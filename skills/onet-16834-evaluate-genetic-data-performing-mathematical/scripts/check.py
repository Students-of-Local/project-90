#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16834-evaluate-genetic-data-performing-mathematical."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "onet-16834-evaluate-genetic-data-performing-mathematical": "onet-16834-evaluate-genetic-data-performing-mathematical",
  "onet-16836-design-sampling-plans-coordinate-field": "onet-16836-design-sampling-plans-coordinate-field",
  "onet-16837-create-use-statistical-models-analysis": "onet-16837-create-use-statistical-models-analysis",
  "onet-16841-write-reports-academic-papers-communicate": "onet-16841-write-reports-academic-papers-communicate",
  "onet-16845-prepare-grant-applications-obtain-funding": "onet-16845-prepare-grant-applications-obtain-funding",
  "onet-16847-develop-contribute-development-educational-outrea": "onet-16847-develop-contribute-development-educational-outrea",
  "onet-16850-prepare-study-reports-memoranda-briefs": "onet-16850-prepare-study-reports-memoranda-briefs",
  "onet-16856-develop-environmental-restoration-project-schedul": "onet-16856-develop-environmental-restoration-project-schedul",
  "onet-16858-create-diagrams-communicate-environmental-remedia": "onet-16858-create-diagrams-communicate-environmental-remedia",
  "onet-16867-identify-environmental-mitigation-alternatives-en": "onet-16867-identify-environmental-mitigation-alternatives-en",
  "onet-16868-create-environmental-models-simulations-geographi": "onet-16868-create-environmental-models-simulations-geographi",
  "onet-16895-forecast-future-status-condition-ecosystems": "onet-16895-forecast-future-status-condition-ecosystems",
  "onet-16896-conduct-applied-research-effects-industrial": "onet-16896-conduct-applied-research-effects-industrial",
  "onet-16902-write-technical-documents-academic-articles": "onet-16902-write-technical-documents-academic-articles",
  "onet-16903-write-social-legal-economic-impact": "onet-16903-write-social-legal-economic-impact",
  "onet-16906-develop-collecting-analyzing-interpreting-environ": "onet-16906-develop-collecting-analyzing-interpreting-environ",
  "onet-16908-develop-environmental-research-project-plans": "onet-16908-develop-environmental-research-project-plans",
  "onet-16934-prepare-review-engineering-studies-specifications": "onet-16934-prepare-review-engineering-studies-specifications",
  "onet-16941-analyze-traffic-counting-programs": "onet-16941-analyze-traffic-counting-programs",
  "onet-16942-review-development-plans-transportation-effects": "onet-16942-review-development-plans-transportation-effects"
}
REQ_FIELDS = {
  "onet-16834-evaluate-genetic-data-performing-mathematical": [
    "sample_count",
    "variant_count",
    "alt_alleles",
    "total_alleles"
  ],
  "onet-16836-design-sampling-plans-coordinate-field": [
    "strata",
    "samples_per_stratum",
    "budget_cents",
    "cost_per_sample_cents"
  ],
  "onet-16837-create-use-statistical-models-analysis": [
    "n",
    "sum_x",
    "sum_y",
    "sum_xy",
    "sum_xx"
  ],
  "onet-16841-write-reports-academic-papers-communicate": [
    "pages",
    "words_per_page",
    "figures",
    "tables",
    "deadline_days"
  ],
  "onet-16845-prepare-grant-applications-obtain-funding": [
    "requested_cents",
    "match_cents",
    "indirect_rate_bps",
    "duration_months"
  ],
  "onet-16847-develop-contribute-development-educational-outrea": [
    "program_id",
    "hours"
  ],
  "onet-16850-prepare-study-reports-memoranda-briefs": [
    "report_id",
    "pages"
  ],
  "onet-16856-develop-environmental-restoration-project-schedul": [
    "project_id",
    "days"
  ],
  "onet-16858-create-diagrams-communicate-environmental-remedia": [
    "diagram_id",
    "panels"
  ],
  "onet-16867-identify-environmental-mitigation-alternatives-en": [
    "alt_id",
    "cost_cents"
  ],
  "onet-16868-create-environmental-models-simulations-geographi": [
    "model_type",
    "grid_cells",
    "time_steps",
    "load_kg",
    "decay_bps",
    "volume_m3"
  ],
  "onet-16895-forecast-future-status-condition-ecosystems": [
    "ecosystem_type",
    "baseline_index",
    "trend_bps",
    "horizon_years",
    "area_ha"
  ],
  "onet-16896-conduct-applied-research-effects-industrial": [
    "process_type",
    "sample_count",
    "treatment_cost_cents",
    "restoration_cost_cents",
    "protected_area_ha",
    "impact_bps"
  ],
  "onet-16902-write-technical-documents-academic-articles": [
    "doc_type",
    "word_count",
    "figure_count",
    "review_hours",
    "hourly_rate_cents",
    "deadline_days"
  ],
  "onet-16903-write-social-legal-economic-impact": [
    "policy_area",
    "affected_population",
    "annual_benefit_cents",
    "annual_cost_cents",
    "discount_bps",
    "horizon_years"
  ],
  "onet-16906-develop-collecting-analyzing-interpreting-environ": [
    "site_id",
    "period",
    "samples",
    "cost_per_sample_cents",
    "budget_cents",
    "quality_bps"
  ],
  "onet-16908-develop-environmental-research-project-plans": [
    "plan_id",
    "start_date",
    "duration_days",
    "staff_count",
    "budget_cents",
    "daily_rate_cents"
  ],
  "onet-16934-prepare-review-engineering-studies-specifications": [
    "study_id",
    "review_date",
    "pages",
    "reviewers",
    "hours_per_page_bps",
    "hourly_rate_cents",
    "budget_cents"
  ],
  "onet-16941-analyze-traffic-counting-programs": [
    "counter_id",
    "count_date",
    "vehicle_count",
    "interval_minutes",
    "peak_factor_bps",
    "capacity_per_hour"
  ],
  "onet-16942-review-development-plans-transportation-effects": [
    "plan_id",
    "review_date",
    "dwelling_units",
    "trips_per_unit_bps",
    "road_capacity_vph",
    "mitigation_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16834-evaluate-genetic-data-performing-mathematical": [
    "alt_alleles",
    "sample_count",
    "total_alleles",
    "variant_count"
  ],
  "onet-16836-design-sampling-plans-coordinate-field": [
    "budget_cents",
    "cost_per_sample_cents",
    "samples_per_stratum",
    "strata"
  ],
  "onet-16837-create-use-statistical-models-analysis": [
    "n",
    "sum_x",
    "sum_xx",
    "sum_xy",
    "sum_y"
  ],
  "onet-16841-write-reports-academic-papers-communicate": [
    "deadline_days",
    "figures",
    "pages",
    "tables",
    "words_per_page"
  ],
  "onet-16845-prepare-grant-applications-obtain-funding": [
    "duration_months",
    "indirect_rate_bps",
    "match_cents",
    "requested_cents"
  ],
  "onet-16847-develop-contribute-development-educational-outrea": [
    "hours",
    "participants",
    "program_id"
  ],
  "onet-16850-prepare-study-reports-memoranda-briefs": [
    "copies",
    "pages",
    "report_id"
  ],
  "onet-16856-develop-environmental-restoration-project-schedul": [
    "budget_cents",
    "days",
    "project_id"
  ],
  "onet-16858-create-diagrams-communicate-environmental-remedia": [
    "diagram_id",
    "layers",
    "panels"
  ],
  "onet-16867-identify-environmental-mitigation-alternatives-en": [
    "alt_id",
    "benefit_cents",
    "cost_cents"
  ],
  "onet-16868-create-environmental-models-simulations-geographi": [
    "decay_bps",
    "grid_cells",
    "load_kg",
    "model_type",
    "time_steps",
    "volume_m3"
  ],
  "onet-16895-forecast-future-status-condition-ecosystems": [
    "area_ha",
    "baseline_index",
    "ecosystem_type",
    "horizon_years",
    "trend_bps"
  ],
  "onet-16896-conduct-applied-research-effects-industrial": [
    "impact_bps",
    "process_type",
    "protected_area_ha",
    "restoration_cost_cents",
    "sample_count",
    "treatment_cost_cents"
  ],
  "onet-16902-write-technical-documents-academic-articles": [
    "deadline_days",
    "doc_type",
    "figure_count",
    "hourly_rate_cents",
    "review_hours",
    "word_count"
  ],
  "onet-16903-write-social-legal-economic-impact": [
    "affected_population",
    "annual_benefit_cents",
    "annual_cost_cents",
    "discount_bps",
    "horizon_years",
    "policy_area"
  ],
  "onet-16906-develop-collecting-analyzing-interpreting-environ": [
    "budget_cents",
    "cost_per_sample_cents",
    "period",
    "quality_bps",
    "samples",
    "site_id"
  ],
  "onet-16908-develop-environmental-research-project-plans": [
    "budget_cents",
    "daily_rate_cents",
    "duration_days",
    "plan_id",
    "staff_count",
    "start_date"
  ],
  "onet-16934-prepare-review-engineering-studies-specifications": [
    "budget_cents",
    "hourly_rate_cents",
    "hours_per_page_bps",
    "pages",
    "review_date",
    "reviewers",
    "study_id"
  ],
  "onet-16941-analyze-traffic-counting-programs": [
    "capacity_per_hour",
    "count_date",
    "counter_id",
    "interval_minutes",
    "peak_factor_bps",
    "vehicle_count"
  ],
  "onet-16942-review-development-plans-transportation-effects": [
    "dwelling_units",
    "mitigation_bps",
    "plan_id",
    "review_date",
    "road_capacity_vph",
    "trips_per_unit_bps"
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

    def c1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("sample_count", "variant_count", "alt_alleles", "total_alleles")
        absent = [k for k in keys if d.get(k) is None]
        if absent: return u.need(tid, absent)
        bounds = {"sample_count": (1, 100000), "variant_count": (1, 100000), "alt_alleles": (0, 1000000), "total_alleles": (1, 1000000)}
        vals = {}
        for k in keys:
            lo, hi = bounds[k]
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        if vals["alt_alleles"] > vals["total_alleles"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "allele_freq_bps": u.div_he(vals["alt_alleles"] * 10000, vals["total_alleles"]), "variants_per_sample_bps": u.div_he(vals["variant_count"] * 10000, vals["sample_count"])}

    def c2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("strata", "samples_per_stratum", "budget_cents", "cost_per_sample_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        def g(k, lo, hi):
            return u.int_in(d[k], lo, hi)
        a = g("strata", 1, 1000)
        b = g("samples_per_stratum", 1, 10000)
        c = g("budget_cents", 0, 10**12)
        e = g("cost_per_sample_cents", 1, 10**9)
        if a is None or b is None or c is None or e is None: return u.inv(tid, "bad_input")
        total = a * b
        cost = total * e
        return {"task_id": tid, "status": "valid", "total_samples": total, "total_cost_cents": cost, "budget_remaining_cents": c - cost}

    def c3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fields = ("n", "sum_x", "sum_y", "sum_xy", "sum_xx")
        missing = []
        for f in fields:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        n = u.int_in(d["n"], 2, 100000)
        sx = u.int_in(d["sum_x"], -10**12, 10**12)
        sy = u.int_in(d["sum_y"], -10**12, 10**12)
        sxy = u.int_in(d["sum_xy"], -10**12, 10**12)
        sxx = u.int_in(d["sum_xx"], -10**12, 10**12)
        if any(v is None for v in (n, sx, sy, sxy, sxx)): return u.inv(tid, "bad_input")
        dnom = n * sxx - sx * sx
        if dnom <= 0: return u.inv(tid, "bad_input")
        numer = n * sxy - sx * sy
        return {"task_id": tid, "status": "valid", "slope_bps": u.div_he(numer * 10000, dnom), "intercept_bps": u.div_he((sy * dnom - numer * sx) * 10000, n * dnom)}

    def c4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("pages", "words_per_page", "figures", "tables", "deadline_days")
        miss = [k for k in req if d.get(k) is None]
        if miss: return u.need(tid, miss)
        vals = [u.int_in(d["pages"], 1, 1000), u.int_in(d["words_per_page"], 1, 2000), u.int_in(d["figures"], 0, 1000), u.int_in(d["tables"], 0, 1000), u.int_in(d["deadline_days"], 1, 3650)]
        if any(x is None for x in vals): return u.inv(tid, "bad_input")
        pg, wpp, fg, tb, dd = vals
        tw = pg * wpp
        tew = tw + 250 * fg + 300 * tb
        return {"task_id": tid, "status": "valid", "total_words": tw, "total_equiv_words": tew, "words_per_day": u.div_he(tew, dd)}

    def c5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("requested_cents", 0, 10**12), ("match_cents", 0, 10**12), ("indirect_rate_bps", 0, 10000), ("duration_months", 1, 120))
        miss = []
        for k, _, _ in spec:
            if k not in d or d[k] is None: miss.append(k)
        if miss: return u.need(tid, miss)
        got = {}
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got[k] = v
        ind = u.div_he(got["requested_cents"] * got["indirect_rate_bps"], 10000)
        tf = got["requested_cents"] + ind + got["match_cents"]
        return {"task_id": tid, "status": "valid", "indirect_cents": ind, "total_funding_cents": tf, "monthly_cents": u.div_he(tf, got["duration_months"])}

    CHECK_FNS = {
        "onet-16834-evaluate-genetic-data-performing-mathematical": c1,
        "onet-16836-design-sampling-plans-coordinate-field": c2,
        "onet-16837-create-use-statistical-models-analysis": c3,
        "onet-16841-write-reports-academic-papers-communicate": c4,
        "onet-16845-prepare-grant-applications-obtain-funding": c5,
    }
    return CHECK_FNS


def _init_b1():
    import datetime


    def fn_check_edu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                need.append(f)
        if need:
            return u.need(tid, need)
        h = u.int_in(d.get("hours"), 1, 100000)
        if h is None:
            return u.inv(tid, "bad_input")
        code = u.str_id(d.get("program_id"))
        if code is None:
            return u.inv(tid, "bad_input")
        p = u.int_in(d.get("participants", 0), 0, 1000000)
        if p is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": code, "hours": h, "participants": p, "score": p + h * 100}

    def fn_check_report(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                need.append(f)
        if need:
            return u.need(tid, need)
        pg = u.int_in(d.get("pages"), 1, 100000)
        if pg is None:
            return u.inv(tid, "bad_input")
        code = u.str_id(d.get("report_id"))
        if code is None:
            return u.inv(tid, "bad_input")
        cp = u.int_in(d.get("copies", 1), 1, 100000)
        if cp is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "report_id": code, "pages": pg, "copies": cp, "total_pages": cp * pg}

    def fn_check_restore(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                need.append(f)
        if need:
            return u.need(tid, need)
        dy = u.int_in(d.get("days"), 1, 100000)
        if dy is None:
            return u.inv(tid, "bad_input")
        code = u.str_id(d.get("project_id"))
        if code is None:
            return u.inv(tid, "bad_input")
        bg = u.int_in(d.get("budget_cents", 0), 0, 100000000000)
        if bg is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "project_id": code, "days": dy, "budget_cents": bg, "per_day_cents": u.div_he(bg, dy)}

    def fn_check_diagram(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                need.append(f)
        if need:
            return u.need(tid, need)
        pn = u.int_in(d.get("panels"), 1, 100000)
        if pn is None:
            return u.inv(tid, "bad_input")
        code = u.str_id(d.get("diagram_id"))
        if code is None:
            return u.inv(tid, "bad_input")
        ly = u.int_in(d.get("layers", 1), 1, 100000)
        if ly is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "diagram_id": code, "panels": pn, "layers": ly, "total_cells": ly * pn}

    def fn_check_mitigation(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                need.append(f)
        if need:
            return u.need(tid, need)
        cs = u.int_in(d.get("cost_cents"), 0, 100000000000)
        if cs is None:
            return u.inv(tid, "bad_input")
        code = u.str_id(d.get("alt_id"))
        if code is None:
            return u.inv(tid, "bad_input")
        bn = u.int_in(d.get("benefit_cents", 0), 0, 100000000000)
        if bn is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "alt_id": code, "cost_cents": cs, "benefit_cents": bn, "net_cents": bn - cs}

    CHECK_FNS = {
        "onet-16847-develop-contribute-development-educational-outrea": fn_check_edu,
        "onet-16850-prepare-study-reports-memoranda-briefs": fn_check_report,
        "onet-16856-develop-environmental-restoration-project-schedul": fn_check_restore,
        "onet-16858-create-diagrams-communicate-environmental-remedia": fn_check_diagram,
        "onet-16867-identify-environmental-mitigation-alternatives-en": fn_check_mitigation,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "env_model": "onet-16868-create-environmental-models-simulations-geographi",
        "eco_forecast": "onet-16895-forecast-future-status-condition-ecosystems",
        "applied_research": "onet-16896-conduct-applied-research-effects-industrial",
        "tech_docs": "onet-16902-write-technical-documents-academic-articles",
        "impact_stmt": "onet-16903-write-social-legal-economic-impact",
    }

    def fn_check_env_model(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        if u.str_id(d["model_type"], 80) not in {"hydrology", "air_quality", "ecosystem"}: return u.inv(tid, "bad_input")
        vals = []
        for k, lo, hi in (("grid_cells", 1, 1000000), ("time_steps", 1, 100000), ("load_kg", 0, 1000000000), ("decay_bps", 0, 10000), ("volume_m3", 1, 1000000000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            vals.append(x)
        gc, ts, lk, db, vm = vals
        rem = u.div_he(lk * (10000 - db), 10000)
        return {"task_id": tid, "status": "valid", "residual_kg": rem, "conc_mg_m3": u.div_he(rem * 1000000, vm), "cell_steps": gc * ts}

    def fn_check_eco_forecast(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        if u.str_id(d["ecosystem_type"], 80) not in {"forest", "wetland", "grassland"}: return u.inv(tid, "bad_input")
        bi = u.int_in(d["baseline_index"], 0, 1000000)
        tb = u.int_in(d["trend_bps"], -10000, 10000)
        hy = u.int_in(d["horizon_years"], 1, 100)
        ah = u.int_in(d["area_ha"], 1, 100000000)
        if bi is None or tb is None or hy is None or ah is None: return u.inv(tid, "bad_input")
        p = u.div_he(bi * (10000 + tb * hy), 10000)
        return {"task_id": tid, "status": "valid", "projected_index": p if p > 0 else 0, "area_years": ah * hy}

    def fn_check_applied_research(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        if u.str_id(d["process_type"], 80) not in {"mining", "manufacturing", "energy"}: return u.inv(tid, "bad_input")
        sc = u.int_in(d["sample_count"], 1, 100000)
        tc = u.int_in(d["treatment_cost_cents"], 0, 1000000000)
        rc = u.int_in(d["restoration_cost_cents"], 0, 1000000000)
        pa = u.int_in(d["protected_area_ha"], 1, 100000000)
        ib = u.int_in(d["impact_bps"], 0, 10000)
        if sc is None or tc is None or rc is None or pa is None or ib is None: return u.inv(tid, "bad_input")
        tot = sc * tc + rc
        return {"task_id": tid, "status": "valid", "total_cost_cents": tot, "cost_per_ha_cents": u.div_he(tot, pa), "effective_benefit_ha": u.div_he(pa * ib, 10000)}

    def fn_check_tech_docs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        if u.str_id(d["doc_type"], 80) not in {"journal_article", "technical_report", "policy_brief"}: return u.inv(tid, "bad_input")
        wc = u.int_in(d["word_count"], 1, 1000000)
        fc = u.int_in(d["figure_count"], 0, 10000)
        rh = u.int_in(d["review_hours"], 0, 100000)
        hr = u.int_in(d["hourly_rate_cents"], 0, 1000000)
        dd = u.int_in(d["deadline_days"], 1, 3650)
        if wc is None or fc is None or rh is None or hr is None or dd is None: return u.inv(tid, "bad_input")
        prod = rh * hr
        return {"task_id": tid, "status": "valid", "production_cost_cents": prod, "words_per_day": u.div_he(wc, dd), "total_cost_cents": prod + fc * 5000}

    def fn_check_impact_stmt(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        if u.str_id(d["policy_area"], 80) not in {"water", "land", "climate"}: return u.inv(tid, "bad_input")
        ap = u.int_in(d["affected_population"], 0, 1000000000)
        ab = u.int_in(d["annual_benefit_cents"], 0, 1000000000000)
        ac = u.int_in(d["annual_cost_cents"], 0, 1000000000000)
        db = u.int_in(d["discount_bps"], 0, 10000)
        hy = u.int_in(d["horizon_years"], 1, 100)
        if ap is None or ab is None or ac is None or db is None or hy is None: return u.inv(tid, "bad_input")
        net = ab - ac
        disc = u.div_he(net * (10000 - db), 10000)
        total = disc * hy
        per = u.div_he(total, ap) if ap > 0 else 0
        return {"task_id": tid, "status": "valid", "net_annual_cents": net, "discounted_net_cents": disc, "total_net_cents": total, "per_capita_cents": per}

    CHECK_FNS = {
        ROUTES["env_model"]: fn_check_env_model,
        ROUTES["eco_forecast"]: fn_check_eco_forecast,
        ROUTES["applied_research"]: fn_check_applied_research,
        ROUTES["tech_docs"]: fn_check_tech_docs,
        ROUTES["impact_stmt"]: fn_check_impact_stmt,
    }
    return CHECK_FNS


def _init_b3():

    T1 = "onet-16906-develop-collecting-analyzing-interpreting-environ"

    T2 = "onet-16908-develop-environmental-research-project-plans"

    T3 = "onet-16934-prepare-review-engineering-studies-specifications"

    T4 = "onet-16941-analyze-traffic-counting-programs"

    T5 = "onet-16942-review-development-plans-transportation-effects"

    def c1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gaps = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        if u.str_id(d["site_id"]) is None or u.parse_date(d["period"]) is None:
            return u.inv(tid, "bad_input")
        spec = (("samples", 1, 10**7), ("cost_per_sample_cents", 1, 10**9),
                ("budget_cents", 0, 10**13), ("quality_bps", 0, 10000))
        vals = {}
        for key, lo, hi in spec:
            v = u.int_in(d[key], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[key] = v
        cost = vals["samples"] * vals["cost_per_sample_cents"]
        if cost > vals["budget_cents"]:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_cost_cents": cost,
                "remaining_cents": vals["budget_cents"] - cost,
                "quality_bps": vals["quality_bps"],
                "unit_cost_cents": vals["cost_per_sample_cents"]}

    def c2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gaps = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        if u.str_id(d["plan_id"]) is None or u.parse_date(d["start_date"]) is None:
            return u.inv(tid, "bad_input")
        spec = (("duration_days", 1, 3650), ("staff_count", 1, 1000),
                ("budget_cents", 0, 10**13), ("daily_rate_cents", 1, 10**8))
        vals = {}
        for key, lo, hi in spec:
            v = u.int_in(d[key], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[key] = v
        lab = vals["duration_days"] * vals["staff_count"] * vals["daily_rate_cents"]
        if lab > vals["budget_cents"]:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "labor_cost_cents": lab,
                "remaining_cents": vals["budget_cents"] - lab,
                "staff_days": vals["duration_days"] * vals["staff_count"]}

    def c3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gaps = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        if u.str_id(d["study_id"]) is None or u.parse_date(d["review_date"]) is None:
            return u.inv(tid, "bad_input")
        spec = (("pages", 1, 100000), ("reviewers", 1, 100),
                ("hours_per_page_bps", 1, 10000), ("hourly_rate_cents", 1, 10**7),
                ("budget_cents", 0, 10**13))
        vals = {}
        for key, lo, hi in spec:
            v = u.int_in(d[key], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[key] = v
        th = vals["pages"] * vals["reviewers"] * vals["hours_per_page_bps"]
        cost = u.div_he(th * vals["hourly_rate_cents"], 10000)
        if cost > vals["budget_cents"]:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_hours_bps": th,
                "cost_cents": cost, "remaining_cents": vals["budget_cents"] - cost}

    def c4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gaps = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        if u.str_id(d["counter_id"]) is None or u.parse_date(d["count_date"]) is None:
            return u.inv(tid, "bad_input")
        spec = (("vehicle_count", 0, 10**7), ("interval_minutes", 1, 1440),
                ("peak_factor_bps", 1, 10000), ("capacity_per_hour", 1, 10**6))
        vals = {}
        for key, lo, hi in spec:
            v = u.int_in(d[key], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[key] = v
        vph = u.div_he(vals["vehicle_count"] * 60, vals["interval_minutes"])
        adj = u.div_he(vph * vals["peak_factor_bps"], 10000)
        if adj > vals["capacity_per_hour"]:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "vehicles_per_hour": vph,
                "adjusted_vph": adj, "headroom_vph": vals["capacity_per_hour"] - adj}

    def c5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gaps = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        if u.str_id(d["plan_id"]) is None or u.parse_date(d["review_date"]) is None:
            return u.inv(tid, "bad_input")
        spec = (("dwelling_units", 1, 100000), ("trips_per_unit_bps", 1, 100000),
                ("road_capacity_vph", 1, 10**6), ("mitigation_bps", 0, 10000))
        vals = {}
        for key, lo, hi in spec:
            v = u.int_in(d[key], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[key] = v
        gen = vals["dwelling_units"] * vals["trips_per_unit_bps"]
        net = u.div_he(gen * (10000 - vals["mitigation_bps"]), 10000)
        nv = u.div_he(net, 10000)
        if nv > vals["road_capacity_vph"]:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "generated_trips_bps": gen,
                "net_trips_bps": net, "net_vph": nv,
                "headroom_vph": vals["road_capacity_vph"] - nv}

    CHECK_FNS = {T1: c1, T2: c2, T3: c3, T4: c4, T5: c5}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Evaluate genetic data by performing appropriate mathematical or statistical calculations and analyses": "onet-16834-evaluate-genetic-data-performing-mathematical",
  "Design sampling plans or coordinate the field collection of samples such as tissue specimens": "onet-16836-design-sampling-plans-coordinate-field",
  "Create or use statistical models for the analysis of genetic data": "onet-16837-create-use-statistical-models-analysis",
  "Write reports or academic papers to communicate findings of climate-related studies": "onet-16841-write-reports-academic-papers-communicate",
  "Prepare grant applications to obtain funding for programs related to climate change, environmental management": "onet-16845-prepare-grant-applications-obtain-funding",
  "Develop, or contribute to the development of, educational or outreach programs on the environment or climate change": "onet-16847-develop-contribute-development-educational-outrea",
  "Prepare study reports, memoranda, briefs, testimonies": "onet-16850-prepare-study-reports-memoranda-briefs",
  "Develop environmental restoration project schedules and budgets": "onet-16856-develop-environmental-restoration-project-schedul",
  "Create diagrams to communicate environmental remediation planning": "onet-16858-create-diagrams-communicate-environmental-remedia",
  "Identify environmental mitigation alternatives, ensuring compliance with applicable standards, laws, or regulations": "onet-16867-identify-environmental-mitigation-alternatives-en",
  "Create environmental models or simulations": "onet-16868-create-environmental-models-simulations-geographi",
  "Forecast future status or condition of ecosystems": "onet-16895-forecast-future-status-condition-ecosystems",
  "Conduct applied research on the effects of industrial processes on the protection, restoration, inventory": "onet-16896-conduct-applied-research-effects-industrial",
  "Write technical documents or academic articles to communicate study results or economic forecasts": "onet-16902-write-technical-documents-academic-articles",
  "Write social, legal, or economic impact statements to inform decision makers for natural resource policies": "onet-16903-write-social-legal-economic-impact",
  "Develop systems for collecting, analyzing, and interpreting environmental and economic data": "onet-16906-develop-collecting-analyzing-interpreting-environ",
  "Develop environmental research project plans": "onet-16908-develop-environmental-research-project-plans",
  "Prepare or review engineering studies or specifications": "onet-16934-prepare-review-engineering-studies-specifications",
  "Analyze information from traffic counting programs": "onet-16941-analyze-traffic-counting-programs",
  "Review development plans for transportation system effects, infrastructure requirements": "onet-16942-review-development-plans-transportation-effects"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
