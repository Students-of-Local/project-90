#!/usr/bin/env python3
"""Deterministic renderer for onet-15803-analyze-retail-data-identify-current."""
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

    def fn_render_t1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("period_start", "period_end", "shrink_cents", "sales_cents", "prior_shrink_cents", "prior_sales_cents")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        ps = u.parse_date(d["period_start"]); pe = u.parse_date(d["period_end"])
        sc = u.int_in(d["shrink_cents"], 0, 10**12); sa = u.int_in(d["sales_cents"], 1, 10**12)
        psc = u.int_in(d["prior_shrink_cents"], 0, 10**12); psa = u.int_in(d["prior_sales_cents"], 1, 10**12)
        if ps is None or pe is None or ps > pe or None in (sc, sa, psc, psa): return u.inv(tid, "bad_input")
        r = u.div_he(sc * 10000, sa); pr = u.div_he(psc * 10000, psa)
        dl = r - pr
        return {"task_id": tid, "status": "valid", "shrink_rate_bps": r, "prior_rate_bps": pr, "delta_bps": dl, "emerging": 1 if dl > 50 else 0}

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("exposure_cents", "control_cost_cents", "residual_risk_bps", "mitigation_bps")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        ex = u.int_in(d["exposure_cents"], 0, 10**12); cc = u.int_in(d["control_cost_cents"], 0, 10**12)
        rr = u.int_in(d["residual_risk_bps"], 0, 10000); mb = u.int_in(d["mitigation_bps"], 0, 10000)
        if None in (ex, cc, rr, mb): return u.inv(tid, "bad_input")
        el = u.div_he(ex * rr, 10000); ml = u.div_he(el * (10000 - mb), 10000)
        nb = el - ml - cc
        return {"task_id": tid, "status": "valid", "expected_loss_cents": el, "mitigated_loss_cents": ml, "net_benefit_cents": nb, "recommend": 1 if nb > 0 else 0}

    def fn_render_t3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("bid_a_cents", "bid_b_cents", "bid_c_cents", "quality_a_bps", "quality_b_bps", "quality_c_bps")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        ba = u.int_in(d["bid_a_cents"], 1, 10**12); bb = u.int_in(d["bid_b_cents"], 1, 10**12); bc = u.int_in(d["bid_c_cents"], 1, 10**12)
        qa = u.int_in(d["quality_a_bps"], 0, 10000); qb = u.int_in(d["quality_b_bps"], 0, 10000); qc = u.int_in(d["quality_c_bps"], 0, 10000)
        if None in (ba, bb, bc, qa, qb, qc): return u.inv(tid, "bad_input")
        sa = u.div_he(qa * 1000000, ba); sb = u.div_he(qb * 1000000, bb); sc = u.div_he(qc * 1000000, bc)
        best = 1; best_score = sa; best_bid = ba
        if sb > best_score or (sb == best_score and bb < best_bid): best = 2; best_score = sb; best_bid = bb
        if sc > best_score or (sc == best_score and bc < best_bid): best = 3; best_score = sc; best_bid = bc
        return {"task_id": tid, "status": "valid", "best_bid": best, "best_score": best_score, "score_spread": max(sa, sb, sc) - min(sa, sb, sc)}

    def fn_render_t4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("turbine_count", "turbine_mw", "capacity_factor_bps", "hours", "layout_area_sqm")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        tc = u.int_in(d["turbine_count"], 1, 1000); tm = u.int_in(d["turbine_mw"], 1, 100)
        cf = u.int_in(d["capacity_factor_bps"], 0, 10000); hr = u.int_in(d["hours"], 1, 8784)
        la = u.int_in(d["layout_area_sqm"], 1, 10**12)
        if None in (tc, tm, cf, hr, la): return u.inv(tid, "bad_input")
        annual = u.div_he(tc * tm * hr * cf, 10000)
        density = u.div_he(tc * 1000000, la)
        return {"task_id": tid, "status": "valid", "annual_mwh": annual, "layout_density": density}

    def fn_render_t5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fs = ("application_fee_cents", "review_days", "expedite_flag", "dept_count", "document_pages")
        miss = [f for f in fs if f not in d]
        if miss: return u.need(tid, miss)
        fee = u.int_in(d["application_fee_cents"], 0, 10**12); rd = u.int_in(d["review_days"], 1, 3650)
        ef = u.int_in(d["expedite_flag"], 0, 1); dc = u.int_in(d["dept_count"], 1, 100)
        dp = u.int_in(d["document_pages"], 1, 100000)
        if None in (fee, rd, ef, dc, dp): return u.inv(tid, "bad_input")
        tf = fee * dc
        tr = rd * dc
        if ef == 1: tr = u.div_he(tr, 2)
        return {"task_id": tid, "status": "valid", "total_fee_cents": tf, "total_review_days": tr, "pages_per_dept": u.div_he(dp, dc), "expedited": ef}

    RENDER_FNS = {
        "onet-15803-analyze-retail-data-identify-current": fn_render_t1,
        "onet-15806-identify-potential-loss-develop-strategies": fn_render_t2,
        "onet-15829-review-evaluate-proposals-bids-make": fn_render_t3,
        "onet-15833-prepare-wind-project-documentation-diagrams": fn_render_t4,
        "onet-15837-prepare-assist-preparation-applications-environme": fn_render_t5,
    }
    return RENDER_FNS


def _init_b1():
    import re

    import datetime

    def fn_render_permit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in REQ_FIELDS[tid] if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pid = u.str_id(d.get("permit_id"))
        pt = u.str_id(d.get("project_type"))
        area = u.int_in(d.get("site_area_sqm"), 1, 10000000)
        sd = u.parse_date(d.get("submitted_date"))
        aid = u.str_id(d.get("applicant_id"))
        exp = d.get("expedited", False)
        if pid is None or pt not in ("demolition", "cleanup", "remediation", "construction") or area is None or sd is None or aid is None or not isinstance(exp, bool):
            return u.inv(tid, "bad_input")
        base = {"demolition": 50000, "cleanup": 30000, "remediation": 40000, "construction": 60000}[pt]
        rate = {"demolition": 25, "cleanup": 15, "remediation": 20, "construction": 35}[pt]
        sub = base + area * rate
        sur = u.div_he(sub, 4) if exp else 0
        return {"task_id": tid, "status": "valid", "fee_cents": sub + sur, "surcharge_cents": sur}

    def fn_render_record(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in REQ_FIELDS[tid] if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rid = u.str_id(d.get("record_id"))
        pid = u.str_id(d.get("project_id"))
        dec = u.str_id(d.get("decision"))
        act = u.str_id(d.get("action"))
        pct = u.int_in(d.get("progress_pct"), 0, 100)
        rd = u.parse_date(d.get("record_date"))
        cost = u.int_in(d.get("cost_cents"), 0, 1000000000)
        if rid is None or pid is None or dec not in ("approved", "rejected", "deferred", "revised") or act not in ("site_assessment", "remediation_plan", "permit_filing", "construction_start", "monitoring") or pct is None or rd is None or cost is None:
            return u.inv(tid, "bad_input")
        rem = 100 - pct
        return {"task_id": tid, "status": "valid", "remaining_pct": rem, "remaining_cost_cents": u.div_he(cost * rem, 100)}

    def fn_render_regen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in REQ_FIELDS[tid] if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        plid = u.str_id(d.get("plan_id"))
        sid = u.str_id(d.get("site_id"))
        area = u.int_in(d.get("area_sqm"), 1, 10000000)
        bud = u.int_in(d.get("budget_cents"), 0, 10000000000)
        spent = u.int_in(d.get("spent_cents"), 0, 10000000000)
        ph = u.str_id(d.get("phase"))
        td = u.parse_date(d.get("target_date"))
        if plid is None or sid is None or area is None or bud is None or spent is None or ph not in ("assessment", "design", "remediation", "construction", "monitoring") or td is None or spent > bud:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "remaining_budget_cents": bud - spent, "cost_per_sqm_cents": u.div_he(spent, area)}

    def fn_render_tariff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in REQ_FIELDS[tid] if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gid = u.str_id(d.get("goods_id"))
        hs = u.str_id(d.get("hs_code"), 10)
        oc = u.str_id(d.get("origin_code"), 2)
        dc = u.str_id(d.get("destination_code"), 2)
        val = u.int_in(d.get("value_cents"), 0, 100000000000)
        wt = u.int_in(d.get("weight_kg"), 0, 1000000000)
        if gid is None or hs is None or oc is None or dc is None or val is None or wt is None:
            return u.inv(tid, "bad_input")
        if not (all("0" <= c <= "9" for c in hs) and len(hs) in (6, 8)) or not (all("A" <= c <= "Z" for c in oc) and len(oc) == 2) or not (all("A" <= c <= "Z" for c in dc) and len(dc) == 2):
            return u.inv(tid, "bad_input")
        chapter = int(hs[:2])
        if chapter < 1 or chapter > 97:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "chapter": chapter, "value_per_kg_cents": u.div_he(val, wt) if wt else 0}

    def fn_render_duty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in REQ_FIELDS[tid] if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sid = u.str_id(d.get("shipment_id"))
        hs = u.str_id(d.get("hs_code"), 10)
        oc = u.str_id(d.get("origin_code"), 2)
        dc = u.str_id(d.get("destination_code"), 2)
        val = u.int_in(d.get("value_cents"), 0, 100000000000)
        wt = u.int_in(d.get("weight_kg"), 0, 1000000000)
        bps = u.int_in(d.get("rate_bps"), 0, 10000)
        if sid is None or hs is None or oc is None or dc is None or val is None or wt is None or bps is None:
            return u.inv(tid, "bad_input")
        if not (all("0" <= c <= "9" for c in hs) and len(hs) in (6, 8)) or not (all("A" <= c <= "Z" for c in oc) and len(oc) == 2) or not (all("A" <= c <= "Z" for c in dc) and len(dc) == 2):
            return u.inv(tid, "bad_input")
        duty = u.div_he(val * bps, 10000)
        return {"task_id": tid, "status": "valid", "duty_cents": duty, "total_payable_cents": duty}

    RENDER_FNS = {
        "onet-15845-prepare-submit-permit-applications-demolition": fn_render_permit,
        "onet-15846-maintain-records-decisions-actions-progress": fn_render_record,
        "onet-15860-develop-implement-plans-sustainable-regeneration": fn_render_regen,
        "onet-15941-classify-goods-according-tariff-coding": fn_render_tariff,
        "onet-15942-calculate-duty-tariff-payments-owed": fn_render_duty,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_t1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        m = u.int_in(d.get("method_count"), 1, 100)
        l = u.int_in(d.get("latency_ms"), 0, 100000)
        s = u.int_in(d.get("secure"), 0, 1)
        if m is None or l is None or s is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "method_count": m, "latency_ms": l, "secure": s, "score_bps": u.div_he(m * 10000 + s * 500, 1 + l)}

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        p = u.int_in(d.get("prototype_count"), 1, 20)
        pg = u.int_in(d.get("page_count"), 1, 500)
        b = u.int_in(d.get("budget_cents"), 0, 1000000000)
        r = u.int_in(d.get("revision_rounds"), 0, 50)
        if p is None or pg is None or b is None or r is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "prototype_count": p, "page_count": pg, "budget_cents": b, "revision_rounds": r, "estimated_cents": u.div_he(b * p, pg + r)}

    def fn_render_t3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        sc = u.int_in(d.get("spec_count"), 1, 100)
        rc = u.int_in(d.get("requirement_count"), 1, 10000)
        rh = u.int_in(d.get("review_hours"), 0, 10000)
        ap = u.int_in(d.get("approved"), 0, 1)
        if sc is None or rc is None or rh is None or ap is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "spec_count": sc, "requirement_count": rc, "review_hours": rh, "approved": ap, "coverage_bps": u.div_he(rc * 10000, sc * 100 + rh + 1)}

    def fn_render_t4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        ec = u.int_in(d.get("endpoint_count"), 1, 1000)
        tc = u.int_in(d.get("transaction_count"), 1, 1000000)
        bc = u.int_in(d.get("bug_count"), 0, 100000)
        th = u.int_in(d.get("test_hours"), 0, 100000)
        if ec is None or tc is None or bc is None or th is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "endpoint_count": ec, "transaction_count": tc, "bug_count": bc, "test_hours": th, "defect_bps": u.div_he(bc * 10000, tc), "throughput": u.div_he(tc, ec + th + 1)}

    def fn_render_t5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        st = u.int_in(d.get("store_count"), 1, 1000)
        pop = u.int_in(d.get("population"), 0, 1000000000)
        exp = u.int_in(d.get("expenditure_cents"), 0, 1000000000000)
        comp = u.int_in(d.get("competitor_count"), 0, 10000)
        if st is None or pop is None or exp is None or comp is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "store_count": st, "population": pop, "expenditure_cents": exp, "competitor_count": comp, "potential_bps": u.div_he(pop * 10000, (st + comp + 1) * (1 + exp // 100000)), "population_per_store": u.div_he(pop, st)}

    RENDER_FNS = {
        "onet-16176-identify-methods-interfacing-web-application": fn_render_t1,
        "onet-16181-prepare-electronic-commerce-designs-prototypes": fn_render_t2,
        "onet-16183-identify-develop-commercial-technical-specificati": fn_render_t3,
        "onet-16184-develop-transactional-web-applications-web": fn_render_t4,
        "onet-17-assess-marketing-potential-new-existing": fn_render_t5,
    }
    return RENDER_FNS


def _init_b3():
    import datetime

    def fn_render_env(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["program_id"]); bc = u.int_in(d["budget_cents"], 0, 10**12)
        hs = u.int_in(d["households_served"], 1, 10**7); wd = u.int_in(d["waste_diverted_lbs"], 0, 10**9)
        a = u.parse_date(d["as_of"]); b = u.parse_date(d["deadline"])
        if None in (pid, bc, hs, wd, a, b) or b < a: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": pid,
                "cost_per_household_cents": u.div_he(bc, hs),
                "diversion_per_household_lbs": u.div_he(wd, hs),
                "days_to_deadline": (b - a).days}

    def fn_render_sus(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["program_id"]); cc = u.int_in(d["cost_cents"], 0, 10**12)
        ek = u.int_in(d["energy_saved_kwh"], 1, 10**9); cg = u.int_in(d["co2_avoided_grams"], 0, 10**12)
        sd = u.parse_date(d["start_date"]); ad = u.parse_date(d["as_of"])
        if None in (pid, cc, ek, cg, sd, ad) or ad < sd: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": pid,
                "cost_per_kwh_cents": u.div_he(cc, ek),
                "co2_per_kwh_grams": u.div_he(cg, ek),
                "days_elapsed": (ad - sd).days}

    def fn_render_pref(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        sid = u.str_id(d["segment_id"]); tc = u.int_in(d["total_customers"], 1, 10**8)
        pa = u.int_in(d["pref_a"], 0, 10**8); pb = u.int_in(d["pref_b"], 0, 10**8); pc = u.int_in(d["pref_c"], 0, 10**8)
        if None in (sid, tc, pa, pb, pc) or pa + pb + pc != tc: return u.inv(tid, "bad_input")
        sa = u.div_he(pa * 10000, tc); sb = u.div_he(pb * 10000, tc); sc = u.div_he(pc * 10000, tc)
        if pa >= pb and pa >= pc: idx, top = 0, sa
        elif pb >= pc: idx, top = 1, sb
        else: idx, top = 2, sc
        return {"task_id": tid, "status": "valid", "segment_id": sid,
                "share_a_bps": sa, "share_b_bps": sb, "share_c_bps": sc,
                "top_preference_index": idx, "top_share_bps": top}

    def fn_render_edu(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["program_id"]); sp = u.int_in(d["sessions_planned"], 1, 10**6)
        at = u.int_in(d["attendees_total"], 1, 10**8); bc = u.int_in(d["budget_cents"], 0, 10**12)
        sd = u.parse_date(d["start_date"]); ed = u.parse_date(d["end_date"])
        if None in (pid, sp, at, bc, sd, ed) or ed < sd: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": pid,
                "avg_attendees_per_session": u.div_he(at, sp),
                "cost_per_attendee_cents": u.div_he(bc, at),
                "duration_days": (ed - sd).days}

    def fn_render_kpi(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        cid = u.str_id(d["campaign_id"]); im = u.int_in(d["impressions"], 1, 10**12)
        cl = u.int_in(d["clicks"], 1, 10**12); cv = u.int_in(d["conversions"], 1, 10**12)
        sp = u.int_in(d["spend_cents"], 1, 10**12); rv = u.int_in(d["revenue_cents"], 0, 10**12)
        if None in (cid, im, cl, cv, sp, rv): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "campaign_id": cid,
                "ctr_bps": u.div_he(cl * 10000, im),
                "cvr_bps": u.div_he(cv * 10000, cl),
                "cpa_cents": u.div_he(sp, cv),
                "roas_bps": u.div_he(rv * 10000, sp)}

    RENDER_FNS = {
        "onet-19520-develop-implement-environmental-protection-progra": fn_render_env,
        "onet-19525-develop-implement-programs-improve-sustainability": fn_render_sus,
        "onet-2-monitor-customer-preferences-focus-sales": fn_render_pref,
        "onet-20137-develop-coordinate-educational-programs-residents": fn_render_edu,
        "onet-20326-identify-key-performance-indicators-kpis": fn_render_kpi,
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
