#!/usr/bin/env python3
"""Deterministic renderer for onet-227-conduct-field-investigations-surveys-impact."""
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
  "onet-227-conduct-field-investigations-surveys-impact": "onet-227-conduct-field-investigations-surveys-impact",
  "onet-232-review-evaluate-environmental-impact-reports": "onet-232-review-evaluate-environmental-impact-reports",
  "onet-23948-feasibility-costs-performance-benefits-new": "onet-23948-feasibility-costs-performance-benefits-new",
  "onet-23956-develop-software-control-electrical": "onet-23956-develop-software-control-electrical",
  "onet-23988-review-documents-written-others": "onet-23988-review-documents-written-others",
  "onet-3554-prepare-estimate-production-costs-production": "onet-3554-prepare-estimate-production-costs-production",
  "onet-3565-prepare-schedules-reports-estimates-costs": "onet-3565-prepare-schedules-reports-estimates-costs",
  "onet-3566-monitor-mine-production-rates-assess": "onet-3566-monitor-mine-production-rates-assess",
  "onet-3569-prepare-technical-reports-use-mining": "onet-3569-prepare-technical-reports-use-mining",
  "onet-3576-evaluate-data-develop-new-mining": "onet-3576-evaluate-data-develop-new-mining",
  "onet-3580-monitor-production-rates-plan-rework": "onet-3580-monitor-production-rates-plan-rework",
  "onet-3581-analyze-data-recommend-placement-wells": "onet-3581-analyze-data-recommend-placement-wells",
  "onet-3586-maintain-records-drilling-production-operations": "onet-3586-maintain-records-drilling-production-operations",
  "onet-3588-write-technical-reports-engineering-management": "onet-3588-write-technical-reports-engineering-management",
  "onet-3600-test-machinery-equipment-safe-conforms": "onet-3600-test-machinery-equipment-safe-conforms",
  "onet-3702-analyze-interpret-geological-geochemical-geophysic": "onet-3702-analyze-interpret-geological-geochemical-geophysic",
  "onet-3713-measure-characteristics-earth-gravity-magnetic": "onet-3713-measure-characteristics-earth-gravity-magnetic",
  "onet-3716-develop-applied-software-analysis-interpretation": "onet-3716-develop-applied-software-analysis-interpretation",
  "onet-3717-organize-data-analyze-interpret-its": "onet-3717-organize-data-analyze-interpret-its",
  "onet-3731-translate-request-translation-reference": "onet-3731-translate-request-translation-reference"
}
REQ_FIELDS = {
  "onet-227-conduct-field-investigations-surveys-impact": [
    "sample_size",
    "response_count",
    "baseline_cents",
    "projected_cents"
  ],
  "onet-232-review-evaluate-environmental-impact-reports": [
    "pages",
    "issues_found",
    "mitigation_bps",
    "review_hours"
  ],
  "onet-23948-feasibility-costs-performance-benefits-new": [
    "purchase_cents",
    "annual_savings_cents",
    "lifetime_years",
    "discount_bps"
  ],
  "onet-23956-develop-software-control-electrical": [
    "channels",
    "sample_rate_hz",
    "bits_per_sample",
    "duty_bps"
  ],
  "onet-23988-review-documents-written-others": [
    "documents",
    "pages_per_doc",
    "errors_found",
    "review_minutes"
  ],
  "onet-3554-prepare-estimate-production-costs-production": [
    "units",
    "unit_cost_cents",
    "completed_units"
  ],
  "onet-3565-prepare-schedules-reports-estimates-costs": [
    "development_cost_cents",
    "operating_cost_cents",
    "years"
  ],
  "onet-3566-monitor-mine-production-rates-assess": [
    "planned_tons",
    "actual_tons",
    "period_days"
  ],
  "onet-3569-prepare-technical-reports-use-mining": [
    "pages",
    "words_per_page",
    "review_hours"
  ],
  "onet-3576-evaluate-data-develop-new-mining": [
    "trials",
    "success_count",
    "cost_per_trial_cents"
  ],
  "onet-3580-monitor-production-rates-plan-rework": [
    "period_days",
    "target_rate",
    "actual_rate",
    "rework_capacity"
  ],
  "onet-3581-analyze-data-recommend-placement-wells": [
    "area_acres",
    "drainage_acres",
    "existing_wells",
    "budget_units"
  ],
  "onet-3586-maintain-records-drilling-production-operations": [
    "date",
    "well_id",
    "drilled_meters",
    "produced_barrels",
    "event_count"
  ],
  "onet-3588-write-technical-reports-engineering-management": [
    "pages",
    "review_hours",
    "audience_count",
    "approved"
  ],
  "onet-3600-test-machinery-equipment-safe-conforms": [
    "test_count",
    "passed_count",
    "safety_margin_bps",
    "tolerance_bps"
  ],
  "onet-3702-analyze-interpret-geological-geochemical-geophysic": [
    "depth_m",
    "assay_ppm",
    "threshold_ppm",
    "trust_bps"
  ],
  "onet-3713-measure-characteristics-earth-gravity-magnetic": [
    "lat_mdeg",
    "lon_mdeg",
    "gravity_mgal",
    "magnetic_nt"
  ],
  "onet-3716-develop-applied-software-analysis-interpretation": [
    "sample_count",
    "valid_count",
    "runtime_ms",
    "error_count"
  ],
  "onet-3717-organize-data-analyze-interpret-its": [
    "record_count",
    "verified_count",
    "source_weight_bps",
    "duplicate_count"
  ],
  "onet-3731-translate-request-translation-reference": [
    "char_count",
    "term_count",
    "deadline_days",
    "translator_count"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-227-conduct-field-investigations-surveys-impact": [
    "baseline_cents",
    "projected_cents",
    "response_count",
    "sample_size"
  ],
  "onet-232-review-evaluate-environmental-impact-reports": [
    "issues_found",
    "mitigation_bps",
    "pages",
    "review_hours"
  ],
  "onet-23948-feasibility-costs-performance-benefits-new": [
    "annual_savings_cents",
    "discount_bps",
    "lifetime_years",
    "purchase_cents"
  ],
  "onet-23956-develop-software-control-electrical": [
    "bits_per_sample",
    "channels",
    "duty_bps",
    "sample_rate_hz"
  ],
  "onet-23988-review-documents-written-others": [
    "documents",
    "errors_found",
    "pages_per_doc",
    "review_minutes"
  ],
  "onet-3554-prepare-estimate-production-costs-production": [
    "completed_units",
    "overhead_bps",
    "unit_cost_cents",
    "units"
  ],
  "onet-3565-prepare-schedules-reports-estimates-costs": [
    "development_cost_cents",
    "discount_bps",
    "operating_cost_cents",
    "years"
  ],
  "onet-3566-monitor-mine-production-rates-assess": [
    "actual_tons",
    "period_days",
    "planned_tons"
  ],
  "onet-3569-prepare-technical-reports-use-mining": [
    "hourly_rate_cents",
    "pages",
    "review_hours",
    "words_per_page"
  ],
  "onet-3576-evaluate-data-develop-new-mining": [
    "cost_per_trial_cents",
    "success_count",
    "target_success_bps",
    "trials"
  ],
  "onet-3580-monitor-production-rates-plan-rework": [
    "actual_rate",
    "period_days",
    "rework_capacity",
    "target_rate"
  ],
  "onet-3581-analyze-data-recommend-placement-wells": [
    "area_acres",
    "budget_units",
    "drainage_acres",
    "existing_wells"
  ],
  "onet-3586-maintain-records-drilling-production-operations": [
    "date",
    "drilled_meters",
    "event_count",
    "produced_barrels",
    "well_id"
  ],
  "onet-3588-write-technical-reports-engineering-management": [
    "approved",
    "audience_count",
    "pages",
    "review_hours"
  ],
  "onet-3600-test-machinery-equipment-safe-conforms": [
    "passed_count",
    "safety_margin_bps",
    "test_count",
    "tolerance_bps"
  ],
  "onet-3702-analyze-interpret-geological-geochemical-geophysic": [
    "assay_ppm",
    "depth_m",
    "threshold_ppm",
    "trust_bps"
  ],
  "onet-3713-measure-characteristics-earth-gravity-magnetic": [
    "gravity_mgal",
    "lat_mdeg",
    "lon_mdeg",
    "magnetic_nt"
  ],
  "onet-3716-develop-applied-software-analysis-interpretation": [
    "error_count",
    "runtime_ms",
    "sample_count",
    "valid_count"
  ],
  "onet-3717-organize-data-analyze-interpret-its": [
    "duplicate_count",
    "record_count",
    "source_weight_bps",
    "verified_count"
  ],
  "onet-3731-translate-request-translation-reference": [
    "char_count",
    "deadline_days",
    "term_count",
    "translator_count"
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
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"sample_size", "response_count", "baseline_cents", "projected_cents"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("sample_size", "response_count", "baseline_cents", "projected_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        a = u.int_in(d["sample_size"], 1, 1000000)
        b = u.int_in(d["response_count"], 0, 1000000)
        c = u.int_in(d["baseline_cents"], 0, 1000000000000)
        e = u.int_in(d["projected_cents"], 0, 1000000000000)
        if a is None or b is None or c is None or e is None: return u.inv(tid, "bad_input")
        if b > a: return u.inv(tid, "bad_input")
        r = u.div_he(b * 10000, a)
        return {"task_id": tid, "status": "valid", "value": u.div_he((e - c) * r, 10000)}

    def r2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"pages", "issues_found", "mitigation_bps", "review_hours"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("pages", "issues_found", "mitigation_bps", "review_hours")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        a = u.int_in(d["pages"], 1, 1000000)
        b = u.int_in(d["issues_found"], 0, 1000000)
        c = u.int_in(d["mitigation_bps"], 0, 10000)
        e = u.int_in(d["review_hours"], 1, 1000000)
        if a is None or b is None or c is None or e is None: return u.inv(tid, "bad_input")
        res = b - u.div_he(b * c, 10000)
        return {"task_id": tid, "status": "valid", "value": u.div_he(res * 10000, a * e)}

    def r3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"purchase_cents", "annual_savings_cents", "lifetime_years", "discount_bps"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("purchase_cents", "annual_savings_cents", "lifetime_years", "discount_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        a = u.int_in(d["purchase_cents"], 0, 1000000000000)
        b = u.int_in(d["annual_savings_cents"], 0, 1000000000000)
        c = u.int_in(d["lifetime_years"], 1, 100)
        e = u.int_in(d["discount_bps"], 0, 10000)
        if a is None or b is None or c is None or e is None: return u.inv(tid, "bad_input")
        net = b * c - a
        return {"task_id": tid, "status": "valid", "value": u.div_he(net * (10000 - e), 10000)}

    def r4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"channels", "sample_rate_hz", "bits_per_sample", "duty_bps"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("channels", "sample_rate_hz", "bits_per_sample", "duty_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        a = u.int_in(d["channels"], 1, 1000000)
        b = u.int_in(d["sample_rate_hz"], 1, 1000000000)
        c = u.int_in(d["bits_per_sample"], 1, 64)
        e = u.int_in(d["duty_bps"], 0, 10000)
        if a is None or b is None or c is None or e is None: return u.inv(tid, "bad_input")
        raw = a * b * c
        return {"task_id": tid, "status": "valid", "value": u.div_he(raw * e, 10000)}

    def r5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"documents", "pages_per_doc", "errors_found", "review_minutes"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("documents", "pages_per_doc", "errors_found", "review_minutes")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        a = u.int_in(d["documents"], 1, 1000000)
        b = u.int_in(d["pages_per_doc"], 1, 1000000)
        c = u.int_in(d["errors_found"], 0, 1000000000)
        e = u.int_in(d["review_minutes"], 1, 1000000000)
        if a is None or b is None or c is None or e is None: return u.inv(tid, "bad_input")
        pages = a * b
        rate = u.div_he(c * 10000, pages)
        q = 10000 - rate
        if q < 0: q = 0
        thr = u.div_he(pages * 60, e)
        return {"task_id": tid, "status": "valid", "value": u.div_he(thr * q, 10000)}

    RENDER_FNS = {
        "onet-227-conduct-field-investigations-surveys-impact": r1,
        "onet-232-review-evaluate-environmental-impact-reports": r2,
        "onet-23948-feasibility-costs-performance-benefits-new": r3,
        "onet-23956-develop-software-control-electrical": r4,
        "onet-23988-review-documents-written-others": r5,
    }
    return RENDER_FNS


def _init_b1():

    def r1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("units", "unit_cost_cents", "completed_units") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        units = u.int_in(d["units"], 1, 10**9)
        uc = u.int_in(d["unit_cost_cents"], 0, 10**12)
        cu = u.int_in(d["completed_units"], 0, 10**9)
        ov = 0
        if "overhead_bps" in d and d["overhead_bps"] is not None:
            ov = u.int_in(d["overhead_bps"], 0, 10000)
        if units is None or uc is None or cu is None or ov is None or cu > units:
            return u.inv(tid, "bad_input")
        base = units * uc
        tot = base + u.div_he(base * ov, 10000)
        return {"task_id": tid, "status": "valid", "total_cost_cents": tot,
                "progress_bps": u.div_he(cu * 10000, units),
                "cost_to_date_cents": u.div_he(tot * cu, units)}

    def r2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("development_cost_cents", "operating_cost_cents", "years") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        dev = u.int_in(d["development_cost_cents"], 0, 10**15)
        op = u.int_in(d["operating_cost_cents"], 0, 10**15)
        yrs = u.int_in(d["years"], 1, 100)
        disc = 0
        if "discount_bps" in d and d["discount_bps"] is not None:
            disc = u.int_in(d["discount_bps"], 0, 10000)
        if dev is None or op is None or yrs is None or disc is None:
            return u.inv(tid, "bad_input")
        dop = u.div_he(op * 10000, 10000 + disc)
        tot = dev + dop
        return {"task_id": tid, "status": "valid", "total_cost_cents": tot,
                "annual_cost_cents": u.div_he(tot, yrs),
                "operating_share_bps": 0 if tot == 0 else u.div_he(dop * 10000, tot),
                "discounted_operating_cents": dop}

    def r3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("planned_tons", "actual_tons", "period_days") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        p = u.int_in(d["planned_tons"], 1, 10**12)
        a = u.int_in(d["actual_tons"], 0, 10**12)
        n = u.int_in(d["period_days"], 1, 3660)
        if p is None or a is None or n is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid",
                "actual_rate_tons_per_day": u.div_he(a, n),
                "planned_rate_tons_per_day": u.div_he(p, n),
                "attainment_bps": u.div_he(a * 10000, p),
                "gap_tons": a - p}

    def r4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("pages", "words_per_page", "review_hours") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pg = u.int_in(d["pages"], 1, 10000)
        wp = u.int_in(d["words_per_page"], 1, 10000)
        hr = u.int_in(d["review_hours"], 0, 100000)
        rt = 0
        if "hourly_rate_cents" in d and d["hourly_rate_cents"] is not None:
            rt = u.int_in(d["hourly_rate_cents"], 0, 10**9)
        if pg is None or wp is None or hr is None or rt is None:
            return u.inv(tid, "bad_input")
        tw = pg * wp
        return {"task_id": tid, "status": "valid", "total_words": tw,
                "review_cost_cents": hr * rt,
                "words_per_hour": 0 if hr == 0 else u.div_he(tw, hr)}

    def r5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("trials", "success_count", "cost_per_trial_cents") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tr = u.int_in(d["trials"], 1, 10**6)
        sc = u.int_in(d["success_count"], 0, 10**6)
        cp = u.int_in(d["cost_per_trial_cents"], 0, 10**12)
        tg = 0
        if "target_success_bps" in d and d["target_success_bps"] is not None:
            tg = u.int_in(d["target_success_bps"], 0, 10000)
        if tr is None or sc is None or cp is None or tg is None or sc > tr:
            return u.inv(tid, "bad_input")
        rate = u.div_he(sc * 10000, tr)
        return {"task_id": tid, "status": "valid", "success_rate_bps": rate,
                "total_cost_cents": tr * cp, "meets_target": rate >= tg}

    RENDER_FNS = {
        "onet-3554-prepare-estimate-production-costs-production": r1,
        "onet-3565-prepare-schedules-reports-estimates-costs": r2,
        "onet-3566-monitor-mine-production-rates-assess": r3,
        "onet-3569-prepare-technical-reports-use-mining": r4,
        "onet-3576-evaluate-data-develop-new-mining": r5,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_monitor(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        period = u.int_in(d["period_days"], 1, 366)
        target = u.int_in(d["target_rate"], 0, 100000)
        actual = u.int_in(d["actual_rate"], 0, 100000)
        cap = u.int_in(d["rework_capacity"], 1, 100000)
        if period is None or target is None or actual is None or cap is None:
            return u.inv(tid, "bad_input")
        short = target - actual
        if short < 0: short = 0
        days = 0 if short == 0 else (short * period + cap - 1) // cap
        return {"task_id": tid, "status": "valid", "shortfall_units": short, "rework_days": days, "rework_required": short > 0}

    def fn_render_wells(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        area = u.int_in(d["area_acres"], 1, 100000)
        drain = u.int_in(d["drainage_acres"], 1, 10000)
        existing = u.int_in(d["existing_wells"], 0, 1000)
        budget = u.int_in(d["budget_units"], 0, 1000000)
        if area is None or drain is None or existing is None or budget is None:
            return u.inv(tid, "bad_input")
        area_cap = area // drain
        budget_cap = budget // 25000
        rec = min(area_cap, budget_cap) - existing
        if rec < 0: rec = 0
        return {"task_id": tid, "status": "valid", "recommended_wells": rec, "area_capacity": area_cap, "budget_capacity": budget_cap}

    def fn_render_records(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        dt = u.parse_date(d["date"])
        wid = u.str_id(d["well_id"])
        drilled = u.int_in(d["drilled_meters"], 0, 100000)
        produced = u.int_in(d["produced_barrels"], 0, 1000000)
        events = u.int_in(d["event_count"], 0, 1000)
        if dt is None or wid is None or drilled is None or produced is None or events is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_units": drilled + produced, "event_flag": events > 0}

    def fn_render_reports(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        pages = u.int_in(d["pages"], 1, 1000)
        hours = u.int_in(d["review_hours"], 0, 1000)
        audience = u.int_in(d["audience_count"], 1, 1000)
        approved = d["approved"]
        if pages is None or hours is None or audience is None or not isinstance(approved, bool):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_minutes": pages * 2 + hours * 60, "copies": audience, "approved": approved}

    def fn_render_equipment(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        tests = u.int_in(d["test_count"], 1, 1000)
        passed = u.int_in(d["passed_count"], 0, 1000)
        margin = u.int_in(d["safety_margin_bps"], 0, 10000)
        tol = u.int_in(d["tolerance_bps"], 0, 10000)
        if tests is None or passed is None or margin is None or tol is None or passed > tests:
            return u.inv(tid, "bad_input")
        rate = u.div_he(passed * 10000, tests)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": rate, "conforms": rate >= (10000 - tol) and margin >= tol}

    RENDER_FNS = {
        "onet-3580-monitor-production-rates-plan-rework": fn_render_monitor,
        "onet-3581-analyze-data-recommend-placement-wells": fn_render_wells,
        "onet-3586-maintain-records-drilling-production-operations": fn_render_records,
        "onet-3588-write-technical-reports-engineering-management": fn_render_reports,
        "onet-3600-test-machinery-equipment-safe-conforms": fn_render_equipment,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "geo_analyze": "onet-3702-analyze-interpret-geological-geochemical-geophysic",
        "earth_measure": "onet-3713-measure-characteristics-earth-gravity-magnetic",
        "geo_software": "onet-3716-develop-applied-software-analysis-interpretation",
        "data_organize": "onet-3717-organize-data-analyze-interpret-its",
        "ref_translate": "onet-3731-translate-request-translation-reference",
    }

    def fn_render_geo_analyze(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("depth_m", "assay_ppm", "threshold_ppm", "trust_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        depth = u.int_in(d["depth_m"], 0, 100000)
        assay = u.int_in(d["assay_ppm"], 0, 1000000)
        thr = u.int_in(d["threshold_ppm"], 1, 1000000)
        trust = u.int_in(d["trust_bps"], 0, 10000)
        if None in (depth, assay, thr, trust): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "ratio_bps": u.div_he(assay * 10000, thr), "flagged": 1 if assay >= thr and trust >= 5000 else 0}

    def fn_render_earth_measure(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("lat_mdeg", "lon_mdeg", "gravity_mgal", "magnetic_nt")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        lat = u.int_in(d["lat_mdeg"], -90000, 90000)
        lon = u.int_in(d["lon_mdeg"], -180000, 180000)
        grav = u.int_in(d["gravity_mgal"], -1000000, 1000000)
        mag = u.int_in(d["magnetic_nt"], -1000000, 1000000)
        if None in (lat, lon, grav, mag): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "gravity_anomaly_mgal": grav - 980000, "magnetic_delta_nt": mag - 50000}

    def fn_render_geo_software(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("sample_count", "valid_count", "runtime_ms", "error_count")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        sc = u.int_in(d["sample_count"], 1, 1000000)
        vc = u.int_in(d["valid_count"], 0, 1000000)
        rt = u.int_in(d["runtime_ms"], 1, 100000000)
        ec = u.int_in(d["error_count"], 0, 1000000)
        if None in (sc, vc, rt, ec): return u.inv(tid, "bad_input")
        if vc > sc or ec > sc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "quality_bps": u.div_he(vc * 10000, sc), "throughput_per_sec": u.div_he(sc * 1000, rt)}

    def fn_render_data_organize(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("record_count", "verified_count", "source_weight_bps", "duplicate_count")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        rc = u.int_in(d["record_count"], 1, 1000000)
        vc = u.int_in(d["verified_count"], 0, 1000000)
        sw = u.int_in(d["source_weight_bps"], 0, 10000)
        dc = u.int_in(d["duplicate_count"], 0, 1000000)
        if None in (rc, vc, sw, dc): return u.inv(tid, "bad_input")
        if vc > rc or dc > rc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "authenticity_bps": u.div_he(vc * 10000, rc), "weighted_bps": u.div_he(vc * sw, rc)}

    def fn_render_ref_translate(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("char_count", "term_count", "deadline_days", "translator_count")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        cc = u.int_in(d["char_count"], 1, 10000000)
        tc = u.int_in(d["term_count"], 0, 1000000)
        dd = u.int_in(d["deadline_days"], 1, 3650)
        tr = u.int_in(d["translator_count"], 1, 1000)
        if None in (cc, tc, dd, tr): return u.inv(tid, "bad_input")
        cap = tr * dd * 2000
        term_cap = tr * dd * 50
        return {"task_id": tid, "status": "valid", "load_bps": u.div_he(cc * 10000, cap), "feasible": 1 if cc <= cap and tc <= term_cap else 0}

    RENDER_FNS = {
        ROUTES["geo_analyze"]: fn_render_geo_analyze,
        ROUTES["earth_measure"]: fn_render_earth_measure,
        ROUTES["geo_software"]: fn_render_geo_software,
        ROUTES["data_organize"]: fn_render_data_organize,
        ROUTES["ref_translate"]: fn_render_ref_translate,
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
