#!/usr/bin/env python3
"""Deterministic renderer for onet-21467-identify-project-needs-resources-staff."""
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
    def fn_render_project_needs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["project_id"])
        sd = u.parse_date(d["start_date"])
        ed = u.parse_date(d["end_date"])
        sh = u.int_in(d["staff_hours"], 0, 1000000)
        hr = u.int_in(d["hourly_rate_cents"], 0, 10000000)
        mc = u.int_in(d["materials_cents"], 0, 1000000000000)
        rb = u.int_in(d["reserve_bps"], 0, 10000)
        if pid is None or sd is None or ed is None or sh is None or hr is None or mc is None or rb is None: return u.inv(tid, "bad_input")
        if ed < sd: return u.inv(tid, "bad_input")
        days = (ed - sd).days + 1
        staff = sh * hr
        sub = staff + mc
        res = u.div_he(sub * rb, 10000)
        return {"task_id": tid, "status": "valid", "duration_days": days, "staff_cost_cents": staff, "reserve_cents": res, "total_budget_cents": sub + res, "avg_hours_per_day": u.div_he(sh, days)}

    def fn_render_project_docs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        did = u.str_id(d["doc_id"])
        pg = u.int_in(d["pages"], 0, 1000000)
        cp = u.int_in(d["copies"], 0, 1000000)
        pp = u.int_in(d["print_cost_cents_per_page"], 0, 10000000)
        dc = u.int_in(d["distribution_cost_cents"], 0, 1000000000000)
        dd = u.parse_date(d["deadline_date"])
        rd = u.parse_date(d["ready_date"])
        if did is None or pg is None or cp is None or pp is None or dc is None or dd is None or rd is None: return u.inv(tid, "bad_input")
        if rd > dd: return u.inv(tid, "bad_input")
        total_pages = pg * cp
        print_cost = total_pages * pp
        return {"task_id": tid, "status": "valid", "total_pages": total_pages, "print_cost_cents": print_cost, "total_cost_cents": print_cost + dc, "slack_days": (dd - rd).days}

    def fn_render_security_policy(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["policy_id"])
        ac = u.int_in(d["alarm_count"], 1, 1000000)
        rm = u.int_in(d["response_minutes"], 0, 1440)
        fa = u.int_in(d["false_alarm_count"], 0, 1000000)
        cb = u.int_in(d["coverage_bps"], 0, 10000)
        rv = u.parse_date(d["review_date"])
        if pid is None or ac is None or rm is None or fa is None or cb is None or rv is None: return u.inv(tid, "bad_input")
        if fa > ac: return u.inv(tid, "bad_input")
        total_min = ac * rm
        return {"task_id": tid, "status": "valid", "total_response_minutes": total_min, "false_alarm_rate_bps": u.div_he(fa * 10000, ac), "coverage_target_minutes": u.div_he(total_min * cb, 10000)}

    def fn_render_security_spec(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        sid = u.str_id(d["spec_id"])
        dc = u.int_in(d["device_count"], 0, 1000000)
        uc = u.int_in(d["unit_cost_cents"], 0, 10000000)
        ih = u.int_in(d["installation_hours"], 0, 1000000)
        lr = u.int_in(d["labor_rate_cents"], 0, 10000000)
        pf = u.int_in(d["permit_fee_cents"], 0, 1000000000000)
        tb = u.int_in(d["tax_bps"], 0, 10000)
        if sid is None or dc is None or uc is None or ih is None or lr is None or pf is None or tb is None: return u.inv(tid, "bad_input")
        eq = dc * uc
        lab = ih * lr
        sub = eq + lab + pf
        tax = u.div_he(sub * tb, 10000)
        return {"task_id": tid, "status": "valid", "equipment_cost_cents": eq, "labor_cost_cents": lab, "tax_cents": tax, "total_cost_cents": sub + tax}

    def fn_render_case_reports(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        cid = u.str_id(d["case_id"])
        ec = u.int_in(d["exhibit_count"], 0, 1000000)
        pe = u.int_in(d["pages_per_exhibit"], 0, 1000000)
        rc = u.int_in(d["redaction_count"], 0, 1000000)
        rm = u.int_in(d["redaction_minutes"], 0, 1440)
        ff = u.int_in(d["filing_fee_cents"], 0, 1000000000000)
        fd = u.parse_date(d["filing_date"])
        dd = u.parse_date(d["due_date"])
        if cid is None or ec is None or pe is None or rc is None or rm is None or ff is None or fd is None or dd is None: return u.inv(tid, "bad_input")
        if dd < fd: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_pages": ec * pe, "redaction_minutes_total": rc * rm, "days_until_due": (dd - fd).days, "filing_fee_cents": ff}

    RENDER_FNS = {
        "onet-21467-identify-project-needs-resources-staff": fn_render_project_needs,
        "onet-21475-produce-distribute-project-documents": fn_render_project_docs,
        "onet-21485-design-security-policies-programs-practices": fn_render_security_policy,
        "onet-21488-develop-review-specifications-design-construction": fn_render_security_spec,
        "onet-21497-prepare-documentation-case-reports-court": fn_render_case_reports,
    }
    return RENDER_FNS


def _init_b1():
    import datetime

    def fn_render_21498(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        doc = u.str_id(d["doc_id"])
        if doc is None:
            return u.inv(tid, "bad_input")
        rev = u.int_in(d["revision"], 1, 999)
        if rev is None:
            return u.inv(tid, "bad_input")
        tot = u.int_in(d["total_pages"], 1, 5000)
        if tot is None:
            return u.inv(tid, "bad_input")
        revp = u.int_in(d["reviewed_pages"], 0, 5000)
        if revp is None:
            return u.inv(tid, "bad_input")
        if revp > tot:
            return u.inv(tid, "bad_input")
        eff = u.parse_date(d["effective_date"])
        if eff is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "completion_bps": u.div_he(revp * 10000, tot), "remaining_pages": tot - revp, "revision": rev, "effective_ordinal": eff.toordinal(), "field_names": list(req)}

    def fn_render_21502(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        did = u.str_id(d["drawing_id"])
        if did is None:
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sheet_count"], 1, 2000)
        if sc is None:
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["checked_sheets"], 0, 2000)
        if cs is None:
            return u.inv(tid, "bad_input")
        if cs > sc:
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["defect_count"], 0, 10000)
        if dc is None:
            return u.inv(tid, "bad_input")
        rd = u.parse_date(d["review_date"])
        if rd is None:
            return u.inv(tid, "bad_input")
        rate = u.div_he(dc * 10000, cs) if cs > 0 else 0
        return {"task_id": tid, "status": "valid", "defect_rate_bps": rate, "unchecked_sheets": sc - cs, "review_ordinal": rd.toordinal(), "field_names": list(req)}

    def fn_render_23131(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        tix = u.str_id(d["ticket_id"])
        if tix is None:
            return u.inv(tid, "bad_input")
        jc = u.int_in(d["jackpot_cents"], 1, 1000000000)
        if jc is None:
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["paid_cents"], 0, 1000000000)
        if pc is None:
            return u.inv(tid, "bad_input")
        if pc > jc:
            return u.inv(tid, "bad_input")
        hd = d["hand_delivered"]
        if not isinstance(hd, bool) or not hd:
            return u.inv(tid, "bad_input")
        dd = u.parse_date(d["due_date"])
        if dd is None:
            return u.inv(tid, "bad_input")
        pd = u.parse_date(d["paid_date"])
        if pd is None:
            return u.inv(tid, "bad_input")
        if pd < dd:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "outstanding_cents": jc - pc, "delay_days": (pd - dd).days, "paid_ratio_bps": u.div_he(pc * 10000, jc), "field_names": list(req)}

    def fn_render_23138(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        mid = u.str_id(d["machine_id"])
        if mid is None:
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fault_code"], 1, 9999)
        if fc is None:
            return u.inv(tid, "bad_input")
        dm = u.int_in(d["downtime_minutes"], 0, 100000)
        if dm is None:
            return u.inv(tid, "bad_input")
        rn = d["repair_needed"]
        if not isinstance(rn, bool):
            return u.inv(tid, "bad_input")
        rd = u.parse_date(d["report_date"])
        if rd is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "downtime_centihours": u.div_he(dm * 100, 60), "repair_flag": 1 if rn else 0, "report_ordinal": rd.toordinal(), "field_names": list(req)}

    def fn_render_23139(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        rid = u.str_id(d["report_id"])
        if rid is None:
            return u.inv(tid, "bad_input")
        sev = u.int_in(d["severity"], 1, 5)
        if sev is None:
            return u.inv(tid, "bad_input")
        wc = u.int_in(d["witness_count"], 0, 500)
        if wc is None:
            return u.inv(tid, "bad_input")
        ed = u.parse_date(d["event_date"])
        if ed is None:
            return u.inv(tid, "bad_input")
        rd = u.parse_date(d["reported_date"])
        if rd is None:
            return u.inv(tid, "bad_input")
        if rd < ed:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "severity": sev, "witness_count": wc, "response_days": (rd - ed).days, "field_names": list(req)}

    RENDER_FNS = {
        "onet-21498-prepare-maintain-update-security-security": fn_render_21498,
        "onet-21502-review-design-drawings-technical-documents": fn_render_21502,
        "onet-23131-monitor-payment-hand-delivered-jackpots": fn_render_23131,
        "onet-23138-record-specifics-malfunctioning-machines-document": fn_render_23138,
        "onet-23139-report-customer-incidents-occurring-gaming": fn_render_23139,
    }
    return RENDER_FNS


def _init_b2():
    import datetime

    def _r_bet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        bid = u.str_id(d.get("bet_id"))
        stake = u.int_in(d.get("stake_cents"), 0, 10**12)
        on = u.int_in(d.get("odds_num"), 1, 10**6)
        od = u.int_in(d.get("odds_den"), 1, 10**6)
        paid = u.int_in(d.get("paid_cents"), 0, 10**12)
        if bid is None or stake is None or on is None or od is None or paid is None:
            return u.inv(tid, "bad_input")
        payout = u.div_he(stake * on, od)
        return {"task_id": tid, "status": "valid", "bet_id": bid, "payout_cents": payout,
                "net_cents": payout - stake, "settle_cents": paid - payout}

    def _r_tables(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        day = u.parse_date(d.get("day"))
        players = u.int_in(d.get("players"), 0, 10**6)
        ppt = u.int_in(d.get("players_per_table"), 1, 1000)
        spt = u.int_in(d.get("staff_per_table"), 1, 100)
        if day is None or players is None or ppt is None or spt is None:
            return u.inv(tid, "bad_input")
        tables = (players + ppt - 1) // ppt
        return {"task_id": tid, "status": "valid", "day": day.isoformat(),
                "tables_open": tables, "staff_needed": tables * spt}

    def _r_policy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("policy_id"))
        mc = u.int_in(d.get("max_credit_cents"), 0, 10**12)
        mn = u.int_in(d.get("min_odds_num"), 1, 10**6)
        md = u.int_in(d.get("min_odds_den"), 1, 10**6)
        xn = u.int_in(d.get("max_odds_num"), 1, 10**6)
        xd = u.int_in(d.get("max_odds_den"), 1, 10**6)
        if None in (pid, mc, mn, md, xn, xd):
            return u.inv(tid, "bad_input")
        if mn * xd > xn * md:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "policy_id": pid,
                "credit_limit_cents": mc, "odds_ok": True}

    def _r_ops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d.get("report_id"))
        hrs = u.int_in(d.get("hours_total"), 0, 10**7)
        sc = u.int_in(d.get("staff_count"), 1, 10**5)
        ev = u.int_in(d.get("events"), 0, 10**6)
        if None in (rid, hrs, sc, ev):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "report_id": rid, "hours_total": hrs,
                "avg_hours": u.div_he(hrs, sc), "events": ev}

    def _r_comp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("policy_id"))
        sal = u.int_in(d.get("salary_cents"), 0, 10**12)
        mw = u.int_in(d.get("min_wage_cents"), 0, 10**12)
        hpw = u.int_in(d.get("hours_per_week"), 1, 168)
        if None in (pid, sal, mw, hpw):
            return u.inv(tid, "bad_input")
        weekly = u.div_he(sal, 52)
        floor = mw * hpw
        return {"task_id": tid, "status": "valid", "policy_id": pid, "weekly_cents": weekly,
                "floor_cents": floor, "ok": weekly >= floor}

    RENDER_FNS = {
        "onet-23148-record-issue-receipts-pay-off": _r_bet,
        "onet-23150-how-many-gaming-tables-open": _r_tables,
        "onet-23154-establish-policies-types-gambling-offered": _r_policy,
        "onet-23157-analyze-record-personnel-operational-data": _r_ops,
        "onet-3273-analyze-compensation-policies-government-regulatio": _r_comp,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_write_articles(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        ac = u.int_in(d["article_count"], 0, 1000)
        wpa = u.int_in(d["words_per_article"], 0, 100000)
        rr = u.int_in(d["revision_rounds"], 0, 50)
        hrc = u.int_in(d["hourly_rate_cents"], 0, 1000000)
        mp100 = u.int_in(d["minutes_per_100_words"], 1, 600)
        if None in (ac, wpa, rr, hrc, mp100): return u.inv(tid, "bad_input")
        tw = ac * wpa
        bm = u.div_he(tw * mp100, 100)
        rm = u.div_he(bm * rr * 15, 100)
        tm = bm + rm
        lc = u.div_he(tm * hrc, 60)
        return {"task_id": tid, "status": "valid", "total_words": tw, "base_minutes": bm, "revision_minutes": rm, "total_minutes": tm, "labor_cents": lc}

    def fn_render_review_programs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        pc = u.int_in(d["program_count"], 1, 500)
        rme = u.int_in(d["review_minutes_each"], 1, 10000)
        cs = u.int_in(d["committee_size"], 1, 100)
        hrc = u.int_in(d["hourly_rate_cents"], 0, 1000000)
        arb = u.int_in(d["approval_rate_bps"], 0, 10000)
        if None in (pc, rme, cs, hrc, arb): return u.inv(tid, "bad_input")
        tm = pc * rme * cs
        lc = u.div_he(tm * hrc, 60)
        ac = u.div_he(pc * arb, 10000)
        mc = pc - ac
        return {"task_id": tid, "status": "valid", "total_minutes": tm, "labor_cents": lc, "approved_count": ac, "modification_count": mc}

    def fn_render_prep_records(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        rc = u.int_in(d["record_count"], 0, 100000)
        mpr = u.int_in(d["minutes_per_record"], 1, 600)
        sc = u.int_in(d["staff_count"], 1, 1000)
        hrc = u.int_in(d["hourly_rate_cents"], 0, 1000000)
        erb = u.int_in(d["error_rate_bps"], 0, 10000)
        if None in (rc, mpr, sc, hrc, erb): return u.inv(tid, "bad_input")
        tm = rc * mpr
        mps = u.div_he(tm, sc)
        lc = u.div_he(tm * hrc, 60)
        er = u.div_he(rc * erb, 10000)
        return {"task_id": tid, "status": "valid", "total_minutes": tm, "minutes_per_staff": mps, "labor_cents": lc, "error_records": er}

    def fn_render_direct_committees(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        cc = u.int_in(d["committee_count"], 1, 200)
        mpc = u.int_in(d["members_per_committee"], 1, 500)
        mm = u.int_in(d["meeting_minutes"], 1, 1000)
        mpc2 = u.int_in(d["meetings_per_committee"], 1, 100)
        hrc = u.int_in(d["hourly_rate_cents"], 0, 1000000)
        if None in (cc, mpc, mm, mpc2, hrc): return u.inv(tid, "bad_input")
        tm = cc * mpc
        tmm = cc * mpc2 * mm
        tpm = tmm * mpc
        lc = u.div_he(tpm * hrc, 60)
        return {"task_id": tid, "status": "valid", "total_members": tm, "total_meeting_minutes": tmm, "total_person_minutes": tpm, "labor_cents": lc}

    def fn_render_oversee_programs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        dc = u.int_in(d["district_count"], 1, 1000)
        ppd = u.int_in(d["programs_per_district"], 1, 100)
        che = u.int_in(d["coordination_hours_each"], 1, 10000)
        hrc = u.int_in(d["hourly_rate_cents"], 0, 1000000)
        tcc = u.int_in(d["travel_cost_cents"], 0, 100000000)
        if None in (dc, ppd, che, hrc, tcc): return u.inv(tid, "bad_input")
        tp = dc * ppd
        th = tp * che
        lc = th * hrc
        tc = lc + tcc
        return {"task_id": tid, "status": "valid", "total_programs": tp, "total_hours": th, "labor_cents": lc, "total_cost_cents": tc}

    RENDER_FNS = {
        "onet-5206-write-articles-manuals-publications-assist": fn_render_write_articles,
        "onet-5210-review-approve-new-programs-recommend": fn_render_review_programs,
        "onet-5211-prepare-maintain-oversee-preparation-maintenance": fn_render_prep_records,
        "onet-5216-organize-direct-committees-volunteers-staff": fn_render_direct_committees,
        "onet-5227-establish-coordinate-oversee-particular-programs": fn_render_oversee_programs,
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
