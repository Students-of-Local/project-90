#!/usr/bin/env python3
"""Clean-room independent verifier for onet-15613-monitor-study-compliance-protocols-relevant."""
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
  "onet-15613-monitor-study-compliance-protocols-relevant": "onet-15613-monitor-study-compliance-protocols-relevant",
  "onet-15614-maintain-required-records-study-activity": "onet-15614-maintain-required-records-study-activity",
  "onet-15636-verify-software-technology-place-adequately": "onet-15636-verify-software-technology-place-adequately",
  "onet-15638-maintain-documentation-compliance-complaints-rece": "onet-15638-maintain-documentation-compliance-complaints-rece",
  "onet-15643-review-communications-securities-sales-advertisin": "onet-15643-review-communications-securities-sales-advertisin",
  "onet-15645-report-violations-compliance-regulatory-standards": "onet-15645-report-violations-compliance-regulatory-standards",
  "onet-15647-prepare-management-reports-regarding-compliance": "onet-15647-prepare-management-reports-regarding-compliance",
  "onet-15649-monitor-compliance-effectiveness": "onet-15649-monitor-compliance-effectiveness",
  "onet-15650-identify-compliance-issues-require-follow": "onet-15650-identify-compliance-issues-require-follow",
  "onet-15654-design-implement-improvements-communication-monit": "onet-15654-design-implement-improvements-communication-monit",
  "onet-15655-conduct-periodic-internal-reviews-audits": "onet-15655-conduct-periodic-internal-reviews-audits",
  "onet-15661-verify-regulatory-compliance-transaction-reportin": "onet-15661-verify-regulatory-compliance-transaction-reportin",
  "onet-15666-review-offering-documents-marketing-regulatory": "onet-15666-review-offering-documents-marketing-regulatory",
  "onet-15670-monitor-regulatory-tax-law-changes": "onet-15670-monitor-regulatory-tax-law-changes",
  "onet-15831-review-civil-design-engineering-construction": "onet-15831-review-civil-design-engineering-construction",
  "onet-15949-interpret-government-regulations-applicable-codes": "onet-15949-interpret-government-regulations-applicable-codes",
  "onet-16075-implement-controls-provide-security-operating": "onet-16075-implement-controls-provide-security-operating",
  "onet-16109-design-databases-support-business-applications": "onet-16109-design-databases-support-business-applications",
  "onet-16239-identify-classify-documents-electronic-content": "onet-16239-identify-classify-documents-electronic-content",
  "onet-17609-monitor-operations-compliance-applicable-health": "onet-17609-monitor-operations-compliance-applicable-health"
}
REQ_FIELDS = {
  "onet-15613-monitor-study-compliance-protocols-relevant": [
    "rec_id",
    "act_date",
    "metric_val",
    "ok_flag"
  ],
  "onet-15614-maintain-required-records-study-activity": [
    "rec_id",
    "act_date",
    "metric_val",
    "ok_flag"
  ],
  "onet-15636-verify-software-technology-place-adequately": [
    "rec_id",
    "act_date",
    "metric_val",
    "ok_flag"
  ],
  "onet-15638-maintain-documentation-compliance-complaints-rece": [
    "rec_id",
    "act_date",
    "metric_val",
    "ok_flag"
  ],
  "onet-15643-review-communications-securities-sales-advertisin": [
    "rec_id",
    "act_date",
    "metric_val",
    "ok_flag"
  ],
  "onet-15645-report-violations-compliance-regulatory-standards": [
    "standard_id",
    "severity",
    "violation_count",
    "reported_date",
    "due_date",
    "fine_cents"
  ],
  "onet-15647-prepare-management-reports-regarding-compliance": [
    "period_start",
    "period_end",
    "open_findings",
    "closed_findings",
    "budget_cents"
  ],
  "onet-15649-monitor-compliance-effectiveness": [
    "control_id",
    "tests_run",
    "tests_passed",
    "remediation_days",
    "target_days"
  ],
  "onet-15650-identify-compliance-issues-require-follow": [
    "issue_id",
    "severity",
    "age_days",
    "repeat_count",
    "owner_assigned"
  ],
  "onet-15654-design-implement-improvements-communication-monit": [
    "initiative_id",
    "baseline_bps",
    "target_bps",
    "actual_bps",
    "cost_cents",
    "benefit_cents"
  ],
  "onet-15655-conduct-periodic-internal-reviews-audits": [
    "review_id",
    "period_start",
    "period_end",
    "procedures_total",
    "procedures_tested",
    "findings_count"
  ],
  "onet-15661-verify-regulatory-compliance-transaction-reportin": [
    "report_id",
    "trade_count",
    "reported_count",
    "late_count"
  ],
  "onet-15666-review-offering-documents-marketing-regulatory": [
    "doc_id",
    "pages_total",
    "pages_reviewed",
    "required_disclosures",
    "disclosures_present"
  ],
  "onet-15670-monitor-regulatory-tax-law-changes": [
    "change_id",
    "effective_date",
    "review_date",
    "impacted_funds",
    "updated_funds"
  ],
  "onet-15831-review-civil-design-engineering-construction": [
    "project_id",
    "design_checks_total",
    "design_checks_passed",
    "rfi_count",
    "change_orders",
    "budget_cents",
    "spent_cents"
  ],
  "onet-15949-interpret-government-regulations-applicable-codes": [
    "reg_code",
    "jurisdiction",
    "controls_total",
    "controls_ok"
  ],
  "onet-16075-implement-controls-provide-security-operating": [
    "asset_id",
    "control_type",
    "risk_score",
    "mitigated"
  ],
  "onet-16109-design-databases-support-business-applications": [
    "db_name",
    "tables",
    "rows_per_table",
    "index_count",
    "replica_count"
  ],
  "onet-16239-identify-classify-documents-electronic-content": [
    "doc_id",
    "security_level",
    "page_count",
    "pii_count"
  ],
  "onet-17609-monitor-operations-compliance-applicable-health": [
    "site_id",
    "checks_total",
    "checks_passed",
    "critical_findings"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-15613-monitor-study-compliance-protocols-relevant": [
    "act_date",
    "metric_val",
    "ok_flag",
    "rec_id"
  ],
  "onet-15614-maintain-required-records-study-activity": [
    "act_date",
    "metric_val",
    "ok_flag",
    "rec_id"
  ],
  "onet-15636-verify-software-technology-place-adequately": [
    "act_date",
    "metric_val",
    "ok_flag",
    "rec_id"
  ],
  "onet-15638-maintain-documentation-compliance-complaints-rece": [
    "act_date",
    "metric_val",
    "ok_flag",
    "rec_id"
  ],
  "onet-15643-review-communications-securities-sales-advertisin": [
    "act_date",
    "metric_val",
    "ok_flag",
    "rec_id"
  ],
  "onet-15645-report-violations-compliance-regulatory-standards": [
    "due_date",
    "fine_cents",
    "reported_date",
    "severity",
    "standard_id",
    "violation_count"
  ],
  "onet-15647-prepare-management-reports-regarding-compliance": [
    "budget_cents",
    "closed_findings",
    "open_findings",
    "period_end",
    "period_start"
  ],
  "onet-15649-monitor-compliance-effectiveness": [
    "control_id",
    "remediation_days",
    "target_days",
    "tests_passed",
    "tests_run"
  ],
  "onet-15650-identify-compliance-issues-require-follow": [
    "age_days",
    "issue_id",
    "owner_assigned",
    "repeat_count",
    "severity"
  ],
  "onet-15654-design-implement-improvements-communication-monit": [
    "actual_bps",
    "baseline_bps",
    "benefit_cents",
    "cost_cents",
    "initiative_id",
    "target_bps"
  ],
  "onet-15655-conduct-periodic-internal-reviews-audits": [
    "findings_count",
    "period_end",
    "period_start",
    "procedures_tested",
    "procedures_total",
    "review_id"
  ],
  "onet-15661-verify-regulatory-compliance-transaction-reportin": [
    "late_count",
    "report_id",
    "reported_count",
    "trade_count"
  ],
  "onet-15666-review-offering-documents-marketing-regulatory": [
    "disclosures_present",
    "doc_id",
    "pages_reviewed",
    "pages_total",
    "required_disclosures"
  ],
  "onet-15670-monitor-regulatory-tax-law-changes": [
    "change_id",
    "effective_date",
    "impacted_funds",
    "review_date",
    "updated_funds"
  ],
  "onet-15831-review-civil-design-engineering-construction": [
    "budget_cents",
    "change_orders",
    "design_checks_passed",
    "design_checks_total",
    "project_id",
    "rfi_count",
    "spent_cents"
  ],
  "onet-15949-interpret-government-regulations-applicable-codes": [
    "controls_ok",
    "controls_total",
    "jurisdiction",
    "reg_code"
  ],
  "onet-16075-implement-controls-provide-security-operating": [
    "asset_id",
    "control_type",
    "mitigated",
    "risk_score"
  ],
  "onet-16109-design-databases-support-business-applications": [
    "db_name",
    "index_count",
    "replica_count",
    "rows_per_table",
    "tables"
  ],
  "onet-16239-identify-classify-documents-electronic-content": [
    "doc_id",
    "page_count",
    "pii_count",
    "security_level"
  ],
  "onet-17609-monitor-operations-compliance-applicable-health": [
    "checks_passed",
    "checks_total",
    "critical_findings",
    "site_id"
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
    ROUTES = {
        "monitor_study": "onet-15613-monitor-study-compliance-protocols-relevant",
        "maintain_records": "onet-15614-maintain-required-records-study-activity",
        "verify_software": "onet-15636-verify-software-technology-place-adequately",
        "maintain_docs": "onet-15638-maintain-documentation-compliance-complaints-rece",
        "review_comms": "onet-15643-review-communications-securities-sales-advertisin",
    }

    def fn_check_t1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        flag = d["ok_flag"]
        if not isinstance(flag, bool): return u.inv(tid, "bad_input")
        metric = u.int_in(d["metric_val"], 0, 1000000)
        if metric is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "score_val": metric * 100}

    def fn_check_t2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        flag = d["ok_flag"]
        if not isinstance(flag, bool): return u.inv(tid, "bad_input")
        metric = u.int_in(d["metric_val"], 0, 1000000)
        if metric is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "rec_idx": u.div_he(metric * 100, 7)}

    def fn_check_t3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        flag = d["ok_flag"]
        if not isinstance(flag, bool): return u.inv(tid, "bad_input")
        metric = u.int_in(d["metric_val"], 0, 1000000)
        if metric is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "over_score": u.div_he(metric * 100, 3)}

    def fn_check_t4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        flag = d["ok_flag"]
        if not isinstance(flag, bool): return u.inv(tid, "bad_input")
        metric = u.int_in(d["metric_val"], 0, 1000000)
        if metric is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "doc_idx": u.div_he(metric * 100, 9)}

    def fn_check_t5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        flag = d["ok_flag"]
        if not isinstance(flag, bool): return u.inv(tid, "bad_input")
        metric = u.int_in(d["metric_val"], 0, 1000000)
        if metric is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "rev_sample": u.div_he(metric * 100, 7)}

    CHECK_FNS = {
        ROUTES["monitor_study"]: fn_check_t1,
        ROUTES["maintain_records"]: fn_check_t2,
        ROUTES["verify_software"]: fn_check_t3,
        ROUTES["maintain_docs"]: fn_check_t4,
        ROUTES["review_comms"]: fn_check_t5,
    }
    return CHECK_FNS


def _init_b1():
    T1 = "onet-15645-report-violations-compliance-regulatory-standards"

    T2 = "onet-15647-prepare-management-reports-regarding-compliance"

    T3 = "onet-15649-monitor-compliance-effectiveness"

    T4 = "onet-15650-identify-compliance-issues-require-follow"

    T5 = "onet-15654-design-implement-improvements-communication-monit"


    def fn_check_15645(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("standard_id", "severity", "violation_count", "reported_date", "due_date", "fine_cents"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        a = u.str_id(d.get("standard_id"))
        b = u.int_in(d.get("severity"), 1, 4)
        c = u.int_in(d.get("violation_count"), 0, 1000)
        e = u.parse_date(d.get("reported_date"))
        f = u.parse_date(d.get("due_date"))
        g = u.int_in(d.get("fine_cents"), 0, 1000000000)
        if a is None or b is None or c is None or e is None or f is None or g is None:
            return u.inv(tid, "bad_input")
        if f < e:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "risk_points": b * c * 10 + g // 100, "days_to_due": (f - e).days, "fine_cents": g}

    def fn_check_15647(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("period_start", "period_end", "open_findings", "closed_findings", "budget_cents"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        start = u.parse_date(d.get("period_start"))
        end = u.parse_date(d.get("period_end"))
        opened = u.int_in(d.get("open_findings"), 0, 10000)
        closed = u.int_in(d.get("closed_findings"), 0, 10000)
        budget = u.int_in(d.get("budget_cents"), 0, 1000000000000)
        if start is None or end is None or opened is None or closed is None or budget is None:
            return u.inv(tid, "bad_input")
        if end < start:
            return u.inv(tid, "bad_input")
        total = opened + closed
        rate = 0 if total == 0 else u.div_he(closed * 10000, total)
        per = 0 if closed == 0 else u.div_he(budget, closed)
        return {"task_id": tid, "status": "valid", "total_findings": total, "closure_bps": rate, "cost_per_closed_cents": per, "period_days": (end - start).days}

    def fn_check_15649(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("control_id", "tests_run", "tests_passed", "remediation_days", "target_days"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        cid = u.str_id(d.get("control_id"))
        total = u.int_in(d.get("tests_run"), 1, 100000)
        good = u.int_in(d.get("tests_passed"), 0, 100000)
        days = u.int_in(d.get("remediation_days"), 0, 3650)
        target = u.int_in(d.get("target_days"), 1, 3650)
        if cid is None or total is None or good is None or days is None or target is None:
            return u.inv(tid, "bad_input")
        if good > total:
            return u.inv(tid, "bad_input")
        pass_bps = u.div_he(good * 10000, total)
        if days > target:
            eff_bps = u.div_he(pass_bps * target, days)
            ok = False
        else:
            eff_bps = pass_bps
            ok = True
        return {"task_id": tid, "status": "valid", "pass_rate_bps": pass_bps, "effectiveness_bps": eff_bps, "on_time": ok}

    def fn_check_15650(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("issue_id", "severity", "age_days", "repeat_count", "owner_assigned"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        iid = u.str_id(d.get("issue_id"))
        sev = u.int_in(d.get("severity"), 1, 5)
        age = u.int_in(d.get("age_days"), 0, 3650)
        rep = u.int_in(d.get("repeat_count"), 0, 100)
        own = d.get("owner_assigned")
        if iid is None or sev is None or age is None or rep is None or type(own) is not bool:
            return u.inv(tid, "bad_input")
        capped = age if age <= 365 else 365
        weeks = capped // 7
        score = sev * 20 + weeks * 3 + rep * 5
        follow = (score >= 50) or (sev >= 4) or (rep >= 2)
        return {"task_id": tid, "status": "valid", "priority_score": score, "follow_up_required": follow, "age_weeks": weeks}

    def fn_check_15654(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("initiative_id", "baseline_bps", "target_bps", "actual_bps", "cost_cents", "benefit_cents"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        iid = u.str_id(d.get("initiative_id"))
        base = u.int_in(d.get("baseline_bps"), 0, 10000)
        tgt = u.int_in(d.get("target_bps"), 0, 10000)
        act = u.int_in(d.get("actual_bps"), 0, 10000)
        cost = u.int_in(d.get("cost_cents"), 0, 1000000000000)
        ben = u.int_in(d.get("benefit_cents"), 0, 1000000000000)
        if iid is None or base is None or tgt is None or act is None or cost is None or ben is None:
            return u.inv(tid, "bad_input")
        if tgt < base:
            return u.inv(tid, "bad_input")
        delta = act - base
        span = tgt - base
        ach = 0 if span == 0 else u.div_he(delta * 10000, span)
        roi = 0 if cost == 0 else u.div_he(ben * 10000, cost)
        return {"task_id": tid, "status": "valid", "improvement_bps": delta, "achievement_bps": ach, "roi_bps": roi}

    CHECK_FNS = {T1: fn_check_15645, T2: fn_check_15647, T3: fn_check_15649, T4: fn_check_15650, T5: fn_check_15654}
    return CHECK_FNS


def _init_b2():

    def fn_check_audit(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        need = sorted(set(REQ_FIELDS[tid]) - set(d))
        if need: return u.need(tid, need)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        spec = [("review_id", "s", 0, 0), ("period_start", "d", 0, 0), ("period_end", "d", 0, 0), ("procedures_total", "i", 1, 10**9), ("procedures_tested", "i", 0, 10**9), ("findings_count", "i", 0, 10**9)]
        v = {}
        for f, kind, lo, hi in spec:
            v[f] = u.str_id(d[f]) if kind == "s" else (u.parse_date(d[f]) if kind == "d" else u.int_in(d[f], lo, hi))
            if v[f] is None: return u.inv(tid, "bad_input")
        if v["period_end"] < v["period_start"] or v["procedures_tested"] > v["procedures_total"] or v["findings_count"] > v["procedures_tested"]: return u.inv(tid, "bad_input")
        tes = v["procedures_tested"]; tot = v["procedures_total"]; fnd = v["findings_count"]
        return {"task_id": tid, "status": "valid", "coverage_bps": u.div_he(tes * 10000, tot), "findings_bps": 0 if tes == 0 else u.div_he(fnd * 10000, tes), "review_ok": fnd == 0}

    def fn_check_txn(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        need = sorted(set(REQ_FIELDS[tid]) - set(d))
        if need: return u.need(tid, need)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        spec = [("report_id", "s", 0, 0), ("trade_count", "i", 1, 10**9), ("reported_count", "i", 0, 10**9), ("late_count", "i", 0, 10**9)]
        v = {}
        for f, kind, lo, hi in spec:
            v[f] = u.str_id(d[f]) if kind == "s" else (u.parse_date(d[f]) if kind == "d" else u.int_in(d[f], lo, hi))
            if v[f] is None: return u.inv(tid, "bad_input")
        if v["reported_count"] > v["trade_count"] or v["late_count"] > v["reported_count"]: return u.inv(tid, "bad_input")
        tr = v["trade_count"]; rp = v["reported_count"]; lt = v["late_count"]
        return {"task_id": tid, "status": "valid", "completeness_bps": u.div_he(rp * 10000, tr), "timeliness_bps": u.div_he((rp - lt) * 10000, tr), "report_ok": rp == tr and lt == 0}

    def fn_check_offering(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        need = sorted(set(REQ_FIELDS[tid]) - set(d))
        if need: return u.need(tid, need)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        spec = [("doc_id", "s", 0, 0), ("pages_total", "i", 1, 10**9), ("pages_reviewed", "i", 0, 10**9), ("required_disclosures", "i", 1, 10**9), ("disclosures_present", "i", 0, 10**9)]
        v = {}
        for f, kind, lo, hi in spec:
            v[f] = u.str_id(d[f]) if kind == "s" else (u.parse_date(d[f]) if kind == "d" else u.int_in(d[f], lo, hi))
            if v[f] is None: return u.inv(tid, "bad_input")
        if v["pages_reviewed"] > v["pages_total"] or v["disclosures_present"] > v["required_disclosures"]: return u.inv(tid, "bad_input")
        pt = v["pages_total"]; pr = v["pages_reviewed"]; rd = v["required_disclosures"]; dp = v["disclosures_present"]
        return {"task_id": tid, "status": "valid", "review_bps": u.div_he(pr * 10000, pt), "disclosure_bps": u.div_he(dp * 10000, rd), "doc_ok": pr == pt and dp == rd}

    def fn_check_law(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        need = sorted(set(REQ_FIELDS[tid]) - set(d))
        if need: return u.need(tid, need)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        spec = [("change_id", "s", 0, 0), ("effective_date", "d", 0, 0), ("review_date", "d", 0, 0), ("impacted_funds", "i", 1, 10**9), ("updated_funds", "i", 0, 10**9)]
        v = {}
        for f, kind, lo, hi in spec:
            v[f] = u.str_id(d[f]) if kind == "s" else (u.parse_date(d[f]) if kind == "d" else u.int_in(d[f], lo, hi))
            if v[f] is None: return u.inv(tid, "bad_input")
        if v["review_date"] < v["effective_date"] or v["updated_funds"] > v["impacted_funds"]: return u.inv(tid, "bad_input")
        lag = (v["review_date"] - v["effective_date"]).days
        return {"task_id": tid, "status": "valid", "lag_days": lag, "update_bps": u.div_he(v["updated_funds"] * 10000, v["impacted_funds"]), "monitor_ok": lag <= 30 and v["updated_funds"] == v["impacted_funds"]}

    def fn_check_civil(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        need = sorted(set(REQ_FIELDS[tid]) - set(d))
        if need: return u.need(tid, need)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        spec = [("project_id", "s", 0, 0), ("design_checks_total", "i", 1, 10**9), ("design_checks_passed", "i", 0, 10**9), ("rfi_count", "i", 0, 10**9), ("change_orders", "i", 0, 10**9), ("budget_cents", "i", 1, 10**15), ("spent_cents", "i", 0, 10**15)]
        v = {}
        for f, kind, lo, hi in spec:
            v[f] = u.str_id(d[f]) if kind == "s" else (u.parse_date(d[f]) if kind == "d" else u.int_in(d[f], lo, hi))
            if v[f] is None: return u.inv(tid, "bad_input")
        if v["design_checks_passed"] > v["design_checks_total"]: return u.inv(tid, "bad_input")
        tot = v["design_checks_total"]; pas = v["design_checks_passed"]; bud = v["budget_cents"]; spd = v["spent_cents"]
        return {"task_id": tid, "status": "valid", "pass_bps": u.div_he(pas * 10000, tot), "budget_bps": u.div_he(spd * 10000, bud), "review_ok": pas == tot and v["rfi_count"] == 0 and v["change_orders"] == 0 and spd <= bud}

    CHECK_FNS = {
        "onet-15655-conduct-periodic-internal-reviews-audits": fn_check_audit,
        "onet-15661-verify-regulatory-compliance-transaction-reportin": fn_check_txn,
        "onet-15666-review-offering-documents-marketing-regulatory": fn_check_offering,
        "onet-15670-monitor-regulatory-tax-law-changes": fn_check_law,
        "onet-15831-review-civil-design-engineering-construction": fn_check_civil,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_regs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("reg_code", "jurisdiction", "controls_total", "controls_ok")
        absent = []
        for k in keys:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        code = u.str_id(d["reg_code"]); jur = u.str_id(d["jurisdiction"])
        total = u.int_in(d["controls_total"], 1, 1000000); ok = u.int_in(d["controls_ok"], 0, 1000000)
        if code is None or jur is None or total is None or ok is None: return u.inv(tid, "bad_input")
        if ok > total: return u.inv(tid, "bad_input")
        gap = total - ok
        bps = u.div_he(ok * 10000, total)
        return {"task_id": tid, "status": "valid", "compliance_bps": bps, "gap": gap}

    def fn_check_controls(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = []
        for k in ("asset_id", "control_type", "risk_score", "mitigated"):
            if d.get(k) is None: need.append(k)
        if need: return u.need(tid, need)
        aid = u.str_id(d["asset_id"]); ct = d["control_type"]
        valid_ct = isinstance(ct, str) and ct in ("access", "crypto", "patch", "backup")
        rs = u.int_in(d["risk_score"], 0, 100); mi = u.int_in(d["mitigated"], 0, 100)
        if aid is None or not valid_ct or rs is None or mi is None or mi > rs: return u.inv(tid, "bad_input")
        cov = 10000 if rs == 0 else u.div_he(mi * 10000, rs)
        return {"task_id": tid, "status": "valid", "residual_risk": rs - mi, "coverage_bps": cov}

    def fn_check_dbdesign(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("db_name", "tables", "rows_per_table", "index_count", "replica_count")
        missing = tuple(k for k in req if d.get(k) is None)
        if missing: return u.need(tid, list(missing))
        name = u.str_id(d["db_name"]); t = u.int_in(d["tables"], 1, 10000)
        r = u.int_in(d["rows_per_table"], 1, 100000000); idx = u.int_in(d["index_count"], 0, 1000)
        rep = u.int_in(d["replica_count"], 0, 10)
        if name is None or t is None or r is None or idx is None or rep is None: return u.inv(tid, "bad_input")
        base = t * r
        eff = u.div_he(base * (10000 + idx * 250), 10000)
        return {"task_id": tid, "status": "valid", "total_rows": base, "effective_rows": eff, "replicated_rows": eff * (rep + 1)}

    def fn_check_classify(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("doc_id", "security_level", "page_count", "pii_count")
        miss = []
        for k in req:
            if k not in d or d[k] is None: miss.append(k)
        if miss: return u.need(tid, miss)
        doc = u.str_id(d["doc_id"]); lvl = d["security_level"]
        ranks = {"public": 1, "internal": 2, "confidential": 3, "secret": 4}
        if not isinstance(lvl, str) or lvl not in ranks: return u.inv(tid, "bad_input")
        pages = u.int_in(d["page_count"], 1, 100000); pii = u.int_in(d["pii_count"], 0, 100000)
        if doc is None or pages is None or pii is None or pii > pages: return u.inv(tid, "bad_input")
        rk = ranks[lvl]
        years = rk * 2 + (1 if pii else 0)
        return {"task_id": tid, "status": "valid", "rank": rk, "retention_years": years}

    def fn_check_health(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("site_id", "checks_total", "checks_passed", "critical_findings")
        missing = [k for k in req if d.get(k) is None]
        if missing: return u.need(tid, missing)
        site = u.str_id(d["site_id"]); total = u.int_in(d["checks_total"], 1, 100000)
        passed = u.int_in(d["checks_passed"], 0, 100000); crit = u.int_in(d["critical_findings"], 0, 100000)
        if site is None or total is None or passed is None or crit is None or passed > total: return u.inv(tid, "bad_input")
        rate = u.div_he(passed * 10000, total)
        ok = (rate >= 9500) and (crit == 0)
        return {"task_id": tid, "status": "valid", "pass_bps": rate, "compliant": ok}

    CHECK_FNS = {
        "onet-15949-interpret-government-regulations-applicable-codes": fn_check_regs,
        "onet-16075-implement-controls-provide-security-operating": fn_check_controls,
        "onet-16109-design-databases-support-business-applications": fn_check_dbdesign,
        "onet-16239-identify-classify-documents-electronic-content": fn_check_classify,
        "onet-17609-monitor-operations-compliance-applicable-health": fn_check_health,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Monitor study activities to ensure compliance with protocols and with all relevant local, federal": "onet-15613-monitor-study-compliance-protocols-relevant",
  "Maintain required records of study activity including case report forms, drug dispensation records": "onet-15614-maintain-required-records-study-activity",
  "Verify that software technology is in place to adequately provide oversight and monitoring in all required areas": "onet-15636-verify-software-technology-place-adequately",
  "Maintain documentation of compliance activities, such as complaints received or investigation outcomes": "onet-15638-maintain-documentation-compliance-complaints-rece",
  "Review communications such as securities sales advertising": "onet-15643-review-communications-securities-sales-advertisin",
  "Report violations of compliance or regulatory standards": "onet-15645-report-violations-compliance-regulatory-standards",
  "Prepare management reports regarding compliance operations and progress": "onet-15647-prepare-management-reports-regarding-compliance",
  "Monitor compliance systems to ensure their effectiveness": "onet-15649-monitor-compliance-effectiveness",
  "Identify compliance issues that require follow-up or investigation": "onet-15650-identify-compliance-issues-require-follow",
  "Design or implement improvements in communication, monitoring, or enforcement of compliance standards": "onet-15654-design-implement-improvements-communication-monit",
  "Conduct periodic internal reviews or audits to ensure that compliance procedures are followed": "onet-15655-conduct-periodic-internal-reviews-audits",
  "Verify regulatory compliance of transaction reporting": "onet-15661-verify-regulatory-compliance-transaction-reportin",
  "Review offering documents or marketing materials to ensure regulatory compliance": "onet-15666-review-offering-documents-marketing-regulatory",
  "Monitor regulatory or tax law changes to ensure fund compliance or to capitalize on development opportunities": "onet-15670-monitor-regulatory-tax-law-changes",
  "Review civil design, engineering": "onet-15831-review-civil-design-engineering-construction",
  "Interpret government regulations and applicable codes to ensure compliance": "onet-15949-interpret-government-regulations-applicable-codes",
  "Implement controls to provide security for operating systems, software, and data": "onet-16075-implement-controls-provide-security-operating",
  "Design databases to support business applications, ensuring system scalability, security, performance": "onet-16109-design-databases-support-business-applications",
  "Identify and classify documents or other electronic content according to characteristics such as security level": "onet-16239-identify-classify-documents-electronic-content",
  "Monitor operations to ensure compliance with applicable health, safety, or hygiene standards": "onet-17609-monitor-operations-compliance-applicable-health"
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
