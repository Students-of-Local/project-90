#!/usr/bin/env python3
"""Clean-room independent verifier for onet-5228-review-interpret-government-codes-develop."""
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
  "onet-5228-review-interpret-government-codes-develop": "onet-5228-review-interpret-government-codes-develop",
  "onet-5234-scope-educational-program-offerings-prepare": "onet-5234-scope-educational-program-offerings-prepare",
  "onet-5245-course-schedules-coordinate-teaching-assignments": "onet-5245-course-schedules-coordinate-teaching-assignments",
  "onet-5255-review-registration-statistics-consult-faculty": "onet-5255-review-registration-statistics-consult-faculty",
  "onet-5264-prepare-employee-schedules": "onet-5264-prepare-employee-schedules",
  "onet-7204-develop-client-relationships-communicate-clients": "onet-7204-develop-client-relationships-communicate-clients",
  "onet-7207-design-coordinate-successive-phases-problem": "onet-7207-design-coordinate-successive-phases-problem",
  "onet-7208-review-project-prepare-review-research": "onet-7208-review-project-prepare-review-research",
  "onet-7260-prepare-emergency-situation-status-reports": "onet-7260-prepare-emergency-situation-status-reports",
  "onet-7272-apply-federal-funding-emergency-management": "onet-7272-apply-federal-funding-emergency-management",
  "onet-7277-analyze-data-gathered-develop-solutions": "onet-7277-analyze-data-gathered-develop-solutions",
  "onet-7282-document-findings-study-prepare-recommendations": "onet-7282-document-findings-study-prepare-recommendations",
  "onet-7284-design-evaluate-recommend-approve-changes": "onet-7284-design-evaluate-recommend-approve-changes",
  "onet-79-monitor-competitors-sales-following-advertisements": "onet-79-monitor-competitors-sales-following-advertisements",
  "onet-8048-prepare-film-inspection-reports-attendance": "onet-8048-prepare-film-inspection-reports-attendance",
  "onet-8830-review-reports-submitted-staff-members": "onet-8830-review-reports-submitted-staff-members",
  "onet-8835-establish-departmental-responsibilities-coordinate": "onet-8835-establish-departmental-responsibilities-coordinate",
  "onet-945-develop-implement-product-marketing-strategies": "onet-945-develop-implement-product-marketing-strategies",
  "onet-950-develop-pricing-strategies-balancing-firm": "onet-950-develop-pricing-strategies-balancing-firm",
  "onet-971-develop-computer-resources-providing-data": "onet-971-develop-computer-resources-providing-data"
}
REQ_FIELDS = {
  "onet-5228-review-interpret-government-codes-develop": [
    "facility_id",
    "code_edition_year",
    "inspection_count",
    "violations_found",
    "corrective_actions",
    "staff_count",
    "training_hours"
  ],
  "onet-5234-scope-educational-program-offerings-prepare": [
    "program_id",
    "offering_count",
    "min_enrollment",
    "enrollment_cap",
    "tuition_cents",
    "projected_students"
  ],
  "onet-5245-course-schedules-coordinate-teaching-assignments": [
    "course_id",
    "section_count",
    "teaching_load",
    "faculty_count",
    "room_count",
    "weeks"
  ],
  "onet-5255-review-registration-statistics-consult-faculty": [
    "term_id",
    "registrations",
    "capacity",
    "faculty_official_count",
    "policy_id"
  ],
  "onet-5264-prepare-employee-schedules": [
    "schedule_id",
    "employee_count",
    "shift_count",
    "hours_per_shift",
    "max_hours_per_employee",
    "required_hours"
  ],
  "onet-7204-develop-client-relationships-communicate-clients": [
    "client_id",
    "contact_hours",
    "proposal_count",
    "research_score"
  ],
  "onet-7207-design-coordinate-successive-phases-problem": [
    "phase_id",
    "phase_count",
    "test_hours",
    "risk_score"
  ],
  "onet-7208-review-project-prepare-review-research": [
    "project_id",
    "review_hours",
    "report_count",
    "quality_score"
  ],
  "onet-7260-prepare-emergency-situation-status-reports": [
    "report_id",
    "response_hours",
    "recovery_cost_cents",
    "needs_count"
  ],
  "onet-7272-apply-federal-funding-emergency-management": [
    "application_id",
    "eligible_cost_cents",
    "match_bps",
    "approved"
  ],
  "onet-7277-analyze-data-gathered-develop-solutions": [
    "study_id",
    "observations",
    "baseline_cents",
    "proposed_cents",
    "alternatives",
    "threshold_bps"
  ],
  "onet-7282-document-findings-study-prepare-recommendations": [
    "report_id",
    "findings_count",
    "pages",
    "review_days",
    "priority",
    "implementation_cost_cents",
    "budget_cents"
  ],
  "onet-7284-design-evaluate-recommend-approve-changes": [
    "change_id",
    "forms_changed",
    "reports_changed",
    "review_hours",
    "approvers",
    "approved_count",
    "implementation_days"
  ],
  "onet-79-monitor-competitors-sales-following-advertisements": [
    "ad_id",
    "competitor_count",
    "ads_observed",
    "sales_index",
    "baseline_index",
    "period_days"
  ],
  "onet-8048-prepare-film-inspection-reports-attendance": [
    "report_id",
    "reels_inspected",
    "defects_found",
    "attendee_count",
    "capacity",
    "log_entries"
  ],
  "onet-8830-review-reports-submitted-staff-members": [
    "report_id",
    "staff_id",
    "pages",
    "errors",
    "recommendation"
  ],
  "onet-8835-establish-departmental-responsibilities-coordinate": [
    "dept_id",
    "site_id",
    "duties",
    "headcount",
    "budget_cents",
    "coordination_hours"
  ],
  "onet-945-develop-implement-product-marketing-strategies": [
    "campaign_id",
    "channel",
    "impressions",
    "conversions",
    "spend_cents",
    "revenue_cents"
  ],
  "onet-950-develop-pricing-strategies-balancing-firm": [
    "product_id",
    "price_cents",
    "cost_cents",
    "target_margin_bps",
    "demand_units"
  ],
  "onet-971-develop-computer-resources-providing-data": [
    "resource_id",
    "data_gb",
    "backup_gb",
    "security_bps",
    "uptime_bps",
    "audit_days"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-5228-review-interpret-government-codes-develop": [
    "code_edition_year",
    "corrective_actions",
    "facility_id",
    "inspection_count",
    "staff_count",
    "training_hours",
    "violations_found"
  ],
  "onet-5234-scope-educational-program-offerings-prepare": [
    "enrollment_cap",
    "min_enrollment",
    "offering_count",
    "program_id",
    "projected_students",
    "tuition_cents"
  ],
  "onet-5245-course-schedules-coordinate-teaching-assignments": [
    "course_id",
    "faculty_count",
    "room_count",
    "section_count",
    "teaching_load",
    "weeks"
  ],
  "onet-5255-review-registration-statistics-consult-faculty": [
    "capacity",
    "faculty_official_count",
    "policy_id",
    "registrations",
    "term_id"
  ],
  "onet-5264-prepare-employee-schedules": [
    "employee_count",
    "hours_per_shift",
    "max_hours_per_employee",
    "required_hours",
    "schedule_id",
    "shift_count"
  ],
  "onet-7204-develop-client-relationships-communicate-clients": [
    "client_id",
    "contact_hours",
    "proposal_count",
    "research_score"
  ],
  "onet-7207-design-coordinate-successive-phases-problem": [
    "phase_count",
    "phase_id",
    "risk_score",
    "test_hours"
  ],
  "onet-7208-review-project-prepare-review-research": [
    "project_id",
    "quality_score",
    "report_count",
    "review_hours"
  ],
  "onet-7260-prepare-emergency-situation-status-reports": [
    "needs_count",
    "recovery_cost_cents",
    "report_id",
    "response_hours"
  ],
  "onet-7272-apply-federal-funding-emergency-management": [
    "application_id",
    "approved",
    "eligible_cost_cents",
    "match_bps"
  ],
  "onet-7277-analyze-data-gathered-develop-solutions": [
    "alternatives",
    "baseline_cents",
    "observations",
    "proposed_cents",
    "study_id",
    "threshold_bps"
  ],
  "onet-7282-document-findings-study-prepare-recommendations": [
    "budget_cents",
    "findings_count",
    "implementation_cost_cents",
    "pages",
    "priority",
    "report_id",
    "review_days"
  ],
  "onet-7284-design-evaluate-recommend-approve-changes": [
    "approved_count",
    "approvers",
    "change_id",
    "forms_changed",
    "implementation_days",
    "reports_changed",
    "review_hours"
  ],
  "onet-79-monitor-competitors-sales-following-advertisements": [
    "ad_id",
    "ads_observed",
    "baseline_index",
    "competitor_count",
    "period_days",
    "sales_index"
  ],
  "onet-8048-prepare-film-inspection-reports-attendance": [
    "attendee_count",
    "capacity",
    "defects_found",
    "log_entries",
    "reels_inspected",
    "report_id"
  ],
  "onet-8830-review-reports-submitted-staff-members": [
    "errors",
    "pages",
    "recommendation",
    "report_id",
    "staff_id"
  ],
  "onet-8835-establish-departmental-responsibilities-coordinate": [
    "budget_cents",
    "coordination_hours",
    "dept_id",
    "duties",
    "headcount",
    "site_id"
  ],
  "onet-945-develop-implement-product-marketing-strategies": [
    "campaign_id",
    "channel",
    "conversions",
    "impressions",
    "revenue_cents",
    "spend_cents"
  ],
  "onet-950-develop-pricing-strategies-balancing-firm": [
    "cost_cents",
    "demand_units",
    "price_cents",
    "product_id",
    "target_margin_bps"
  ],
  "onet-971-develop-computer-resources-providing-data": [
    "audit_days",
    "backup_gb",
    "data_gb",
    "resource_id",
    "security_bps",
    "uptime_bps"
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
    def fn_check_gov(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        spec = (("facility_id", 0, 0, 0), ("code_edition_year", 1, 1990, 2100), ("inspection_count", 1, 1, 1000), ("violations_found", 1, 0, 100000), ("corrective_actions", 1, 0, 100000), ("staff_count", 1, 1, 100000), ("training_hours", 1, 0, 1000000))
        got = {}
        for nm, isint, lo, hi in spec:
            val = u.int_in(d[nm], lo, hi) if isint else u.str_id(d[nm])
            if val is None: return u.inv(tid, "bad_input")
            got[nm] = val
        v = got["violations_found"]; n = got["inspection_count"]
        vr = u.div_he(v * 10000, n * 10)
        if vr > 10000: vr = 10000
        if v == 0:
            cr = 10000
        else:
            cr = u.div_he(got["corrective_actions"] * 10000, v)
            if cr > 10000: cr = 10000
        score = u.div_he((10000 - vr) * 7 + cr * 3, 10)
        gap = got["staff_count"] * 4 - got["training_hours"]
        if gap < 0: gap = 0
        return {"task_id": tid, "status": "valid", "code_score_bps": score, "corrective_rate_bps": cr, "training_gap_hours": gap}

    def fn_check_edu(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        lacking = [f for f in REQ_FIELDS[tid] if f not in d]
        if lacking: return u.need(tid, lacking)
        pid = u.str_id(d["program_id"])
        oc = u.int_in(d["offering_count"], 1, 1000)
        me = u.int_in(d["min_enrollment"], 1, 10000)
        ec = u.int_in(d["enrollment_cap"], 1, 100000)
        tc = u.int_in(d["tuition_cents"], 0, 100000000)
        ps = u.int_in(d["projected_students"], 0, 1000000)
        if pid is None or None in (oc, me, ec, tc, ps): return u.inv(tid, "bad_input")
        if ec < me: return u.inv(tid, "bad_input")
        cap = oc * ec
        fill = u.div_he(ps * 10000, cap)
        if fill > 10000: fill = 10000
        viable = ps // me
        if viable > oc: viable = oc
        return {"task_id": tid, "status": "valid", "total_capacity": cap, "fill_rate_bps": fill, "tuition_revenue_cents": ps * tc, "viable_offerings": viable}

    def fn_check_course(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        cid = u.str_id(d["course_id"])
        sc = u.int_in(d["section_count"], 1, 1000)
        tl = u.int_in(d["teaching_load"], 1, 100)
        fc = u.int_in(d["faculty_count"], 1, 10000)
        rc = u.int_in(d["room_count"], 1, 10000)
        wk = u.int_in(d["weeks"], 1, 52)
        if cid is None or None in (sc, tl, fc, rc, wk): return u.inv(tid, "bad_input")
        req = -(-sc // tl)
        gap = req - fc
        if gap < 0: gap = 0
        slots = rc * wk * 5
        util = u.div_he(sc * 10000, slots)
        if util > 10000: util = 10000
        return {"task_id": tid, "status": "valid", "required_faculty": req, "faculty_gap": gap, "room_slots": slots, "utilization_bps": util}

    def fn_check_reg(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        term = u.str_id(d["term_id"])
        pol = u.str_id(d["policy_id"])
        reg = u.int_in(d["registrations"], 0, 1000000)
        cap = u.int_in(d["capacity"], 1, 1000000)
        foc = u.int_in(d["faculty_official_count"], 1, 10000)
        if term is None or pol is None or None in (reg, cap, foc): return u.inv(tid, "bad_input")
        rate = u.div_he(reg * 10000, cap)
        if rate > 10000: rate = 10000
        over = reg - cap
        if over < 0: over = 0
        return {"task_id": tid, "status": "valid", "registration_rate_bps": rate, "overflow_count": over, "policy_review_slots": foc * 2}

    def fn_check_emp(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        sid = u.str_id(d["schedule_id"])
        ec = u.int_in(d["employee_count"], 1, 100000)
        shc = u.int_in(d["shift_count"], 1, 100000)
        hps = u.int_in(d["hours_per_shift"], 1, 24)
        mx = u.int_in(d["max_hours_per_employee"], 1, 200)
        rq = u.int_in(d["required_hours"], 1, 10000000)
        if sid is None or None in (ec, shc, hps, mx, rq): return u.inv(tid, "bad_input")
        tot = shc * hps
        cap = ec * mx
        short = tot - cap
        if short < 0: short = 0
        cov = u.div_he(tot * 10000, rq)
        if cov > 10000: cov = 10000
        avg = u.div_he(tot, ec)
        return {"task_id": tid, "status": "valid", "total_shift_hours": tot, "capacity_hours": cap, "shortfall_hours": short, "coverage_bps": cov, "avg_hours_per_employee": avg}

    CHECK_FNS = {
        "onet-5228-review-interpret-government-codes-develop": fn_check_gov,
        "onet-5234-scope-educational-program-offerings-prepare": fn_check_edu,
        "onet-5245-course-schedules-coordinate-teaching-assignments": fn_check_course,
        "onet-5255-review-registration-statistics-consult-faculty": fn_check_reg,
        "onet-5264-prepare-employee-schedules": fn_check_emp,
    }
    return CHECK_FNS


def _init_b1():
    T1 = "onet-7204-develop-client-relationships-communicate-clients"

    T2 = "onet-7207-design-coordinate-successive-phases-problem"

    T3 = "onet-7208-review-project-prepare-review-research"

    T4 = "onet-7260-prepare-emergency-situation-status-reports"

    T5 = "onet-7272-apply-federal-funding-emergency-management"

    def fn_check_client(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = []
        for f in req:
            if f not in d: absent.append(f)
        if absent: return u.need(tid, absent)
        allowed = ALLOWED_FIELDS[tid]
        for k in tuple(d.keys()):
            if k not in allowed: return u.inv(tid, "bad_input")
        specs = (("client_id", None, None), ("contact_hours", 0, 10000), ("proposal_count", 0, 1000), ("research_score", 0, 100))
        vals = []
        for f, lo, hi in specs:
            v = d[f]
            vals.append(u.str_id(v) if f == "client_id" else u.int_in(v, lo, hi))
        if any(x is None for x in vals): return u.inv(tid, "bad_input")
        cid, ch, pc, rs = vals
        denom = ch + pc + rs
        if denom == 0: denom = 1
        bps = u.div_he((ch * 10 + pc * 25 + rs * 5) * 10000, denom)
        days = u.div_he(ch * 2 + pc * 3 + rs, 10)
        return {"task_id": tid, "status": "valid", "engagement_bps": bps, "followup_days": days}

    def fn_check_phase(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = []
        for f in req:
            if f not in d: absent.append(f)
        if absent: return u.need(tid, absent)
        allowed = ALLOWED_FIELDS[tid]
        for k in tuple(d.keys()):
            if k not in allowed: return u.inv(tid, "bad_input")
        specs = (("phase_id", None, None), ("phase_count", 1, 100), ("test_hours", 0, 10000), ("risk_score", 0, 100))
        vals = []
        for f, lo, hi in specs:
            v = d[f]
            vals.append(u.str_id(v) if f == "phase_id" else u.int_in(v, lo, hi))
        if any(x is None for x in vals): return u.inv(tid, "bad_input")
        pid, pc, th, rs = vals
        denom = pc + th + rs
        if denom == 0: denom = 1
        bps = u.div_he((pc * 100 + th * 10 + rs * 5) * 10000, denom)
        days = u.div_he(pc * 7 + th + rs * 2, 10)
        return {"task_id": tid, "status": "valid", "phase_bps": bps, "schedule_days": days}

    def fn_check_review(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = []
        for f in req:
            if f not in d: absent.append(f)
        if absent: return u.need(tid, absent)
        allowed = ALLOWED_FIELDS[tid]
        for k in tuple(d.keys()):
            if k not in allowed: return u.inv(tid, "bad_input")
        specs = (("project_id", None, None), ("review_hours", 0, 10000), ("report_count", 0, 1000), ("quality_score", 0, 100))
        vals = []
        for f, lo, hi in specs:
            v = d[f]
            vals.append(u.str_id(v) if f == "project_id" else u.int_in(v, lo, hi))
        if any(x is None for x in vals): return u.inv(tid, "bad_input")
        jid, rh, rc, qs = vals
        denom = rh + rc + qs
        if denom == 0: denom = 1
        bps = u.div_he((rh * 20 + rc * 100 + qs * 50) * 10000, denom)
        days = u.div_he(rh + rc * 4 + qs, 10)
        return {"task_id": tid, "status": "valid", "review_bps": bps, "report_days": days}

    def fn_check_situation(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = []
        for f in req:
            if f not in d: absent.append(f)
        if absent: return u.need(tid, absent)
        allowed = ALLOWED_FIELDS[tid]
        for k in tuple(d.keys()):
            if k not in allowed: return u.inv(tid, "bad_input")
        specs = (("report_id", None, None), ("response_hours", 0, 10000), ("recovery_cost_cents", 0, 10**12), ("needs_count", 0, 10000))
        vals = []
        for f, lo, hi in specs:
            v = d[f]
            vals.append(u.str_id(v) if f == "report_id" else u.int_in(v, lo, hi))
        if any(x is None for x in vals): return u.inv(tid, "bad_input")
        rid, rh, rc, nct = vals
        total = rc + rh * 2500 + nct * 1000
        bps = u.div_he(total * 10000, rc + 1)
        days = u.div_he(rh + nct * 2, 10)
        return {"task_id": tid, "status": "valid", "situation_bps": bps, "response_days": days}

    def fn_check_funding(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = []
        for f in req:
            if f not in d: absent.append(f)
        if absent: return u.need(tid, absent)
        allowed = ALLOWED_FIELDS[tid]
        for k in tuple(d.keys()):
            if k not in allowed: return u.inv(tid, "bad_input")
        specs = (("application_id", None, None), ("eligible_cost_cents", 0, 10**12), ("match_bps", 0, 10000), ("approved", 0, 1))
        vals = []
        for f, lo, hi in specs:
            v = d[f]
            vals.append(u.str_id(v) if f == "application_id" else u.int_in(v, lo, hi))
        if any(x is None for x in vals): return u.inv(tid, "bad_input")
        aid, ec, mb, ap = vals
        match = u.div_he(ec * mb, 10000)
        award = match if ap == 1 else 0
        return {"task_id": tid, "status": "valid", "match_cents": match, "award_cents": award}

    CHECK_FNS = {T1: fn_check_client, T2: fn_check_phase, T3: fn_check_review, T4: fn_check_situation, T5: fn_check_funding}
    return CHECK_FNS


def _init_b2():
    def fn_check_analyze(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("study_id", 0, 0), ("observations", 1, 100000), ("baseline_cents", 1, 10**12), ("proposed_cents", 0, 10**12), ("alternatives", 1, 20), ("threshold_bps", 0, 10000))
        got = {}; gaps = []
        for key, lo, hi in spec:
            if key not in d or d[key] is None: gaps.append(key); continue
            got[key] = u.str_id(d[key]) if key == "study_id" else u.int_in(d[key], lo, hi)
        if gaps: return u.need(tid, gaps)
        if any(v is None for v in got.values()): return u.inv(tid, "bad_input")
        if got["proposed_cents"] > got["baseline_cents"]: return u.inv(tid, "bad_input")
        diff = got["baseline_cents"] - got["proposed_cents"]
        rate = u.div_he(diff * 10000, got["baseline_cents"])
        return {"task_id": tid, "status": "valid", "study_id": got["study_id"], "observations": got["observations"], "baseline_cents": got["baseline_cents"], "proposed_cents": got["proposed_cents"], "alternatives": got["alternatives"], "threshold_bps": got["threshold_bps"], "savings_cents": diff, "savings_bps": rate, "meets_threshold": rate >= got["threshold_bps"]}

    def fn_check_document(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("report_id", 0, 0), ("findings_count", 1, 10000), ("pages", 1, 10000), ("review_days", 1, 365), ("priority", 1, 5), ("implementation_cost_cents", 0, 10**12), ("budget_cents", 1, 10**12))
        got = {}; gaps = []
        for key, lo, hi in spec:
            if key not in d or d[key] is None: gaps.append(key); continue
            got[key] = u.str_id(d[key]) if key == "report_id" else u.int_in(d[key], lo, hi)
        if gaps: return u.need(tid, gaps)
        if any(v is None for v in got.values()): return u.inv(tid, "bad_input")
        fpp = u.div_he(got["findings_count"] * 10000, got["pages"])
        util = u.div_he(got["implementation_cost_cents"] * 10000, got["budget_cents"])
        return {"task_id": tid, "status": "valid", "report_id": got["report_id"], "findings_count": got["findings_count"], "pages": got["pages"], "review_days": got["review_days"], "priority": got["priority"], "implementation_cost_cents": got["implementation_cost_cents"], "budget_cents": got["budget_cents"], "findings_per_page_bps": fpp, "budget_utilization_bps": util, "within_budget": got["implementation_cost_cents"] <= got["budget_cents"]}

    def fn_check_design(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("change_id", 0, 0), ("forms_changed", 0, 1000), ("reports_changed", 0, 1000), ("review_hours", 0, 10000), ("approvers", 1, 20), ("approved_count", 0, 20), ("implementation_days", 1, 365))
        got = {}; gaps = []
        for key, lo, hi in spec:
            if key not in d or d[key] is None: gaps.append(key); continue
            got[key] = u.str_id(d[key]) if key == "change_id" else u.int_in(d[key], lo, hi)
        if gaps: return u.need(tid, gaps)
        if any(v is None for v in got.values()): return u.inv(tid, "bad_input")
        total = got["forms_changed"] + got["reports_changed"]
        if total < 1 or got["approved_count"] > got["approvers"]: return u.inv(tid, "bad_input")
        abps = u.div_he(got["approved_count"] * 10000, got["approvers"])
        rpc = u.div_he(got["review_hours"] * 10000, total)
        return {"task_id": tid, "status": "valid", "change_id": got["change_id"], "forms_changed": got["forms_changed"], "reports_changed": got["reports_changed"], "review_hours": got["review_hours"], "approvers": got["approvers"], "approved_count": got["approved_count"], "implementation_days": got["implementation_days"], "total_changes": total, "approval_bps": abps, "review_per_change_bps": rpc, "approved": got["approved_count"] * 2 >= got["approvers"]}

    def fn_check_monitor(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("ad_id", 0, 0), ("competitor_count", 1, 100), ("ads_observed", 1, 10000), ("sales_index", 0, 10**9), ("baseline_index", 1, 10**9), ("period_days", 1, 3650))
        got = {}; gaps = []
        for key, lo, hi in spec:
            if key not in d or d[key] is None: gaps.append(key); continue
            got[key] = u.str_id(d[key]) if key == "ad_id" else u.int_in(d[key], lo, hi)
        if gaps: return u.need(tid, gaps)
        if any(v is None for v in got.values()): return u.inv(tid, "bad_input")
        apc = u.div_he(got["ads_observed"] * 10000, got["competitor_count"])
        delta = u.div_he((got["sales_index"] - got["baseline_index"]) * 10000, got["baseline_index"])
        apd = u.div_he(got["ads_observed"] * 10000, got["period_days"])
        return {"task_id": tid, "status": "valid", "ad_id": got["ad_id"], "competitor_count": got["competitor_count"], "ads_observed": got["ads_observed"], "sales_index": got["sales_index"], "baseline_index": got["baseline_index"], "period_days": got["period_days"], "ads_per_competitor_bps": apc, "index_delta_bps": delta, "ads_per_day_bps": apd}

    def fn_check_film(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("report_id", 0, 0), ("reels_inspected", 1, 100000), ("defects_found", 0, 100000), ("attendee_count", 0, 100000), ("capacity", 1, 100000), ("log_entries", 0, 100000))
        got = {}; gaps = []
        for key, lo, hi in spec:
            if key not in d or d[key] is None: gaps.append(key); continue
            got[key] = u.str_id(d[key]) if key == "report_id" else u.int_in(d[key], lo, hi)
        if gaps: return u.need(tid, gaps)
        if any(v is None for v in got.values()): return u.inv(tid, "bad_input")
        if got["defects_found"] > got["reels_inspected"] or got["attendee_count"] > got["capacity"]: return u.inv(tid, "bad_input")
        dr = u.div_he(got["defects_found"] * 10000, got["reels_inspected"])
        au = u.div_he(got["attendee_count"] * 10000, got["capacity"])
        lc = u.div_he(got["log_entries"] * 10000, got["reels_inspected"])
        return {"task_id": tid, "status": "valid", "report_id": got["report_id"], "reels_inspected": got["reels_inspected"], "defects_found": got["defects_found"], "attendee_count": got["attendee_count"], "capacity": got["capacity"], "log_entries": got["log_entries"], "defect_rate_bps": dr, "attendee_utilization_bps": au, "log_coverage_bps": lc, "compliant": True}

    CHECK_FNS = {
        "onet-7277-analyze-data-gathered-develop-solutions": fn_check_analyze,
        "onet-7282-document-findings-study-prepare-recommendations": fn_check_document,
        "onet-7284-design-evaluate-recommend-approve-changes": fn_check_design,
        "onet-79-monitor-competitors-sales-following-advertisements": fn_check_monitor,
        "onet-8048-prepare-film-inspection-reports-attendance": fn_check_film,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_8830(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        for f in d:
            if f not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        a = u.str_id(d["report_id"]); b = u.str_id(d["staff_id"])
        p = u.int_in(d["pages"], 1, 1000); e = u.int_in(d["errors"], 0, 1000)
        r = u.str_id(d["recommendation"])
        if a is None or b is None or p is None or e is None or r is None: return u.inv(tid, "bad_input")
        if e > p: return u.inv(tid, "bad_input")
        if r != "approve" and r != "changes": return u.inv(tid, "bad_input")
        rate = u.div_he(e * 10000, p)
        dec = 0
        if r == "approve" and rate <= 500: dec = 1
        return {"task_id": tid, "status": "valid", "error_rate_bps": rate, "quality_score_bps": 10000 - rate, "decision_code": dec}

    def fn_check_8835(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        for f in d:
            if f not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        spec = (("dept_id", "s", 0, 0), ("site_id", "s", 0, 0), ("duties", "i", 1, 100), ("headcount", "i", 1, 100000), ("budget_cents", "i", 0, 10**12), ("coordination_hours", "i", 0, 10000))
        got = {}
        for name, kind, lo, hi in spec:
            got[name] = u.str_id(d[name]) if kind == "s" else u.int_in(d[name], lo, hi)
            if got[name] is None: return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["cost_per_head_cents"] = u.div_he(got["budget_cents"], got["headcount"])
        out["coordination_per_duty_bps"] = u.div_he(got["coordination_hours"] * 10000, got["duties"])
        out["budget_per_duty_cents"] = u.div_he(got["budget_cents"], got["duties"])
        return out

    def fn_check_945(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        for f in d:
            if f not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        cid = u.str_id(d["campaign_id"]); ch = u.str_id(d["channel"])
        imp = u.int_in(d["impressions"], 1, 10**9); conv = u.int_in(d["conversions"], 0, 10**9)
        spend = u.int_in(d["spend_cents"], 0, 10**12); rev = u.int_in(d["revenue_cents"], 0, 10**12)
        if cid is None or ch is None or imp is None or conv is None or spend is None or rev is None: return u.inv(tid, "bad_input")
        if conv > imp: return u.inv(tid, "bad_input")
        if ch not in ("search", "social", "email", "display"): return u.inv(tid, "bad_input")
        ctr = u.div_he(conv * 10000, imp)
        cpa = 0
        if conv > 0: cpa = u.div_he(spend, conv)
        roas = 0
        if spend > 0: roas = u.div_he(rev * 10000, spend)
        return {"task_id": tid, "status": "valid", "ctr_bps": ctr, "cpa_cents": cpa, "roas_bps": roas}

    def fn_check_950(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        for f in d:
            if f not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        pid = u.str_id(d["product_id"]); price = u.int_in(d["price_cents"], 1, 10**9)
        cost = u.int_in(d["cost_cents"], 0, 10**9); tgt = u.int_in(d["target_margin_bps"], 0, 10000)
        dem = u.int_in(d["demand_units"], 0, 10**9)
        if pid is None or price is None or cost is None or tgt is None or dem is None: return u.inv(tid, "bad_input")
        unit_profit = price - cost
        margin = u.div_he(unit_profit * 10000, price)
        out = {"task_id": tid, "status": "valid"}
        out["margin_bps"] = margin
        out["margin_gap_bps"] = margin - tgt
        out["revenue_cents"] = price * dem
        out["profit_cents"] = unit_profit * dem
        return out

    def fn_check_971(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        for f in d:
            if f not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        rid = u.str_id(d["resource_id"]); gb = u.int_in(d["data_gb"], 1, 10**9)
        bk = u.int_in(d["backup_gb"], 0, 10**9); sec = u.int_in(d["security_bps"], 0, 10000)
        up = u.int_in(d["uptime_bps"], 0, 10000); days = u.int_in(d["audit_days"], 0, 3650)
        if rid is None or gb is None or bk is None or sec is None or up is None or days is None: return u.inv(tid, "bad_input")
        if bk > gb: return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["backup_ratio_bps"] = u.div_he(bk * 10000, gb)
        out["risk_score_bps"] = 10000 - sec
        out["composite_score_bps"] = u.div_he(sec * up, 10000)
        out["audit_interval_days"] = days
        return out

    CHECK_FNS = {
        "onet-8830-review-reports-submitted-staff-members": fn_check_8830,
        "onet-8835-establish-departmental-responsibilities-coordinate": fn_check_8835,
        "onet-945-develop-implement-product-marketing-strategies": fn_check_945,
        "onet-950-develop-pricing-strategies-balancing-firm": fn_check_950,
        "onet-971-develop-computer-resources-providing-data": fn_check_971,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Review and interpret government codes, and develop programs to ensure adherence to codes and facility safety": "onet-5228-review-interpret-government-codes-develop",
  "Determine the scope of educational program offerings": "onet-5234-scope-educational-program-offerings-prepare",
  "Determine course schedules": "onet-5245-course-schedules-coordinate-teaching-assignments",
  "Review registration statistics, and consult with faculty officials to develop registration policies": "onet-5255-review-registration-statistics-consult-faculty",
  "Prepare employee work schedules": "onet-5264-prepare-employee-schedules",
  "Develop client relationships and communicate with clients to explain proposals, present research findings": "onet-7204-develop-client-relationships-communicate-clients",
  "Design or coordinate successive phases of problem analysis, solution proposals, or testing": "onet-7207-design-coordinate-successive-phases-problem",
  "Review project activities and prepare and review research, testing, or operational reports": "onet-7208-review-project-prepare-review-research",
  "Prepare emergency situation status reports that describe response and recovery efforts, needs": "onet-7260-prepare-emergency-situation-status-reports",
  "Apply for federal funding for emergency-management-related needs": "onet-7272-apply-federal-funding-emergency-management",
  "Analyze data gathered and develop solutions or alternative methods of proceeding": "onet-7277-analyze-data-gathered-develop-solutions",
  "Document findings of study and prepare recommendations for implementation of new systems, procedures": "onet-7282-document-findings-study-prepare-recommendations",
  "Design, evaluate, recommend, and approve changes of forms and reports": "onet-7284-design-evaluate-recommend-approve-changes",
  "Monitor competitors' sales activities by following their advertisements in newspapers or other media": "onet-79-monitor-competitors-sales-following-advertisements",
  "Prepare film inspection reports, attendance sheets, and log books": "onet-8048-prepare-film-inspection-reports-attendance",
  "Review reports submitted by staff members to recommend approval or to suggest changes": "onet-8830-review-reports-submitted-staff-members",
  "Establish departmental responsibilities and coordinate functions among departments and sites": "onet-8835-establish-departmental-responsibilities-coordinate",
  "Develop or implement product-marketing strategies, including advertising campaigns or sales promotions": "onet-945-develop-implement-product-marketing-strategies",
  "Develop pricing strategies, balancing firm objectives and customer satisfaction": "onet-950-develop-pricing-strategies-balancing-firm",
  "Develop computer information resources, providing for data security and control, strategic computing": "onet-971-develop-computer-resources-providing-data"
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
