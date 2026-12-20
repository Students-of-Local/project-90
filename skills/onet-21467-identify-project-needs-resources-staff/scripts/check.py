#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21467-identify-project-needs-resources-staff."""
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
  "onet-21467-identify-project-needs-resources-staff": "onet-21467-identify-project-needs-resources-staff",
  "onet-21475-produce-distribute-project-documents": "onet-21475-produce-distribute-project-documents",
  "onet-21485-design-security-policies-programs-practices": "onet-21485-design-security-policies-programs-practices",
  "onet-21488-develop-review-specifications-design-construction": "onet-21488-develop-review-specifications-design-construction",
  "onet-21497-prepare-documentation-case-reports-court": "onet-21497-prepare-documentation-case-reports-court",
  "onet-21498-prepare-maintain-update-security-security": "onet-21498-prepare-maintain-update-security-security",
  "onet-21502-review-design-drawings-technical-documents": "onet-21502-review-design-drawings-technical-documents",
  "onet-23131-monitor-payment-hand-delivered-jackpots": "onet-23131-monitor-payment-hand-delivered-jackpots",
  "onet-23138-record-specifics-malfunctioning-machines-document": "onet-23138-record-specifics-malfunctioning-machines-document",
  "onet-23139-report-customer-incidents-occurring-gaming": "onet-23139-report-customer-incidents-occurring-gaming",
  "onet-23148-record-issue-receipts-pay-off": "onet-23148-record-issue-receipts-pay-off",
  "onet-23150-how-many-gaming-tables-open": "onet-23150-how-many-gaming-tables-open",
  "onet-23154-establish-policies-types-gambling-offered": "onet-23154-establish-policies-types-gambling-offered",
  "onet-23157-analyze-record-personnel-operational-data": "onet-23157-analyze-record-personnel-operational-data",
  "onet-3273-analyze-compensation-policies-government-regulatio": "onet-3273-analyze-compensation-policies-government-regulatio",
  "onet-5206-write-articles-manuals-publications-assist": "onet-5206-write-articles-manuals-publications-assist",
  "onet-5210-review-approve-new-programs-recommend": "onet-5210-review-approve-new-programs-recommend",
  "onet-5211-prepare-maintain-oversee-preparation-maintenance": "onet-5211-prepare-maintain-oversee-preparation-maintenance",
  "onet-5216-organize-direct-committees-volunteers-staff": "onet-5216-organize-direct-committees-volunteers-staff",
  "onet-5227-establish-coordinate-oversee-particular-programs": "onet-5227-establish-coordinate-oversee-particular-programs"
}
REQ_FIELDS = {
  "onet-21467-identify-project-needs-resources-staff": [
    "project_id",
    "start_date",
    "end_date",
    "staff_hours",
    "hourly_rate_cents",
    "materials_cents",
    "reserve_bps"
  ],
  "onet-21475-produce-distribute-project-documents": [
    "doc_id",
    "pages",
    "copies",
    "print_cost_cents_per_page",
    "distribution_cost_cents",
    "deadline_date",
    "ready_date"
  ],
  "onet-21485-design-security-policies-programs-practices": [
    "policy_id",
    "alarm_count",
    "response_minutes",
    "false_alarm_count",
    "coverage_bps",
    "review_date"
  ],
  "onet-21488-develop-review-specifications-design-construction": [
    "spec_id",
    "device_count",
    "unit_cost_cents",
    "installation_hours",
    "labor_rate_cents",
    "permit_fee_cents",
    "tax_bps"
  ],
  "onet-21497-prepare-documentation-case-reports-court": [
    "case_id",
    "exhibit_count",
    "pages_per_exhibit",
    "redaction_count",
    "redaction_minutes",
    "filing_fee_cents",
    "filing_date",
    "due_date"
  ],
  "onet-21498-prepare-maintain-update-security-security": [
    "doc_id",
    "revision",
    "total_pages",
    "reviewed_pages",
    "effective_date"
  ],
  "onet-21502-review-design-drawings-technical-documents": [
    "drawing_id",
    "sheet_count",
    "checked_sheets",
    "defect_count",
    "review_date"
  ],
  "onet-23131-monitor-payment-hand-delivered-jackpots": [
    "ticket_id",
    "jackpot_cents",
    "paid_cents",
    "hand_delivered",
    "due_date",
    "paid_date"
  ],
  "onet-23138-record-specifics-malfunctioning-machines-document": [
    "machine_id",
    "fault_code",
    "downtime_minutes",
    "repair_needed",
    "report_date"
  ],
  "onet-23139-report-customer-incidents-occurring-gaming": [
    "report_id",
    "severity",
    "witness_count",
    "event_date",
    "reported_date"
  ],
  "onet-23148-record-issue-receipts-pay-off": [
    "bet_id",
    "stake_cents",
    "odds_num",
    "odds_den",
    "paid_cents"
  ],
  "onet-23150-how-many-gaming-tables-open": [
    "day",
    "players",
    "players_per_table",
    "staff_per_table"
  ],
  "onet-23154-establish-policies-types-gambling-offered": [
    "policy_id",
    "max_credit_cents",
    "min_odds_num",
    "min_odds_den",
    "max_odds_num",
    "max_odds_den"
  ],
  "onet-23157-analyze-record-personnel-operational-data": [
    "report_id",
    "hours_total",
    "staff_count",
    "events"
  ],
  "onet-3273-analyze-compensation-policies-government-regulatio": [
    "policy_id",
    "salary_cents",
    "min_wage_cents",
    "hours_per_week"
  ],
  "onet-5206-write-articles-manuals-publications-assist": [
    "article_count",
    "words_per_article",
    "revision_rounds",
    "hourly_rate_cents",
    "minutes_per_100_words"
  ],
  "onet-5210-review-approve-new-programs-recommend": [
    "program_count",
    "review_minutes_each",
    "committee_size",
    "hourly_rate_cents",
    "approval_rate_bps"
  ],
  "onet-5211-prepare-maintain-oversee-preparation-maintenance": [
    "record_count",
    "minutes_per_record",
    "staff_count",
    "hourly_rate_cents",
    "error_rate_bps"
  ],
  "onet-5216-organize-direct-committees-volunteers-staff": [
    "committee_count",
    "members_per_committee",
    "meeting_minutes",
    "meetings_per_committee",
    "hourly_rate_cents"
  ],
  "onet-5227-establish-coordinate-oversee-particular-programs": [
    "district_count",
    "programs_per_district",
    "coordination_hours_each",
    "hourly_rate_cents",
    "travel_cost_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21467-identify-project-needs-resources-staff": [
    "end_date",
    "hourly_rate_cents",
    "materials_cents",
    "project_id",
    "reserve_bps",
    "staff_hours",
    "start_date"
  ],
  "onet-21475-produce-distribute-project-documents": [
    "copies",
    "deadline_date",
    "distribution_cost_cents",
    "doc_id",
    "pages",
    "print_cost_cents_per_page",
    "ready_date"
  ],
  "onet-21485-design-security-policies-programs-practices": [
    "alarm_count",
    "coverage_bps",
    "false_alarm_count",
    "policy_id",
    "response_minutes",
    "review_date"
  ],
  "onet-21488-develop-review-specifications-design-construction": [
    "device_count",
    "installation_hours",
    "labor_rate_cents",
    "permit_fee_cents",
    "spec_id",
    "tax_bps",
    "unit_cost_cents"
  ],
  "onet-21497-prepare-documentation-case-reports-court": [
    "case_id",
    "due_date",
    "exhibit_count",
    "filing_date",
    "filing_fee_cents",
    "pages_per_exhibit",
    "redaction_count",
    "redaction_minutes"
  ],
  "onet-21498-prepare-maintain-update-security-security": [
    "doc_id",
    "effective_date",
    "reviewed_pages",
    "revision",
    "total_pages"
  ],
  "onet-21502-review-design-drawings-technical-documents": [
    "checked_sheets",
    "defect_count",
    "drawing_id",
    "review_date",
    "sheet_count"
  ],
  "onet-23131-monitor-payment-hand-delivered-jackpots": [
    "due_date",
    "hand_delivered",
    "jackpot_cents",
    "paid_cents",
    "paid_date",
    "ticket_id"
  ],
  "onet-23138-record-specifics-malfunctioning-machines-document": [
    "downtime_minutes",
    "fault_code",
    "machine_id",
    "repair_needed",
    "report_date"
  ],
  "onet-23139-report-customer-incidents-occurring-gaming": [
    "event_date",
    "report_id",
    "reported_date",
    "severity",
    "witness_count"
  ],
  "onet-23148-record-issue-receipts-pay-off": [
    "bet_id",
    "odds_den",
    "odds_num",
    "paid_cents",
    "stake_cents"
  ],
  "onet-23150-how-many-gaming-tables-open": [
    "day",
    "players",
    "players_per_table",
    "staff_per_table"
  ],
  "onet-23154-establish-policies-types-gambling-offered": [
    "max_credit_cents",
    "max_odds_den",
    "max_odds_num",
    "min_odds_den",
    "min_odds_num",
    "policy_id"
  ],
  "onet-23157-analyze-record-personnel-operational-data": [
    "events",
    "hours_total",
    "report_id",
    "staff_count"
  ],
  "onet-3273-analyze-compensation-policies-government-regulatio": [
    "hours_per_week",
    "min_wage_cents",
    "policy_id",
    "salary_cents"
  ],
  "onet-5206-write-articles-manuals-publications-assist": [
    "article_count",
    "hourly_rate_cents",
    "minutes_per_100_words",
    "revision_rounds",
    "words_per_article"
  ],
  "onet-5210-review-approve-new-programs-recommend": [
    "approval_rate_bps",
    "committee_size",
    "hourly_rate_cents",
    "program_count",
    "review_minutes_each"
  ],
  "onet-5211-prepare-maintain-oversee-preparation-maintenance": [
    "error_rate_bps",
    "hourly_rate_cents",
    "minutes_per_record",
    "record_count",
    "staff_count"
  ],
  "onet-5216-organize-direct-committees-volunteers-staff": [
    "committee_count",
    "hourly_rate_cents",
    "meeting_minutes",
    "meetings_per_committee",
    "members_per_committee"
  ],
  "onet-5227-establish-coordinate-oversee-particular-programs": [
    "coordination_hours_each",
    "district_count",
    "hourly_rate_cents",
    "programs_per_district",
    "travel_cost_cents"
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
    def fn_check_project_needs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d.keys():
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        vals = {}
        for f, lo, hi in (("staff_hours", 0, 1000000), ("hourly_rate_cents", 0, 10000000), ("materials_cents", 0, 1000000000000), ("reserve_bps", 0, 10000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        ident = u.str_id(d["project_id"])
        s = u.parse_date(d["start_date"])
        e = u.parse_date(d["end_date"])
        if ident is None or s is None or e is None or e < s: return u.inv(tid, "bad_input")
        span = (e - s).days + 1
        labor = vals["staff_hours"] * vals["hourly_rate_cents"]
        base = labor + vals["materials_cents"]
        hold = u.div_he(base * vals["reserve_bps"], 10000)
        return {"task_id": tid, "status": "valid", "duration_days": span, "staff_cost_cents": labor, "reserve_cents": hold, "total_budget_cents": base + hold, "avg_hours_per_day": u.div_he(vals["staff_hours"], span)}

    def fn_check_project_docs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d.keys():
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        vals = {}
        for f, lo, hi in (("pages", 0, 1000000), ("copies", 0, 1000000), ("print_cost_cents_per_page", 0, 10000000), ("distribution_cost_cents", 0, 1000000000000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        ident = u.str_id(d["doc_id"])
        dl = u.parse_date(d["deadline_date"])
        rd = u.parse_date(d["ready_date"])
        if ident is None or dl is None or rd is None or rd > dl: return u.inv(tid, "bad_input")
        pages = vals["pages"] * vals["copies"]
        pc = pages * vals["print_cost_cents_per_page"]
        return {"task_id": tid, "status": "valid", "total_pages": pages, "print_cost_cents": pc, "total_cost_cents": pc + vals["distribution_cost_cents"], "slack_days": (dl - rd).days}

    def fn_check_security_policy(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d.keys():
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        vals = {}
        for f, lo, hi in (("alarm_count", 1, 1000000), ("response_minutes", 0, 1440), ("false_alarm_count", 0, 1000000), ("coverage_bps", 0, 10000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        ident = u.str_id(d["policy_id"])
        rv = u.parse_date(d["review_date"])
        if ident is None or rv is None: return u.inv(tid, "bad_input")
        if vals["false_alarm_count"] > vals["alarm_count"]: return u.inv(tid, "bad_input")
        tot = vals["alarm_count"] * vals["response_minutes"]
        return {"task_id": tid, "status": "valid", "total_response_minutes": tot, "false_alarm_rate_bps": u.div_he(vals["false_alarm_count"] * 10000, vals["alarm_count"]), "coverage_target_minutes": u.div_he(tot * vals["coverage_bps"], 10000)}

    def fn_check_security_spec(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d.keys():
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        vals = {}
        for f, lo, hi in (("device_count", 0, 1000000), ("unit_cost_cents", 0, 10000000), ("installation_hours", 0, 1000000), ("labor_rate_cents", 0, 10000000), ("permit_fee_cents", 0, 1000000000000), ("tax_bps", 0, 10000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        ident = u.str_id(d["spec_id"])
        if ident is None: return u.inv(tid, "bad_input")
        equip = vals["device_count"] * vals["unit_cost_cents"]
        labor = vals["installation_hours"] * vals["labor_rate_cents"]
        base = equip + labor + vals["permit_fee_cents"]
        tax = u.div_he(base * vals["tax_bps"], 10000)
        return {"task_id": tid, "status": "valid", "equipment_cost_cents": equip, "labor_cost_cents": labor, "tax_cents": tax, "total_cost_cents": base + tax}

    def fn_check_case_reports(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d.keys():
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        need = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        vals = {}
        for f, lo, hi in (("exhibit_count", 0, 1000000), ("pages_per_exhibit", 0, 1000000), ("redaction_count", 0, 1000000), ("redaction_minutes", 0, 1440), ("filing_fee_cents", 0, 1000000000000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        ident = u.str_id(d["case_id"])
        fd = u.parse_date(d["filing_date"])
        dd = u.parse_date(d["due_date"])
        if ident is None or fd is None or dd is None or dd < fd: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_pages": vals["exhibit_count"] * vals["pages_per_exhibit"], "redaction_minutes_total": vals["redaction_count"] * vals["redaction_minutes"], "days_until_due": (dd - fd).days, "filing_fee_cents": vals["filing_fee_cents"]}

    CHECK_FNS = {
        "onet-21467-identify-project-needs-resources-staff": fn_check_project_needs,
        "onet-21475-produce-distribute-project-documents": fn_check_project_docs,
        "onet-21485-design-security-policies-programs-practices": fn_check_security_policy,
        "onet-21488-develop-review-specifications-design-construction": fn_check_security_spec,
        "onet-21497-prepare-documentation-case-reports-court": fn_check_case_reports,
    }
    return CHECK_FNS


def _init_b1():
    import datetime

    def fn_check_21498(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        doc = u.str_id(d["doc_id"])
        rev = u.int_in(d["revision"], 1, 999)
        tot = u.int_in(d["total_pages"], 1, 5000)
        revp = u.int_in(d["reviewed_pages"], 0, 5000)
        eff = u.parse_date(d["effective_date"])
        ok = doc is not None and rev is not None and tot is not None and revp is not None and eff is not None
        if ok and revp > tot:
            ok = False
        if not ok:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "completion_bps": u.div_he(revp * 10000, tot), "remaining_pages": tot - revp, "revision": rev, "effective_ordinal": eff.toordinal(), "field_names": list(req)}

    def fn_check_21502(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        did = u.str_id(d["drawing_id"])
        sc = u.int_in(d["sheet_count"], 1, 2000)
        cs = u.int_in(d["checked_sheets"], 0, 2000)
        dc = u.int_in(d["defect_count"], 0, 10000)
        rd = u.parse_date(d["review_date"])
        ok = did is not None and sc is not None and cs is not None and dc is not None and rd is not None
        if ok and cs > sc:
            ok = False
        if not ok:
            return u.inv(tid, "bad_input")
        rate = u.div_he(dc * 10000, cs) if cs > 0 else 0
        return {"task_id": tid, "status": "valid", "defect_rate_bps": rate, "unchecked_sheets": sc - cs, "review_ordinal": rd.toordinal(), "field_names": list(req)}

    def fn_check_23131(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        tix = u.str_id(d["ticket_id"])
        jc = u.int_in(d["jackpot_cents"], 1, 1000000000)
        pc = u.int_in(d["paid_cents"], 0, 1000000000)
        hd = d["hand_delivered"]
        dd = u.parse_date(d["due_date"])
        pd = u.parse_date(d["paid_date"])
        ok = tix is not None and jc is not None and pc is not None and isinstance(hd, bool) and hd and dd is not None and pd is not None
        if ok and (pc > jc or pd < dd):
            ok = False
        if not ok:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "outstanding_cents": jc - pc, "delay_days": (pd - dd).days, "paid_ratio_bps": u.div_he(pc * 10000, jc), "field_names": list(req)}

    def fn_check_23138(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        mid = u.str_id(d["machine_id"])
        fc = u.int_in(d["fault_code"], 1, 9999)
        dm = u.int_in(d["downtime_minutes"], 0, 100000)
        rn = d["repair_needed"]
        rd = u.parse_date(d["report_date"])
        ok = mid is not None and fc is not None and dm is not None and isinstance(rn, bool) and rd is not None
        if not ok:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "downtime_centihours": u.div_he(dm * 100, 60), "repair_flag": 1 if rn else 0, "report_ordinal": rd.toordinal(), "field_names": list(req)}

    def fn_check_23139(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["report_id"])
        sev = u.int_in(d["severity"], 1, 5)
        wc = u.int_in(d["witness_count"], 0, 500)
        ed = u.parse_date(d["event_date"])
        rd = u.parse_date(d["reported_date"])
        ok = rid is not None and sev is not None and wc is not None and ed is not None and rd is not None
        if ok and rd < ed:
            ok = False
        if not ok:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "severity": sev, "witness_count": wc, "response_days": (rd - ed).days, "field_names": list(req)}

    CHECK_FNS = {
        "onet-21498-prepare-maintain-update-security-security": fn_check_21498,
        "onet-21502-review-design-drawings-technical-documents": fn_check_21502,
        "onet-23131-monitor-payment-hand-delivered-jackpots": fn_check_23131,
        "onet-23138-record-specifics-malfunctioning-machines-document": fn_check_23138,
        "onet-23139-report-customer-incidents-occurring-gaming": fn_check_23139,
    }
    return CHECK_FNS


def _init_b2():
    import datetime

    def _c_bet(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        specs = (("bet_id", "s"), ("stake_cents", (0, 10**12)), ("odds_num", (1, 10**6)),
                 ("odds_den", (1, 10**6)), ("paid_cents", (0, 10**12)))
        v = {}
        miss = []
        for name, rng in specs:
            if name not in d or d[name] is None:
                miss.append(name)
                continue
            v[name] = u.str_id(d[name]) if rng == "s" else u.int_in(d[name], rng[0], rng[1])
        if miss:
            return u.need(tid, miss)
        if any(x is None for x in v.values()):
            return u.inv(tid, "bad_input")
        p = u.div_he(v["stake_cents"] * v["odds_num"], v["odds_den"])
        return {"task_id": tid, "status": "valid", "bet_id": v["bet_id"], "payout_cents": p,
                "net_cents": p - v["stake_cents"], "settle_cents": v["paid_cents"] - p}

    def _c_tables(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        specs = (("day", "d"), ("players", (0, 10**6)), ("players_per_table", (1, 1000)),
                 ("staff_per_table", (1, 100)))
        v = {}
        miss = []
        for name, rng in specs:
            if name not in d or d[name] is None:
                miss.append(name)
                continue
            v[name] = u.parse_date(d[name]) if rng == "d" else u.int_in(d[name], rng[0], rng[1])
        if miss:
            return u.need(tid, miss)
        if any(x is None for x in v.values()):
            return u.inv(tid, "bad_input")
        t = -(-v["players"] // v["players_per_table"])
        return {"task_id": tid, "status": "valid", "day": v["day"].isoformat(),
                "tables_open": t, "staff_needed": t * v["staff_per_table"]}

    def _c_policy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        specs = (("policy_id", "s"), ("max_credit_cents", (0, 10**12)), ("min_odds_num", (1, 10**6)),
                 ("min_odds_den", (1, 10**6)), ("max_odds_num", (1, 10**6)), ("max_odds_den", (1, 10**6)))
        v = {}
        miss = []
        for name, rng in specs:
            if name not in d or d[name] is None:
                miss.append(name)
                continue
            v[name] = u.str_id(d[name]) if rng == "s" else u.int_in(d[name], rng[0], rng[1])
        if miss:
            return u.need(tid, miss)
        if any(x is None for x in v.values()):
            return u.inv(tid, "bad_input")
        if v["min_odds_num"] * v["max_odds_den"] > v["max_odds_num"] * v["min_odds_den"]:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "policy_id": v["policy_id"],
                "credit_limit_cents": v["max_credit_cents"], "odds_ok": True}

    def _c_ops(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        specs = (("report_id", "s"), ("hours_total", (0, 10**7)), ("staff_count", (1, 10**5)),
                 ("events", (0, 10**6)))
        v = {}
        miss = []
        for name, rng in specs:
            if name not in d or d[name] is None:
                miss.append(name)
                continue
            v[name] = u.str_id(d[name]) if rng == "s" else u.int_in(d[name], rng[0], rng[1])
        if miss:
            return u.need(tid, miss)
        if any(x is None for x in v.values()):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "report_id": v["report_id"],
                "hours_total": v["hours_total"],
                "avg_hours": u.div_he(v["hours_total"], v["staff_count"]), "events": v["events"]}

    def _c_comp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        specs = (("policy_id", "s"), ("salary_cents", (0, 10**12)), ("min_wage_cents", (0, 10**12)),
                 ("hours_per_week", (1, 168)))
        v = {}
        miss = []
        for name, rng in specs:
            if name not in d or d[name] is None:
                miss.append(name)
                continue
            v[name] = u.str_id(d[name]) if rng == "s" else u.int_in(d[name], rng[0], rng[1])
        if miss:
            return u.need(tid, miss)
        if any(x is None for x in v.values()):
            return u.inv(tid, "bad_input")
        w = u.div_he(v["salary_cents"], 52)
        f = v["min_wage_cents"] * v["hours_per_week"]
        return {"task_id": tid, "status": "valid", "policy_id": v["policy_id"],
                "weekly_cents": w, "floor_cents": f, "ok": w >= f}

    CHECK_FNS = {
        "onet-23148-record-issue-receipts-pay-off": _c_bet,
        "onet-23150-how-many-gaming-tables-open": _c_tables,
        "onet-23154-establish-policies-types-gambling-offered": _c_policy,
        "onet-23157-analyze-record-personnel-operational-data": _c_ops,
        "onet-3273-analyze-compensation-policies-government-regulatio": _c_comp,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_write_articles(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: need.append(k)
        if need: return u.need(tid, need)
        specs = (("article_count", 0, 1000), ("words_per_article", 0, 100000), ("revision_rounds", 0, 50), ("hourly_rate_cents", 0, 1000000), ("minutes_per_100_words", 1, 600))
        vals = {}
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        tw = vals["article_count"] * vals["words_per_article"]
        bm = u.div_he(tw * vals["minutes_per_100_words"], 100)
        rm = u.div_he(bm * vals["revision_rounds"] * 15, 100)
        tm = bm + rm
        lc = u.div_he(tm * vals["hourly_rate_cents"], 60)
        return {"task_id": tid, "status": "valid", "total_words": tw, "base_minutes": bm, "revision_minutes": rm, "total_minutes": tm, "labor_cents": lc}

    def fn_check_review_programs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: need.append(k)
        if need: return u.need(tid, need)
        specs = (("program_count", 1, 500), ("review_minutes_each", 1, 10000), ("committee_size", 1, 100), ("hourly_rate_cents", 0, 1000000), ("approval_rate_bps", 0, 10000))
        vals = {}
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        tm = vals["program_count"] * vals["review_minutes_each"] * vals["committee_size"]
        lc = u.div_he(tm * vals["hourly_rate_cents"], 60)
        ac = u.div_he(vals["program_count"] * vals["approval_rate_bps"], 10000)
        mc = vals["program_count"] - ac
        return {"task_id": tid, "status": "valid", "total_minutes": tm, "labor_cents": lc, "approved_count": ac, "modification_count": mc}

    def fn_check_prep_records(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: need.append(k)
        if need: return u.need(tid, need)
        specs = (("record_count", 0, 100000), ("minutes_per_record", 1, 600), ("staff_count", 1, 1000), ("hourly_rate_cents", 0, 1000000), ("error_rate_bps", 0, 10000))
        vals = {}
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        tm = vals["record_count"] * vals["minutes_per_record"]
        mps = u.div_he(tm, vals["staff_count"])
        lc = u.div_he(tm * vals["hourly_rate_cents"], 60)
        er = u.div_he(vals["record_count"] * vals["error_rate_bps"], 10000)
        return {"task_id": tid, "status": "valid", "total_minutes": tm, "minutes_per_staff": mps, "labor_cents": lc, "error_records": er}

    def fn_check_direct_committees(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: need.append(k)
        if need: return u.need(tid, need)
        specs = (("committee_count", 1, 200), ("members_per_committee", 1, 500), ("meeting_minutes", 1, 1000), ("meetings_per_committee", 1, 100), ("hourly_rate_cents", 0, 1000000))
        vals = {}
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        tm = vals["committee_count"] * vals["members_per_committee"]
        tmm = vals["committee_count"] * vals["meetings_per_committee"] * vals["meeting_minutes"]
        tpm = tmm * vals["members_per_committee"]
        lc = u.div_he(tpm * vals["hourly_rate_cents"], 60)
        return {"task_id": tid, "status": "valid", "total_members": tm, "total_meeting_minutes": tmm, "total_person_minutes": tpm, "labor_cents": lc}

    def fn_check_oversee_programs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: need.append(k)
        if need: return u.need(tid, need)
        specs = (("district_count", 1, 1000), ("programs_per_district", 1, 100), ("coordination_hours_each", 1, 10000), ("hourly_rate_cents", 0, 1000000), ("travel_cost_cents", 0, 100000000))
        vals = {}
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        tp = vals["district_count"] * vals["programs_per_district"]
        th = tp * vals["coordination_hours_each"]
        lc = th * vals["hourly_rate_cents"]
        tc = lc + vals["travel_cost_cents"]
        return {"task_id": tid, "status": "valid", "total_programs": tp, "total_hours": th, "labor_cents": lc, "total_cost_cents": tc}

    CHECK_FNS = {
        "onet-5206-write-articles-manuals-publications-assist": fn_check_write_articles,
        "onet-5210-review-approve-new-programs-recommend": fn_check_review_programs,
        "onet-5211-prepare-maintain-oversee-preparation-maintenance": fn_check_prep_records,
        "onet-5216-organize-direct-committees-volunteers-staff": fn_check_direct_committees,
        "onet-5227-establish-coordinate-oversee-particular-programs": fn_check_oversee_programs,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Identify project needs such as resources, staff, or finances by reviewing project objectives and schedules": "onet-21467-identify-project-needs-resources-staff",
  "Produce and distribute project documents": "onet-21475-produce-distribute-project-documents",
  "Design security policies, programs, or practices to ensure adequate security relating to alarm response": "onet-21485-design-security-policies-programs-practices",
  "Develop or review specifications for design or construction of security systems": "onet-21488-develop-review-specifications-design-construction",
  "Prepare documentation for case reports or court proceedings": "onet-21497-prepare-documentation-case-reports-court",
  "Prepare, maintain, or update security procedures, security system drawings, or related documentation": "onet-21498-prepare-maintain-update-security-security",
  "Review design drawings or technical documents for completeness, correctness, or appropriateness": "onet-21502-review-design-drawings-technical-documents",
  "Monitor payment of hand-delivered jackpots to ensure promptness": "onet-23131-monitor-payment-hand-delivered-jackpots",
  "Record the specifics of malfunctioning machines and document malfunctions needing repair": "onet-23138-record-specifics-malfunctioning-machines-document",
  "Report customer-related incidents occurring in gaming areas to supervisors": "onet-23139-report-customer-incidents-occurring-gaming",
  "Record, issue receipts for, and pay off bets": "onet-23148-record-issue-receipts-pay-off",
  "Determine how many gaming tables to open each day and schedule staff accordingly": "onet-23150-how-many-gaming-tables-open",
  "Establish policies on types of gambling offered, odds, or extension of credit": "onet-23154-establish-policies-types-gambling-offered",
  "Analyze and record personnel or operational data and write related activity reports": "onet-23157-analyze-record-personnel-operational-data",
  "Analyze compensation policies, government regulations": "onet-3273-analyze-compensation-policies-government-regulatio",
  "Write articles, manuals, and other publications and assist": "onet-5206-write-articles-manuals-publications-assist",
  "Review and approve new programs, or recommend modifications to existing programs": "onet-5210-review-approve-new-programs-recommend",
  "Prepare, maintain, or oversee the preparation and maintenance of attendance, activity, planning": "onet-5211-prepare-maintain-oversee-preparation-maintenance",
  "Organize and direct committees of specialists, volunteers": "onet-5216-organize-direct-committees-volunteers-staff",
  "Establish, coordinate, and oversee particular programs across school districts": "onet-5227-establish-coordinate-oversee-particular-programs"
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
