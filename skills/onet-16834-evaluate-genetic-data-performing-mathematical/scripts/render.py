#!/usr/bin/env python3
"""Deterministic renderer for onet-16834-evaluate-genetic-data-performing-mathematical."""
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
import sys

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

    def r1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("sample_count", "variant_count", "alt_alleles", "total_alleles")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        sc = u.int_in(d["sample_count"], 1, 100000)
        vc = u.int_in(d["variant_count"], 1, 100000)
        aa = u.int_in(d["alt_alleles"], 0, 1000000)
        ta = u.int_in(d["total_alleles"], 1, 1000000)
        if sc is None or vc is None or aa is None or ta is None or aa > ta: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "allele_freq_bps": u.div_he(aa * 10000, ta), "variants_per_sample_bps": u.div_he(vc * 10000, sc)}

    def r2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("strata", "samples_per_stratum", "budget_cents", "cost_per_sample_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        st = u.int_in(d["strata"], 1, 1000)
        sp = u.int_in(d["samples_per_stratum"], 1, 10000)
        bc = u.int_in(d["budget_cents"], 0, 10**12)
        cp = u.int_in(d["cost_per_sample_cents"], 1, 10**9)
        if st is None or sp is None or bc is None or cp is None: return u.inv(tid, "bad_input")
        ts = st * sp
        tc = ts * cp
        return {"task_id": tid, "status": "valid", "total_samples": ts, "total_cost_cents": tc, "budget_remaining_cents": bc - tc}

    def r3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("n", "sum_x", "sum_y", "sum_xy", "sum_xx")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        n = u.int_in(d["n"], 2, 100000)
        sx = u.int_in(d["sum_x"], -10**12, 10**12)
        sy = u.int_in(d["sum_y"], -10**12, 10**12)
        sxy = u.int_in(d["sum_xy"], -10**12, 10**12)
        sxx = u.int_in(d["sum_xx"], -10**12, 10**12)
        if n is None or sx is None or sy is None or sxy is None or sxx is None: return u.inv(tid, "bad_input")
        den = n * sxx - sx * sx
        if den <= 0: return u.inv(tid, "bad_input")
        num = n * sxy - sx * sy
        return {"task_id": tid, "status": "valid", "slope_bps": u.div_he(num * 10000, den), "intercept_bps": u.div_he((sy * den - num * sx) * 10000, n * den)}

    def r4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("pages", "words_per_page", "figures", "tables", "deadline_days")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        pg = u.int_in(d["pages"], 1, 1000)
        wpp = u.int_in(d["words_per_page"], 1, 2000)
        fg = u.int_in(d["figures"], 0, 1000)
        tb = u.int_in(d["tables"], 0, 1000)
        dd = u.int_in(d["deadline_days"], 1, 3650)
        if pg is None or wpp is None or fg is None or tb is None or dd is None: return u.inv(tid, "bad_input")
        tw = pg * wpp
        tew = tw + fg * 250 + tb * 300
        return {"task_id": tid, "status": "valid", "total_words": tw, "total_equiv_words": tew, "words_per_day": u.div_he(tew, dd)}

    def r5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("requested_cents", "match_cents", "indirect_rate_bps", "duration_months")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        rc = u.int_in(d["requested_cents"], 0, 10**12)
        mc = u.int_in(d["match_cents"], 0, 10**12)
        ir = u.int_in(d["indirect_rate_bps"], 0, 10000)
        dm = u.int_in(d["duration_months"], 1, 120)
        if rc is None or mc is None or ir is None or dm is None: return u.inv(tid, "bad_input")
        ic = u.div_he(rc * ir, 10000)
        tf = rc + ic + mc
        return {"task_id": tid, "status": "valid", "indirect_cents": ic, "total_funding_cents": tf, "monthly_cents": u.div_he(tf, dm)}

    RENDER_FNS = {
        "onet-16834-evaluate-genetic-data-performing-mathematical": r1,
        "onet-16836-design-sampling-plans-coordinate-field": r2,
        "onet-16837-create-use-statistical-models-analysis": r3,
        "onet-16841-write-reports-academic-papers-communicate": r4,
        "onet-16845-prepare-grant-applications-obtain-funding": r5,
    }
    return RENDER_FNS


def _init_b1():
    import datetime


    def fn_render_edu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("program_id"))
        hrs = u.int_in(d.get("hours"), 1, 100000)
        if pid is None or hrs is None:
            return u.inv(tid, "bad_input")
        part = u.int_in(d.get("participants", 0), 0, 1000000)
        if part is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": pid, "hours": hrs, "participants": part, "score": hrs * 100 + part}

    def fn_render_report(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d.get("report_id"))
        pgs = u.int_in(d.get("pages"), 1, 100000)
        if rid is None or pgs is None:
            return u.inv(tid, "bad_input")
        cps = u.int_in(d.get("copies", 1), 1, 100000)
        if cps is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "report_id": rid, "pages": pgs, "copies": cps, "total_pages": pgs * cps}

    def fn_render_restore(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("project_id"))
        days = u.int_in(d.get("days"), 1, 100000)
        if pid is None or days is None:
            return u.inv(tid, "bad_input")
        bud = u.int_in(d.get("budget_cents", 0), 0, 100000000000)
        if bud is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "project_id": pid, "days": days, "budget_cents": bud, "per_day_cents": u.div_he(bud, days)}

    def fn_render_diagram(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        did = u.str_id(d.get("diagram_id"))
        pnl = u.int_in(d.get("panels"), 1, 100000)
        if did is None or pnl is None:
            return u.inv(tid, "bad_input")
        lay = u.int_in(d.get("layers", 1), 1, 100000)
        if lay is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "diagram_id": did, "panels": pnl, "layers": lay, "total_cells": pnl * lay}

    def fn_render_mitigation(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d.get("alt_id"))
        cost = u.int_in(d.get("cost_cents"), 0, 100000000000)
        if aid is None or cost is None:
            return u.inv(tid, "bad_input")
        ben = u.int_in(d.get("benefit_cents", 0), 0, 100000000000)
        if ben is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "alt_id": aid, "cost_cents": cost, "benefit_cents": ben, "net_cents": ben - cost}

    RENDER_FNS = {
        "onet-16847-develop-contribute-development-educational-outrea": fn_render_edu,
        "onet-16850-prepare-study-reports-memoranda-briefs": fn_render_report,
        "onet-16856-develop-environmental-restoration-project-schedul": fn_render_restore,
        "onet-16858-create-diagrams-communicate-environmental-remedia": fn_render_diagram,
        "onet-16867-identify-environmental-mitigation-alternatives-en": fn_render_mitigation,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "env_model": "onet-16868-create-environmental-models-simulations-geographi",
        "eco_forecast": "onet-16895-forecast-future-status-condition-ecosystems",
        "applied_research": "onet-16896-conduct-applied-research-effects-industrial",
        "tech_docs": "onet-16902-write-technical-documents-academic-articles",
        "impact_stmt": "onet-16903-write-social-legal-economic-impact",
    }

    def fn_render_env_model(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        mt = u.str_id(d["model_type"], 80)
        if mt not in {"hydrology", "air_quality", "ecosystem"}: return u.inv(tid, "bad_input")
        gc = u.int_in(d["grid_cells"], 1, 1000000)
        ts = u.int_in(d["time_steps"], 1, 100000)
        lk = u.int_in(d["load_kg"], 0, 1000000000)
        db = u.int_in(d["decay_bps"], 0, 10000)
        vm = u.int_in(d["volume_m3"], 1, 1000000000)
        if None in (gc, ts, lk, db, vm): return u.inv(tid, "bad_input")
        residual = u.div_he(lk * (10000 - db), 10000)
        conc = u.div_he(residual * 1000000, vm)
        return {"task_id": tid, "status": "valid", "residual_kg": residual, "conc_mg_m3": conc, "cell_steps": gc * ts}

    def fn_render_eco_forecast(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        et = u.str_id(d["ecosystem_type"], 80)
        if et not in {"forest", "wetland", "grassland"}: return u.inv(tid, "bad_input")
        bi = u.int_in(d["baseline_index"], 0, 1000000)
        tb = u.int_in(d["trend_bps"], -10000, 10000)
        hy = u.int_in(d["horizon_years"], 1, 100)
        ah = u.int_in(d["area_ha"], 1, 100000000)
        if None in (bi, tb, hy, ah): return u.inv(tid, "bad_input")
        proj = u.div_he(bi * (10000 + tb * hy), 10000)
        if proj < 0: proj = 0
        return {"task_id": tid, "status": "valid", "projected_index": proj, "area_years": ah * hy}

    def fn_render_applied_research(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        pt = u.str_id(d["process_type"], 80)
        if pt not in {"mining", "manufacturing", "energy"}: return u.inv(tid, "bad_input")
        sc = u.int_in(d["sample_count"], 1, 100000)
        tc = u.int_in(d["treatment_cost_cents"], 0, 1000000000)
        rc = u.int_in(d["restoration_cost_cents"], 0, 1000000000)
        pa = u.int_in(d["protected_area_ha"], 1, 100000000)
        ib = u.int_in(d["impact_bps"], 0, 10000)
        if None in (sc, tc, rc, pa, ib): return u.inv(tid, "bad_input")
        total = sc * tc + rc
        return {"task_id": tid, "status": "valid", "total_cost_cents": total, "cost_per_ha_cents": u.div_he(total, pa), "effective_benefit_ha": u.div_he(pa * ib, 10000)}

    def fn_render_tech_docs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        dt = u.str_id(d["doc_type"], 80)
        if dt not in {"journal_article", "technical_report", "policy_brief"}: return u.inv(tid, "bad_input")
        wc = u.int_in(d["word_count"], 1, 1000000)
        fc = u.int_in(d["figure_count"], 0, 10000)
        rh = u.int_in(d["review_hours"], 0, 100000)
        hr = u.int_in(d["hourly_rate_cents"], 0, 1000000)
        dd = u.int_in(d["deadline_days"], 1, 3650)
        if None in (wc, fc, rh, hr, dd): return u.inv(tid, "bad_input")
        prod = rh * hr
        return {"task_id": tid, "status": "valid", "production_cost_cents": prod, "words_per_day": u.div_he(wc, dd), "total_cost_cents": prod + fc * 5000}

    def fn_render_impact_stmt(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        pa = u.str_id(d["policy_area"], 80)
        if pa not in {"water", "land", "climate"}: return u.inv(tid, "bad_input")
        ap = u.int_in(d["affected_population"], 0, 1000000000)
        ab = u.int_in(d["annual_benefit_cents"], 0, 1000000000000)
        ac = u.int_in(d["annual_cost_cents"], 0, 1000000000000)
        db = u.int_in(d["discount_bps"], 0, 10000)
        hy = u.int_in(d["horizon_years"], 1, 100)
        if None in (ap, ab, ac, db, hy): return u.inv(tid, "bad_input")
        net = ab - ac
        disc = u.div_he(net * (10000 - db), 10000)
        total = disc * hy
        per = u.div_he(total, ap) if ap > 0 else 0
        return {"task_id": tid, "status": "valid", "net_annual_cents": net, "discounted_net_cents": disc, "total_net_cents": total, "per_capita_cents": per}

    RENDER_FNS = {
        ROUTES["env_model"]: fn_render_env_model,
        ROUTES["eco_forecast"]: fn_render_eco_forecast,
        ROUTES["applied_research"]: fn_render_applied_research,
        ROUTES["tech_docs"]: fn_render_tech_docs,
        ROUTES["impact_stmt"]: fn_render_impact_stmt,
    }
    return RENDER_FNS


def _init_b3():

    T1 = "onet-16906-develop-collecting-analyzing-interpreting-environ"

    T2 = "onet-16908-develop-environmental-research-project-plans"

    T3 = "onet-16934-prepare-review-engineering-studies-specifications"

    T4 = "onet-16941-analyze-traffic-counting-programs"

    T5 = "onet-16942-review-development-plans-transportation-effects"

    def r1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sid = u.str_id(d["site_id"])
        per = u.parse_date(d["period"])
        n = u.int_in(d["samples"], 1, 10**7)
        c = u.int_in(d["cost_per_sample_cents"], 1, 10**9)
        b = u.int_in(d["budget_cents"], 0, 10**13)
        q = u.int_in(d["quality_bps"], 0, 10000)
        if None in (sid, per, n, c, b, q):
            return u.inv(tid, "bad_input")
        tot = n * c
        if tot > b:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_cost_cents": tot,
                "remaining_cents": b - tot, "quality_bps": q, "unit_cost_cents": c}

    def r2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pid = u.str_id(d["plan_id"])
        sd = u.parse_date(d["start_date"])
        dur = u.int_in(d["duration_days"], 1, 3650)
        st = u.int_in(d["staff_count"], 1, 1000)
        bud = u.int_in(d["budget_cents"], 0, 10**13)
        rate = u.int_in(d["daily_rate_cents"], 1, 10**8)
        if None in (pid, sd, dur, st, bud, rate):
            return u.inv(tid, "bad_input")
        lab = dur * st * rate
        if lab > bud:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "labor_cost_cents": lab,
                "remaining_cents": bud - lab, "staff_days": dur * st}

    def r3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sid = u.str_id(d["study_id"])
        rd = u.parse_date(d["review_date"])
        pg = u.int_in(d["pages"], 1, 100000)
        rv = u.int_in(d["reviewers"], 1, 100)
        hb = u.int_in(d["hours_per_page_bps"], 1, 10000)
        hr = u.int_in(d["hourly_rate_cents"], 1, 10**7)
        bud = u.int_in(d["budget_cents"], 0, 10**13)
        if None in (sid, rd, pg, rv, hb, hr, bud):
            return u.inv(tid, "bad_input")
        th = pg * rv * hb
        cost = u.div_he(th * hr, 10000)
        if cost > bud:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_hours_bps": th,
                "cost_cents": cost, "remaining_cents": bud - cost}

    def r4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cid = u.str_id(d["counter_id"])
        cd = u.parse_date(d["count_date"])
        vc = u.int_in(d["vehicle_count"], 0, 10**7)
        im = u.int_in(d["interval_minutes"], 1, 1440)
        pf = u.int_in(d["peak_factor_bps"], 1, 10000)
        cap = u.int_in(d["capacity_per_hour"], 1, 10**6)
        if None in (cid, cd, vc, im, pf, cap):
            return u.inv(tid, "bad_input")
        vph = u.div_he(vc * 60, im)
        adj = u.div_he(vph * pf, 10000)
        if adj > cap:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "vehicles_per_hour": vph,
                "adjusted_vph": adj, "headroom_vph": cap - adj}

    def r5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pid = u.str_id(d["plan_id"])
        rd = u.parse_date(d["review_date"])
        du = u.int_in(d["dwelling_units"], 1, 100000)
        tp = u.int_in(d["trips_per_unit_bps"], 1, 100000)
        cap = u.int_in(d["road_capacity_vph"], 1, 10**6)
        mb = u.int_in(d["mitigation_bps"], 0, 10000)
        if None in (pid, rd, du, tp, cap, mb):
            return u.inv(tid, "bad_input")
        gen = du * tp
        net = u.div_he(gen * (10000 - mb), 10000)
        nv = u.div_he(net, 10000)
        if nv > cap:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "generated_trips_bps": gen,
                "net_trips_bps": net, "net_vph": nv, "headroom_vph": cap - nv}

    RENDER_FNS = {T1: r1, T2: r2, T3: r3, T4: r4, T5: r5}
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
