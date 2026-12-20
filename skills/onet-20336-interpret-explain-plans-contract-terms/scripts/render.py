#!/usr/bin/env python3
"""Deterministic renderer for onet-20336-interpret-explain-plans-contract-terms."""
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
    def fn_render_contract(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        cv = u.int_in(d["contract_value_cents"], 1, 10**12)
        ea = u.int_in(d["explained_amount_cents"], 0, 10**12)
        tc = u.int_in(d["terms_count"], 1, 10000)
        et = u.int_in(d["explained_terms"], 0, 10000)
        ac = u.int_in(d["audience_count"], 1, 100000)
        sm = u.int_in(d["session_minutes"], 1, 100000)
        if None in (cv, ea, tc, et, ac, sm): return u.inv(tid, "bad_input")
        if ea > cv or et > tc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "coverage_bps": u.div_he(ea*10000, cv), "term_coverage_bps": u.div_he(et*10000, tc), "minutes_per_attendee_bps": u.div_he(sm*10000, ac)}

    def fn_render_staff(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        sc = u.int_in(d["staff_count"], 1, 10000)
        sh = u.int_in(d["shift_count"], 1, 10000)
        th = u.int_in(d["total_hours"], 0, 10**9)
        mh = u.int_in(d["max_hours_per_staff"], 1, 1000)
        ad = u.int_in(d["assigned_duties"], 0, 10000)
        rd = u.int_in(d["required_duties"], 1, 10000)
        if None in (sc, sh, th, mh, ad, rd): return u.inv(tid, "bad_input")
        if th > sc * mh or ad > rd: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "avg_hours_bps": u.div_he(th*10000, sc), "shifts_per_staff_bps": u.div_he(sh*10000, sc), "duty_coverage_bps": u.div_he(ad*10000, rd)}

    def fn_render_usher(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        uc = u.int_in(d["usher_count"], 1, 100000)
        ec = u.int_in(d["event_count"], 1, 10000)
        sp = u.int_in(d["slots_per_event"], 1, 100000)
        fs = u.int_in(d["filled_slots"], 0, 10**9)
        vh = u.int_in(d["volunteer_hours"], 0, 10**9)
        mh = u.int_in(d["min_hours_per_usher"], 0, 1000)
        if None in (uc, ec, sp, fs, vh, mh): return u.inv(tid, "bad_input")
        req_slots = ec * sp
        if fs > req_slots or vh < uc * mh: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "required_slots": req_slots, "fill_bps": u.div_he(fs*10000, req_slots), "hours_per_usher_bps": u.div_he(vh*10000, uc)}

    def fn_render_payroll(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        ec = u.int_in(d["employee_count"], 1, 100000)
        sh = u.int_in(d["scheduled_hours"], 1, 10**9)
        ah = u.int_in(d["attended_hours"], 0, 10**9)
        hr = u.int_in(d["hourly_rate_cents"], 0, 10**9)
        oh = u.int_in(d["overtime_hours"], 0, 10**9)
        om = u.int_in(d["overtime_multiplier_bps"], 10000, 30000)
        if None in (ec, sh, ah, hr, oh, om): return u.inv(tid, "bad_input")
        if ah > sh or oh > ah: return u.inv(tid, "bad_input")
        prem = u.div_he(oh * hr * (om - 10000), 10000)
        pay = ah * hr + prem
        return {"task_id": tid, "status": "valid", "attend_bps": u.div_he(ah*10000, sh), "payroll_cents": pay, "overtime_premium_cents": prem, "avg_payroll_per_employee_bps": u.div_he(pay*10000, ec)}

    def fn_render_school(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        sc = u.int_in(d["student_count"], 1, 10**7)
        pc = u.int_in(d["proficient_count"], 0, 10**7)
        tp = u.int_in(d["target_proficient_count"], 0, 10**7)
        bs = u.int_in(d["baseline_score_bps"], 0, 10000)
        ts = u.int_in(d["target_score_bps"], 0, 10000)
        pw = u.int_in(d["plan_weeks"], 1, 520)
        if None in (sc, pc, tp, bs, ts, pw): return u.inv(tid, "bad_input")
        if pc > sc or tp > sc or tp < pc or ts <= bs: return u.inv(tid, "bad_input")
        gain = ts - bs
        return {"task_id": tid, "status": "valid", "proficiency_bps": u.div_he(pc*10000, sc), "target_proficiency_bps": u.div_he(tp*10000, sc), "score_gain_bps": gain, "weeks_per_gain_bps": u.div_he(pw*10000, gain)}

    RENDER_FNS = {
        "onet-20336-interpret-explain-plans-contract-terms": fn_render_contract,
        "onet-20701-prepare-staff-schedules-assign-duties": fn_render_staff,
        "onet-20768-schedule-manage-staff-volunteer-usher": fn_render_usher,
        "onet-20842-monitor-employees-schedules-attendance-payroll": fn_render_payroll,
        "onet-21040-create-school-improvement-plans-student": fn_render_school,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_academic(tid, d, u):
        req = ("term", "enrolled", "completed", "budget_cents", "spent_cents")
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d) or set(d) - set(req):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        term = u.str_id(d["term"])
        en = u.int_in(d["enrolled"], 0, 1000000)
        co = u.int_in(d["completed"], 0, 1000000)
        bu = u.int_in(d["budget_cents"], 0, 1000000000000)
        sp = u.int_in(d["spent_cents"], 0, 1000000000000)
        if None in (term, en, co, bu, sp) or co > en:
            return u.inv(tid, "bad_input")
        cr = u.div_he(co * 10000, en) if en else 0
        ut = u.div_he(sp * 10000, bu) if bu else 0
        return {"task_id": tid, "status": "valid", "term": term, "completion_rate_bps": cr, "budget_util_bps": ut, "over_budget": sp > bu}

    def fn_render_sales(tid, d, u):
        req = ("period", "sales_cents", "prev_sales_cents", "months")
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d) or set(d) - set(req):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        per = u.str_id(d["period"])
        sa = u.int_in(d["sales_cents"], 0, 1000000000000)
        pr = u.int_in(d["prev_sales_cents"], 0, 1000000000000)
        mo = u.int_in(d["months"], 1, 60)
        if None in (per, sa, pr, mo):
            return u.inv(tid, "bad_input")
        gr = u.div_he((sa - pr) * 10000, pr) if pr else 0
        fc = sa + (sa - pr) * mo
        return {"task_id": tid, "status": "valid", "period": per, "growth_bps": gr, "forecast_cents": fc}

    def fn_render_speech(tid, d, u):
        req = ("exec_id", "speech_minutes", "prep_minutes", "interviews", "contacts")
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d) or set(d) - set(req):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        eid = u.str_id(d["exec_id"])
        sm = u.int_in(d["speech_minutes"], 1, 600)
        pm = u.int_in(d["prep_minutes"], 0, 600)
        iv = u.int_in(d["interviews"], 0, 1000)
        ct = u.int_in(d["contacts"], 0, 1000)
        if None in (eid, sm, pm, iv, ct):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "exec_id": eid, "total_minutes": sm + pm, "contact_load": iv + ct, "prep_ratio_bps": u.div_he(pm * 10000, sm)}

    def fn_render_pr(tid, d, u):
        req = ("program_id", "ad_spend_cents", "pr_spend_cents", "shared_messages", "total_messages")
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d) or set(d) - set(req):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["program_id"])
        ad = u.int_in(d["ad_spend_cents"], 0, 1000000000000)
        pr = u.int_in(d["pr_spend_cents"], 0, 1000000000000)
        sh = u.int_in(d["shared_messages"], 0, 1000000)
        tot = u.int_in(d["total_messages"], 1, 1000000)
        if None in (pid, ad, pr, sh, tot) or sh > tot:
            return u.inv(tid, "bad_input")
        cb = u.div_he(sh * 10000, tot)
        sr = u.div_he(pr * 10000, ad) if ad else 0
        return {"task_id": tid, "status": "valid", "program_id": pid, "compat_bps": cb, "spend_ratio_bps": sr, "compatible": cb >= 5000}

    def fn_render_fund(tid, d, u):
        req = ("campaign_id", "ad_spend_cents", "fund_spend_cents", "shared_messages", "total_messages")
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d) or set(d) - set(req):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        cid = u.str_id(d["campaign_id"])
        ad = u.int_in(d["ad_spend_cents"], 0, 1000000000000)
        fu = u.int_in(d["fund_spend_cents"], 0, 1000000000000)
        sh = u.int_in(d["shared_messages"], 0, 1000000)
        tot = u.int_in(d["total_messages"], 1, 1000000)
        if None in (cid, ad, fu, sh, tot) or sh > tot:
            return u.inv(tid, "bad_input")
        cb = u.div_he(sh * 10000, tot)
        sr = u.div_he(fu * 10000, ad) if ad else 0
        return {"task_id": tid, "status": "valid", "campaign_id": cid, "compat_bps": cb, "spend_ratio_bps": sr, "compatible": cb >= 5000}

    RENDER_FNS = {
        "onet-21042-prepare-reports-academic-institutional-data": fn_render_academic,
        "onet-21217-analyze-marketing-sales-trends-forecast": fn_render_sales,
        "onet-21232-draft-speeches-company-executives-arrange": fn_render_speech,
        "onet-21234-evaluate-advertising-promotion-programs-compatibi": fn_render_pr,
        "onet-21256-evaluate-advertising-promotion-programs-compatibi": fn_render_fund,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_permit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["permit_id"], 80)
        cur = u.int_in(d["current_fee_cents"], 0, 10**12)
        prop = u.int_in(d["proposed_fee_cents"], 0, 10**12)
        nd = u.int_in(d["notice_days"], 0, 3650)
        rnd = u.int_in(d["required_notice_days"], 0, 3650)
        if pid is None or cur is None or prop is None or nd is None or rnd is None:
            return u.inv(tid, "bad_input")
        delta = prop - cur
        gap = rnd - nd
        return {"task_id": tid, "status": "valid", "permit_id": pid, "fee_delta_cents": delta, "notice_gap_days": gap, "update_required": (delta != 0 or gap > 0)}

    def fn_render_reports(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["report_id"], 80)
        units = u.int_in(d["units_produced"], 0, 10**12)
        hours = u.int_in(d["labor_hours"], 1, 10**9)
        planned = u.int_in(d["planned_units"], 1, 10**12)
        phours = u.int_in(d["planned_hours"], 1, 10**9)
        if rid is None or units is None or hours is None or planned is None or phours is None:
            return u.inv(tid, "bad_input")
        prod = u.div_he(units * 10000, hours)
        eff = u.div_he(units * 10000, planned)
        return {"task_id": tid, "status": "valid", "report_id": rid, "productivity_bps": prod, "efficiency_bps": eff, "unit_delta": units - planned}

    def fn_render_sop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["procedure_id"], 80)
        ptype = d["procedure_type"]
        steps = u.int_in(d["steps_count"], 1, 1000)
        rd = u.int_in(d["review_days"], 0, 3650)
        mrd = u.int_in(d["max_review_days"], 0, 3650)
        if pid is None or ptype not in ("standard", "emergency") or steps is None or rd is None or mrd is None:
            return u.inv(tid, "bad_input")
        gap = mrd - rd
        return {"task_id": tid, "status": "valid", "procedure_id": pid, "steps_count": steps, "review_gap_days": gap, "compliant": gap >= 0}

    def fn_render_staff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d["audit_id"], 80)
        staff = u.int_in(d["staff_count"], 1, 10**9)
        comp = u.int_in(d["compliant_count"], 0, 10**9)
        viol = u.int_in(d["violations_count"], 0, 10**9)
        if aid is None or staff is None or comp is None or viol is None or comp > staff or viol > staff:
            return u.inv(tid, "bad_input")
        cb = u.div_he(comp * 10000, staff)
        vb = u.div_he(viol * 10000, staff)
        return {"task_id": tid, "status": "valid", "audit_id": aid, "compliant_bps": cb, "violation_rate_bps": vb, "compliant": (viol == 0 and comp == staff)}

    def fn_render_fee(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["recommendation_id"], 80)
        cur = u.int_in(d["current_fee_cents"], 0, 10**12)
        prop = u.int_in(d["proposed_fee_cents"], 0, 10**12)
        cv = u.int_in(d["current_volume"], 0, 10**12)
        pv = u.int_in(d["projected_volume"], 0, 10**12)
        sd = u.int_in(d["schedule_change_days"], -3650, 3650)
        if rid is None or cur is None or prop is None or cv is None or pv is None or sd is None:
            return u.inv(tid, "bad_input")
        fd = prop - cur
        rd = prop * pv - cur * cv
        return {"task_id": tid, "status": "valid", "recommendation_id": rid, "fee_delta_cents": fd, "revenue_delta_cents": rd, "schedule_change_days": sd}

    RENDER_FNS = {
        "onet-21336-monitor-permit-requirements-updates": fn_render_permit,
        "onet-21338-prepare-reports-operations-productivity-efficienc": fn_render_reports,
        "onet-21347-develop-document-standard-emergency-operating": fn_render_sop,
        "onet-21348-monitor-operations-staff-members-comply": fn_render_staff,
        "onet-21354-prepare-management-recommendations-proposed-fee": fn_render_fee,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_reports(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        vals = {}
        for f in req:
            v = u.int_in(d[f], 0, 1000000)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        total = vals["state_reports"] + vals["federal_reports"]
        comp = vals["completed_reports"]
        if comp > total: return u.inv(tid, "bad_input")
        rem = total - comp
        bps = 10000 if total == 0 else u.div_he(comp * 10000, total)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "total_required": total, "remaining_reports": rem, "report_rate_bps": bps, "penalty_cents": rem * vals["penalty_per_report_cents"]}

    def fn_render_marketing(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        vals = {}
        for f in req:
            v = u.int_in(d[f], 0, 1000000000000)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        ra = vals["option_a_revenue_cents"]; ca = vals["option_a_cost_cents"]
        rb = vals["option_b_revenue_cents"]; cb = vals["option_b_cost_cents"]
        pa = ra - ca; pb = rb - cb
        best = 1 if pa >= pb else 2
        ma = 0 if ra == 0 else u.div_he(pa * 10000, ra)
        mb = 0 if rb == 0 else u.div_he(pb * 10000, rb)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "profit_a_cents": pa, "profit_b_cents": pb, "best_option": best, "margin_a_bps": ma, "margin_b_bps": mb}

    def fn_render_dept(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        rev = u.int_in(d["revenue_cents"], 0, 1000000000000)
        exp = u.int_in(d["expense_cents"], 0, 1000000000000)
        adj = u.int_in(d["adjustment_cents"], -1000000000000, 1000000000000)
        if rev is None or exp is None or adj is None: return u.inv(tid, "bad_input")
        net = rev - exp + adj
        margin = 0 if rev == 0 else u.div_he(net * 10000, rev)
        ratio = 0 if rev == 0 else u.div_he(exp * 10000, rev)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "net_cents": net, "margin_bps": margin, "expense_ratio_bps": ratio}

    def fn_render_recreation(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        cust = u.int_in(d["customer_survey_score_bps"], 0, 10000)
        emp = u.int_in(d["employee_feedback_score_bps"], 0, 10000)
        att = u.int_in(d["attendee_count"], 0, 1000000)
        cap = u.int_in(d["capacity_count"], 0, 1000000)
        if cust is None or emp is None or att is None or cap is None: return u.inv(tid, "bad_input")
        util = 0 if cap == 0 else u.div_he(att * 10000, cap)
        score = u.div_he(cust * 3 + emp * 2, 5)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "utilization_bps": util, "strategy_score_bps": score}

    def fn_render_project(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        budget = u.int_in(d["budget_cents"], 0, 1000000000000)
        spent = u.int_in(d["spent_cents"], 0, 1000000000000)
        planned = u.int_in(d["planned_days"], 1, 10000)
        elapsed = u.int_in(d["elapsed_days"], 0, 10000)
        done = u.int_in(d["completed_tasks"], 0, 10000)
        total = u.int_in(d["total_tasks"], 1, 10000)
        if budget is None or spent is None or planned is None or elapsed is None or done is None or total is None: return u.inv(tid, "bad_input")
        if done > total: return u.inv(tid, "bad_input")
        comp = u.div_he(done * 10000, total)
        used = 0 if budget == 0 else u.div_he(spent * 10000, budget)
        return {"task_id": tid, "status": "valid", "required_fields": list(req), "remaining_budget_cents": budget - spent, "schedule_gap_days": planned - elapsed, "completion_bps": comp, "budget_used_bps": used}

    RENDER_FNS = {
        "onet-21378-prepare-reports-required-state-federal": fn_render_reports,
        "onet-21395-evaluate-marketing-sales-alternatives-products": fn_render_marketing,
        "onet-21402-calculate-record-department-expenses-revenue": fn_render_dept,
        "onet-21415-write-present-strategies-recreational-facility": fn_render_recreation,
        "onet-21466-develop-update-project-plans-objectives": fn_render_project,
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
