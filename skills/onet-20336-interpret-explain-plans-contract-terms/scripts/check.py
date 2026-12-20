#!/usr/bin/env python3
"""Clean-room independent verifier for onet-20336-interpret-explain-plans-contract-terms."""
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
  "onet-20336-interpret-explain-plans-contract-terms": "onet-20336-interpret-explain-plans-contract-terms",
  "onet-20701-prepare-staff-schedules-assign-duties": "onet-20701-prepare-staff-schedules-assign-duties",
  "onet-20768-schedule-manage-staff-volunteer-usher": "onet-20768-schedule-manage-staff-volunteer-usher",
  "onet-20842-monitor-employees-schedules-attendance-payroll": "onet-20842-monitor-employees-schedules-attendance-payroll",
  "onet-21040-create-school-improvement-plans-student": "onet-21040-create-school-improvement-plans-student",
  "onet-21042-prepare-reports-academic-institutional-data": "onet-21042-prepare-reports-academic-institutional-data",
  "onet-21217-analyze-marketing-sales-trends-forecast": "onet-21217-analyze-marketing-sales-trends-forecast",
  "onet-21232-draft-speeches-company-executives-arrange": "onet-21232-draft-speeches-company-executives-arrange",
  "onet-21234-evaluate-advertising-promotion-programs-compatibi": "onet-21234-evaluate-advertising-promotion-programs-compatibi",
  "onet-21256-evaluate-advertising-promotion-programs-compatibi": "onet-21256-evaluate-advertising-promotion-programs-compatibi",
  "onet-21336-monitor-permit-requirements-updates": "onet-21336-monitor-permit-requirements-updates",
  "onet-21338-prepare-reports-operations-productivity-efficienc": "onet-21338-prepare-reports-operations-productivity-efficienc",
  "onet-21347-develop-document-standard-emergency-operating": "onet-21347-develop-document-standard-emergency-operating",
  "onet-21348-monitor-operations-staff-members-comply": "onet-21348-monitor-operations-staff-members-comply",
  "onet-21354-prepare-management-recommendations-proposed-fee": "onet-21354-prepare-management-recommendations-proposed-fee",
  "onet-21378-prepare-reports-required-state-federal": "onet-21378-prepare-reports-required-state-federal",
  "onet-21395-evaluate-marketing-sales-alternatives-products": "onet-21395-evaluate-marketing-sales-alternatives-products",
  "onet-21402-calculate-record-department-expenses-revenue": "onet-21402-calculate-record-department-expenses-revenue",
  "onet-21415-write-present-strategies-recreational-facility": "onet-21415-write-present-strategies-recreational-facility",
  "onet-21466-develop-update-project-plans-objectives": "onet-21466-develop-update-project-plans-objectives"
}
REQ_FIELDS = {
  "onet-20336-interpret-explain-plans-contract-terms": [
    "contract_value_cents",
    "explained_amount_cents",
    "terms_count",
    "explained_terms",
    "audience_count",
    "session_minutes"
  ],
  "onet-20701-prepare-staff-schedules-assign-duties": [
    "staff_count",
    "shift_count",
    "total_hours",
    "max_hours_per_staff",
    "assigned_duties",
    "required_duties"
  ],
  "onet-20768-schedule-manage-staff-volunteer-usher": [
    "usher_count",
    "event_count",
    "slots_per_event",
    "filled_slots",
    "volunteer_hours",
    "min_hours_per_usher"
  ],
  "onet-20842-monitor-employees-schedules-attendance-payroll": [
    "employee_count",
    "scheduled_hours",
    "attended_hours",
    "hourly_rate_cents",
    "overtime_hours",
    "overtime_multiplier_bps"
  ],
  "onet-21040-create-school-improvement-plans-student": [
    "student_count",
    "proficient_count",
    "target_proficient_count",
    "baseline_score_bps",
    "target_score_bps",
    "plan_weeks"
  ],
  "onet-21042-prepare-reports-academic-institutional-data": [
    "term",
    "enrolled",
    "completed",
    "budget_cents",
    "spent_cents"
  ],
  "onet-21217-analyze-marketing-sales-trends-forecast": [
    "period",
    "sales_cents",
    "prev_sales_cents",
    "months"
  ],
  "onet-21232-draft-speeches-company-executives-arrange": [
    "exec_id",
    "speech_minutes",
    "prep_minutes",
    "interviews",
    "contacts"
  ],
  "onet-21234-evaluate-advertising-promotion-programs-compatibi": [
    "program_id",
    "ad_spend_cents",
    "pr_spend_cents",
    "shared_messages",
    "total_messages"
  ],
  "onet-21256-evaluate-advertising-promotion-programs-compatibi": [
    "campaign_id",
    "ad_spend_cents",
    "fund_spend_cents",
    "shared_messages",
    "total_messages"
  ],
  "onet-21336-monitor-permit-requirements-updates": [
    "permit_id",
    "current_fee_cents",
    "proposed_fee_cents",
    "notice_days",
    "required_notice_days"
  ],
  "onet-21338-prepare-reports-operations-productivity-efficienc": [
    "report_id",
    "units_produced",
    "labor_hours",
    "planned_units",
    "planned_hours"
  ],
  "onet-21347-develop-document-standard-emergency-operating": [
    "procedure_id",
    "procedure_type",
    "steps_count",
    "review_days",
    "max_review_days"
  ],
  "onet-21348-monitor-operations-staff-members-comply": [
    "audit_id",
    "staff_count",
    "compliant_count",
    "violations_count"
  ],
  "onet-21354-prepare-management-recommendations-proposed-fee": [
    "recommendation_id",
    "current_fee_cents",
    "proposed_fee_cents",
    "current_volume",
    "projected_volume",
    "schedule_change_days"
  ],
  "onet-21378-prepare-reports-required-state-federal": [
    "state_reports",
    "federal_reports",
    "completed_reports",
    "penalty_per_report_cents"
  ],
  "onet-21395-evaluate-marketing-sales-alternatives-products": [
    "option_a_revenue_cents",
    "option_a_cost_cents",
    "option_b_revenue_cents",
    "option_b_cost_cents"
  ],
  "onet-21402-calculate-record-department-expenses-revenue": [
    "revenue_cents",
    "expense_cents",
    "adjustment_cents"
  ],
  "onet-21415-write-present-strategies-recreational-facility": [
    "customer_survey_score_bps",
    "employee_feedback_score_bps",
    "attendee_count",
    "capacity_count"
  ],
  "onet-21466-develop-update-project-plans-objectives": [
    "budget_cents",
    "spent_cents",
    "planned_days",
    "elapsed_days",
    "completed_tasks",
    "total_tasks"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-20336-interpret-explain-plans-contract-terms": [
    "audience_count",
    "contract_value_cents",
    "explained_amount_cents",
    "explained_terms",
    "session_minutes",
    "terms_count"
  ],
  "onet-20701-prepare-staff-schedules-assign-duties": [
    "assigned_duties",
    "max_hours_per_staff",
    "required_duties",
    "shift_count",
    "staff_count",
    "total_hours"
  ],
  "onet-20768-schedule-manage-staff-volunteer-usher": [
    "event_count",
    "filled_slots",
    "min_hours_per_usher",
    "slots_per_event",
    "usher_count",
    "volunteer_hours"
  ],
  "onet-20842-monitor-employees-schedules-attendance-payroll": [
    "attended_hours",
    "employee_count",
    "hourly_rate_cents",
    "overtime_hours",
    "overtime_multiplier_bps",
    "scheduled_hours"
  ],
  "onet-21040-create-school-improvement-plans-student": [
    "baseline_score_bps",
    "plan_weeks",
    "proficient_count",
    "student_count",
    "target_proficient_count",
    "target_score_bps"
  ],
  "onet-21042-prepare-reports-academic-institutional-data": [
    "budget_cents",
    "completed",
    "enrolled",
    "spent_cents",
    "term"
  ],
  "onet-21217-analyze-marketing-sales-trends-forecast": [
    "months",
    "period",
    "prev_sales_cents",
    "sales_cents"
  ],
  "onet-21232-draft-speeches-company-executives-arrange": [
    "contacts",
    "exec_id",
    "interviews",
    "prep_minutes",
    "speech_minutes"
  ],
  "onet-21234-evaluate-advertising-promotion-programs-compatibi": [
    "ad_spend_cents",
    "pr_spend_cents",
    "program_id",
    "shared_messages",
    "total_messages"
  ],
  "onet-21256-evaluate-advertising-promotion-programs-compatibi": [
    "ad_spend_cents",
    "campaign_id",
    "fund_spend_cents",
    "shared_messages",
    "total_messages"
  ],
  "onet-21336-monitor-permit-requirements-updates": [
    "current_fee_cents",
    "notice_days",
    "permit_id",
    "proposed_fee_cents",
    "required_notice_days"
  ],
  "onet-21338-prepare-reports-operations-productivity-efficienc": [
    "labor_hours",
    "planned_hours",
    "planned_units",
    "report_id",
    "units_produced"
  ],
  "onet-21347-develop-document-standard-emergency-operating": [
    "max_review_days",
    "procedure_id",
    "procedure_type",
    "review_days",
    "steps_count"
  ],
  "onet-21348-monitor-operations-staff-members-comply": [
    "audit_id",
    "compliant_count",
    "staff_count",
    "violations_count"
  ],
  "onet-21354-prepare-management-recommendations-proposed-fee": [
    "current_fee_cents",
    "current_volume",
    "projected_volume",
    "proposed_fee_cents",
    "recommendation_id",
    "schedule_change_days"
  ],
  "onet-21378-prepare-reports-required-state-federal": [
    "completed_reports",
    "federal_reports",
    "penalty_per_report_cents",
    "state_reports"
  ],
  "onet-21395-evaluate-marketing-sales-alternatives-products": [
    "option_a_cost_cents",
    "option_a_revenue_cents",
    "option_b_cost_cents",
    "option_b_revenue_cents"
  ],
  "onet-21402-calculate-record-department-expenses-revenue": [
    "adjustment_cents",
    "expense_cents",
    "revenue_cents"
  ],
  "onet-21415-write-present-strategies-recreational-facility": [
    "attendee_count",
    "capacity_count",
    "customer_survey_score_bps",
    "employee_feedback_score_bps"
  ],
  "onet-21466-develop-update-project-plans-objectives": [
    "budget_cents",
    "completed_tasks",
    "elapsed_days",
    "planned_days",
    "spent_cents",
    "total_tasks"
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
    def fn_check_contract(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for k in req:
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for k, lo, hi in (("contract_value_cents",1,10**12),("explained_amount_cents",0,10**12),("terms_count",1,10000),("explained_terms",0,10000),("audience_count",1,100000),("session_minutes",1,100000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        if v["explained_amount_cents"] > v["contract_value_cents"] or v["explained_terms"] > v["terms_count"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "coverage_bps": u.div_he(v["explained_amount_cents"]*10000, v["contract_value_cents"]), "term_coverage_bps": u.div_he(v["explained_terms"]*10000, v["terms_count"]), "minutes_per_attendee_bps": u.div_he(v["session_minutes"]*10000, v["audience_count"])}

    def fn_check_staff(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [k for k in req if k not in d]
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for k, lo, hi in (("staff_count",1,10000),("shift_count",1,10000),("total_hours",0,10**9),("max_hours_per_staff",1,1000),("assigned_duties",0,10000),("required_duties",1,10000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        if v["assigned_duties"] > v["required_duties"] or v["total_hours"] > v["staff_count"] * v["max_hours_per_staff"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "avg_hours_bps": u.div_he(v["total_hours"]*10000, v["staff_count"]), "shifts_per_staff_bps": u.div_he(v["shift_count"]*10000, v["staff_count"]), "duty_coverage_bps": u.div_he(v["assigned_duties"]*10000, v["required_duties"])}

    def fn_check_usher(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for k in req:
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for k, lo, hi in (("usher_count",1,100000),("event_count",1,10000),("slots_per_event",1,100000),("filled_slots",0,10**9),("volunteer_hours",0,10**9),("min_hours_per_usher",0,1000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        slots = v["event_count"] * v["slots_per_event"]
        if v["filled_slots"] > slots or v["volunteer_hours"] < v["usher_count"] * v["min_hours_per_usher"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "required_slots": slots, "fill_bps": u.div_he(v["filled_slots"]*10000, slots), "hours_per_usher_bps": u.div_he(v["volunteer_hours"]*10000, v["usher_count"])}

    def fn_check_payroll(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [k for k in req if k not in d]
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for k, lo, hi in (("employee_count",1,100000),("scheduled_hours",1,10**9),("attended_hours",0,10**9),("hourly_rate_cents",0,10**9),("overtime_hours",0,10**9),("overtime_multiplier_bps",10000,30000)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        if v["attended_hours"] > v["scheduled_hours"] or v["overtime_hours"] > v["attended_hours"]: return u.inv(tid, "bad_input")
        base = v["attended_hours"] * v["hourly_rate_cents"]
        prem = u.div_he(v["overtime_hours"] * v["hourly_rate_cents"] * (v["overtime_multiplier_bps"] - 10000), 10000)
        total = base + prem
        return {"task_id": tid, "status": "valid", "attend_bps": u.div_he(v["attended_hours"]*10000, v["scheduled_hours"]), "payroll_cents": total, "overtime_premium_cents": prem, "avg_payroll_per_employee_bps": u.div_he(total*10000, v["employee_count"])}

    def fn_check_school(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for k in req:
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for k, lo, hi in (("student_count",1,10**7),("proficient_count",0,10**7),("target_proficient_count",0,10**7),("baseline_score_bps",0,10000),("target_score_bps",0,10000),("plan_weeks",1,520)):
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        if v["proficient_count"] > v["student_count"] or v["target_proficient_count"] > v["student_count"]: return u.inv(tid, "bad_input")
        if v["target_proficient_count"] < v["proficient_count"] or v["target_score_bps"] <= v["baseline_score_bps"]: return u.inv(tid, "bad_input")
        delta = v["target_score_bps"] - v["baseline_score_bps"]
        return {"task_id": tid, "status": "valid", "proficiency_bps": u.div_he(v["proficient_count"]*10000, v["student_count"]), "target_proficiency_bps": u.div_he(v["target_proficient_count"]*10000, v["student_count"]), "score_gain_bps": delta, "weeks_per_gain_bps": u.div_he(v["plan_weeks"]*10000, delta)}

    CHECK_FNS = {
        "onet-20336-interpret-explain-plans-contract-terms": fn_check_contract,
        "onet-20701-prepare-staff-schedules-assign-duties": fn_check_staff,
        "onet-20768-schedule-manage-staff-volunteer-usher": fn_check_usher,
        "onet-20842-monitor-employees-schedules-attendance-payroll": fn_check_payroll,
        "onet-21040-create-school-improvement-plans-student": fn_check_school,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_academic(tid, d, u):
        spec = (("term", "s"), ("enrolled", 0, 1000000), ("completed", 0, 1000000), ("budget_cents", 0, 1000000000000), ("spent_cents", 0, 1000000000000))
        names = [s[0] for s in spec]
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in names:
                return u.inv(tid, "bad_input")
        absent = [n for n in names if n not in d]
        if absent:
            return u.need(tid, absent)
        vals = {s[0]: (u.str_id(d[s[0]]) if s[1] == "s" else u.int_in(d[s[0]], s[1], s[2])) for s in spec}
        if any(v is None for v in vals.values()):
            return u.inv(tid, "bad_input")
        if vals["completed"] > vals["enrolled"]:
            return u.inv(tid, "bad_input")
        en = vals["enrolled"]; bu = vals["budget_cents"]
        cr = 0 if en == 0 else u.div_he(vals["completed"] * 10000, en)
        ut = 0 if bu == 0 else u.div_he(vals["spent_cents"] * 10000, bu)
        return {"task_id": tid, "status": "valid", "term": vals["term"], "completion_rate_bps": cr, "budget_util_bps": ut, "over_budget": vals["spent_cents"] > bu}

    def fn_check_sales(tid, d, u):
        spec = (("period", "s"), ("sales_cents", 0, 1000000000000), ("prev_sales_cents", 0, 1000000000000), ("months", 1, 60))
        names = [s[0] for s in spec]
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in names:
                return u.inv(tid, "bad_input")
        absent = [n for n in names if n not in d]
        if absent:
            return u.need(tid, absent)
        vals = {s[0]: (u.str_id(d[s[0]]) if s[1] == "s" else u.int_in(d[s[0]], s[1], s[2])) for s in spec}
        if any(v is None for v in vals.values()):
            return u.inv(tid, "bad_input")
        sa = vals["sales_cents"]; pr = vals["prev_sales_cents"]; mo = vals["months"]
        gr = 0 if pr == 0 else u.div_he((sa - pr) * 10000, pr)
        fc = sa + (sa - pr) * mo
        return {"task_id": tid, "status": "valid", "period": vals["period"], "growth_bps": gr, "forecast_cents": fc}

    def fn_check_speech(tid, d, u):
        spec = (("exec_id", "s"), ("speech_minutes", 1, 600), ("prep_minutes", 0, 600), ("interviews", 0, 1000), ("contacts", 0, 1000))
        names = [s[0] for s in spec]
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in names:
                return u.inv(tid, "bad_input")
        absent = [n for n in names if n not in d]
        if absent:
            return u.need(tid, absent)
        vals = {s[0]: (u.str_id(d[s[0]]) if s[1] == "s" else u.int_in(d[s[0]], s[1], s[2])) for s in spec}
        if any(v is None for v in vals.values()):
            return u.inv(tid, "bad_input")
        sm = vals["speech_minutes"]; pm = vals["prep_minutes"]
        return {"task_id": tid, "status": "valid", "exec_id": vals["exec_id"], "total_minutes": sm + pm, "contact_load": vals["interviews"] + vals["contacts"], "prep_ratio_bps": u.div_he(pm * 10000, sm)}

    def fn_check_pr(tid, d, u):
        spec = (("program_id", "s"), ("ad_spend_cents", 0, 1000000000000), ("pr_spend_cents", 0, 1000000000000), ("shared_messages", 0, 1000000), ("total_messages", 1, 1000000))
        names = [s[0] for s in spec]
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in names:
                return u.inv(tid, "bad_input")
        absent = [n for n in names if n not in d]
        if absent:
            return u.need(tid, absent)
        vals = {s[0]: (u.str_id(d[s[0]]) if s[1] == "s" else u.int_in(d[s[0]], s[1], s[2])) for s in spec}
        if any(v is None for v in vals.values()):
            return u.inv(tid, "bad_input")
        if vals["shared_messages"] > vals["total_messages"]:
            return u.inv(tid, "bad_input")
        cb = u.div_he(vals["shared_messages"] * 10000, vals["total_messages"])
        ad = vals["ad_spend_cents"]
        sr = 0 if ad == 0 else u.div_he(vals["pr_spend_cents"] * 10000, ad)
        return {"task_id": tid, "status": "valid", "program_id": vals["program_id"], "compat_bps": cb, "spend_ratio_bps": sr, "compatible": cb >= 5000}

    def fn_check_fund(tid, d, u):
        spec = (("campaign_id", "s"), ("ad_spend_cents", 0, 1000000000000), ("fund_spend_cents", 0, 1000000000000), ("shared_messages", 0, 1000000), ("total_messages", 1, 1000000))
        names = [s[0] for s in spec]
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if type(key) is not str or key not in names:
                return u.inv(tid, "bad_input")
        absent = [n for n in names if n not in d]
        if absent:
            return u.need(tid, absent)
        vals = {s[0]: (u.str_id(d[s[0]]) if s[1] == "s" else u.int_in(d[s[0]], s[1], s[2])) for s in spec}
        if any(v is None for v in vals.values()):
            return u.inv(tid, "bad_input")
        if vals["shared_messages"] > vals["total_messages"]:
            return u.inv(tid, "bad_input")
        cb = u.div_he(vals["shared_messages"] * 10000, vals["total_messages"])
        ad = vals["ad_spend_cents"]
        sr = 0 if ad == 0 else u.div_he(vals["fund_spend_cents"] * 10000, ad)
        return {"task_id": tid, "status": "valid", "campaign_id": vals["campaign_id"], "compat_bps": cb, "spend_ratio_bps": sr, "compatible": cb >= 5000}

    CHECK_FNS = {
        "onet-21042-prepare-reports-academic-institutional-data": fn_check_academic,
        "onet-21217-analyze-marketing-sales-trends-forecast": fn_check_sales,
        "onet-21232-draft-speeches-company-executives-arrange": fn_check_speech,
        "onet-21234-evaluate-advertising-promotion-programs-compatibi": fn_check_pr,
        "onet-21256-evaluate-advertising-promotion-programs-compatibi": fn_check_fund,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_permit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        keys = ("permit_id", "current_fee_cents", "proposed_fee_cents", "notice_days", "required_notice_days")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        a = u.str_id(d["permit_id"], 80)
        b = u.int_in(d["current_fee_cents"], 0, 10**12)
        c = u.int_in(d["proposed_fee_cents"], 0, 10**12)
        e = u.int_in(d["notice_days"], 0, 3650)
        f = u.int_in(d["required_notice_days"], 0, 3650)
        if None in (a, b, c, e, f):
            return u.inv(tid, "bad_input")
        diff = c - b
        slack = f - e
        flag = False
        if diff != 0:
            flag = True
        if slack > 0:
            flag = True
        return {"task_id": tid, "status": "valid", "permit_id": a, "fee_delta_cents": diff, "notice_gap_days": slack, "update_required": flag}

    def fn_check_reports(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        keys = ("report_id", "units_produced", "labor_hours", "planned_units", "planned_hours")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        rid = u.str_id(d["report_id"], 80)
        up = u.int_in(d["units_produced"], 0, 10**12)
        lh = u.int_in(d["labor_hours"], 1, 10**9)
        pu = u.int_in(d["planned_units"], 1, 10**12)
        ph = u.int_in(d["planned_hours"], 1, 10**9)
        if None in (rid, up, lh, pu, ph):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid", "report_id": rid}
        out["productivity_bps"] = u.div_he(up * 10000, lh)
        out["efficiency_bps"] = u.div_he(up * 10000, pu)
        out["unit_delta"] = up - pu
        return out

    def fn_check_sop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        keys = ("procedure_id", "procedure_type", "steps_count", "review_days", "max_review_days")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        pid = u.str_id(d["procedure_id"], 80)
        pt = d["procedure_type"]
        st = u.int_in(d["steps_count"], 1, 1000)
        rd = u.int_in(d["review_days"], 0, 3650)
        mr = u.int_in(d["max_review_days"], 0, 3650)
        if None in (pid, st, rd, mr):
            return u.inv(tid, "bad_input")
        if pt != "standard" and pt != "emergency":
            return u.inv(tid, "bad_input")
        gap = mr - rd
        ok = False
        if gap >= 0:
            ok = True
        return {"task_id": tid, "status": "valid", "procedure_id": pid, "steps_count": st, "review_gap_days": gap, "compliant": ok}

    def fn_check_staff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        keys = ("audit_id", "staff_count", "compliant_count", "violations_count")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        aid = u.str_id(d["audit_id"], 80)
        sc = u.int_in(d["staff_count"], 1, 10**9)
        cc = u.int_in(d["compliant_count"], 0, 10**9)
        vc = u.int_in(d["violations_count"], 0, 10**9)
        if None in (aid, sc, cc, vc):
            return u.inv(tid, "bad_input")
        if cc > sc or vc > sc:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid", "audit_id": aid}
        out["compliant_bps"] = u.div_he(cc * 10000, sc)
        out["violation_rate_bps"] = u.div_he(vc * 10000, sc)
        out["compliant"] = (vc == 0 and cc == sc)
        return out

    def fn_check_fee(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        keys = ("recommendation_id", "current_fee_cents", "proposed_fee_cents", "current_volume", "projected_volume", "schedule_change_days")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        rid = u.str_id(d["recommendation_id"], 80)
        cur = u.int_in(d["current_fee_cents"], 0, 10**12)
        prop = u.int_in(d["proposed_fee_cents"], 0, 10**12)
        cv = u.int_in(d["current_volume"], 0, 10**12)
        pv = u.int_in(d["projected_volume"], 0, 10**12)
        sd = u.int_in(d["schedule_change_days"], -3650, 3650)
        if None in (rid, cur, prop, cv, pv, sd):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid", "recommendation_id": rid}
        out["fee_delta_cents"] = prop - cur
        out["revenue_delta_cents"] = prop * pv - cur * cv
        out["schedule_change_days"] = sd
        return out

    CHECK_FNS = {
        "onet-21336-monitor-permit-requirements-updates": fn_check_permit,
        "onet-21338-prepare-reports-operations-productivity-efficienc": fn_check_reports,
        "onet-21347-develop-document-standard-emergency-operating": fn_check_sop,
        "onet-21348-monitor-operations-staff-members-comply": fn_check_staff,
        "onet-21354-prepare-management-recommendations-proposed-fee": fn_check_fee,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_reports(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        state = u.int_in(d["state_reports"], 0, 1000000)
        fed = u.int_in(d["federal_reports"], 0, 1000000)
        comp = u.int_in(d["completed_reports"], 0, 1000000)
        pen = u.int_in(d["penalty_per_report_cents"], 0, 1000000)
        if state is None or fed is None or comp is None or pen is None: return u.inv(tid, "bad_input")
        total = state + fed
        if comp > total: return u.inv(tid, "bad_input")
        rem = total - comp
        bps = 10000 if total == 0 else u.div_he(comp * 10000, total)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "total_required": total, "remaining_reports": rem, "report_rate_bps": bps, "penalty_cents": rem * pen}

    def fn_check_marketing(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        a_rev = u.int_in(d["option_a_revenue_cents"], 0, 1000000000000)
        a_cost = u.int_in(d["option_a_cost_cents"], 0, 1000000000000)
        b_rev = u.int_in(d["option_b_revenue_cents"], 0, 1000000000000)
        b_cost = u.int_in(d["option_b_cost_cents"], 0, 1000000000000)
        if a_rev is None or a_cost is None or b_rev is None or b_cost is None: return u.inv(tid, "bad_input")
        profit_a = a_rev - a_cost; profit_b = b_rev - b_cost
        best = 2 if profit_b > profit_a else 1
        margin_a = 0 if a_rev == 0 else u.div_he(profit_a * 10000, a_rev)
        margin_b = 0 if b_rev == 0 else u.div_he(profit_b * 10000, b_rev)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "profit_a_cents": profit_a, "profit_b_cents": profit_b, "best_option": best, "margin_a_bps": margin_a, "margin_b_bps": margin_b}

    def fn_check_dept(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        spec = (("revenue_cents", 0, 1000000000000), ("expense_cents", 0, 1000000000000), ("adjustment_cents", -1000000000000, 1000000000000))
        got = {}
        for f, lo, hi in spec:
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got[f] = v
        rev = got["revenue_cents"]; exp = got["expense_cents"]; adj = got["adjustment_cents"]
        net = rev - exp + adj
        if rev == 0:
            margin = 0; ratio = 0
        else:
            margin = u.div_he(net * 10000, rev); ratio = u.div_he(exp * 10000, rev)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "net_cents": net, "margin_bps": margin, "expense_ratio_bps": ratio}

    def fn_check_recreation(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        c = u.int_in(d["customer_survey_score_bps"], 0, 10000)
        e = u.int_in(d["employee_feedback_score_bps"], 0, 10000)
        a = u.int_in(d["attendee_count"], 0, 1000000)
        k = u.int_in(d["capacity_count"], 0, 1000000)
        if c is None or e is None or a is None or k is None: return u.inv(tid, "bad_input")
        util = 0 if k == 0 else u.div_he(a * 10000, k)
        score = u.div_he(c * 3 + e * 2, 5)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "utilization_bps": util, "strategy_score_bps": score}

    def fn_check_project(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        spec = (("budget_cents", 0, 1000000000000), ("spent_cents", 0, 1000000000000), ("planned_days", 1, 10000), ("elapsed_days", 0, 10000), ("completed_tasks", 0, 10000), ("total_tasks", 1, 10000))
        got = {}
        for f, lo, hi in spec:
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got[f] = v
        if got["completed_tasks"] > got["total_tasks"]: return u.inv(tid, "bad_input")
        budget = got["budget_cents"]; spent = got["spent_cents"]
        planned = got["planned_days"]; elapsed = got["elapsed_days"]
        done = got["completed_tasks"]; total = got["total_tasks"]
        comp = u.div_he(done * 10000, total)
        used = 0 if budget == 0 else u.div_he(spent * 10000, budget)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "remaining_budget_cents": budget - spent, "schedule_gap_days": planned - elapsed, "completion_bps": comp, "budget_used_bps": used}

    CHECK_FNS = {
        "onet-21378-prepare-reports-required-state-federal": fn_check_reports,
        "onet-21395-evaluate-marketing-sales-alternatives-products": fn_check_marketing,
        "onet-21402-calculate-record-department-expenses-revenue": fn_check_dept,
        "onet-21415-write-present-strategies-recreational-facility": fn_check_recreation,
        "onet-21466-develop-update-project-plans-objectives": fn_check_project,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Interpret and explain plans and contract terms to representatives of the owner or developer": "onet-20336-interpret-explain-plans-contract-terms",
  "Prepare staff work schedules and assign specific duties": "onet-20701-prepare-staff-schedules-assign-duties",
  "Schedule or manage staff, such as volunteer usher corps": "onet-20768-schedule-manage-staff-volunteer-usher",
  "Monitor employees' work schedules and attendance for payroll purposes": "onet-20842-monitor-employees-schedules-attendance-payroll",
  "Create school improvement plans, using student performance data": "onet-21040-create-school-improvement-plans-student",
  "Prepare reports on academic or institutional data": "onet-21042-prepare-reports-academic-institutional-data",
  "Analyze marketing or sales trends to forecast future conditions": "onet-21217-analyze-marketing-sales-trends-forecast",
  "Draft speeches for company executives and arrange interviews and other forms of contact for them": "onet-21232-draft-speeches-company-executives-arrange",
  "Evaluate advertising and promotion programs for compatibility with public relations efforts": "onet-21234-evaluate-advertising-promotion-programs-compatibi",
  "Evaluate advertising and promotion programs for compatibility with fundraising efforts": "onet-21256-evaluate-advertising-promotion-programs-compatibi",
  "Monitor permit requirements for updates": "onet-21336-monitor-permit-requirements-updates",
  "Prepare reports on operations and system productivity or efficiency": "onet-21338-prepare-reports-operations-productivity-efficienc",
  "Develop and document standard and emergency operating procedures for receiving, handling, storing, shipping": "onet-21347-develop-document-standard-emergency-operating",
  "Monitor operations to ensure that staff members comply with administrative policies and procedures, safety rules": "onet-21348-monitor-operations-staff-members-comply",
  "Prepare management recommendations, such as proposed fee and tariff increases or schedule changes": "onet-21354-prepare-management-recommendations-proposed-fee",
  "Prepare reports required by state and federal laws": "onet-21378-prepare-reports-required-state-federal",
  "Evaluate marketing or sales alternatives for products": "onet-21395-evaluate-marketing-sales-alternatives-products",
  "Calculate and record department expenses and revenue": "onet-21402-calculate-record-department-expenses-revenue",
  "Write and present strategies for recreational facility programming using customer or employee data": "onet-21415-write-present-strategies-recreational-facility",
  "Develop or update project plans including information such as objectives, technologies, schedules, funding": "onet-21466-develop-update-project-plans-objectives"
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
