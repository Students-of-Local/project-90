#!/usr/bin/env python3
"""Deterministic renderer for onet-5228-review-interpret-government-codes-develop."""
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
    def fn_render_gov(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        fid = u.str_id(d["facility_id"])
        yr = u.int_in(d["code_edition_year"], 1990, 2100)
        ic = u.int_in(d["inspection_count"], 1, 1000)
        vf = u.int_in(d["violations_found"], 0, 100000)
        ca = u.int_in(d["corrective_actions"], 0, 100000)
        sc = u.int_in(d["staff_count"], 1, 100000)
        th = u.int_in(d["training_hours"], 0, 1000000)
        if None in (fid, yr, ic, vf, ca, sc, th): return u.inv(tid, "bad_input")
        vr = min(10000, u.div_he(vf * 10000, ic * 10))
        cr = 10000 if vf == 0 else min(10000, u.div_he(ca * 10000, vf))
        score = u.div_he((10000 - vr) * 7 + cr * 3, 10)
        gap = max(0, sc * 4 - th)
        return {"task_id": tid, "status": "valid", "code_score_bps": score, "corrective_rate_bps": cr, "training_gap_hours": gap}

    def fn_render_edu(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["program_id"])
        oc = u.int_in(d["offering_count"], 1, 1000)
        me = u.int_in(d["min_enrollment"], 1, 10000)
        ec = u.int_in(d["enrollment_cap"], 1, 100000)
        tc = u.int_in(d["tuition_cents"], 0, 100000000)
        ps = u.int_in(d["projected_students"], 0, 1000000)
        if None in (pid, oc, me, ec, tc, ps): return u.inv(tid, "bad_input")
        if me > ec: return u.inv(tid, "bad_input")
        cap = oc * ec
        fill = min(10000, u.div_he(ps * 10000, cap))
        viable = min(oc, ps // me)
        return {"task_id": tid, "status": "valid", "total_capacity": cap, "fill_rate_bps": fill, "tuition_revenue_cents": ps * tc, "viable_offerings": viable}

    def fn_render_course(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        cid = u.str_id(d["course_id"])
        sc = u.int_in(d["section_count"], 1, 1000)
        tl = u.int_in(d["teaching_load"], 1, 100)
        fc = u.int_in(d["faculty_count"], 1, 10000)
        rc = u.int_in(d["room_count"], 1, 10000)
        wk = u.int_in(d["weeks"], 1, 52)
        if None in (cid, sc, tl, fc, rc, wk): return u.inv(tid, "bad_input")
        req = (sc + tl - 1) // tl
        gap = max(0, req - fc)
        slots = rc * wk * 5
        util = min(10000, u.div_he(sc * 10000, slots))
        return {"task_id": tid, "status": "valid", "required_faculty": req, "faculty_gap": gap, "room_slots": slots, "utilization_bps": util}

    def fn_render_reg(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        term = u.str_id(d["term_id"])
        reg = u.int_in(d["registrations"], 0, 1000000)
        cap = u.int_in(d["capacity"], 1, 1000000)
        foc = u.int_in(d["faculty_official_count"], 1, 10000)
        pol = u.str_id(d["policy_id"])
        if None in (term, reg, cap, foc, pol): return u.inv(tid, "bad_input")
        rate = min(10000, u.div_he(reg * 10000, cap))
        over = max(0, reg - cap)
        return {"task_id": tid, "status": "valid", "registration_rate_bps": rate, "overflow_count": over, "policy_review_slots": foc * 2}

    def fn_render_emp(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        sid = u.str_id(d["schedule_id"])
        ec = u.int_in(d["employee_count"], 1, 100000)
        shc = u.int_in(d["shift_count"], 1, 100000)
        hps = u.int_in(d["hours_per_shift"], 1, 24)
        mx = u.int_in(d["max_hours_per_employee"], 1, 200)
        rq = u.int_in(d["required_hours"], 1, 10000000)
        if None in (sid, ec, shc, hps, mx, rq): return u.inv(tid, "bad_input")
        tot = shc * hps
        cap = ec * mx
        short = max(0, tot - cap)
        cov = min(10000, u.div_he(tot * 10000, rq))
        avg = u.div_he(tot, ec)
        return {"task_id": tid, "status": "valid", "total_shift_hours": tot, "capacity_hours": cap, "shortfall_hours": short, "coverage_bps": cov, "avg_hours_per_employee": avg}

    RENDER_FNS = {
        "onet-5228-review-interpret-government-codes-develop": fn_render_gov,
        "onet-5234-scope-educational-program-offerings-prepare": fn_render_edu,
        "onet-5245-course-schedules-coordinate-teaching-assignments": fn_render_course,
        "onet-5255-review-registration-statistics-consult-faculty": fn_render_reg,
        "onet-5264-prepare-employee-schedules": fn_render_emp,
    }
    return RENDER_FNS


def _init_b1():
    T1 = "onet-7204-develop-client-relationships-communicate-clients"

    T2 = "onet-7207-design-coordinate-successive-phases-problem"

    T3 = "onet-7208-review-project-prepare-review-research"

    T4 = "onet-7260-prepare-emergency-situation-status-reports"

    T5 = "onet-7272-apply-federal-funding-emergency-management"

    def fn_render_client(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        cid = u.str_id(d["client_id"]); ch = u.int_in(d["contact_hours"], 0, 10000)
        pc = u.int_in(d["proposal_count"], 0, 1000); rs = u.int_in(d["research_score"], 0, 100)
        if cid is None or ch is None or pc is None or rs is None: return u.inv(tid, "bad_input")
        den = ch + pc + rs
        if den == 0: den = 1
        bps = u.div_he((ch * 10 + pc * 25 + rs * 5) * 10000, den)
        days = u.div_he(ch * 2 + pc * 3 + rs, 10)
        return {"task_id": tid, "status": "valid", "engagement_bps": bps, "followup_days": days}

    def fn_render_phase(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        pid = u.str_id(d["phase_id"]); pc = u.int_in(d["phase_count"], 1, 100)
        th = u.int_in(d["test_hours"], 0, 10000); rs = u.int_in(d["risk_score"], 0, 100)
        if pid is None or pc is None or th is None or rs is None: return u.inv(tid, "bad_input")
        den = pc + th + rs
        if den == 0: den = 1
        bps = u.div_he((pc * 100 + th * 10 + rs * 5) * 10000, den)
        days = u.div_he(pc * 7 + th + rs * 2, 10)
        return {"task_id": tid, "status": "valid", "phase_bps": bps, "schedule_days": days}

    def fn_render_review(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        jid = u.str_id(d["project_id"]); rh = u.int_in(d["review_hours"], 0, 10000)
        rc = u.int_in(d["report_count"], 0, 1000); qs = u.int_in(d["quality_score"], 0, 100)
        if jid is None or rh is None or rc is None or qs is None: return u.inv(tid, "bad_input")
        den = rh + rc + qs
        if den == 0: den = 1
        bps = u.div_he((rh * 20 + rc * 100 + qs * 50) * 10000, den)
        days = u.div_he(rh + rc * 4 + qs, 10)
        return {"task_id": tid, "status": "valid", "review_bps": bps, "report_days": days}

    def fn_render_situation(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        rid = u.str_id(d["report_id"]); rh = u.int_in(d["response_hours"], 0, 10000)
        rc = u.int_in(d["recovery_cost_cents"], 0, 10**12); nct = u.int_in(d["needs_count"], 0, 10000)
        if rid is None or rh is None or rc is None or nct is None: return u.inv(tid, "bad_input")
        total = rc + rh * 2500 + nct * 1000
        bps = u.div_he(total * 10000, rc + 1)
        days = u.div_he(rh + nct * 2, 10)
        return {"task_id": tid, "status": "valid", "situation_bps": bps, "response_days": days}

    def fn_render_funding(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        aid = u.str_id(d["application_id"]); ec = u.int_in(d["eligible_cost_cents"], 0, 10**12)
        mb = u.int_in(d["match_bps"], 0, 10000); ap = u.int_in(d["approved"], 0, 1)
        if aid is None or ec is None or mb is None or ap is None: return u.inv(tid, "bad_input")
        match = u.div_he(ec * mb, 10000)
        award = match if ap == 1 else 0
        return {"task_id": tid, "status": "valid", "match_cents": match, "award_cents": award}

    RENDER_FNS = {T1: fn_render_client, T2: fn_render_phase, T3: fn_render_review, T4: fn_render_situation, T5: fn_render_funding}
    return RENDER_FNS


def _init_b2():
    def fn_render_analyze(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        sid = u.str_id(d["study_id"]); obs = u.int_in(d["observations"], 1, 100000)
        base = u.int_in(d["baseline_cents"], 1, 10**12); prop = u.int_in(d["proposed_cents"], 0, 10**12)
        alt = u.int_in(d["alternatives"], 1, 20); thr = u.int_in(d["threshold_bps"], 0, 10000)
        if None in (sid, obs, base, prop, alt, thr): return u.inv(tid, "bad_input")
        if prop > base: return u.inv(tid, "bad_input")
        sav = base - prop; bps = u.div_he(sav * 10000, base)
        return {"task_id": tid, "status": "valid", "study_id": sid, "observations": obs, "baseline_cents": base, "proposed_cents": prop, "alternatives": alt, "threshold_bps": thr, "savings_cents": sav, "savings_bps": bps, "meets_threshold": bps >= thr}

    def fn_render_document(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        rid = u.str_id(d["report_id"]); fc = u.int_in(d["findings_count"], 1, 10000)
        pg = u.int_in(d["pages"], 1, 10000); rd = u.int_in(d["review_days"], 1, 365)
        pr = u.int_in(d["priority"], 1, 5); cost = u.int_in(d["implementation_cost_cents"], 0, 10**12)
        bud = u.int_in(d["budget_cents"], 1, 10**12)
        if None in (rid, fc, pg, rd, pr, cost, bud): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "report_id": rid, "findings_count": fc, "pages": pg, "review_days": rd, "priority": pr, "implementation_cost_cents": cost, "budget_cents": bud, "findings_per_page_bps": u.div_he(fc * 10000, pg), "budget_utilization_bps": u.div_he(cost * 10000, bud), "within_budget": cost <= bud}

    def fn_render_design(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        cid = u.str_id(d["change_id"]); fc = u.int_in(d["forms_changed"], 0, 1000)
        rc = u.int_in(d["reports_changed"], 0, 1000); rh = u.int_in(d["review_hours"], 0, 10000)
        ap = u.int_in(d["approvers"], 1, 20); ac = u.int_in(d["approved_count"], 0, 20)
        days = u.int_in(d["implementation_days"], 1, 365)
        if None in (cid, fc, rc, rh, ap, ac, days): return u.inv(tid, "bad_input")
        total = fc + rc
        if total < 1 or ac > ap: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "change_id": cid, "forms_changed": fc, "reports_changed": rc, "review_hours": rh, "approvers": ap, "approved_count": ac, "implementation_days": days, "total_changes": total, "approval_bps": u.div_he(ac * 10000, ap), "review_per_change_bps": u.div_he(rh * 10000, total), "approved": ac * 2 >= ap}

    def fn_render_monitor(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        aid = u.str_id(d["ad_id"]); cc = u.int_in(d["competitor_count"], 1, 100)
        ao = u.int_in(d["ads_observed"], 1, 10000); si = u.int_in(d["sales_index"], 0, 10**9)
        bi = u.int_in(d["baseline_index"], 1, 10**9); pd = u.int_in(d["period_days"], 1, 3650)
        if None in (aid, cc, ao, si, bi, pd): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "ad_id": aid, "competitor_count": cc, "ads_observed": ao, "sales_index": si, "baseline_index": bi, "period_days": pd, "ads_per_competitor_bps": u.div_he(ao * 10000, cc), "index_delta_bps": u.div_he((si - bi) * 10000, bi), "ads_per_day_bps": u.div_he(ao * 10000, pd)}

    def fn_render_film(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        rid = u.str_id(d["report_id"]); ri = u.int_in(d["reels_inspected"], 1, 100000)
        df = u.int_in(d["defects_found"], 0, 100000); ac = u.int_in(d["attendee_count"], 0, 100000)
        cap = u.int_in(d["capacity"], 1, 100000); le = u.int_in(d["log_entries"], 0, 100000)
        if None in (rid, ri, df, ac, cap, le): return u.inv(tid, "bad_input")
        if df > ri or ac > cap: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "report_id": rid, "reels_inspected": ri, "defects_found": df, "attendee_count": ac, "capacity": cap, "log_entries": le, "defect_rate_bps": u.div_he(df * 10000, ri), "attendee_utilization_bps": u.div_he(ac * 10000, cap), "log_coverage_bps": u.div_he(le * 10000, ri), "compliant": True}

    RENDER_FNS = {
        "onet-7277-analyze-data-gathered-develop-solutions": fn_render_analyze,
        "onet-7282-document-findings-study-prepare-recommendations": fn_render_document,
        "onet-7284-design-evaluate-recommend-approve-changes": fn_render_design,
        "onet-79-monitor-competitors-sales-following-advertisements": fn_render_monitor,
        "onet-8048-prepare-film-inspection-reports-attendance": fn_render_film,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_8830(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        rid = u.str_id(d["report_id"]); sid = u.str_id(d["staff_id"])
        pages = u.int_in(d["pages"], 1, 1000); errs = u.int_in(d["errors"], 0, 1000)
        rec = u.str_id(d["recommendation"])
        if None in (rid, sid, pages, errs, rec): return u.inv(tid, "bad_input")
        if errs > pages or rec not in ("approve", "changes"): return u.inv(tid, "bad_input")
        rate = u.div_he(errs * 10000, pages)
        return {"task_id": tid, "status": "valid", "error_rate_bps": rate, "quality_score_bps": 10000 - rate, "decision_code": 1 if rec == "approve" and rate <= 500 else 0}

    def fn_render_8835(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        did = u.str_id(d["dept_id"]); sid = u.str_id(d["site_id"])
        duties = u.int_in(d["duties"], 1, 100); heads = u.int_in(d["headcount"], 1, 100000)
        budget = u.int_in(d["budget_cents"], 0, 10**12); hours = u.int_in(d["coordination_hours"], 0, 10000)
        if None in (did, sid, duties, heads, budget, hours): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "cost_per_head_cents": u.div_he(budget, heads), "coordination_per_duty_bps": u.div_he(hours * 10000, duties), "budget_per_duty_cents": u.div_he(budget, duties)}

    def fn_render_945(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        cid = u.str_id(d["campaign_id"]); ch = u.str_id(d["channel"])
        imp = u.int_in(d["impressions"], 1, 10**9); conv = u.int_in(d["conversions"], 0, 10**9)
        spend = u.int_in(d["spend_cents"], 0, 10**12); rev = u.int_in(d["revenue_cents"], 0, 10**12)
        if None in (cid, ch, imp, conv, spend, rev): return u.inv(tid, "bad_input")
        if conv > imp or ch not in ("search", "social", "email", "display"): return u.inv(tid, "bad_input")
        ctr = u.div_he(conv * 10000, imp)
        cpa = u.div_he(spend, conv) if conv > 0 else 0
        roas = u.div_he(rev * 10000, spend) if spend > 0 else 0
        return {"task_id": tid, "status": "valid", "ctr_bps": ctr, "cpa_cents": cpa, "roas_bps": roas}

    def fn_render_950(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        pid = u.str_id(d["product_id"]); price = u.int_in(d["price_cents"], 1, 10**9)
        cost = u.int_in(d["cost_cents"], 0, 10**9); tgt = u.int_in(d["target_margin_bps"], 0, 10000)
        dem = u.int_in(d["demand_units"], 0, 10**9)
        if None in (pid, price, cost, tgt, dem): return u.inv(tid, "bad_input")
        margin = u.div_he((price - cost) * 10000, price)
        return {"task_id": tid, "status": "valid", "margin_bps": margin, "margin_gap_bps": margin - tgt, "revenue_cents": price * dem, "profit_cents": (price - cost) * dem}

    def fn_render_971(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        rid = u.str_id(d["resource_id"]); gb = u.int_in(d["data_gb"], 1, 10**9)
        bk = u.int_in(d["backup_gb"], 0, 10**9); sec = u.int_in(d["security_bps"], 0, 10000)
        up = u.int_in(d["uptime_bps"], 0, 10000); days = u.int_in(d["audit_days"], 0, 3650)
        if None in (rid, gb, bk, sec, up, days): return u.inv(tid, "bad_input")
        if bk > gb: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "backup_ratio_bps": u.div_he(bk * 10000, gb), "risk_score_bps": 10000 - sec, "composite_score_bps": u.div_he(sec * up, 10000), "audit_interval_days": days}

    RENDER_FNS = {
        "onet-8830-review-reports-submitted-staff-members": fn_render_8830,
        "onet-8835-establish-departmental-responsibilities-coordinate": fn_render_8835,
        "onet-945-develop-implement-product-marketing-strategies": fn_render_945,
        "onet-950-develop-pricing-strategies-balancing-firm": fn_render_950,
        "onet-971-develop-computer-resources-providing-data": fn_render_971,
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
