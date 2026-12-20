#!/usr/bin/env python3
"""Clean-room independent verifier for onet-227-conduct-field-investigations-surveys-impact."""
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

    def c1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"sample_size", "response_count", "baseline_cents", "projected_cents"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("sample_size", "response_count", "baseline_cents", "projected_cents")
        miss = []
        for k in req:
            if k not in d or d[k] is None: miss.append(k)
        if miss: return u.need(tid, miss)
        vals = {}
        for k, lo, hi in (("sample_size", 1, 1000000), ("response_count", 0, 1000000), ("baseline_cents", 0, 1000000000000), ("projected_cents", 0, 1000000000000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            vals[k] = x
        if vals["response_count"] > vals["sample_size"]: return u.inv(tid, "bad_input")
        r = u.div_he(vals["response_count"] * 10000, vals["sample_size"])
        return {"task_id": tid, "status": "valid", "value": u.div_he((vals["projected_cents"] - vals["baseline_cents"]) * r, 10000)}

    def c2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"pages", "issues_found", "mitigation_bps", "review_hours"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("pages", "issues_found", "mitigation_bps", "review_hours")
        miss = []
        for k in req:
            if k not in d or d[k] is None: miss.append(k)
        if miss: return u.need(tid, miss)
        vals = {}
        for k, lo, hi in (("pages", 1, 1000000), ("issues_found", 0, 1000000), ("mitigation_bps", 0, 10000), ("review_hours", 1, 1000000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            vals[k] = x
        res = vals["issues_found"] - u.div_he(vals["issues_found"] * vals["mitigation_bps"], 10000)
        return {"task_id": tid, "status": "valid", "value": u.div_he(res * 10000, vals["pages"] * vals["review_hours"])}

    def c3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"purchase_cents", "annual_savings_cents", "lifetime_years", "discount_bps"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("purchase_cents", "annual_savings_cents", "lifetime_years", "discount_bps")
        miss = []
        for k in req:
            if k not in d or d[k] is None: miss.append(k)
        if miss: return u.need(tid, miss)
        vals = {}
        for k, lo, hi in (("purchase_cents", 0, 1000000000000), ("annual_savings_cents", 0, 1000000000000), ("lifetime_years", 1, 100), ("discount_bps", 0, 10000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            vals[k] = x
        net = vals["annual_savings_cents"] * vals["lifetime_years"] - vals["purchase_cents"]
        return {"task_id": tid, "status": "valid", "value": u.div_he(net * (10000 - vals["discount_bps"]), 10000)}

    def c4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"channels", "sample_rate_hz", "bits_per_sample", "duty_bps"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("channels", "sample_rate_hz", "bits_per_sample", "duty_bps")
        miss = []
        for k in req:
            if k not in d or d[k] is None: miss.append(k)
        if miss: return u.need(tid, miss)
        vals = {}
        for k, lo, hi in (("channels", 1, 1000000), ("sample_rate_hz", 1, 1000000000), ("bits_per_sample", 1, 64), ("duty_bps", 0, 10000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            vals[k] = x
        raw = vals["channels"] * vals["sample_rate_hz"] * vals["bits_per_sample"]
        return {"task_id": tid, "status": "valid", "value": u.div_he(raw * vals["duty_bps"], 10000)}

    def c5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = {"documents", "pages_per_doc", "errors_found", "review_minutes"}
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        req = ("documents", "pages_per_doc", "errors_found", "review_minutes")
        miss = []
        for k in req:
            if k not in d or d[k] is None: miss.append(k)
        if miss: return u.need(tid, miss)
        vals = {}
        for k, lo, hi in (("documents", 1, 1000000), ("pages_per_doc", 1, 1000000), ("errors_found", 0, 1000000000), ("review_minutes", 1, 1000000000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            vals[k] = x
        pages = vals["documents"] * vals["pages_per_doc"]
        rate = u.div_he(vals["errors_found"] * 10000, pages)
        q = 10000 - rate
        if q < 0: q = 0
        thr = u.div_he(pages * 60, vals["review_minutes"])
        return {"task_id": tid, "status": "valid", "value": u.div_he(thr * q, 10000)}

    CHECK_FNS = {
        "onet-227-conduct-field-investigations-surveys-impact": c1,
        "onet-232-review-evaluate-environmental-impact-reports": c2,
        "onet-23948-feasibility-costs-performance-benefits-new": c3,
        "onet-23956-develop-software-control-electrical": c4,
        "onet-23988-review-documents-written-others": c5,
    }
    return CHECK_FNS


def _init_b1():

    def c1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for f in ("units", "unit_cost_cents", "completed_units"):
            if f not in d or d[f] is None:
                need.append(f)
        if need:
            return u.need(tid, need)
        got = {}
        for f, lo, hi in (("units", 1, 10**9), ("unit_cost_cents", 0, 10**12), ("completed_units", 0, 10**9)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            got[f] = v
        ov = 0
        if "overhead_bps" in d and d["overhead_bps"] is not None:
            ov = u.int_in(d["overhead_bps"], 0, 10000)
            if ov is None:
                return u.inv(tid, "bad_input")
        if got["completed_units"] > got["units"]:
            return u.inv(tid, "bad_input")
        b = got["units"] * got["unit_cost_cents"]
        t = b + u.div_he(b * ov, 10000)
        return {"task_id": tid, "status": "valid", "total_cost_cents": t,
                "progress_bps": u.div_he(got["completed_units"] * 10000, got["units"]),
                "cost_to_date_cents": u.div_he(t * got["completed_units"], got["units"])}

    def c2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = [k for k in ("development_cost_cents", "operating_cost_cents", "years") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        dev = u.int_in(d["development_cost_cents"], 0, 10**15)
        op = u.int_in(d["operating_cost_cents"], 0, 10**15)
        yrs = u.int_in(d["years"], 1, 100)
        if dev is None or op is None or yrs is None:
            return u.inv(tid, "bad_input")
        disc = 0
        if "discount_bps" in d and d["discount_bps"] is not None:
            disc = u.int_in(d["discount_bps"], 0, 10000)
            if disc is None:
                return u.inv(tid, "bad_input")
        dop = u.div_he(op * 10000, 10000 + disc)
        tot = dev + dop
        share = 0
        if tot != 0:
            share = u.div_he(dop * 10000, tot)
        return {"task_id": tid, "status": "valid", "total_cost_cents": tot,
                "annual_cost_cents": u.div_he(tot, yrs),
                "operating_share_bps": share,
                "discounted_operating_cents": dop}

    def c3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("planned_tons", "actual_tons", "period_days"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        p = u.int_in(d["planned_tons"], 1, 10**12)
        a = u.int_in(d["actual_tons"], 0, 10**12)
        n = u.int_in(d["period_days"], 1, 3660)
        if p is None or a is None or n is None:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["actual_rate_tons_per_day"] = u.div_he(a, n)
        out["planned_rate_tons_per_day"] = u.div_he(p, n)
        out["attainment_bps"] = u.div_he(a * 10000, p)
        out["gap_tons"] = a - p
        return out

    def c4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = [k for k in ("pages", "words_per_page", "review_hours") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        pg = u.int_in(d["pages"], 1, 10000)
        wp = u.int_in(d["words_per_page"], 1, 10000)
        hr = u.int_in(d["review_hours"], 0, 100000)
        if pg is None or wp is None or hr is None:
            return u.inv(tid, "bad_input")
        rt = 0
        if "hourly_rate_cents" in d and d["hourly_rate_cents"] is not None:
            rt = u.int_in(d["hourly_rate_cents"], 0, 10**9)
            if rt is None:
                return u.inv(tid, "bad_input")
        tw = pg * wp
        wph = 0
        if hr > 0:
            wph = u.div_he(tw, hr)
        return {"task_id": tid, "status": "valid", "total_words": tw,
                "review_cost_cents": hr * rt, "words_per_hour": wph}

    def c5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = [k for k in ("trials", "success_count", "cost_per_trial_cents") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        tr = u.int_in(d["trials"], 1, 10**6)
        sc = u.int_in(d["success_count"], 0, 10**6)
        cp = u.int_in(d["cost_per_trial_cents"], 0, 10**12)
        if tr is None or sc is None or cp is None or sc > tr:
            return u.inv(tid, "bad_input")
        tg = 0
        if "target_success_bps" in d and d["target_success_bps"] is not None:
            tg = u.int_in(d["target_success_bps"], 0, 10000)
            if tg is None:
                return u.inv(tid, "bad_input")
        rate = u.div_he(sc * 10000, tr)
        return {"task_id": tid, "status": "valid", "success_rate_bps": rate,
                "total_cost_cents": tr * cp, "meets_target": rate >= tg}

    CHECK_FNS = {
        "onet-3554-prepare-estimate-production-costs-production": c1,
        "onet-3565-prepare-schedules-reports-estimates-costs": c2,
        "onet-3566-monitor-mine-production-rates-assess": c3,
        "onet-3569-prepare-technical-reports-use-mining": c4,
        "onet-3576-evaluate-data-develop-new-mining": c5,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_monitor(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        absent = []
        for name in REQ_FIELDS[tid]:
            if name not in d: absent.append(name)
        if absent: return u.need(tid, absent)
        vals = []
        for name, lo, hi in (("period_days", 1, 366), ("target_rate", 0, 100000), ("actual_rate", 0, 100000), ("rework_capacity", 1, 100000)):
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        period, target, actual, cap = vals
        deficit = target - actual if target > actual else 0
        days = 0 if deficit == 0 else (deficit * period + cap - 1) // cap
        return {"task_id": tid, "status": "valid", "shortfall_units": deficit, "rework_days": days, "rework_required": deficit > 0}

    def fn_check_wells(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d: miss.append(f)
        if miss: return u.need(tid, miss)
        a = u.int_in(d["area_acres"], 1, 100000)
        dr = u.int_in(d["drainage_acres"], 1, 10000)
        ex = u.int_in(d["existing_wells"], 0, 1000)
        bu = u.int_in(d["budget_units"], 0, 1000000)
        if None in (a, dr, ex, bu): return u.inv(tid, "bad_input")
        cap_area = a // dr
        cap_budget = bu // 25000
        cap = cap_area if cap_area < cap_budget else cap_budget
        rec = cap - ex
        if rec < 0: rec = 0
        return {"task_id": tid, "status": "valid", "recommended_wells": rec, "area_capacity": cap_area, "budget_capacity": cap_budget}

    def fn_check_records(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        absent = []
        for name in REQ_FIELDS[tid]:
            if name not in d: absent.append(name)
        if absent: return u.need(tid, absent)
        date_ok = u.parse_date(d["date"])
        id_ok = u.str_id(d["well_id"])
        m = u.int_in(d["drilled_meters"], 0, 100000)
        b = u.int_in(d["produced_barrels"], 0, 1000000)
        e = u.int_in(d["event_count"], 0, 1000)
        if date_ok is None or id_ok is None or m is None or b is None or e is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_units": m + b, "event_flag": e > 0}

    def fn_check_reports(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d: miss.append(f)
        if miss: return u.need(tid, miss)
        p = u.int_in(d["pages"], 1, 1000)
        h = u.int_in(d["review_hours"], 0, 1000)
        a = u.int_in(d["audience_count"], 1, 1000)
        ok = d["approved"]
        if p is None or h is None or a is None or type(ok) is not bool:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_minutes": p * 2 + h * 60, "copies": a, "approved": ok}

    def fn_check_equipment(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        absent = []
        for name in REQ_FIELDS[tid]:
            if name not in d: absent.append(name)
        if absent: return u.need(tid, absent)
        t = u.int_in(d["test_count"], 1, 1000)
        p = u.int_in(d["passed_count"], 0, 1000)
        m = u.int_in(d["safety_margin_bps"], 0, 10000)
        tol = u.int_in(d["tolerance_bps"], 0, 10000)
        if t is None or p is None or m is None or tol is None or p > t:
            return u.inv(tid, "bad_input")
        rate = u.div_he(p * 10000, t)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": rate, "conforms": (rate >= 10000 - tol) and (m >= tol)}

    CHECK_FNS = {
        "onet-3580-monitor-production-rates-plan-rework": fn_check_monitor,
        "onet-3581-analyze-data-recommend-placement-wells": fn_check_wells,
        "onet-3586-maintain-records-drilling-production-operations": fn_check_records,
        "onet-3588-write-technical-reports-engineering-management": fn_check_reports,
        "onet-3600-test-machinery-equipment-safe-conforms": fn_check_equipment,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "geo_analyze": "onet-3702-analyze-interpret-geological-geochemical-geophysic",
        "earth_measure": "onet-3713-measure-characteristics-earth-gravity-magnetic",
        "geo_software": "onet-3716-develop-applied-software-analysis-interpretation",
        "data_organize": "onet-3717-organize-data-analyze-interpret-its",
        "ref_translate": "onet-3731-translate-request-translation-reference",
    }

    def fn_check_geo_analyze(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("depth_m", 0, 100000), ("assay_ppm", 0, 1000000), ("threshold_ppm", 1, 1000000), ("trust_bps", 0, 10000))
        absent = []
        for k, lo, hi in spec:
            if k not in d: absent.append(k)
        if absent: return u.need(tid, absent)
        got = {}
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got[k] = v
        a = got["assay_ppm"]; t = got["threshold_ppm"]
        ratio = u.div_he(a * 10000, t)
        flag = 0
        if a >= t and got["trust_bps"] >= 5000: flag = 1
        return {"task_id": tid, "status": "valid", "ratio_bps": ratio, "flagged": flag}

    def fn_check_earth_measure(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        bounds = {"lat_mdeg": (-90000, 90000), "lon_mdeg": (-180000, 180000), "gravity_mgal": (-1000000, 1000000), "magnetic_nt": (-1000000, 1000000)}
        need = []
        for k in bounds:
            if k not in d: need.append(k)
        if need: return u.need(tid, need)
        parsed = {}
        for k, (lo, hi) in bounds.items():
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            parsed[k] = v
        return {"task_id": tid, "status": "valid", "gravity_anomaly_mgal": parsed["gravity_mgal"] - 980000, "magnetic_delta_nt": parsed["magnetic_nt"] - 50000}

    def fn_check_geo_software(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fields = ("sample_count", "valid_count", "runtime_ms", "error_count")
        missing = [f for f in fields if f not in d]
        if missing: return u.need(tid, missing)
        sc = u.int_in(d["sample_count"], 1, 1000000)
        vc = u.int_in(d["valid_count"], 0, 1000000)
        rt = u.int_in(d["runtime_ms"], 1, 100000000)
        ec = u.int_in(d["error_count"], 0, 1000000)
        if sc is None or vc is None or rt is None or ec is None: return u.inv(tid, "bad_input")
        if not (vc <= sc and ec <= sc): return u.inv(tid, "bad_input")
        q = u.div_he(vc * 10000, sc)
        t = u.div_he(sc * 1000, rt)
        return {"task_id": tid, "status": "valid", "quality_bps": q, "throughput_per_sec": t}

    def fn_check_data_organize(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("record_count", 1, 1000000), ("verified_count", 0, 1000000), ("source_weight_bps", 0, 10000), ("duplicate_count", 0, 1000000))
        miss = []
        for k, lo, hi in spec:
            if k not in d: miss.append(k)
        if miss: return u.need(tid, miss)
        vals = {}
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        rc = vals["record_count"]; vc = vals["verified_count"]
        sw = vals["source_weight_bps"]; dc = vals["duplicate_count"]
        if vc > rc or dc > rc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "authenticity_bps": u.div_he(vc * 10000, rc), "weighted_bps": u.div_he(vc * sw, rc)}

    def fn_check_ref_translate(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("char_count", "term_count", "deadline_days", "translator_count")
        missing = [k for k in keys if k not in d]
        if missing: return u.need(tid, missing)
        cc = u.int_in(d["char_count"], 1, 10000000)
        tc = u.int_in(d["term_count"], 0, 1000000)
        dd = u.int_in(d["deadline_days"], 1, 3650)
        tr = u.int_in(d["translator_count"], 1, 1000)
        if cc is None or tc is None or dd is None or tr is None: return u.inv(tid, "bad_input")
        cap = tr * dd * 2000
        term_cap = tr * dd * 50
        load = u.div_he(cc * 10000, cap)
        ok = 1 if (cc <= cap and tc <= term_cap) else 0
        return {"task_id": tid, "status": "valid", "load_bps": load, "feasible": ok}

    CHECK_FNS = {
        ROUTES["geo_analyze"]: fn_check_geo_analyze,
        ROUTES["earth_measure"]: fn_check_earth_measure,
        ROUTES["geo_software"]: fn_check_geo_software,
        ROUTES["data_organize"]: fn_check_data_organize,
        ROUTES["ref_translate"]: fn_check_ref_translate,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Conduct field investigations, surveys, impact studies, or other research to compile and analyze data on economic": "onet-227-conduct-field-investigations-surveys-impact",
  "Review and evaluate environmental impact reports pertaining to private or public planning projects or programs": "onet-232-review-evaluate-environmental-impact-reports",
  "Determine the feasibility, costs, or performance benefits of new mechatronic equipment": "onet-23948-feasibility-costs-performance-benefits-new",
  "Develop software to control electrical systems": "onet-23956-develop-software-control-electrical",
  "Review documents written by others": "onet-23988-review-documents-written-others",
  "Prepare estimate of production costs and production progress reports for management": "onet-3554-prepare-estimate-production-costs-production",
  "Prepare schedules, reports, and estimates of the costs involved in developing and operating mines": "onet-3565-prepare-schedules-reports-estimates-costs",
  "Monitor mine production rates to assess operational effectiveness": "onet-3566-monitor-mine-production-rates-assess",
  "Prepare technical reports for use by mining, engineering, and management personnel": "onet-3569-prepare-technical-reports-use-mining",
  "Evaluate data to develop new mining products, equipment, or processes": "onet-3576-evaluate-data-develop-new-mining",
  "Monitor production rates, and plan rework processes to improve production": "onet-3580-monitor-production-rates-plan-rework",
  "Analyze data to recommend placement of wells and supplementary processes to enhance production": "onet-3581-analyze-data-recommend-placement-wells",
  "Maintain records of drilling and production operations": "onet-3586-maintain-records-drilling-production-operations",
  "Write technical reports for engineering and management personnel": "onet-3588-write-technical-reports-engineering-management",
  "Test machinery and equipment to ensure that it is safe and conforms to performance specifications": "onet-3600-test-machinery-equipment-safe-conforms",
  "Analyze and interpret geological, geochemical, or geophysical information from sources": "onet-3702-analyze-interpret-geological-geochemical-geophysic",
  "Measure characteristics of the Earth": "onet-3713-measure-characteristics-earth-gravity-magnetic",
  "Develop applied software for the analysis and interpretation of geological data": "onet-3716-develop-applied-software-analysis-interpretation",
  "Organize data, and analyze and interpret its authenticity and relative significance": "onet-3717-organize-data-analyze-interpret-its",
  "Translate or request translation of reference materials": "onet-3731-translate-request-translation-reference"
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
