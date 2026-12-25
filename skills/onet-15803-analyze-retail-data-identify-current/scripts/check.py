#!/usr/bin/env python3
"""Clean-room independent verifier for onet-15803-analyze-retail-data-identify-current."""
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
  "onet-15803-analyze-retail-data-identify-current": "onet-15803-analyze-retail-data-identify-current",
  "onet-15806-identify-potential-loss-develop-strategies": "onet-15806-identify-potential-loss-develop-strategies",
  "onet-15829-review-evaluate-proposals-bids-make": "onet-15829-review-evaluate-proposals-bids-make",
  "onet-15833-prepare-wind-project-documentation-diagrams": "onet-15833-prepare-wind-project-documentation-diagrams",
  "onet-15837-prepare-assist-preparation-applications-environme": "onet-15837-prepare-assist-preparation-applications-environme",
  "onet-15845-prepare-submit-permit-applications-demolition": "onet-15845-prepare-submit-permit-applications-demolition",
  "onet-15846-maintain-records-decisions-actions-progress": "onet-15846-maintain-records-decisions-actions-progress",
  "onet-15860-develop-implement-plans-sustainable-regeneration": "onet-15860-develop-implement-plans-sustainable-regeneration",
  "onet-15941-classify-goods-according-tariff-coding": "onet-15941-classify-goods-according-tariff-coding",
  "onet-15942-calculate-duty-tariff-payments-owed": "onet-15942-calculate-duty-tariff-payments-owed",
  "onet-16176-identify-methods-interfacing-web-application": "onet-16176-identify-methods-interfacing-web-application",
  "onet-16181-prepare-electronic-commerce-designs-prototypes": "onet-16181-prepare-electronic-commerce-designs-prototypes",
  "onet-16183-identify-develop-commercial-technical-specificati": "onet-16183-identify-develop-commercial-technical-specificati",
  "onet-16184-develop-transactional-web-applications-web": "onet-16184-develop-transactional-web-applications-web",
  "onet-17-assess-marketing-potential-new-existing": "onet-17-assess-marketing-potential-new-existing",
  "onet-19520-develop-implement-environmental-protection-progra": "onet-19520-develop-implement-environmental-protection-progra",
  "onet-19525-develop-implement-programs-improve-sustainability": "onet-19525-develop-implement-programs-improve-sustainability",
  "onet-2-monitor-customer-preferences-focus-sales": "onet-2-monitor-customer-preferences-focus-sales",
  "onet-20137-develop-coordinate-educational-programs-residents": "onet-20137-develop-coordinate-educational-programs-residents",
  "onet-20326-identify-key-performance-indicators-kpis": "onet-20326-identify-key-performance-indicators-kpis"
}
REQ_FIELDS = {
  "onet-15803-analyze-retail-data-identify-current": [
    "period_start",
    "period_end",
    "shrink_cents",
    "sales_cents",
    "prior_shrink_cents",
    "prior_sales_cents"
  ],
  "onet-15806-identify-potential-loss-develop-strategies": [
    "exposure_cents",
    "control_cost_cents",
    "residual_risk_bps",
    "mitigation_bps"
  ],
  "onet-15829-review-evaluate-proposals-bids-make": [
    "bid_a_cents",
    "bid_b_cents",
    "bid_c_cents",
    "quality_a_bps",
    "quality_b_bps",
    "quality_c_bps"
  ],
  "onet-15833-prepare-wind-project-documentation-diagrams": [
    "turbine_count",
    "turbine_mw",
    "capacity_factor_bps",
    "hours",
    "layout_area_sqm"
  ],
  "onet-15837-prepare-assist-preparation-applications-environme": [
    "application_fee_cents",
    "review_days",
    "expedite_flag",
    "dept_count",
    "document_pages"
  ],
  "onet-15845-prepare-submit-permit-applications-demolition": [
    "permit_id",
    "project_type",
    "site_area_sqm",
    "submitted_date",
    "applicant_id"
  ],
  "onet-15846-maintain-records-decisions-actions-progress": [
    "record_id",
    "project_id",
    "decision",
    "action",
    "progress_pct",
    "record_date",
    "cost_cents"
  ],
  "onet-15860-develop-implement-plans-sustainable-regeneration": [
    "plan_id",
    "site_id",
    "area_sqm",
    "budget_cents",
    "spent_cents",
    "phase",
    "target_date"
  ],
  "onet-15941-classify-goods-according-tariff-coding": [
    "goods_id",
    "hs_code",
    "origin_code",
    "destination_code",
    "value_cents",
    "weight_kg"
  ],
  "onet-15942-calculate-duty-tariff-payments-owed": [
    "shipment_id",
    "hs_code",
    "origin_code",
    "destination_code",
    "value_cents",
    "weight_kg",
    "rate_bps"
  ],
  "onet-16176-identify-methods-interfacing-web-application": [
    "method_count",
    "latency_ms",
    "secure"
  ],
  "onet-16181-prepare-electronic-commerce-designs-prototypes": [
    "prototype_count",
    "page_count",
    "budget_cents",
    "revision_rounds"
  ],
  "onet-16183-identify-develop-commercial-technical-specificati": [
    "spec_count",
    "requirement_count",
    "review_hours",
    "approved"
  ],
  "onet-16184-develop-transactional-web-applications-web": [
    "endpoint_count",
    "transaction_count",
    "bug_count",
    "test_hours"
  ],
  "onet-17-assess-marketing-potential-new-existing": [
    "store_count",
    "population",
    "expenditure_cents",
    "competitor_count"
  ],
  "onet-19520-develop-implement-environmental-protection-progra": [
    "program_id",
    "budget_cents",
    "households_served",
    "waste_diverted_lbs",
    "as_of",
    "deadline"
  ],
  "onet-19525-develop-implement-programs-improve-sustainability": [
    "program_id",
    "cost_cents",
    "energy_saved_kwh",
    "co2_avoided_grams",
    "start_date",
    "as_of"
  ],
  "onet-2-monitor-customer-preferences-focus-sales": [
    "segment_id",
    "total_customers",
    "pref_a",
    "pref_b",
    "pref_c"
  ],
  "onet-20137-develop-coordinate-educational-programs-residents": [
    "program_id",
    "sessions_planned",
    "attendees_total",
    "budget_cents",
    "start_date",
    "end_date"
  ],
  "onet-20326-identify-key-performance-indicators-kpis": [
    "campaign_id",
    "impressions",
    "clicks",
    "conversions",
    "spend_cents",
    "revenue_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-15803-analyze-retail-data-identify-current": [
    "period_end",
    "period_start",
    "prior_sales_cents",
    "prior_shrink_cents",
    "sales_cents",
    "shrink_cents"
  ],
  "onet-15806-identify-potential-loss-develop-strategies": [
    "control_cost_cents",
    "exposure_cents",
    "mitigation_bps",
    "residual_risk_bps"
  ],
  "onet-15829-review-evaluate-proposals-bids-make": [
    "bid_a_cents",
    "bid_b_cents",
    "bid_c_cents",
    "quality_a_bps",
    "quality_b_bps",
    "quality_c_bps"
  ],
  "onet-15833-prepare-wind-project-documentation-diagrams": [
    "capacity_factor_bps",
    "hours",
    "layout_area_sqm",
    "turbine_count",
    "turbine_mw"
  ],
  "onet-15837-prepare-assist-preparation-applications-environme": [
    "application_fee_cents",
    "dept_count",
    "document_pages",
    "expedite_flag",
    "review_days"
  ],
  "onet-15845-prepare-submit-permit-applications-demolition": [
    "applicant_id",
    "expedited",
    "permit_id",
    "project_type",
    "site_area_sqm",
    "submitted_date"
  ],
  "onet-15846-maintain-records-decisions-actions-progress": [
    "action",
    "cost_cents",
    "decision",
    "progress_pct",
    "project_id",
    "record_date",
    "record_id"
  ],
  "onet-15860-develop-implement-plans-sustainable-regeneration": [
    "area_sqm",
    "budget_cents",
    "phase",
    "plan_id",
    "site_id",
    "spent_cents",
    "target_date"
  ],
  "onet-15941-classify-goods-according-tariff-coding": [
    "destination_code",
    "goods_id",
    "hs_code",
    "origin_code",
    "value_cents",
    "weight_kg"
  ],
  "onet-15942-calculate-duty-tariff-payments-owed": [
    "destination_code",
    "hs_code",
    "origin_code",
    "rate_bps",
    "shipment_id",
    "value_cents",
    "weight_kg"
  ],
  "onet-16176-identify-methods-interfacing-web-application": [
    "latency_ms",
    "method_count",
    "secure"
  ],
  "onet-16181-prepare-electronic-commerce-designs-prototypes": [
    "budget_cents",
    "page_count",
    "prototype_count",
    "revision_rounds"
  ],
  "onet-16183-identify-develop-commercial-technical-specificati": [
    "approved",
    "requirement_count",
    "review_hours",
    "spec_count"
  ],
  "onet-16184-develop-transactional-web-applications-web": [
    "bug_count",
    "endpoint_count",
    "test_hours",
    "transaction_count"
  ],
  "onet-17-assess-marketing-potential-new-existing": [
    "competitor_count",
    "expenditure_cents",
    "population",
    "store_count"
  ],
  "onet-19520-develop-implement-environmental-protection-progra": [
    "as_of",
    "budget_cents",
    "deadline",
    "households_served",
    "program_id",
    "waste_diverted_lbs"
  ],
  "onet-19525-develop-implement-programs-improve-sustainability": [
    "as_of",
    "co2_avoided_grams",
    "cost_cents",
    "energy_saved_kwh",
    "program_id",
    "start_date"
  ],
  "onet-2-monitor-customer-preferences-focus-sales": [
    "pref_a",
    "pref_b",
    "pref_c",
    "segment_id",
    "total_customers"
  ],
  "onet-20137-develop-coordinate-educational-programs-residents": [
    "attendees_total",
    "budget_cents",
    "end_date",
    "program_id",
    "sessions_planned",
    "start_date"
  ],
  "onet-20326-identify-key-performance-indicators-kpis": [
    "campaign_id",
    "clicks",
    "conversions",
    "impressions",
    "revenue_cents",
    "spend_cents"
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

    def fn_check_t1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("period_start", "period_end", "shrink_cents", "sales_cents", "prior_shrink_cents", "prior_sales_cents")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        spec = (("shrink_cents", 0, 10**12), ("sales_cents", 1, 10**12), ("prior_shrink_cents", 0, 10**12), ("prior_sales_cents", 1, 10**12))
        got = []
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got.append(v)
        a = u.parse_date(d["period_start"]); b = u.parse_date(d["period_end"])
        if a is None or b is None or a > b: return u.inv(tid, "bad_input")
        x = u.div_he(got[0] * 10000, got[1]); y = u.div_he(got[2] * 10000, got[3])
        z = x - y
        return {"task_id": tid, "status": "valid", "shrink_rate_bps": x, "prior_rate_bps": y, "delta_bps": z, "emerging": int(z > 50)}

    def fn_check_t2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("exposure_cents", "control_cost_cents", "residual_risk_bps", "mitigation_bps")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        spec = (("exposure_cents", 0, 10**12), ("control_cost_cents", 0, 10**12), ("residual_risk_bps", 0, 10000), ("mitigation_bps", 0, 10000))
        got = []
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got.append(v)
        ex, cc, rr, mb = got
        el = u.div_he(ex * rr, 10000)
        ml = u.div_he(el * (10000 - mb), 10000)
        nb = el - ml - cc
        return {"task_id": tid, "status": "valid", "expected_loss_cents": el, "mitigated_loss_cents": ml, "net_benefit_cents": nb, "recommend": int(nb > 0)}

    def fn_check_t3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("bid_a_cents", "bid_b_cents", "bid_c_cents", "quality_a_bps", "quality_b_bps", "quality_c_bps")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        spec = (("bid_a_cents", 1, 10**12), ("bid_b_cents", 1, 10**12), ("bid_c_cents", 1, 10**12), ("quality_a_bps", 0, 10000), ("quality_b_bps", 0, 10000), ("quality_c_bps", 0, 10000))
        got = []
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got.append(v)
        ba, bb, bc, qa, qb, qc = got
        sa = u.div_he(qa * 1000000, ba); sb = u.div_he(qb * 1000000, bb); sc = u.div_he(qc * 1000000, bc)
        cand = [(sa, -ba, -1, 1), (sb, -bb, -2, 2), (sc, -bc, -3, 3)]
        top = max(cand)
        return {"task_id": tid, "status": "valid", "best_bid": top[3], "best_score": top[0], "score_spread": max(sa, sb, sc) - min(sa, sb, sc)}

    def fn_check_t4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("turbine_count", "turbine_mw", "capacity_factor_bps", "hours", "layout_area_sqm")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        spec = (("turbine_count", 1, 1000), ("turbine_mw", 1, 100), ("capacity_factor_bps", 0, 10000), ("hours", 1, 8784), ("layout_area_sqm", 1, 10**12))
        got = []
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got.append(v)
        tc, tm, cf, hr, la = got
        annual = u.div_he(tc * tm * hr * cf, 10000)
        density = u.div_he(tc * 1000000, la)
        return {"task_id": tid, "status": "valid", "annual_mwh": annual, "layout_density": density}

    def fn_check_t5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("application_fee_cents", "review_days", "expedite_flag", "dept_count", "document_pages")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        spec = (("application_fee_cents", 0, 10**12), ("review_days", 1, 3650), ("expedite_flag", 0, 1), ("dept_count", 1, 100), ("document_pages", 1, 100000))
        got = []
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got.append(v)
        fee, rd, ef, dc, dp = got
        days = rd * dc
        if ef: days = u.div_he(days, 2)
        return {"task_id": tid, "status": "valid", "total_fee_cents": fee * dc, "total_review_days": days, "pages_per_dept": u.div_he(dp, dc), "expedited": ef}

    CHECK_FNS = {
        "onet-15803-analyze-retail-data-identify-current": fn_check_t1,
        "onet-15806-identify-potential-loss-develop-strategies": fn_check_t2,
        "onet-15829-review-evaluate-proposals-bids-make": fn_check_t3,
        "onet-15833-prepare-wind-project-documentation-diagrams": fn_check_t4,
        "onet-15837-prepare-assist-preparation-applications-environme": fn_check_t5,
    }
    return CHECK_FNS


def _init_b1():
    import re

    import datetime

    def fn_check_permit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = []
        for k in REQ_FIELDS[tid]:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        if u.str_id(d["permit_id"]) is None or u.str_id(d["applicant_id"]) is None:
            return u.inv(tid, "bad_input")
        pt = u.str_id(d["project_type"])
        if pt not in ("demolition", "cleanup", "remediation", "construction"):
            return u.inv(tid, "bad_input")
        area = u.int_in(d["site_area_sqm"], 1, 10000000)
        if area is None or u.parse_date(d["submitted_date"]) is None:
            return u.inv(tid, "bad_input")
        exp = d.get("expedited", False)
        if type(exp) is not bool:
            return u.inv(tid, "bad_input")
        if pt == "demolition":
            base, rate = 50000, 25
        elif pt == "cleanup":
            base, rate = 30000, 15
        elif pt == "remediation":
            base, rate = 40000, 20
        else:
            base, rate = 60000, 35
        sub = base + area * rate
        sur = u.div_he(sub, 4) if exp else 0
        return {"task_id": tid, "status": "valid", "fee_cents": sub + sur, "surcharge_cents": sur}

    def fn_check_record(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if k not in d]
        if absent:
            return u.need(tid, absent)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        if u.str_id(d["record_id"]) is None or u.str_id(d["project_id"]) is None:
            return u.inv(tid, "bad_input")
        dec = u.str_id(d["decision"])
        act = u.str_id(d["action"])
        if dec not in ("approved", "rejected", "deferred", "revised"):
            return u.inv(tid, "bad_input")
        if act not in ("site_assessment", "remediation_plan", "permit_filing", "construction_start", "monitoring"):
            return u.inv(tid, "bad_input")
        pct = u.int_in(d["progress_pct"], 0, 100)
        if pct is None or u.parse_date(d["record_date"]) is None:
            return u.inv(tid, "bad_input")
        cost = u.int_in(d["cost_cents"], 0, 1000000000)
        if cost is None:
            return u.inv(tid, "bad_input")
        rem = 100 - pct
        return {"task_id": tid, "status": "valid", "remaining_pct": rem, "remaining_cost_cents": u.div_he(cost * rem, 100)}

    def fn_check_regen(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if k not in d]
        if absent:
            return u.need(tid, absent)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        if u.str_id(d["plan_id"]) is None or u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        area = u.int_in(d["area_sqm"], 1, 10000000)
        bud = u.int_in(d["budget_cents"], 0, 10000000000)
        spent = u.int_in(d["spent_cents"], 0, 10000000000)
        if area is None or bud is None or spent is None or spent > bud:
            return u.inv(tid, "bad_input")
        ph = u.str_id(d["phase"])
        if ph not in ("assessment", "design", "remediation", "construction", "monitoring"):
            return u.inv(tid, "bad_input")
        if u.parse_date(d["target_date"]) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "remaining_budget_cents": bud - spent, "cost_per_sqm_cents": u.div_he(spent, area)}

    def fn_check_tariff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if k not in d]
        if absent:
            return u.need(tid, absent)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        if u.str_id(d["goods_id"]) is None:
            return u.inv(tid, "bad_input")
        hs = u.str_id(d["hs_code"], 10)
        oc = u.str_id(d["origin_code"], 2)
        dc = u.str_id(d["destination_code"], 2)
        if hs is None or oc is None or dc is None:
            return u.inv(tid, "bad_input")
        if re.fullmatch(r"[0-9]{6}|[0-9]{8}", hs) is None:
            return u.inv(tid, "bad_input")
        if re.fullmatch(r"[A-Z]{2}", oc) is None or re.fullmatch(r"[A-Z]{2}", dc) is None:
            return u.inv(tid, "bad_input")
        val = u.int_in(d["value_cents"], 0, 100000000000)
        wt = u.int_in(d["weight_kg"], 0, 1000000000)
        if val is None or wt is None:
            return u.inv(tid, "bad_input")
        chapter = int(hs[0:2])
        if chapter < 1 or chapter > 97:
            return u.inv(tid, "bad_input")
        per = u.div_he(val, wt) if wt else 0
        return {"task_id": tid, "status": "valid", "chapter": chapter, "value_per_kg_cents": per}

    def fn_check_duty(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if k not in d]
        if absent:
            return u.need(tid, absent)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        if u.str_id(d["shipment_id"]) is None:
            return u.inv(tid, "bad_input")
        hs = u.str_id(d["hs_code"], 10)
        oc = u.str_id(d["origin_code"], 2)
        dc = u.str_id(d["destination_code"], 2)
        if hs is None or oc is None or dc is None:
            return u.inv(tid, "bad_input")
        if re.fullmatch(r"[0-9]{6}|[0-9]{8}", hs) is None:
            return u.inv(tid, "bad_input")
        if re.fullmatch(r"[A-Z]{2}", oc) is None or re.fullmatch(r"[A-Z]{2}", dc) is None:
            return u.inv(tid, "bad_input")
        val = u.int_in(d["value_cents"], 0, 100000000000)
        wt = u.int_in(d["weight_kg"], 0, 1000000000)
        bps = u.int_in(d["rate_bps"], 0, 10000)
        if val is None or wt is None or bps is None:
            return u.inv(tid, "bad_input")
        duty = u.div_he(val * bps, 10000)
        return {"task_id": tid, "status": "valid", "duty_cents": duty, "total_payable_cents": duty}

    CHECK_FNS = {
        "onet-15845-prepare-submit-permit-applications-demolition": fn_check_permit,
        "onet-15846-maintain-records-decisions-actions-progress": fn_check_record,
        "onet-15860-develop-implement-plans-sustainable-regeneration": fn_check_regen,
        "onet-15941-classify-goods-according-tariff-coding": fn_check_tariff,
        "onet-15942-calculate-duty-tariff-payments-owed": fn_check_duty,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_t1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        specs = (("method_count", 1, 100), ("latency_ms", 0, 100000), ("secure", 0, 1))
        vals = []
        for name, lo, hi in specs:
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        m, l, s = vals
        return {"task_id": tid, "status": "valid", "method_count": m, "latency_ms": l, "secure": s, "score_bps": u.div_he(m * 10000 + s * 500, l + 1)}

    def fn_check_t2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        specs = (("prototype_count", 1, 20), ("page_count", 1, 500), ("budget_cents", 0, 1000000000), ("revision_rounds", 0, 50))
        vals = []
        for name, lo, hi in specs:
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        p, pg, b, r = vals
        return {"task_id": tid, "status": "valid", "prototype_count": p, "page_count": pg, "budget_cents": b, "revision_rounds": r, "estimated_cents": u.div_he(b * p, pg + r)}

    def fn_check_t3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        specs = (("spec_count", 1, 100), ("requirement_count", 1, 10000), ("review_hours", 0, 10000), ("approved", 0, 1))
        vals = []
        for name, lo, hi in specs:
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        sc, rc, rh, ap = vals
        return {"task_id": tid, "status": "valid", "spec_count": sc, "requirement_count": rc, "review_hours": rh, "approved": ap, "coverage_bps": u.div_he(rc * 10000, sc * 100 + rh + 1)}

    def fn_check_t4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        specs = (("endpoint_count", 1, 1000), ("transaction_count", 1, 1000000), ("bug_count", 0, 100000), ("test_hours", 0, 100000))
        vals = []
        for name, lo, hi in specs:
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        ec, tc, bc, th = vals
        return {"task_id": tid, "status": "valid", "endpoint_count": ec, "transaction_count": tc, "bug_count": bc, "test_hours": th, "defect_bps": u.div_he(bc * 10000, tc), "throughput": u.div_he(tc, ec + th + 1)}

    def fn_check_t5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        specs = (("store_count", 1, 1000), ("population", 0, 1000000000), ("expenditure_cents", 0, 1000000000000), ("competitor_count", 0, 10000))
        vals = []
        for name, lo, hi in specs:
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        st, pop, exp, comp = vals
        return {"task_id": tid, "status": "valid", "store_count": st, "population": pop, "expenditure_cents": exp, "competitor_count": comp, "potential_bps": u.div_he(pop * 10000, (st + comp + 1) * (1 + exp // 100000)), "population_per_store": u.div_he(pop, st)}

    CHECK_FNS = {
        "onet-16176-identify-methods-interfacing-web-application": fn_check_t1,
        "onet-16181-prepare-electronic-commerce-designs-prototypes": fn_check_t2,
        "onet-16183-identify-develop-commercial-technical-specificati": fn_check_t3,
        "onet-16184-develop-transactional-web-applications-web": fn_check_t4,
        "onet-17-assess-marketing-potential-new-existing": fn_check_t5,
    }
    return CHECK_FNS


def _init_b3():
    import datetime

    def fn_check_env(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = tuple(f for f in REQ_FIELDS[tid] if f not in d)
        if need: return u.need(tid, list(need))
        v = {}
        v["program_id"] = u.str_id(d.get("program_id"))
        v["budget_cents"] = u.int_in(d.get("budget_cents"), 0, 1000000000000)
        v["households_served"] = u.int_in(d.get("households_served"), 1, 10000000)
        v["waste_diverted_lbs"] = u.int_in(d.get("waste_diverted_lbs"), 0, 1000000000)
        v["as_of"] = u.parse_date(d.get("as_of"))
        v["deadline"] = u.parse_date(d.get("deadline"))
        if any(x is None for x in v.values()): return u.inv(tid, "bad_input")
        if v["deadline"] < v["as_of"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": v["program_id"],
                "cost_per_household_cents": u.div_he(v["budget_cents"], v["households_served"]),
                "diversion_per_household_lbs": u.div_he(v["waste_diverted_lbs"], v["households_served"]),
                "days_to_deadline": (v["deadline"] - v["as_of"]).days}

    def fn_check_sus(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = tuple(f for f in REQ_FIELDS[tid] if f not in d)
        if need: return u.need(tid, list(need))
        v = {}
        v["program_id"] = u.str_id(d.get("program_id"))
        v["cost_cents"] = u.int_in(d.get("cost_cents"), 0, 1000000000000)
        v["energy_saved_kwh"] = u.int_in(d.get("energy_saved_kwh"), 1, 1000000000)
        v["co2_avoided_grams"] = u.int_in(d.get("co2_avoided_grams"), 0, 1000000000000)
        v["start_date"] = u.parse_date(d.get("start_date"))
        v["as_of"] = u.parse_date(d.get("as_of"))
        if any(x is None for x in v.values()): return u.inv(tid, "bad_input")
        if v["as_of"] < v["start_date"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": v["program_id"],
                "cost_per_kwh_cents": u.div_he(v["cost_cents"], v["energy_saved_kwh"]),
                "co2_per_kwh_grams": u.div_he(v["co2_avoided_grams"], v["energy_saved_kwh"]),
                "days_elapsed": (v["as_of"] - v["start_date"]).days}

    def fn_check_pref(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = tuple(f for f in REQ_FIELDS[tid] if f not in d)
        if need: return u.need(tid, list(need))
        v = {}
        v["segment_id"] = u.str_id(d.get("segment_id"))
        v["total_customers"] = u.int_in(d.get("total_customers"), 1, 100000000)
        v["pref_a"] = u.int_in(d.get("pref_a"), 0, 100000000)
        v["pref_b"] = u.int_in(d.get("pref_b"), 0, 100000000)
        v["pref_c"] = u.int_in(d.get("pref_c"), 0, 100000000)
        if any(x is None for x in v.values()): return u.inv(tid, "bad_input")
        if v["pref_a"] + v["pref_b"] + v["pref_c"] != v["total_customers"]: return u.inv(tid, "bad_input")
        shares = [u.div_he(v["pref_a"] * 10000, v["total_customers"]),
                  u.div_he(v["pref_b"] * 10000, v["total_customers"]),
                  u.div_he(v["pref_c"] * 10000, v["total_customers"])]
        counts = [v["pref_a"], v["pref_b"], v["pref_c"]]
        best = 0
        for i in (1, 2):
            if counts[i] > counts[best]: best = i
        return {"task_id": tid, "status": "valid", "segment_id": v["segment_id"],
                "share_a_bps": shares[0], "share_b_bps": shares[1], "share_c_bps": shares[2],
                "top_preference_index": best, "top_share_bps": shares[best]}

    def fn_check_edu(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = tuple(f for f in REQ_FIELDS[tid] if f not in d)
        if need: return u.need(tid, list(need))
        v = {}
        v["program_id"] = u.str_id(d.get("program_id"))
        v["sessions_planned"] = u.int_in(d.get("sessions_planned"), 1, 1000000)
        v["attendees_total"] = u.int_in(d.get("attendees_total"), 1, 100000000)
        v["budget_cents"] = u.int_in(d.get("budget_cents"), 0, 1000000000000)
        v["start_date"] = u.parse_date(d.get("start_date"))
        v["end_date"] = u.parse_date(d.get("end_date"))
        if any(x is None for x in v.values()): return u.inv(tid, "bad_input")
        if v["end_date"] < v["start_date"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": v["program_id"],
                "avg_attendees_per_session": u.div_he(v["attendees_total"], v["sessions_planned"]),
                "cost_per_attendee_cents": u.div_he(v["budget_cents"], v["attendees_total"]),
                "duration_days": (v["end_date"] - v["start_date"]).days}

    def fn_check_kpi(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = tuple(f for f in REQ_FIELDS[tid] if f not in d)
        if need: return u.need(tid, list(need))
        v = {}
        v["campaign_id"] = u.str_id(d.get("campaign_id"))
        v["impressions"] = u.int_in(d.get("impressions"), 1, 1000000000000)
        v["clicks"] = u.int_in(d.get("clicks"), 1, 1000000000000)
        v["conversions"] = u.int_in(d.get("conversions"), 1, 1000000000000)
        v["spend_cents"] = u.int_in(d.get("spend_cents"), 1, 1000000000000)
        v["revenue_cents"] = u.int_in(d.get("revenue_cents"), 0, 1000000000000)
        if any(x is None for x in v.values()): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "campaign_id": v["campaign_id"],
                "ctr_bps": u.div_he(v["clicks"] * 10000, v["impressions"]),
                "cvr_bps": u.div_he(v["conversions"] * 10000, v["clicks"]),
                "cpa_cents": u.div_he(v["spend_cents"], v["conversions"]),
                "roas_bps": u.div_he(v["revenue_cents"] * 10000, v["spend_cents"])}

    CHECK_FNS = {
        "onet-19520-develop-implement-environmental-protection-progra": fn_check_env,
        "onet-19525-develop-implement-programs-improve-sustainability": fn_check_sus,
        "onet-2-monitor-customer-preferences-focus-sales": fn_check_pref,
        "onet-20137-develop-coordinate-educational-programs-residents": fn_check_edu,
        "onet-20326-identify-key-performance-indicators-kpis": fn_check_kpi,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Analyze retail data to identify current or emerging trends in theft or fraud": "onet-15803-analyze-retail-data-identify-current",
  "Identify potential for loss and develop strategies to eliminate it": "onet-15806-identify-potential-loss-develop-strategies",
  "Review or evaluate proposals or bids to make recommendations regarding awarding of contracts": "onet-15829-review-evaluate-proposals-bids-make",
  "Prepare wind project documentation, including diagrams or layouts": "onet-15833-prepare-wind-project-documentation-diagrams",
  "Prepare or assist in the preparation of applications for environmental, building, or other required permits": "onet-15837-prepare-assist-preparation-applications-environme",
  "Prepare and submit permit applications for demolition, cleanup, remediation, or construction projects": "onet-15845-prepare-submit-permit-applications-demolition",
  "Maintain records of decisions, actions, and progress related to environmental redevelopment projects": "onet-15846-maintain-records-decisions-actions-progress",
  "Develop or implement plans for the sustainable regeneration of brownfield sites": "onet-15860-develop-implement-plans-sustainable-regeneration",
  "Classify goods according to tariff coding system": "onet-15941-classify-goods-according-tariff-coding",
  "Calculate duty and tariff payments owed on shipments": "onet-15942-calculate-duty-tariff-payments-owed",
  "Identify methods for interfacing Web application technologies": "onet-16176-identify-methods-interfacing-web-application",
  "Prepare electronic commerce designs or prototypes": "onet-16181-prepare-electronic-commerce-designs-prototypes",
  "Identify and develop commercial or technical specifications": "onet-16183-identify-develop-commercial-technical-specificati",
  "Develop transactional Web applications, using Web programming software and knowledge of programming languages": "onet-16184-develop-transactional-web-applications-web",
  "Assess marketing potential of new and existing store locations, considering statistics and expenditures": "onet-17-assess-marketing-potential-new-existing",
  "Develop or implement environmental protection programs": "onet-19520-develop-implement-environmental-protection-progra",
  "Develop or implement programs": "onet-19525-develop-implement-programs-improve-sustainability",
  "Monitor customer preferences to determine focus of sales efforts": "onet-2-monitor-customer-preferences-focus-sales",
  "Develop and coordinate educational programs for residents": "onet-20137-develop-coordinate-educational-programs-residents",
  "Identify appropriate Key Performance Indicators (KPIs) and report key metrics from digital campaigns": "onet-20326-identify-key-performance-indicators-kpis"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
