#!/usr/bin/env python3
"""Clean-room independent verifier for onet-18287-identify-areas-need-pesticide-treatment."""
from __future__ import annotations
import re
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "onet-18287-identify-areas-need-pesticide-treatment": "onet-18287-identify-areas-need-pesticide-treatment",
  "onet-18289-create-layer-analyze-maps-showing": "onet-18289-create-layer-analyze-maps-showing",
  "onet-18295-document-maintain-records-precision-agriculture": "onet-18295-document-maintain-records-precision-agriculture",
  "onet-18472-evaluate-chemical-equipment-identify-ways": "onet-18472-evaluate-chemical-equipment-identify-ways",
  "onet-18604-write-documents-describing-protocols-policies": "onet-18604-write-documents-describing-protocols-policies",
  "onet-18607-estimate-production-costs-cost-saving": "onet-18607-estimate-production-costs-cost-saving",
  "onet-18613-prepare-technical-research-reports-environmental": "onet-18613-prepare-technical-research-reports-environmental",
  "onet-18614-review-reports-proposals-relating-land": "onet-18614-review-reports-proposals-relating-land",
  "onet-18616-check-compliance-environmental-laws-notify": "onet-18616-check-compliance-environmental-laws-notify",
  "onet-18619-interpret-test-results-prepare-psychological": "onet-18619-interpret-test-results-prepare-psychological",
  "onet-189-prepare-requests-proposals-statements": "onet-189-prepare-requests-proposals-statements",
  "onet-19615-evaluate-construction-project-compliance-environm": "onet-19615-evaluate-construction-project-compliance-environm",
  "onet-19617-design-electrical-components-minimize-electric": "onet-19617-design-electrical-components-minimize-electric",
  "onet-19623-research-develop-new-green-electronics": "onet-19623-research-develop-new-green-electronics",
  "onet-19626-write-reports-articles-web-sites": "onet-19626-write-reports-articles-web-sites",
  "onet-19636-develop-specifications-vehicles-powered-alternati": "onet-19636-develop-specifications-vehicles-powered-alternati",
  "onet-19649-analyze-financial-impacts-sustainable-manufacturi": "onet-19649-analyze-financial-impacts-sustainable-manufacturi",
  "onet-19663-design-redesign-optical-fibers-minimize": "onet-19663-design-redesign-optical-fibers-minimize",
  "onet-19668-design-robotics-applications-manufacturers-green": "onet-19668-design-robotics-applications-manufacturers-green",
  "onet-19692-evaluate-industrial-operations-compliance-permits": "onet-19692-evaluate-industrial-operations-compliance-permits"
}
REQ_FIELDS = {
  "onet-18287-identify-areas-need-pesticide-treatment": [
    "field_id",
    "pest_count",
    "threshold",
    "date"
  ],
  "onet-18289-create-layer-analyze-maps-showing": [
    "map_id",
    "layers",
    "resolution",
    "date"
  ],
  "onet-18295-document-maintain-records-precision-agriculture": [
    "record_id",
    "equipment_id",
    "reading",
    "date"
  ],
  "onet-18472-evaluate-chemical-equipment-identify-ways": [
    "equipment_id",
    "flow_rate",
    "pressure",
    "date"
  ],
  "onet-18604-write-documents-describing-protocols-policies": [
    "doc_id",
    "equipment_type",
    "pages",
    "date"
  ],
  "onet-18607-estimate-production-costs-cost-saving": [
    "units",
    "base_unit_cents",
    "saving_bps",
    "fixed_cents"
  ],
  "onet-18613-prepare-technical-research-reports-environmental": [
    "sections",
    "samples",
    "charts",
    "min_per_section"
  ],
  "onet-18614-review-reports-proposals-relating-land": [
    "parcel_acres",
    "buffer_acres",
    "max_cov_bps",
    "proposed_acres"
  ],
  "onet-18616-check-compliance-environmental-laws-notify": [
    "measured_ppm",
    "limit_ppm",
    "grace_bps",
    "days_since_event"
  ],
  "onet-18619-interpret-test-results-prepare-psychological": [
    "raw_score",
    "mean_score",
    "sd_score",
    "cutoff_z_x100"
  ],
  "onet-189-prepare-requests-proposals-statements": [
    "budget_cents",
    "scope_items",
    "complexity"
  ],
  "onet-19615-evaluate-construction-project-compliance-environm": [
    "material_grade",
    "recycled_pct",
    "voc_g_per_l",
    "sample_count"
  ],
  "onet-19617-design-electrical-components-minimize-electric": [
    "load_watts",
    "hours_per_day",
    "efficiency_bps",
    "standby_watts"
  ],
  "onet-19623-research-develop-new-green-electronics": [
    "project_cost_cents",
    "expected_savings_cents",
    "risk_bps",
    "years"
  ],
  "onet-19626-write-reports-articles-web-sites": [
    "word_count",
    "research_hours",
    "revision_rounds",
    "audience_level"
  ],
  "onet-19636-develop-specifications-vehicles-powered-alternati": [
    "pack_wh",
    "wh_per_km",
    "usable_bps",
    "min_range_km"
  ],
  "onet-19649-analyze-financial-impacts-sustainable-manufacturi": [
    "capex_cents",
    "annual_save_cents",
    "rebate_cents",
    "max_payback_mo"
  ],
  "onet-19663-design-redesign-optical-fibers-minimize": [
    "len_km",
    "atten_md_km",
    "splices",
    "splice_md",
    "budget_md"
  ],
  "onet-19668-design-robotics-applications-manufacturers-green": [
    "cycle_sec",
    "shift_hrs",
    "units_target",
    "kwh_per_unit_x100"
  ],
  "onet-19692-evaluate-industrial-operations-compliance-permits": [
    "stored_kg",
    "cap_kg",
    "days_held",
    "max_days"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-18287-identify-areas-need-pesticide-treatment": [
    "area",
    "date",
    "field_id",
    "pest_count",
    "threshold"
  ],
  "onet-18289-create-layer-analyze-maps-showing": [
    "date",
    "format",
    "layers",
    "map_id",
    "resolution"
  ],
  "onet-18295-document-maintain-records-precision-agriculture": [
    "date",
    "equipment_id",
    "operator",
    "reading",
    "record_id"
  ],
  "onet-18472-evaluate-chemical-equipment-identify-ways": [
    "date",
    "equipment_id",
    "flow_rate",
    "pressure",
    "temperature"
  ],
  "onet-18604-write-documents-describing-protocols-policies": [
    "date",
    "doc_id",
    "equipment_type",
    "pages",
    "version"
  ],
  "onet-18607-estimate-production-costs-cost-saving": [
    "base_unit_cents",
    "fixed_cents",
    "saving_bps",
    "units"
  ],
  "onet-18613-prepare-technical-research-reports-environmental": [
    "charts",
    "min_per_section",
    "samples",
    "sections"
  ],
  "onet-18614-review-reports-proposals-relating-land": [
    "buffer_acres",
    "max_cov_bps",
    "parcel_acres",
    "proposed_acres"
  ],
  "onet-18616-check-compliance-environmental-laws-notify": [
    "days_since_event",
    "grace_bps",
    "limit_ppm",
    "measured_ppm"
  ],
  "onet-18619-interpret-test-results-prepare-psychological": [
    "cutoff_z_x100",
    "mean_score",
    "raw_score",
    "sd_score"
  ],
  "onet-189-prepare-requests-proposals-statements": [
    "budget_cents",
    "complexity",
    "scope_items"
  ],
  "onet-19615-evaluate-construction-project-compliance-environm": [
    "material_grade",
    "recycled_pct",
    "sample_count",
    "voc_g_per_l"
  ],
  "onet-19617-design-electrical-components-minimize-electric": [
    "efficiency_bps",
    "hours_per_day",
    "load_watts",
    "standby_watts"
  ],
  "onet-19623-research-develop-new-green-electronics": [
    "expected_savings_cents",
    "project_cost_cents",
    "risk_bps",
    "years"
  ],
  "onet-19626-write-reports-articles-web-sites": [
    "audience_level",
    "research_hours",
    "revision_rounds",
    "word_count"
  ],
  "onet-19636-develop-specifications-vehicles-powered-alternati": [
    "min_range_km",
    "pack_wh",
    "usable_bps",
    "wh_per_km"
  ],
  "onet-19649-analyze-financial-impacts-sustainable-manufacturi": [
    "annual_save_cents",
    "capex_cents",
    "max_payback_mo",
    "rebate_cents"
  ],
  "onet-19663-design-redesign-optical-fibers-minimize": [
    "atten_md_km",
    "budget_md",
    "len_km",
    "splice_md",
    "splices"
  ],
  "onet-19668-design-robotics-applications-manufacturers-green": [
    "cycle_sec",
    "kwh_per_unit_x100",
    "shift_hrs",
    "units_target"
  ],
  "onet-19692-evaluate-industrial-operations-compliance-permits": [
    "cap_kg",
    "days_held",
    "max_days",
    "stored_kg"
  ]
}.items()}
CSV_MODES = {}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    import datetime

    import json

    import math

    from typing import Any, Dict, List, Tuple, Optional


    def check_identify_pesticide_areas(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        fid = u.str_id(d.get("field_id"))
        pc = u.int_in(d.get("pest_count"), 0, 10000)
        thr = u.int_in(d.get("threshold"), 1, 1000)
        dt = u.parse_date(d.get("date"))
        if None in (fid, pc, thr, dt):
            return u.inv(tid, "bad_value")
        ar = u.int_in(d.get("area"), 1, 1000) if "area" in d else None
        treat = pc > thr
        treat_area = ar if treat and ar else 0
        return {"task_id": tid, "status": "valid", "field": fid, "needs_treatment": treat, "treatment_area": treat_area, "date": str(dt)}

    def check_create_layer_maps(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        mid = u.str_id(d.get("map_id"))
        lyrs = u.int_in(d.get("layers"), 1, 20)
        res = u.int_in(d.get("resolution"), 1, 1000)
        dt = u.parse_date(d.get("date"))
        if None in (mid, lyrs, res, dt):
            return u.inv(tid, "bad_value")
        frm = u.str_id(d.get("format")) if "format" in d else None
        sz = lyrs * res * 100
        return {"task_id": tid, "status": "valid", "map": mid, "data_size": sz, "layers": lyrs, "date": str(dt)}

    def check_document_records(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        rid = u.str_id(d.get("record_id"))
        eid = u.str_id(d.get("equipment_id"))
        rd = u.int_in(d.get("reading"), 0, 10000)
        dt = u.parse_date(d.get("date"))
        if None in (rid, eid, rd, dt):
            return u.inv(tid, "bad_value")
        op = u.str_id(d.get("operator")) if "operator" in d else None
        st = "normal" if 100 <= rd <= 900 else "alert"
        return {"task_id": tid, "status": "valid", "record": rid, "equipment": eid, "reading_status": st, "date": str(dt)}

    def check_evaluate_chemical(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        eid = u.str_id(d.get("equipment_id"))
        fr = u.int_in(d.get("flow_rate"), 1, 500)
        pr = u.int_in(d.get("pressure"), 1, 200)
        dt = u.parse_date(d.get("date"))
        if None in (eid, fr, pr, dt):
            return u.inv(tid, "bad_value")
        tp = u.int_in(d.get("temperature"), -20, 150) if "temperature" in d else None
        eff = u.div_he(fr * 100, pr)
        comp = eff >= 80
        return {"task_id": tid, "status": "valid", "equipment": eid, "efficiency": eff, "compliant": comp, "date": str(dt)}

    def check_write_documents(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        did = u.str_id(d.get("doc_id"))
        etype = u.str_id(d.get("equipment_type"))
        pgs = u.int_in(d.get("pages"), 1, 500)
        dt = u.parse_date(d.get("date"))
        if None in (did, etype, pgs, dt):
            return u.inv(tid, "bad_value")
        ver = u.str_id(d.get("version")) if "version" in d else None
        rt = pgs * 30
        return {"task_id": tid, "status": "valid", "document": did, "review_minutes": rt, "equipment": etype, "date": str(dt)}

    CHECK_FNS = {
        "onet-18287-identify-areas-need-pesticide-treatment": check_identify_pesticide_areas,
        "onet-18289-create-layer-analyze-maps-showing": check_create_layer_maps,
        "onet-18295-document-maintain-records-precision-agriculture": check_document_records,
        "onet-18472-evaluate-chemical-equipment-identify-ways": check_evaluate_chemical,
        "onet-18604-write-documents-describing-protocols-policies": check_write_documents
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_pcost(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        qty = u.int_in(d["units"], 1, 10**7)
        unit = u.int_in(d["base_unit_cents"], 1, 10**9)
        bps = u.int_in(d["saving_bps"], 0, 9999)
        fix = u.int_in(d["fixed_cents"], 0, 10**12)
        if any(x is None for x in (qty, unit, bps, fix)):
            return u.inv(tid, "bad_input")
        var = qty * unit
        disc = he(var * bps, 10000)
        tot = var + fix
        return {
            "task_id": tid,
            "status": "valid",
            "base_total_cents": tot,
            "savings_cents": disc,
            "net_total_cents": tot - disc,
        }

    def fn_check_trpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sections"], 1, 500)
        n = u.int_in(d["samples"], 0, 100000)
        c = u.int_in(d["charts"], 0, 500)
        m = u.int_in(d["min_per_section"], 1, 600)
        if any(v is None for v in (s, n, c, m)):
            return u.inv(tid, "bad_input")
        dr = s * m + 15 * c
        batches = -((-n) // 10)
        qa = batches * 5
        return {
            "task_id": tid,
            "status": "valid",
            "draft_min": dr,
            "qa_min": qa,
            "total_min": dr + qa,
        }

    def fn_check_lprop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tot = u.int_in(d["parcel_acres"], 1, 1000000)
        buf = u.int_in(d["buffer_acres"], 0, 1000000)
        cap = u.int_in(d["max_cov_bps"], 1, 10000)
        req_a = u.int_in(d["proposed_acres"], 0, 1000000)
        if any(x is None for x in (tot, buf, cap, req_a)) or buf >= tot:
            return u.inv(tid, "bad_input")
        net = tot - buf
        lim, _ = divmod(net * cap, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "buildable_acres": net,
            "max_allowed_acres": lim,
            "compliant": req_a <= lim,
        }

    def fn_check_ecomp(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = u.int_in(d["measured_ppm"], 0, 1000000)
        base = u.int_in(d["limit_ppm"], 1, 1000000)
        gb = u.int_in(d["grace_bps"], 0, 5000)
        age = u.int_in(d["days_since_event"], 0, 3650)
        if any(v is None for v in (val, base, gb, age)):
            return u.inv(tid, "bad_input")
        ceil_ppm = bankers(base * (10000 + gb), 10000)
        over = val - ceil_ppm if val > ceil_ppm else 0
        return {
            "task_id": tid,
            "status": "valid",
            "effective_limit_ppm": ceil_ppm,
            "excess_ppm": over,
            "exceeded": over > 0,
            "notify_required": over > 0 and age <= 30,
        }

    def fn_check_psych(tid, d, u):
        def round_he(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["raw_score"], 0, 1000)
        m = u.int_in(d["mean_score"], 0, 1000)
        s = u.int_in(d["sd_score"], 1, 500)
        c = u.int_in(d["cutoff_z_x100"], -500, 500)
        if any(v is None for v in (x, m, s, c)):
            return u.inv(tid, "bad_input")
        z = round_he((x - m) * 100, s)
        t = 50 + round_he(z, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "z_x100": z,
            "t_score": t,
            "flagged": z <= c,
        }

    CHECK_FNS = {
        "onet-18607-estimate-production-costs-cost-saving": fn_check_pcost,
        "onet-18613-prepare-technical-research-reports-environmental": fn_check_trpt,
        "onet-18614-review-reports-proposals-relating-land": fn_check_lprop,
        "onet-18616-check-compliance-environmental-laws-notify": fn_check_ecomp,
        "onet-18619-interpret-test-results-prepare-psychological": fn_check_psych,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_rfp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = []
        for f, lo, hi in (("budget_cents", 0, 10**12), ("scope_items", 1, 500), ("complexity", 1, 5)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        b, s, c = vals
        pages = min(120, max(10, 8 + 2 * s + 4 * c))
        days = min(60, max(3, 5 + s + 3 * c))
        fee = u.div_he(b * (150 * c + 25 * s), 10000)
        return {"task_id": tid, "status": "valid", "page_limit": pages, "review_days": days, "fee_cents": fee}

    def fn_check_env(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = []
        for f, lo, hi in (("material_grade", 1, 5), ("recycled_pct", 0, 100), ("voc_g_per_l", 0, 1000), ("sample_count", 1, 1000)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        g, r, v, n = vals
        pen = max(0, v - 50) * 2 + max(0, 40 - r) + (5 - g) * 5 + max(0, 10 - n) * 2
        score = max(0, min(100, 100 - pen))
        flag = 1 if (score >= 70 and v <= 100) else 0
        return {"task_id": tid, "status": "valid", "score": score, "pass_flag": flag}

    def fn_check_elec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = []
        for f, lo, hi in (("load_watts", 1, 100000), ("hours_per_day", 1, 24), ("efficiency_bps", 1, 10000), ("standby_watts", 0, 10000)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        w, h, e, s = vals
        daily = u.div_he(w * h * 10000, e) + s * (24 - h)
        annual = u.div_he(daily * 365, 1000)
        return {"task_id": tid, "status": "valid", "daily_wh": daily, "annual_kwh": annual}

    def fn_check_green(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = []
        for f, lo, hi in (("project_cost_cents", 0, 10**12), ("expected_savings_cents", 0, 10**12), ("risk_bps", 0, 10000), ("years", 1, 30)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        c, s, r, y = vals
        gross = s * y
        net = gross - c - u.div_he(gross * r, 10000)
        roi = 0 if c == 0 else u.div_he((gross - c) * 10000, c)
        return {"task_id": tid, "status": "valid", "net_benefit_cents": net, "roi_bps": roi}

    def fn_check_write(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = []
        for f, lo, hi in (("word_count", 100, 100000), ("research_hours", 0, 1000), ("revision_rounds", 0, 20), ("audience_level", 1, 5)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        w, h, r, a = vals
        hours = min(500, max(1, u.div_he(w * (10 + a * 2), 1000) + h + r * 2))
        cost = hours * 7500
        return {"task_id": tid, "status": "valid", "effort_hours": hours, "cost_cents": cost}

    CHECK_FNS = {
        "onet-189-prepare-requests-proposals-statements": fn_check_rfp,
        "onet-19615-evaluate-construction-project-compliance-environm": fn_check_env,
        "onet-19617-design-electrical-components-minimize-electric": fn_check_elec,
        "onet-19623-research-develop-new-green-electronics": fn_check_green,
        "onet-19626-write-reports-articles-web-sites": fn_check_write,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_afuel(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["pack_wh"], 1000, 10**9)
        c = u.int_in(d["wh_per_km"], 10, 10000)
        b = u.int_in(d["usable_bps"], 1000, 10000)
        lim = u.int_in(d["min_range_km"], 1, 10000)
        if any(x is None for x in (e, c, b, lim)):
            return u.inv(tid, "bad_input")
        net = he(e * b, 10000)
        km, _ = divmod(net, c)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_wh": net,
            "range_km": km,
            "meets_spec": km >= lim,
        }

    def fn_check_sfin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["capex_cents"], 1, 10**14)
        s = u.int_in(d["annual_save_cents"], 1, 10**14)
        r = u.int_in(d["rebate_cents"], 0, 10**14)
        lim = u.int_in(d["max_payback_mo"], 1, 600)
        if any(v is None for v in (c, s, r, lim)) or r > c:
            return u.inv(tid, "bad_input")
        outlay = c - r
        mos = -((-(outlay * 12)) // s)
        return {
            "task_id": tid,
            "status": "valid",
            "net_capex_cents": outlay,
            "payback_months": mos,
            "viable": mos <= lim,
        }

    def fn_check_fiber(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dist = u.int_in(d["len_km"], 1, 100000)
        rate = u.int_in(d["atten_md_km"], 1, 100000)
        cnt = u.int_in(d["splices"], 0, 10000)
        each = u.int_in(d["splice_md"], 0, 10000)
        cap = u.int_in(d["budget_md"], 1, 10**9)
        if any(x is None for x in (dist, rate, cnt, each, cap)):
            return u.inv(tid, "bad_input")
        tot = sum((dist * rate, cnt * each))
        rem = cap - tot
        return {
            "task_id": tid,
            "status": "valid",
            "total_loss_md": tot,
            "margin_md": rem,
            "within_budget": tot <= cap,
        }

    def fn_check_gbot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        sec = u.int_in(d["cycle_sec"], 1, 3600)
        hrs = u.int_in(d["shift_hrs"], 1, 24)
        goal = u.int_in(d["units_target"], 1, 1000000)
        e_unit = u.int_in(d["kwh_per_unit_x100"], 1, 100000)
        if any(v is None for v in (sec, hrs, goal, e_unit)):
            return u.inv(tid, "bad_input")
        cap, _ = divmod(3600 * hrs, sec)
        return {
            "task_id": tid,
            "status": "valid",
            "shift_units": cap,
            "shift_kwh_x100": cap * e_unit,
            "meets_target": cap >= goal,
        }

    def fn_check_iperm(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        kg = u.int_in(d["stored_kg"], 0, 10**9)
        lim = u.int_in(d["cap_kg"], 1, 10**9)
        days = u.int_in(d["days_held"], 0, 3650)
        maxd = u.int_in(d["max_days"], 1, 3650)
        if any(v is None for v in (kg, lim, days, maxd)):
            return u.inv(tid, "bad_input")
        bps = bankers(kg * 10000, lim)
        bad_w = kg > lim
        bad_d = days > maxd
        return {
            "task_id": tid,
            "status": "valid",
            "util_bps": bps,
            "over_cap": bad_w,
            "over_time": bad_d,
            "compliant": not bad_w and not bad_d,
        }

    CHECK_FNS = {
        "onet-19636-develop-specifications-vehicles-powered-alternati": fn_check_afuel,
        "onet-19649-analyze-financial-impacts-sustainable-manufacturi": fn_check_sfin,
        "onet-19663-design-redesign-optical-fibers-minimize": fn_check_fiber,
        "onet-19668-design-robotics-applications-manufacturers-green": fn_check_gbot,
        "onet-19692-evaluate-industrial-operations-compliance-permits": fn_check_iperm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Identify areas in need of pesticide treatment by analyzing geospatial data": "onet-18287-identify-areas-need-pesticide-treatment",
  "Create, layer, and analyze maps showing precision agricultural data": "onet-18289-create-layer-analyze-maps-showing",
  "Document and maintain records of precision agriculture information": "onet-18295-document-maintain-records-precision-agriculture",
  "Evaluate chemical equipment and processes to identify ways to optimize performance or to ensure compliance": "onet-18472-evaluate-chemical-equipment-identify-ways",
  "Write documents describing protocols, policies, standards for use, maintenance, and repair of medical equipment": "onet-18604-write-documents-describing-protocols-policies",
  "Estimate production costs, cost saving methods": "onet-18607-estimate-production-costs-cost-saving",
  "Prepare technical and research reports": "onet-18613-prepare-technical-research-reports-environmental",
  "Review reports and proposals": "onet-18614-review-reports-proposals-relating-land",
  "Check for, and ensure compliance with, environmental laws": "onet-18616-check-compliance-environmental-laws-notify",
  "Interpret test results and prepare psychological reports for teachers, administrators, and parents": "onet-18619-interpret-test-results-prepare-psychological",
  "Prepare requests for proposals or statements of work": "onet-189-prepare-requests-proposals-statements",
  "Evaluate construction project materials for compliance with environmental standards": "onet-19615-evaluate-construction-project-compliance-environm",
  "Design electrical systems or components that minimize electric energy requirements": "onet-19617-design-electrical-components-minimize-electric",
  "Research or develop new green electronics technologies": "onet-19623-research-develop-new-green-electronics",
  "Write reports or articles for Web sites or newsletters related to environmental engineering issues": "onet-19626-write-reports-articles-web-sites",
  "Develop specifications for vehicles powered by alternative fuels or alternative power methods": "onet-19636-develop-specifications-vehicles-powered-alternati",
  "Analyze the financial impacts of sustainable manufacturing processes or sustainable product manufacturing": "onet-19649-analyze-financial-impacts-sustainable-manufacturi",
  "Design or redesign optical fibers to minimize energy loss": "onet-19663-design-redesign-optical-fibers-minimize",
  "Design robotics applications for manufacturers of green products": "onet-19668-design-robotics-applications-manufacturers-green",
  "Evaluate industrial operations for compliance with permits or regulations related to the generation, storage": "onet-19692-evaluate-industrial-operations-compliance-permits"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
