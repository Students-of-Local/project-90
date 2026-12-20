#!/usr/bin/env python3
"""Clean-room independent verifier for cx-vip-entitlement-route."""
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
  "cx-vip-entitlement-route": "cx-vip-entitlement-route",
  "cx-vuln-report-intake-triage": "cx-vuln-report-intake-triage",
  "first-response-template-qa": "first-response-template-qa",
  "kb-freshness-audit": "kb-freshness-audit",
  "macro-var-fill-check": "macro-var-fill-check",
  "onboarding-ticket-route": "onboarding-ticket-route",
  "onet-11307-review-customer-accounts-whether-payments": "onet-11307-review-customer-accounts-whether-payments",
  "onet-11363-review-documents-production-schedules-orders": "onet-11363-review-documents-production-schedules-orders",
  "onet-11370-distribute-production-schedules-orders-department": "onet-11370-distribute-production-schedules-orders-department",
  "onet-11371-compile-production-rates-progress-inventories": "onet-11371-compile-production-rates-progress-inventories",
  "onet-11377-compile-prepare-documentation-production-sequence": "onet-11377-compile-prepare-documentation-production-sequence",
  "onet-13288-read-job-orders-type-done": "onet-13288-read-job-orders-type-done",
  "onet-20438-schedule-tests-patients-lab-rays": "onet-20438-schedule-tests-patients-lab-rays",
  "onet-21078-prepare-proofread-process-legal-documents": "onet-21078-prepare-proofread-process-legal-documents",
  "onet-23275-prepare-issue-orders-court-probation": "onet-23275-prepare-issue-orders-court-probation",
  "onet-23278-record-case-dispositions-court-orders": "onet-23278-record-case-dispositions-court-orders",
  "onet-2474-record-about-financial-status-customers": "onet-2474-record-about-financial-status-customers",
  "onet-2480-perform-various-administrative-functions-assigned": "onet-2480-perform-various-administrative-functions-assigned",
  "onet-2531-prepare-purchase-orders-send-copies": "onet-2531-prepare-purchase-orders-send-copies",
  "onet-2536-review-requisition-orders-verify-accuracy": "onet-2536-review-requisition-orders-verify-accuracy"
}
REQ_FIELDS = {
  "cx-vip-entitlement-route": [
    "arr_cents",
    "vip_min",
    "tam_avail"
  ],
  "cx-vuln-report-intake-triage": [
    "cvss_x10",
    "has_asset",
    "ack_hrs"
  ],
  "first-response-template-qa": [
    "greet_ok",
    "next_step",
    "tone_hits"
  ],
  "kb-freshness-audit": [
    "art_cnt",
    "stale_cnt",
    "broken_cmd"
  ],
  "macro-var-fill-check": [
    "vars_tot",
    "vars_filled",
    "raw_braces"
  ],
  "onboarding-ticket-route": [
    "seats",
    "sso_req",
    "mig_req"
  ],
  "onet-11307-review-customer-accounts-whether-payments": [
    "due_cents",
    "paid_cents",
    "days_past"
  ],
  "onet-11363-review-documents-production-schedules-orders": [
    "orders_cnt",
    "staff_cnt",
    "cap_per_staff"
  ],
  "onet-11370-distribute-production-schedules-orders-department": [
    "depts_req",
    "depts_sent",
    "acked"
  ],
  "onet-11371-compile-production-rates-progress-inventories": [
    "units_made",
    "hours_run",
    "mat_start",
    "mat_used"
  ],
  "onet-11377-compile-prepare-documentation-production-sequence": [
    "steps_cnt",
    "docs_done",
    "trans_ok"
  ],
  "onet-13288-read-job-orders-type-done": [
    "qty",
    "mat_per_u",
    "stock_avail"
  ],
  "onet-20438-schedule-tests-patients-lab-rays": [
    "has_order",
    "fasting_ok",
    "slot_min"
  ],
  "onet-21078-prepare-proofread-process-legal-documents": [
    "pages",
    "typos",
    "citations_ok"
  ],
  "onet-23275-prepare-issue-orders-court-probation": [
    "judge_sign",
    "sealed",
    "days_due"
  ],
  "onet-23278-record-case-dispositions-court-orders": [
    "fee_cents",
    "paid_cents",
    "plan_months"
  ],
  "onet-2474-record-about-financial-status-customers": [
    "owed_cents",
    "coll_cents",
    "dunning_step"
  ],
  "onet-2480-perform-various-administrative-functions-assigned": [
    "accts_cnt",
    "tasks_done",
    "tasks_tot"
  ],
  "onet-2531-prepare-purchase-orders-send-copies": [
    "po_cnt",
    "sent_sup",
    "sent_dept"
  ],
  "onet-2536-review-requisition-orders-verify-accuracy": [
    "lines_cnt",
    "acc_ok",
    "spec_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-vip-entitlement-route": [
    "arr_cents",
    "tam_avail",
    "vip_min"
  ],
  "cx-vuln-report-intake-triage": [
    "ack_hrs",
    "cvss_x10",
    "has_asset"
  ],
  "first-response-template-qa": [
    "greet_ok",
    "next_step",
    "tone_hits"
  ],
  "kb-freshness-audit": [
    "art_cnt",
    "broken_cmd",
    "stale_cnt"
  ],
  "macro-var-fill-check": [
    "raw_braces",
    "vars_filled",
    "vars_tot"
  ],
  "onboarding-ticket-route": [
    "mig_req",
    "seats",
    "sso_req"
  ],
  "onet-11307-review-customer-accounts-whether-payments": [
    "days_past",
    "due_cents",
    "paid_cents"
  ],
  "onet-11363-review-documents-production-schedules-orders": [
    "cap_per_staff",
    "orders_cnt",
    "staff_cnt"
  ],
  "onet-11370-distribute-production-schedules-orders-department": [
    "acked",
    "depts_req",
    "depts_sent"
  ],
  "onet-11371-compile-production-rates-progress-inventories": [
    "hours_run",
    "mat_start",
    "mat_used",
    "units_made"
  ],
  "onet-11377-compile-prepare-documentation-production-sequence": [
    "docs_done",
    "steps_cnt",
    "trans_ok"
  ],
  "onet-13288-read-job-orders-type-done": [
    "mat_per_u",
    "qty",
    "stock_avail"
  ],
  "onet-20438-schedule-tests-patients-lab-rays": [
    "fasting_ok",
    "has_order",
    "slot_min"
  ],
  "onet-21078-prepare-proofread-process-legal-documents": [
    "citations_ok",
    "pages",
    "typos"
  ],
  "onet-23275-prepare-issue-orders-court-probation": [
    "days_due",
    "judge_sign",
    "sealed"
  ],
  "onet-23278-record-case-dispositions-court-orders": [
    "fee_cents",
    "paid_cents",
    "plan_months"
  ],
  "onet-2474-record-about-financial-status-customers": [
    "coll_cents",
    "dunning_step",
    "owed_cents"
  ],
  "onet-2480-perform-various-administrative-functions-assigned": [
    "accts_cnt",
    "tasks_done",
    "tasks_tot"
  ],
  "onet-2531-prepare-purchase-orders-send-copies": [
    "po_cnt",
    "sent_dept",
    "sent_sup"
  ],
  "onet-2536-review-requisition-orders-verify-accuracy": [
    "acc_ok",
    "lines_cnt",
    "spec_ok"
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

    def fn_check_vip(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["arr_cents"], 0, 10**11)
        m = u.int_in(d["vip_min"], 100, 10**11)
        t = d["tam_avail"]
        if a is None or m is None or not isinstance(t, bool):
            return u.inv(tid, "bad_input")
        v = a >= m
        rt = "standard" if not v else ("tam_fast" if t else "vip_queue")
        return {
            "task_id": tid,
            "status": "valid",
            "is_vip": v,
            "route": rt,
        }

    def fn_check_vln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cvss_x10"], 0, 100)
        a = d["has_asset"]
        h = u.int_in(d["ack_hrs"], 0, 720)
        if c is None or not isinstance(a, bool) or h is None:
            return u.inv(tid, "bad_input")
        if c >= 90:
            sv = "crit"
        elif c >= 70:
            sv = "high"
        elif c >= 40:
            sv = "med"
        else:
            sv = "low"
        ok_h = h <= 24
        return {
            "task_id": tid,
            "status": "valid",
            "sev": sv,
            "ack_sla_ok": ok_h,
            "intake_ok": a and ok_h,
        }

    def fn_check_frq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g, n = d["greet_ok"], d["next_step"]
        t = u.int_in(d["tone_hits"], 0, 20)
        if not isinstance(g, bool) or not isinstance(n, bool) or t is None:
            return u.inv(tid, "bad_input")
        pen = 20 - t * 10
        sc = (40 if g else 0) + (40 if n else 0) + (pen if pen > 0 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "qa_score": sc,
            "send_ready": sc == 100,
        }

    def fn_check_kbf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["art_cnt"], 1, 10000)
        s = u.int_in(d["stale_cnt"], 0, 10000)
        b = u.int_in(d["broken_cmd"], 0, 10000)
        if any(x is None for x in (a, s, b)) or s > a:
            return u.inv(tid, "bad_input")
        fb = rhe((a - s) * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "fresh_bps": fb,
            "kb_healthy": (fb >= 9000) and (b == 0),
        }

    def fn_check_mac(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["vars_tot"], 0, 100)
        f = u.int_in(d["vars_filled"], 0, 100)
        r = u.int_in(d["raw_braces"], 0, 100)
        if any(x is None for x in (t, f, r)) or f > t:
            return u.inv(tid, "bad_input")
        rem = t - f
        return {
            "task_id": tid,
            "status": "valid",
            "unfilled": rem,
            "zero_placeholder": rem == 0 and r == 0,
        }

    CHECK_FNS = {
        "cx-vip-entitlement-route": fn_check_vip,
        "cx-vuln-report-intake-triage": fn_check_vln,
        "first-response-template-qa": fn_check_frq,
        "kb-freshness-audit": fn_check_kbf,
        "macro-var-fill-check": fn_check_mac,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_onbr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["seats"], 1, 50000)
        s = d["sso_req"]
        m = d["mig_req"]
        if n is None or not isinstance(s, bool) or not isinstance(m, bool):
            return u.inv(tid, "bad_input")
        iq = "enterprise_impl" if (n >= 100 or (s and m)) else ("guided_impl" if (n >= 20 or s or m) else "self_serve")
        return {
            "task_id": tid,
            "status": "valid",
            "impl_queue": iq,
            "milestones": 3 + int(s) + int(m),
        }

    def fn_check_payc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["due_cents"], 1, 10**10)
        b = u.int_in(d["paid_cents"], 0, 10**10)
        c = u.int_in(d["days_past"], 0, 3650)
        if any(x is None for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        rem = a - b if a > b else 0
        return {
            "task_id": tid,
            "status": "valid",
            "bal_cents": rem,
            "paid_full": rem == 0,
            "delinquent": (rem >= 1) and (c >= 30),
        }

    def fn_check_psch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["orders_cnt"], 1, 100000)
        s = u.int_in(d["staff_cnt"], 1, 5000)
        c = u.int_in(d["cap_per_staff"], 1, 500)
        if any(x is None for x in (o, s, c)):
            return u.inv(tid, "bad_input")
        tot = s * c
        bk = o - tot if o > tot else 0
        return {
            "task_id": tid,
            "status": "valid",
            "shift_cap": tot,
            "backlog": bk,
            "staffed_ok": bk == 0,
        }

    def fn_check_odst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["depts_req"], 1, 100)
        s = u.int_in(d["depts_sent"], 0, 100)
        a = u.int_in(d["acked"], 0, 100)
        if any(x is None for x in (r, s, a)) or s > r or a > s:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unsent": r - s,
            "unacked": r - a,
            "dist_complete": r == a,
        }

    def fn_check_pcmp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units_made"], 0, 10**7)
        hr = u.int_in(d["hours_run"], 1, 10000)
        ms = u.int_in(d["mat_start"], 1, 10**7)
        mu = u.int_in(d["mat_used"], 0, 10**7)
        if any(x is None for x in (un, hr, ms, mu)) or mu > ms:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "uph": rhe(un, hr),
            "mat_rem": ms - mu,
        }

    CHECK_FNS = {
        "onboarding-ticket-route": fn_check_onbr,
        "onet-11307-review-customer-accounts-whether-payments": fn_check_payc,
        "onet-11363-review-documents-production-schedules-orders": fn_check_psch,
        "onet-11370-distribute-production-schedules-orders-department": fn_check_odst,
        "onet-11371-compile-production-rates-progress-inventories": fn_check_pcmp,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_seqd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["steps_cnt"], 1, 500)
        dn = u.int_in(d["docs_done"], 0, 500)
        t = d["trans_ok"]
        if s is None or dn is None or dn > s or not isinstance(t, bool):
            return u.inv(tid, "bad_input")
        rem = s - dn
        return {
            "task_id": tid,
            "status": "valid",
            "pending_docs": rem,
            "seq_ready": rem == 0 and t,
        }

    def fn_check_jobo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["qty"], 1, 100000)
        m = u.int_in(d["mat_per_u"], 1, 10000)
        s = u.int_in(d["stock_avail"], 0, 10**9)
        if any(x is None for x in (q, m, s)):
            return u.inv(tid, "bad_input")
        req_m = q * m
        sh = req_m - s if req_m > s else 0
        return {
            "task_id": tid,
            "status": "valid",
            "mat_needed": req_m,
            "shortage": sh,
            "can_start": sh == 0,
        }

    def fn_check_patt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h, f = d["has_order"], d["fasting_ok"]
        m = u.int_in(d["slot_min"], 10, 240)
        if not isinstance(h, bool) or not isinstance(f, bool) or m is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "bookable": h and f,
            "slot_min": m,
        }

    def fn_check_legd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pages"], 1, 2000)
        t = u.int_in(d["typos"], 0, 1000)
        c = d["citations_ok"]
        if p is None or t is None or not isinstance(c, bool):
            return u.inv(tid, "bad_input")
        cl = t == 0
        return {
            "task_id": tid,
            "status": "valid",
            "proof_clean": cl,
            "file_ready": cl and c,
        }

    def fn_check_crto(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        j, s = d["judge_sign"], d["sealed"]
        dy = u.int_in(d["days_due"], 0, 365)
        if not isinstance(j, bool) or not isinstance(s, bool) or dy is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "issuable": j and s,
            "urgent": dy < 4,
        }

    CHECK_FNS = {
        "onet-11377-compile-prepare-documentation-production-sequence": fn_check_seqd,
        "onet-13288-read-job-orders-type-done": fn_check_jobo,
        "onet-20438-schedule-tests-patients-lab-rays": fn_check_patt,
        "onet-21078-prepare-proofread-process-legal-documents": fn_check_legd,
        "onet-23275-prepare-issue-orders-court-probation": fn_check_crto,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_cfee(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fee_cents"], 100, 10**8)
        p = u.int_in(d["paid_cents"], 0, 10**8)
        m = u.int_in(d["plan_months"], 1, 60)
        if any(x is None for x in (f, p, m)) or p > f:
            return u.inv(tid, "bad_input")
        rem = f - p
        return {
            "task_id": tid,
            "status": "valid",
            "bal_cents": rem,
            "monthly_cents": 0 if rem == 0 else rhe(rem, m),
            "settled": rem == 0,
        }

    def fn_check_colr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["owed_cents"], 1, 10**10)
        c = u.int_in(d["coll_cents"], 0, 10**10)
        s = u.int_in(d["dunning_step"], 0, 5)
        if any(x is None for x in (o, c, s)) or c > o:
            return u.inv(tid, "bad_input")
        rem = o - c
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cents": rem,
            "rec_bps": rhe(c * 10000, o),
            "escalate_agency": (rem >= 1) and (s >= 4),
        }

    def fn_check_adma(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["accts_cnt"], 1, 1000)
        dn = u.int_in(d["tasks_done"], 0, 10000)
        tt = u.int_in(d["tasks_tot"], 1, 10000)
        if any(x is None for x in (a, dn, tt)) or dn > tt:
            return u.inv(tid, "bad_input")
        op = tt - dn
        return {
            "task_id": tid,
            "status": "valid",
            "open_tasks": op,
            "done_bps": rhe(dn * 10000, tt),
            "all_clear": op == 0,
        }

    def fn_check_pos(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["po_cnt"], 1, 5000)
        s = u.int_in(d["sent_sup"], 0, 5000)
        dp = u.int_in(d["sent_dept"], 0, 5000)
        if any(x is None for x in (p, s, dp)) or s > p or dp > p:
            return u.inv(tid, "bad_input")
        r1 = p - s
        r2 = p - dp
        return {
            "task_id": tid,
            "status": "valid",
            "sup_rem": r1,
            "dept_rem": r2,
            "copies_done": (r1 == 0) and (r2 == 0),
        }

    def fn_check_reqv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lines_cnt"], 1, 1000)
        a, s = d["acc_ok"], d["spec_ok"]
        if l is None or not isinstance(a, bool) or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "verified": a and s,
            "lines_cnt": l,
        }

    CHECK_FNS = {
        "onet-23278-record-case-dispositions-court-orders": fn_check_cfee,
        "onet-2474-record-about-financial-status-customers": fn_check_colr,
        "onet-2480-perform-various-administrative-functions-assigned": fn_check_adma,
        "onet-2531-prepare-purchase-orders-send-copies": fn_check_pos,
        "onet-2536-review-requisition-orders-verify-accuracy": fn_check_reqv,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Incoming ticket org ID + CRM entitlement table to dedicated TAM & SLA fast-track": "cx-vip-entitlement-route",
  "Inbound security disclosure email to asset, CVSS vector & 24h ack SLA packet": "cx-vuln-report-intake-triage",
  "Draft agent reply + policy rules to pre-send QA scorecard JSON": "first-response-template-qa",
  "Help-center articles + current UI/CLI spec to stale-doc report": "kb-freshness-audit",
  "Support macro + ticket context to zero-placeholder reply draft": "macro-var-fill-check",
  "New-customer intake form to implementation queue & milestone JSON": "onboarding-ticket-route",
  "Review customer accounts to determine whether payments are made": "onet-11307-review-customer-accounts-whether-payments",
  "Review documents, such as production schedules, work orders, or staffing tables": "onet-11363-review-documents-production-schedules-orders",
  "Distribute production schedules or work orders to departments": "onet-11370-distribute-production-schedules-orders-department",
  "Compile information, such as production rates and progress, materials inventories, materials used": "onet-11371-compile-production-rates-progress-inventories",
  "Compile and prepare documentation related to production sequences, transportation, personnel schedules": "onet-11377-compile-prepare-documentation-production-sequence",
  "Read job orders to determine the type of work to be done, the quantities to be produced, and the materials needed": "onet-13288-read-job-orders-type-done",
  "Schedule tests or procedures for patients, such as lab work or x-rays, based on physician orders": "onet-20438-schedule-tests-patients-lab-rays",
  "Prepare, proofread, or process legal documents": "onet-21078-prepare-proofread-process-legal-documents",
  "Prepare and issue orders of the court": "onet-23275-prepare-issue-orders-court-probation",
  "Record case dispositions, court orders, or arrangements made for payment of court fees": "onet-23278-record-case-dispositions-court-orders",
  "Record information about financial status of customers and status of collection efforts": "onet-2474-record-about-financial-status-customers",
  "Perform various administrative functions for assigned accounts": "onet-2480-perform-various-administrative-functions-assigned",
  "Prepare purchase orders and send copies to suppliers and to departments originating requests": "onet-2531-prepare-purchase-orders-send-copies",
  "Review requisition orders to verify accuracy, terminology, and specifications": "onet-2536-review-requisition-orders-verify-accuracy"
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
