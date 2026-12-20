#!/usr/bin/env python3
"""Deterministic renderer for onet-15613-monitor-study-compliance-protocols-relevant."""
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

    def fn_render_t1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        mv = u.int_in(d["metric_val"], 0, 1000000)
        if mv is None: return u.inv(tid, "bad_input")
        if not isinstance(d["ok_flag"], bool): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "score_val": mv * 100}

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        mv = u.int_in(d["metric_val"], 0, 1000000)
        if mv is None: return u.inv(tid, "bad_input")
        if not isinstance(d["ok_flag"], bool): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "rec_idx": u.div_he(mv * 100, 7)}

    def fn_render_t3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        mv = u.int_in(d["metric_val"], 0, 1000000)
        if mv is None: return u.inv(tid, "bad_input")
        if not isinstance(d["ok_flag"], bool): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "over_score": u.div_he(mv * 100, 3)}

    def fn_render_t4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        mv = u.int_in(d["metric_val"], 0, 1000000)
        if mv is None: return u.inv(tid, "bad_input")
        if not isinstance(d["ok_flag"], bool): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "doc_idx": u.div_he(mv * 100, 9)}

    def fn_render_t5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if u.str_id(d["rec_id"], 80) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["act_date"]) is None: return u.inv(tid, "bad_input")
        mv = u.int_in(d["metric_val"], 0, 1000000)
        if mv is None: return u.inv(tid, "bad_input")
        if not isinstance(d["ok_flag"], bool): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "rev_sample": u.div_he(mv * 100, 7)}

    RENDER_FNS = {
        ROUTES["monitor_study"]: fn_render_t1,
        ROUTES["maintain_records"]: fn_render_t2,
        ROUTES["verify_software"]: fn_render_t3,
        ROUTES["maintain_docs"]: fn_render_t4,
        ROUTES["review_comms"]: fn_render_t5,
    }
    return RENDER_FNS


def _init_b1():
    T1 = "onet-15645-report-violations-compliance-regulatory-standards"

    T2 = "onet-15647-prepare-management-reports-regarding-compliance"

    T3 = "onet-15649-monitor-compliance-effectiveness"

    T4 = "onet-15650-identify-compliance-issues-require-follow"

    T5 = "onet-15654-design-implement-improvements-communication-monit"


    def fn_render_15645(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[T1] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d["standard_id"])
        sev = u.int_in(d["severity"], 1, 4)
        cnt = u.int_in(d["violation_count"], 0, 1000)
        rd = u.parse_date(d["reported_date"])
        dd = u.parse_date(d["due_date"])
        fine = u.int_in(d["fine_cents"], 0, 1000000000)
        if None in (sid, sev, cnt, rd, dd, fine) or dd < rd:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "risk_points": sev * cnt * 10 + fine // 100, "days_to_due": (dd - rd).days, "fine_cents": fine}

    def fn_render_15647(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[T2] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ps = u.parse_date(d["period_start"])
        pe = u.parse_date(d["period_end"])
        op = u.int_in(d["open_findings"], 0, 10000)
        cl = u.int_in(d["closed_findings"], 0, 10000)
        bud = u.int_in(d["budget_cents"], 0, 1000000000000)
        if None in (ps, pe, op, cl, bud) or pe < ps:
            return u.inv(tid, "bad_input")
        total = op + cl
        closure = u.div_he(cl * 10000, total) if total > 0 else 0
        cpc = u.div_he(bud, cl) if cl > 0 else 0
        return {"task_id": tid, "status": "valid", "total_findings": total, "closure_bps": closure, "cost_per_closed_cents": cpc, "period_days": (pe - ps).days}

    def fn_render_15649(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[T3] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cid = u.str_id(d["control_id"])
        run = u.int_in(d["tests_run"], 1, 100000)
        passed = u.int_in(d["tests_passed"], 0, 100000)
        rem = u.int_in(d["remediation_days"], 0, 3650)
        tgt = u.int_in(d["target_days"], 1, 3650)
        if None in (cid, run, passed, rem, tgt) or passed > run:
            return u.inv(tid, "bad_input")
        rate = u.div_he(passed * 10000, run)
        on_time = rem <= tgt
        eff = rate if on_time else u.div_he(rate * tgt, rem)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": rate, "effectiveness_bps": eff, "on_time": on_time}

    def fn_render_15650(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[T4] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        iid = u.str_id(d["issue_id"])
        sev = u.int_in(d["severity"], 1, 5)
        age = u.int_in(d["age_days"], 0, 3650)
        rep = u.int_in(d["repeat_count"], 0, 100)
        own = d["owner_assigned"]
        if None in (iid, sev, age, rep) or not isinstance(own, bool):
            return u.inv(tid, "bad_input")
        weeks = age // 7
        if weeks > 52:
            weeks = 52
        score = sev * 20 + weeks * 3 + rep * 5
        follow = score >= 50 or sev >= 4 or rep >= 2
        return {"task_id": tid, "status": "valid", "priority_score": score, "follow_up_required": follow, "age_weeks": weeks}

    def fn_render_15654(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[T5] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        iid = u.str_id(d["initiative_id"])
        base = u.int_in(d["baseline_bps"], 0, 10000)
        tgt = u.int_in(d["target_bps"], 0, 10000)
        act = u.int_in(d["actual_bps"], 0, 10000)
        cost = u.int_in(d["cost_cents"], 0, 1000000000000)
        ben = u.int_in(d["benefit_cents"], 0, 1000000000000)
        if None in (iid, base, tgt, act, cost, ben) or tgt < base:
            return u.inv(tid, "bad_input")
        imp = act - base
        gap = tgt - base
        ach = u.div_he(imp * 10000, gap) if gap > 0 else 0
        roi = u.div_he(ben * 10000, cost) if cost > 0 else 0
        return {"task_id": tid, "status": "valid", "improvement_bps": imp, "achievement_bps": ach, "roi_bps": roi}

    RENDER_FNS = {T1: fn_render_15645, T2: fn_render_15647, T3: fn_render_15649, T4: fn_render_15650, T5: fn_render_15654}
    return RENDER_FNS


def _init_b2():

    def fn_render_audit(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        rid = u.str_id(d.get("review_id")); ps = u.parse_date(d.get("period_start")); pe = u.parse_date(d.get("period_end"))
        tot = u.int_in(d.get("procedures_total"), 1, 10**9); tes = u.int_in(d.get("procedures_tested"), 0, 10**9); fnd = u.int_in(d.get("findings_count"), 0, 10**9)
        if None in (rid, ps, pe, tot, tes, fnd): return u.inv(tid, "bad_input")
        if pe < ps or tes > tot or fnd > tes: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "coverage_bps": u.div_he(tes * 10000, tot), "findings_bps": 0 if tes == 0 else u.div_he(fnd * 10000, tes), "review_ok": fnd == 0}

    def fn_render_txn(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        rid = u.str_id(d.get("report_id")); tr = u.int_in(d.get("trade_count"), 1, 10**9); rp = u.int_in(d.get("reported_count"), 0, 10**9); lt = u.int_in(d.get("late_count"), 0, 10**9)
        if None in (rid, tr, rp, lt): return u.inv(tid, "bad_input")
        if rp > tr or lt > rp: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "completeness_bps": u.div_he(rp * 10000, tr), "timeliness_bps": u.div_he((rp - lt) * 10000, tr), "report_ok": rp == tr and lt == 0}

    def fn_render_offering(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        did = u.str_id(d.get("doc_id")); pt = u.int_in(d.get("pages_total"), 1, 10**9); pr = u.int_in(d.get("pages_reviewed"), 0, 10**9); rd = u.int_in(d.get("required_disclosures"), 1, 10**9); dp = u.int_in(d.get("disclosures_present"), 0, 10**9)
        if None in (did, pt, pr, rd, dp): return u.inv(tid, "bad_input")
        if pr > pt or dp > rd: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "review_bps": u.div_he(pr * 10000, pt), "disclosure_bps": u.div_he(dp * 10000, rd), "doc_ok": pr == pt and dp == rd}

    def fn_render_law(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        cid = u.str_id(d.get("change_id")); ed = u.parse_date(d.get("effective_date")); rd = u.parse_date(d.get("review_date")); imp = u.int_in(d.get("impacted_funds"), 1, 10**9); upd = u.int_in(d.get("updated_funds"), 0, 10**9)
        if None in (cid, ed, rd, imp, upd): return u.inv(tid, "bad_input")
        if rd < ed or upd > imp: return u.inv(tid, "bad_input")
        lag = (rd - ed).days
        return {"task_id": tid, "status": "valid", "lag_days": lag, "update_bps": u.div_he(upd * 10000, imp), "monitor_ok": lag <= 30 and upd == imp}

    def fn_render_civil(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        pid = u.str_id(d.get("project_id")); tot = u.int_in(d.get("design_checks_total"), 1, 10**9); pas = u.int_in(d.get("design_checks_passed"), 0, 10**9)
        rfi = u.int_in(d.get("rfi_count"), 0, 10**9); co = u.int_in(d.get("change_orders"), 0, 10**9); bud = u.int_in(d.get("budget_cents"), 1, 10**15); spd = u.int_in(d.get("spent_cents"), 0, 10**15)
        if None in (pid, tot, pas, rfi, co, bud, spd): return u.inv(tid, "bad_input")
        if pas > tot: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pass_bps": u.div_he(pas * 10000, tot), "budget_bps": u.div_he(spd * 10000, bud), "review_ok": pas == tot and rfi == 0 and co == 0 and spd <= bud}

    RENDER_FNS = {
        "onet-15655-conduct-periodic-internal-reviews-audits": fn_render_audit,
        "onet-15661-verify-regulatory-compliance-transaction-reportin": fn_render_txn,
        "onet-15666-review-offering-documents-marketing-regulatory": fn_render_offering,
        "onet-15670-monitor-regulatory-tax-law-changes": fn_render_law,
        "onet-15831-review-civil-design-engineering-construction": fn_render_civil,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_regs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("reg_code", "jurisdiction", "controls_total", "controls_ok")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        rc = u.str_id(d["reg_code"]); ju = u.str_id(d["jurisdiction"])
        ct = u.int_in(d["controls_total"], 1, 1000000); co = u.int_in(d["controls_ok"], 0, 1000000)
        if rc is None or ju is None or ct is None or co is None or co > ct: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "compliance_bps": u.div_he(co * 10000, ct), "gap": ct - co}

    def fn_render_controls(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("asset_id", "control_type", "risk_score", "mitigated")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        aid = u.str_id(d["asset_id"]); ctype = d["control_type"]
        if not isinstance(ctype, str) or ctype not in ("access", "crypto", "patch", "backup"): return u.inv(tid, "bad_input")
        rs = u.int_in(d["risk_score"], 0, 100); mi = u.int_in(d["mitigated"], 0, 100)
        if aid is None or rs is None or mi is None or mi > rs: return u.inv(tid, "bad_input")
        cov = 10000 if rs == 0 else u.div_he(mi * 10000, rs)
        return {"task_id": tid, "status": "valid", "residual_risk": rs - mi, "coverage_bps": cov}

    def fn_render_dbdesign(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("db_name", "tables", "rows_per_table", "index_count", "replica_count")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        dn = u.str_id(d["db_name"]); tb = u.int_in(d["tables"], 1, 10000); rpt = u.int_in(d["rows_per_table"], 1, 100000000)
        ic = u.int_in(d["index_count"], 0, 1000); rc = u.int_in(d["replica_count"], 0, 10)
        if dn is None or tb is None or rpt is None or ic is None or rc is None: return u.inv(tid, "bad_input")
        total = tb * rpt
        eff = u.div_he(total * (10000 + ic * 250), 10000)
        return {"task_id": tid, "status": "valid", "total_rows": total, "effective_rows": eff, "replicated_rows": eff * (1 + rc)}

    def fn_render_classify(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("doc_id", "security_level", "page_count", "pii_count")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        did = u.str_id(d["doc_id"]); sl = d["security_level"]
        if not isinstance(sl, str) or sl not in ("public", "internal", "confidential", "secret"): return u.inv(tid, "bad_input")
        pc = u.int_in(d["page_count"], 1, 100000); pii = u.int_in(d["pii_count"], 0, 100000)
        if did is None or pc is None or pii is None or pii > pc: return u.inv(tid, "bad_input")
        rank = {"public": 1, "internal": 2, "confidential": 3, "secret": 4}[sl]
        ret = rank * 2 + (1 if pii > 0 else 0)
        return {"task_id": tid, "status": "valid", "rank": rank, "retention_years": ret}

    def fn_render_health(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("site_id", "checks_total", "checks_passed", "critical_findings")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        sid = u.str_id(d["site_id"]); ct = u.int_in(d["checks_total"], 1, 100000)
        cp = u.int_in(d["checks_passed"], 0, 100000); cf = u.int_in(d["critical_findings"], 0, 100000)
        if sid is None or ct is None or cp is None or cf is None or cp > ct: return u.inv(tid, "bad_input")
        bps = u.div_he(cp * 10000, ct)
        return {"task_id": tid, "status": "valid", "pass_bps": bps, "compliant": bps >= 9500 and cf == 0}

    RENDER_FNS = {
        "onet-15949-interpret-government-regulations-applicable-codes": fn_render_regs,
        "onet-16075-implement-controls-provide-security-operating": fn_render_controls,
        "onet-16109-design-databases-support-business-applications": fn_render_dbdesign,
        "onet-16239-identify-classify-documents-electronic-content": fn_render_classify,
        "onet-17609-monitor-operations-compliance-applicable-health": fn_render_health,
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
