#!/usr/bin/env python3
"""Deterministic renderer for onet-18287-identify-areas-need-pesticide-treatment."""
from __future__ import annotations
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
import sys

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


    def render_identify_pesticide_areas(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        field_id = u.str_id(d.get("field_id"))
        pest_count = u.int_in(d.get("pest_count"), 0, 10000)
        threshold = u.int_in(d.get("threshold"), 1, 1000)
        date_val = u.parse_date(d.get("date"))
        if None in (field_id, pest_count, threshold, date_val):
            return u.inv(tid, "bad_value")
        area = u.int_in(d.get("area"), 1, 1000) if "area" in d else None
        needs_treatment = pest_count > threshold
        treatment_area = area if needs_treatment and area else 0
        return {"task_id": tid, "status": "valid", "field": field_id, "needs_treatment": needs_treatment, "treatment_area": treatment_area, "date": str(date_val)}

    def render_create_layer_maps(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        map_id = u.str_id(d.get("map_id"))
        layers = u.int_in(d.get("layers"), 1, 20)
        resolution = u.int_in(d.get("resolution"), 1, 1000)
        date_val = u.parse_date(d.get("date"))
        if None in (map_id, layers, resolution, date_val):
            return u.inv(tid, "bad_value")
        fmt = u.str_id(d.get("format")) if "format" in d else None
        data_size = layers * resolution * 100
        return {"task_id": tid, "status": "valid", "map": map_id, "data_size": data_size, "layers": layers, "date": str(date_val)}

    def render_document_records(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        record_id = u.str_id(d.get("record_id"))
        equipment_id = u.str_id(d.get("equipment_id"))
        reading = u.int_in(d.get("reading"), 0, 10000)
        date_val = u.parse_date(d.get("date"))
        if None in (record_id, equipment_id, reading, date_val):
            return u.inv(tid, "bad_value")
        operator = u.str_id(d.get("operator")) if "operator" in d else None
        status = "normal" if 100 <= reading <= 900 else "alert"
        return {"task_id": tid, "status": "valid", "record": record_id, "equipment": equipment_id, "reading_status": status, "date": str(date_val)}

    def render_evaluate_chemical(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        equipment_id = u.str_id(d.get("equipment_id"))
        flow_rate = u.int_in(d.get("flow_rate"), 1, 500)
        pressure = u.int_in(d.get("pressure"), 1, 200)
        date_val = u.parse_date(d.get("date"))
        if None in (equipment_id, flow_rate, pressure, date_val):
            return u.inv(tid, "bad_value")
        temp = u.int_in(d.get("temperature"), -20, 150) if "temperature" in d else None
        efficiency = u.div_he(flow_rate * 100, pressure)
        compliant = efficiency >= 80
        return {"task_id": tid, "status": "valid", "equipment": equipment_id, "efficiency": efficiency, "compliant": compliant, "date": str(date_val)}

    def render_write_documents(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        doc_id = u.str_id(d.get("doc_id"))
        equipment_type = u.str_id(d.get("equipment_type"))
        pages = u.int_in(d.get("pages"), 1, 500)
        date_val = u.parse_date(d.get("date"))
        if None in (doc_id, equipment_type, pages, date_val):
            return u.inv(tid, "bad_value")
        version = u.str_id(d.get("version")) if "version" in d else None
        review_time = pages * 30
        return {"task_id": tid, "status": "valid", "document": doc_id, "review_minutes": review_time, "equipment": equipment_type, "date": str(date_val)}

    RENDER_FNS = {
        "onet-18287-identify-areas-need-pesticide-treatment": render_identify_pesticide_areas,
        "onet-18289-create-layer-analyze-maps-showing": render_create_layer_maps,
        "onet-18295-document-maintain-records-precision-agriculture": render_document_records,
        "onet-18472-evaluate-chemical-equipment-identify-ways": render_evaluate_chemical,
        "onet-18604-write-documents-describing-protocols-policies": render_write_documents
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_pcost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 10**7)
        bc = u.int_in(d["base_unit_cents"], 1, 10**9)
        sb = u.int_in(d["saving_bps"], 0, 9999)
        fc = u.int_in(d["fixed_cents"], 0, 10**12)
        if None in (un, bc, sb, fc):
            return u.inv(tid, "bad_input")
        base_tot = un * bc + fc
        var_save = u.div_he(un * bc * sb, 10000)
        new_tot = base_tot - var_save
        return {
            "task_id": tid,
            "status": "valid",
            "base_total_cents": base_tot,
            "savings_cents": var_save,
            "net_total_cents": new_tot,
        }

    def fn_render_trpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sec = u.int_in(d["sections"], 1, 500)
        smp = u.int_in(d["samples"], 0, 100000)
        ch = u.int_in(d["charts"], 0, 500)
        mps = u.int_in(d["min_per_section"], 1, 600)
        if None in (sec, smp, ch, mps):
            return u.inv(tid, "bad_input")
        draft_min = sec * mps + ch * 15
        qa_min = (smp + 9) // 10 * 5
        return {
            "task_id": tid,
            "status": "valid",
            "draft_min": draft_min,
            "qa_min": qa_min,
            "total_min": draft_min + qa_min,
        }

    def fn_render_lprop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pa = u.int_in(d["parcel_acres"], 1, 1000000)
        ba = u.int_in(d["buffer_acres"], 0, 1000000)
        mc = u.int_in(d["max_cov_bps"], 1, 10000)
        pr = u.int_in(d["proposed_acres"], 0, 1000000)
        if None in (pa, ba, mc, pr) or ba >= pa:
            return u.inv(tid, "bad_input")
        buildable = pa - ba
        allowed = (buildable * mc) // 10000
        return {
            "task_id": tid,
            "status": "valid",
            "buildable_acres": buildable,
            "max_allowed_acres": allowed,
            "compliant": pr <= allowed,
        }

    def fn_render_ecomp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["measured_ppm"], 0, 1000000)
        lim = u.int_in(d["limit_ppm"], 1, 1000000)
        gr = u.int_in(d["grace_bps"], 0, 5000)
        days = u.int_in(d["days_since_event"], 0, 3650)
        if None in (m, lim, gr, days):
            return u.inv(tid, "bad_input")
        eff_lim = u.div_he(lim * (10000 + gr), 10000)
        exceed = m > eff_lim
        notify = exceed and (days <= 30)
        return {
            "task_id": tid,
            "status": "valid",
            "effective_limit_ppm": eff_lim,
            "excess_ppm": max(0, m - eff_lim),
            "exceeded": exceed,
            "notify_required": notify,
        }

    def fn_render_psych(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.int_in(d["raw_score"], 0, 1000)
        mu = u.int_in(d["mean_score"], 0, 1000)
        sd = u.int_in(d["sd_score"], 1, 500)
        cut = u.int_in(d["cutoff_z_x100"], -500, 500)
        if None in (raw, mu, sd, cut):
            return u.inv(tid, "bad_input")
        z_x100 = u.div_he((raw - mu) * 100, sd)
        t_score = 50 + u.div_he(z_x100, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "z_x100": z_x100,
            "t_score": t_score,
            "flagged": z_x100 <= cut,
        }

    RENDER_FNS = {
        "onet-18607-estimate-production-costs-cost-saving": fn_render_pcost,
        "onet-18613-prepare-technical-research-reports-environmental": fn_render_trpt,
        "onet-18614-review-reports-proposals-relating-land": fn_render_lprop,
        "onet-18616-check-compliance-environmental-laws-notify": fn_render_ecomp,
        "onet-18619-interpret-test-results-prepare-psychological": fn_render_psych,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_rfp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        b = u.int_in(d["budget_cents"], 0, 10**12)
        s = u.int_in(d["scope_items"], 1, 500)
        c = u.int_in(d["complexity"], 1, 5)
        if b is None or s is None or c is None:
            return u.inv(tid, "bad_input")
        pages = min(120, max(10, 8 + 2 * s + 4 * c))
        days = min(60, max(3, 5 + s + 3 * c))
        fee = u.div_he(b * (150 * c + 25 * s), 10000)
        return {"task_id": tid, "status": "valid", "page_limit": pages, "review_days": days, "fee_cents": fee}

    def fn_render_env(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        g = u.int_in(d["material_grade"], 1, 5)
        r = u.int_in(d["recycled_pct"], 0, 100)
        v = u.int_in(d["voc_g_per_l"], 0, 1000)
        n = u.int_in(d["sample_count"], 1, 1000)
        if g is None or r is None or v is None or n is None:
            return u.inv(tid, "bad_input")
        pen = max(0, v - 50) * 2 + max(0, 40 - r) + (5 - g) * 5 + max(0, 10 - n) * 2
        score = max(0, min(100, 100 - pen))
        flag = 1 if (score >= 70 and v <= 100) else 0
        return {"task_id": tid, "status": "valid", "score": score, "pass_flag": flag}

    def fn_render_elec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        w = u.int_in(d["load_watts"], 1, 100000)
        h = u.int_in(d["hours_per_day"], 1, 24)
        e = u.int_in(d["efficiency_bps"], 1, 10000)
        s = u.int_in(d["standby_watts"], 0, 10000)
        if w is None or h is None or e is None or s is None:
            return u.inv(tid, "bad_input")
        daily = u.div_he(w * h * 10000, e) + s * (24 - h)
        annual = u.div_he(daily * 365, 1000)
        return {"task_id": tid, "status": "valid", "daily_wh": daily, "annual_kwh": annual}

    def fn_render_green(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        c = u.int_in(d["project_cost_cents"], 0, 10**12)
        s = u.int_in(d["expected_savings_cents"], 0, 10**12)
        r = u.int_in(d["risk_bps"], 0, 10000)
        y = u.int_in(d["years"], 1, 30)
        if c is None or s is None or r is None or y is None:
            return u.inv(tid, "bad_input")
        gross = s * y
        net = gross - c - u.div_he(gross * r, 10000)
        roi = 0 if c == 0 else u.div_he((gross - c) * 10000, c)
        return {"task_id": tid, "status": "valid", "net_benefit_cents": net, "roi_bps": roi}

    def fn_render_write(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        w = u.int_in(d["word_count"], 100, 100000)
        h = u.int_in(d["research_hours"], 0, 1000)
        r = u.int_in(d["revision_rounds"], 0, 20)
        a = u.int_in(d["audience_level"], 1, 5)
        if w is None or h is None or r is None or a is None:
            return u.inv(tid, "bad_input")
        hours = min(500, max(1, u.div_he(w * (10 + a * 2), 1000) + h + r * 2))
        cost = hours * 7500
        return {"task_id": tid, "status": "valid", "effort_hours": hours, "cost_cents": cost}

    RENDER_FNS = {
        "onet-189-prepare-requests-proposals-statements": fn_render_rfp,
        "onet-19615-evaluate-construction-project-compliance-environm": fn_render_env,
        "onet-19617-design-electrical-components-minimize-electric": fn_render_elec,
        "onet-19623-research-develop-new-green-electronics": fn_render_green,
        "onet-19626-write-reports-articles-web-sites": fn_render_write,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_afuel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pw = u.int_in(d["pack_wh"], 1000, 10**9)
        wpk = u.int_in(d["wh_per_km"], 10, 10000)
        ub = u.int_in(d["usable_bps"], 1000, 10000)
        mr = u.int_in(d["min_range_km"], 1, 10000)
        if None in (pw, wpk, ub, mr):
            return u.inv(tid, "bad_input")
        usable_wh = u.div_he(pw * ub, 10000)
        range_km = usable_wh // wpk
        return {
            "task_id": tid,
            "status": "valid",
            "usable_wh": usable_wh,
            "range_km": range_km,
            "meets_spec": range_km >= mr,
        }

    def fn_render_sfin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cap = u.int_in(d["capex_cents"], 1, 10**14)
        sav = u.int_in(d["annual_save_cents"], 1, 10**14)
        reb = u.int_in(d["rebate_cents"], 0, 10**14)
        mpm = u.int_in(d["max_payback_mo"], 1, 600)
        if None in (cap, sav, reb, mpm) or reb > cap:
            return u.inv(tid, "bad_input")
        net_cap = cap - reb
        payback_mo = (net_cap * 12 + sav - 1) // sav
        return {
            "task_id": tid,
            "status": "valid",
            "net_capex_cents": net_cap,
            "payback_months": payback_mo,
            "viable": payback_mo <= mpm,
        }

    def fn_render_fiber(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        km = u.int_in(d["len_km"], 1, 100000)
        ak = u.int_in(d["atten_md_km"], 1, 100000)
        sp = u.int_in(d["splices"], 0, 10000)
        sm = u.int_in(d["splice_md"], 0, 10000)
        bd = u.int_in(d["budget_md"], 1, 10**9)
        if None in (km, ak, sp, sm, bd):
            return u.inv(tid, "bad_input")
        loss_md = km * ak + sp * sm
        margin_md = bd - loss_md
        return {
            "task_id": tid,
            "status": "valid",
            "total_loss_md": loss_md,
            "margin_md": margin_md,
            "within_budget": margin_md >= 0,
        }

    def fn_render_gbot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cycle_sec"], 1, 3600)
        sh = u.int_in(d["shift_hrs"], 1, 24)
        ut = u.int_in(d["units_target"], 1, 1000000)
        kw = u.int_in(d["kwh_per_unit_x100"], 1, 100000)
        if None in (cs, sh, ut, kw):
            return u.inv(tid, "bad_input")
        shift_units = (sh * 3600) // cs
        energy_x100 = shift_units * kw
        return {
            "task_id": tid,
            "status": "valid",
            "shift_units": shift_units,
            "shift_kwh_x100": energy_x100,
            "meets_target": shift_units >= ut,
        }

    def fn_render_iperm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stored_kg"], 0, 10**9)
        cp = u.int_in(d["cap_kg"], 1, 10**9)
        dh = u.int_in(d["days_held"], 0, 3650)
        md = u.int_in(d["max_days"], 1, 3650)
        if None in (st, cp, dh, md):
            return u.inv(tid, "bad_input")
        util_bps = u.div_he(st * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "util_bps": util_bps,
            "over_cap": st > cp,
            "over_time": dh > md,
            "compliant": (st <= cp) and (dh <= md),
        }

    RENDER_FNS = {
        "onet-19636-develop-specifications-vehicles-powered-alternati": fn_render_afuel,
        "onet-19649-analyze-financial-impacts-sustainable-manufacturi": fn_render_sfin,
        "onet-19663-design-redesign-optical-fibers-minimize": fn_render_fiber,
        "onet-19668-design-robotics-applications-manufacturers-green": fn_render_gbot,
        "onet-19692-evaluate-industrial-operations-compliance-permits": fn_render_iperm,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
