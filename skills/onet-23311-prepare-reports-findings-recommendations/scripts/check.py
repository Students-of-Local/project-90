#!/usr/bin/env python3
"""Clean-room independent verifier for onet-23311-prepare-reports-findings-recommendations."""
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
  "onet-23311-prepare-reports-findings-recommendations": "onet-23311-prepare-reports-findings-recommendations",
  "onet-23954-prepare-file-payroll-tax-returns": "onet-23954-prepare-file-payroll-tax-returns",
  "onet-2483-trace-delinquent-customers-new-addresses": "onet-2483-trace-delinquent-customers-new-addresses",
  "onet-2486-check-figures-postings-documents-correct": "onet-2486-check-figures-postings-documents-correct",
  "onet-2490-classify-record-summarize-numerical-financial": "onet-2490-classify-record-summarize-numerical-financial",
  "onet-2491-calculate-prepare-issue-bills-invoices": "onet-2491-calculate-prepare-issue-bills-invoices",
  "onet-2492-compile-statistical-financial-accounting-auditing": "onet-2492-compile-statistical-financial-accounting-auditing",
  "onet-2493-code-documents-according-company": "onet-2493-code-documents-according-company",
  "onet-2496-reconcile-note-report-discrepancies-found": "onet-2496-reconcile-note-report-discrepancies-found",
  "onet-2497-perform-financial-calculations-amounts-due": "onet-2497-perform-financial-calculations-amounts-due",
  "onet-2499-prepare-bank-deposits-compiling-data": "onet-2499-prepare-bank-deposits-compiling-data",
  "onet-2500-receive-record-bank-cash-checks": "onet-2500-receive-record-bank-cash-checks",
  "onet-2501-calculate-prepare-checks-utilities-taxes": "onet-2501-calculate-prepare-checks-utilities-taxes",
  "onet-2503-reconcile-records-bank-transactions": "onet-2503-reconcile-records-bank-transactions",
  "onet-2504-prepare-trial-balances-books": "onet-2504-prepare-trial-balances-books",
  "onet-2505-monitor-status-loans-accounts-payments": "onet-2505-monitor-status-loans-accounts-payments",
  "onet-2507-compile-budget-data-documents-estimated": "onet-2507-compile-budget-data-documents-estimated",
  "onet-2508-calculate-costs-overhead-expenses-estimates": "onet-2508-calculate-costs-overhead-expenses-estimates",
  "onet-2509-match-order-forms-invoices-record": "onet-2509-match-order-forms-invoices-record",
  "onet-2510-complete-submit-tax-forms-returns": "onet-2510-complete-submit-tax-forms-returns"
}
REQ_FIELDS = {
  "onet-23311-prepare-reports-findings-recommendations": [
    "issues",
    "crit_cnt",
    "closed_cnt"
  ],
  "onet-23954-prepare-file-payroll-tax-returns": [
    "gross_pay",
    "fica_bps",
    "fed_wh"
  ],
  "onet-2483-trace-delinquent-customers-new-addresses": [
    "acct_bal",
    "trace_fee",
    "hit_bps"
  ],
  "onet-2486-check-figures-postings-documents-correct": [
    "entries",
    "errors",
    "max_bps"
  ],
  "onet-2490-classify-record-summarize-numerical-financial": [
    "rev_list",
    "exp_list"
  ],
  "onet-2491-calculate-prepare-issue-bills-invoices": [
    "base_cents",
    "late_cents",
    "tax_bps"
  ],
  "onet-2492-compile-statistical-financial-accounting-auditing": [
    "vals"
  ],
  "onet-2493-code-documents-according-company": [
    "dept_id",
    "amt_cents",
    "cap_cents"
  ],
  "onet-2496-reconcile-note-report-discrepancies-found": [
    "sys_a",
    "sys_b",
    "tol_cents"
  ],
  "onet-2497-perform-financial-calculations-amounts-due": [
    "principal",
    "apr_bps",
    "days"
  ],
  "onet-2499-prepare-bank-deposits-compiling-data": [
    "cash_cents",
    "chk_list",
    "pos_total"
  ],
  "onet-2500-receive-record-bank-cash-checks": [
    "cash",
    "checks",
    "vouchers",
    "fee_cents"
  ],
  "onet-2501-calculate-prepare-checks-utilities-taxes": [
    "util_cents",
    "tax_cents",
    "other_cents",
    "avail_cents"
  ],
  "onet-2503-reconcile-records-bank-transactions": [
    "beg_bal",
    "deposits",
    "withdrawals",
    "stmt_end"
  ],
  "onet-2504-prepare-trial-balances-books": [
    "dr_list",
    "cr_list"
  ],
  "onet-2505-monitor-status-loans-accounts-payments": [
    "sched_pmt",
    "paid_pmt",
    "grace_days",
    "days_late"
  ],
  "onet-2507-compile-budget-data-documents-estimated": [
    "est_rev",
    "est_exp",
    "prior_net"
  ],
  "onet-2508-calculate-costs-overhead-expenses-estimates": [
    "mat_cents",
    "labor_cents",
    "ovh_bps"
  ],
  "onet-2509-match-order-forms-invoices-record": [
    "ord_qty",
    "inv_qty",
    "ord_unit",
    "inv_unit"
  ],
  "onet-2510-complete-submit-tax-forms-returns": [
    "wages",
    "wc_bps",
    "pen_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-23311-prepare-reports-findings-recommendations": [
    "closed_cnt",
    "crit_cnt",
    "issues"
  ],
  "onet-23954-prepare-file-payroll-tax-returns": [
    "fed_wh",
    "fica_bps",
    "gross_pay"
  ],
  "onet-2483-trace-delinquent-customers-new-addresses": [
    "acct_bal",
    "hit_bps",
    "trace_fee"
  ],
  "onet-2486-check-figures-postings-documents-correct": [
    "entries",
    "errors",
    "max_bps"
  ],
  "onet-2490-classify-record-summarize-numerical-financial": [
    "exp_list",
    "rev_list"
  ],
  "onet-2491-calculate-prepare-issue-bills-invoices": [
    "base_cents",
    "late_cents",
    "tax_bps"
  ],
  "onet-2492-compile-statistical-financial-accounting-auditing": [
    "vals"
  ],
  "onet-2493-code-documents-according-company": [
    "amt_cents",
    "cap_cents",
    "dept_id"
  ],
  "onet-2496-reconcile-note-report-discrepancies-found": [
    "sys_a",
    "sys_b",
    "tol_cents"
  ],
  "onet-2497-perform-financial-calculations-amounts-due": [
    "apr_bps",
    "days",
    "principal"
  ],
  "onet-2499-prepare-bank-deposits-compiling-data": [
    "cash_cents",
    "chk_list",
    "pos_total"
  ],
  "onet-2500-receive-record-bank-cash-checks": [
    "cash",
    "checks",
    "fee_cents",
    "vouchers"
  ],
  "onet-2501-calculate-prepare-checks-utilities-taxes": [
    "avail_cents",
    "other_cents",
    "tax_cents",
    "util_cents"
  ],
  "onet-2503-reconcile-records-bank-transactions": [
    "beg_bal",
    "deposits",
    "stmt_end",
    "withdrawals"
  ],
  "onet-2504-prepare-trial-balances-books": [
    "cr_list",
    "dr_list"
  ],
  "onet-2505-monitor-status-loans-accounts-payments": [
    "days_late",
    "grace_days",
    "paid_pmt",
    "sched_pmt"
  ],
  "onet-2507-compile-budget-data-documents-estimated": [
    "est_exp",
    "est_rev",
    "prior_net"
  ],
  "onet-2508-calculate-costs-overhead-expenses-estimates": [
    "labor_cents",
    "mat_cents",
    "ovh_bps"
  ],
  "onet-2509-match-order-forms-invoices-record": [
    "inv_qty",
    "inv_unit",
    "ord_qty",
    "ord_unit"
  ],
  "onet-2510-complete-submit-tax-forms-returns": [
    "pen_bps",
    "wages",
    "wc_bps"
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

    def fn_check_frpt2(tid, d, u):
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
        tot = u.int_in(d["issues"], 1, 10000)
        hi = u.int_in(d["crit_cnt"], 0, 10000)
        dn = u.int_in(d["closed_cnt"], 0, 10000)
        if any(x is None for x in (tot, hi, dn)) or hi > tot or dn > tot:
            return u.inv(tid, "bad_input")
        rem = tot - dn
        pct = rhe(dn * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": rem,
            "close_bps": pct,
            "urgent": (hi > 0) and (rem > 0),
        }

    def fn_check_ptax2(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gross_pay"], 0, 10**12)
        r = u.int_in(d["fica_bps"], 0, 2000)
        w = u.int_in(d["fed_wh"], 0, 10**12)
        if any(v is None for v in (g, r, w)):
            return u.inv(tid, "bad_input")
        fc = he(g * r, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "emp_fica": fc,
            "er_fica": fc,
            "total_deposit": w + fc + fc,
        }

    def fn_check_strc(tid, d, u):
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
        b = u.int_in(d["acct_bal"], 0, 10**12)
        f = u.int_in(d["trace_fee"], 0, 10**8)
        p = u.int_in(d["hit_bps"], 0, 10000)
        if any(x is None for x in (b, f, p)):
            return u.inv(tid, "bad_input")
        gross_ev = rhe(b * p, 10000)
        net = gross_ev - f
        return {
            "task_id": tid,
            "status": "valid",
            "exp_net": net,
            "pursue": net > 0,
        }

    def fn_check_pchk(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["entries"], 1, 10**7)
        e = u.int_in(d["errors"], 0, 10**7)
        cap = u.int_in(d["max_bps"], 0, 10000)
        if any(v is None for v in (n, e, cap)) or e > n:
            return u.inv(tid, "bad_input")
        rate = he(e * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_cnt": n - e,
            "err_bps": rate,
            "passed": rate <= cap,
        }

    def fn_check_fsum(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        rl = d["rev_list"]
        el = d["exp_list"]
        if type(rl) is not list or type(el) is not list or len(rl) > 200 or len(el) > 200:
            return u.inv(tid, "bad_input")
        r_vals = []
        for item in rl:
            v = u.int_in(item, 0, 10**11)
            if v is None:
                return u.inv(tid, "bad_input")
            r_vals.append(v)
        e_vals = []
        for item in el:
            v = u.int_in(item, 0, 10**11)
            if v is None:
                return u.inv(tid, "bad_input")
            e_vals.append(v)
        tr = sum(r_vals)
        te = sum(e_vals)
        ni = tr - te
        return {
            "task_id": tid,
            "status": "valid",
            "total_rev": tr,
            "total_exp": te,
            "net_inc": ni,
            "surplus": tr >= te,
        }

    CHECK_FNS = {
        "onet-23311-prepare-reports-findings-recommendations": fn_check_frpt2,
        "onet-23954-prepare-file-payroll-tax-returns": fn_check_ptax2,
        "onet-2483-trace-delinquent-customers-new-addresses": fn_check_strc,
        "onet-2486-check-figures-postings-documents-correct": fn_check_pchk,
        "onet-2490-classify-record-summarize-numerical-financial": fn_check_fsum,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_biss(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_cents"], 0, 10**11)
        l = u.int_in(d["late_cents"], 0, 10**10)
        r = u.int_in(d["tax_bps"], 0, 3000)
        if any(v is None for v in (b, l, r)):
            return u.inv(tid, "bad_input")
        tx = rhe(b * r, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_cents": tx,
            "total_bill": b + l + tx,
        }

    def fn_check_scmp(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["vals"]
        if type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        acc = 0
        lo = None
        hi = None
        for item in seq:
            v = u.int_in(item, -10**10, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            acc += v
            if lo is None or v < lo:
                lo = v
            if hi is None or v > hi:
                hi = v
        return {
            "task_id": tid,
            "status": "valid",
            "cnt": len(seq),
            "total": acc,
            "mean": rhe(acc, len(seq)),
            "span": hi - lo,
        }

    def fn_check_dcode(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dept = u.int_in(d["dept_id"], 10, 99)
        val = u.int_in(d["amt_cents"], 1, 10**11)
        lim = u.int_in(d["cap_cents"], 1, 10**11)
        if any(x is None for x in (dept, val, lim)):
            return u.inv(tid, "bad_input")
        if val > lim:
            code, ap, flag = dept * 100 + 90, "exec", True
        else:
            code, ap, flag = dept * 100 + 10, "std", False
        return {
            "task_id": tid,
            "status": "valid",
            "gl_prefix": code,
            "approval": ap,
            "needs_signoff": flag,
        }

    def fn_check_drec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["sys_a"], -10**12, 10**12)
        b = u.int_in(d["sys_b"], -10**12, 10**12)
        t = u.int_in(d["tol_cents"], 0, 10**9)
        if any(v is None for v in (a, b, t)):
            return u.inv(tid, "bad_input")
        diff = a - b
        mag = -diff if diff < 0 else diff
        return {
            "task_id": tid,
            "status": "valid",
            "gap": diff,
            "abs_gap": mag,
            "flag_report": mag > t,
        }

    def fn_check_fcal(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["principal"], 1, 10**12)
        r = u.int_in(d["apr_bps"], 0, 5000)
        t = u.int_in(d["days"], 0, 3650)
        if any(x is None for x in (p, r, t)):
            return u.inv(tid, "bad_input")
        acc = he(p * r * t, 365 * 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "interest": acc,
            "payoff": p + acc,
        }

    CHECK_FNS = {
        "onet-2491-calculate-prepare-issue-bills-invoices": fn_check_biss,
        "onet-2492-compile-statistical-financial-accounting-auditing": fn_check_scmp,
        "onet-2493-code-documents-according-company": fn_check_dcode,
        "onet-2496-reconcile-note-report-discrepancies-found": fn_check_drec,
        "onet-2497-perform-financial-calculations-amounts-due": fn_check_fcal,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_bdep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cash_cents"], 0, 10**11)
        p = u.int_in(d["pos_total"], 0, 10**11)
        seq = d["chk_list"]
        if c is None or p is None or type(seq) is not list or len(seq) > 200:
            return u.inv(tid, "bad_input")
        vals = []
        for item in seq:
            v = u.int_in(item, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        csum = sum(vals)
        tot = c + csum
        diff = tot - p
        return {
            "task_id": tid,
            "status": "valid",
            "chk_sum": csum,
            "deposit": tot,
            "over_short": diff,
            "exact": tot == p,
        }

    def fn_check_crec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["cash"], 0, 10**11)
        b = u.int_in(d["checks"], 0, 10**11)
        v = u.int_in(d["vouchers"], 0, 10**11)
        f = u.int_in(d["fee_cents"], 0, 10**8)
        if any(x is None for x in (a, b, v, f)):
            return u.inv(tid, "bad_input")
        dep = a + b
        return {
            "task_id": tid,
            "status": "valid",
            "gross_rcpt": dep + v,
            "bank_dep": dep,
            "net_dep": dep - f,
        }

    def fn_check_cprp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        u_c = u.int_in(d["util_cents"], 0, 10**11)
        t_c = u.int_in(d["tax_cents"], 0, 10**11)
        o_c = u.int_in(d["other_cents"], 0, 10**11)
        a_c = u.int_in(d["avail_cents"], 0, 10**12)
        if any(v is None for v in (u_c, t_c, o_c, a_c)):
            return u.inv(tid, "bad_input")
        out = u_c + t_c + o_c
        left = a_c - out
        return {
            "task_id": tid,
            "status": "valid",
            "total_checks": out,
            "rem_cash": left,
            "funded": left >= 0,
        }

    def fn_check_brec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["beg_bal"], -10**12, 10**12)
        i = u.int_in(d["deposits"], 0, 10**12)
        o = u.int_in(d["withdrawals"], 0, 10**12)
        e = u.int_in(d["stmt_end"], -10**12, 10**12)
        if any(x is None for x in (b, i, o, e)):
            return u.inv(tid, "bad_input")
        end_c = b + i - o
        gap = e - end_c
        return {
            "task_id": tid,
            "status": "valid",
            "calc_end": end_c,
            "diff": gap,
            "matched": gap == 0,
        }

    def fn_check_tbl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        drs = d["dr_list"]
        crs = d["cr_list"]
        if type(drs) is not list or type(crs) is not list or len(drs) < 1 or len(drs) > 200 or len(crs) < 1 or len(crs) > 200:
            return u.inv(tid, "bad_input")
        a = []
        for item in drs:
            v = u.int_in(item, 0, 10**11)
            if v is None:
                return u.inv(tid, "bad_input")
            a.append(v)
        b = []
        for item in crs:
            v = u.int_in(item, 0, 10**11)
            if v is None:
                return u.inv(tid, "bad_input")
            b.append(v)
        sa, sb = sum(a), sum(b)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_dr": sa,
            "tot_cr": sb,
            "out_of_bal": sa - sb,
            "in_balance": sa == sb,
        }

    CHECK_FNS = {
        "onet-2499-prepare-bank-deposits-compiling-data": fn_check_bdep,
        "onet-2500-receive-record-bank-cash-checks": fn_check_crec,
        "onet-2501-calculate-prepare-checks-utilities-taxes": fn_check_cprp,
        "onet-2503-reconcile-records-bank-transactions": fn_check_brec,
        "onet-2504-prepare-trial-balances-books": fn_check_tbl,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_lmon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sched_pmt"], 1, 10**11)
        p = u.int_in(d["paid_pmt"], 0, 10**11)
        g = u.int_in(d["grace_days"], 0, 60)
        l = u.int_in(d["days_late"], 0, 3650)
        if any(v is None for v in (s, p, g, l)):
            return u.inv(tid, "bad_input")
        gap = s - p if s > p else 0
        late = (gap > 0) or (l > g)
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall": gap,
            "delinquent": late,
        }

    def fn_check_bcmp2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["est_rev"], 0, 10**12)
        e = u.int_in(d["est_exp"], 0, 10**12)
        p = u.int_in(d["prior_net"], -10**12, 10**12)
        if any(x is None for x in (r, e, p)):
            return u.inv(tid, "bad_input")
        net = r - e
        diff = net - p
        return {
            "task_id": tid,
            "status": "valid",
            "proj_net": net,
            "yoy_delta": diff,
            "improving": net >= p,
        }

    def fn_check_oest(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mat_cents"], 0, 10**11)
        l = u.int_in(d["labor_cents"], 0, 10**11)
        r = u.int_in(d["ovh_bps"], 0, 20000)
        if any(v is None for v in (m, l, r)):
            return u.inv(tid, "bad_input")
        base = m + l
        add = rhe(base * r, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "direct_cost": base,
            "overhead": add,
            "total_est": base + add,
        }

    def fn_check_pinv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["ord_qty"], 1, 10**6)
        b = u.int_in(d["inv_qty"], 0, 10**6)
        c = u.int_in(d["ord_unit"], 1, 10**7)
        e = u.int_in(d["inv_unit"], 1, 10**7)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        po = a * c
        iv = b * e
        return {
            "task_id": tid,
            "status": "valid",
            "ord_total": po,
            "inv_total": iv,
            "diff_cents": iv - po,
            "exact_match": (a == b) and (c == e),
        }

    def fn_check_tsub(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wages"], 0, 10**12)
        r1 = u.int_in(d["wc_bps"], 0, 2000)
        r2 = u.int_in(d["pen_bps"], 0, 3000)
        if any(v is None for v in (w, r1, r2)):
            return u.inv(tid, "bad_input")
        c1 = he(w * r1, 10000)
        c2 = he(w * r2, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "wc_due": c1,
            "pension_due": c2,
            "total_remit": c1 + c2,
        }

    CHECK_FNS = {
        "onet-2505-monitor-status-loans-accounts-payments": fn_check_lmon,
        "onet-2507-compile-budget-data-documents-estimated": fn_check_bcmp2,
        "onet-2508-calculate-costs-overhead-expenses-estimates": fn_check_oest,
        "onet-2509-match-order-forms-invoices-record": fn_check_pinv,
        "onet-2510-complete-submit-tax-forms-returns": fn_check_tsub,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare reports of findings and recommendations": "onet-23311-prepare-reports-findings-recommendations",
  "Prepare and file payroll tax returns": "onet-23954-prepare-file-payroll-tax-returns",
  "Trace delinquent customers to new addresses by inquiring at post offices, telephone companies, credit bureaus": "onet-2483-trace-delinquent-customers-new-addresses",
  "Check figures, postings, and documents for correct entry, mathematical accuracy, and proper codes": "onet-2486-check-figures-postings-documents-correct",
  "Classify, record, and summarize numerical and financial data to compile and keep financial records": "onet-2490-classify-record-summarize-numerical-financial",
  "Calculate, prepare, and issue bills, invoices, account statements": "onet-2491-calculate-prepare-issue-bills-invoices",
  "Compile statistical, financial, accounting": "onet-2492-compile-statistical-financial-accounting-auditing",
  "Code documents according to company procedures": "onet-2493-code-documents-according-company",
  "Reconcile or note and report discrepancies found in records": "onet-2496-reconcile-note-report-discrepancies-found",
  "Perform financial calculations, such as amounts due, interest charges, balances, discounts, equity, and principal": "onet-2497-perform-financial-calculations-amounts-due",
  "Prepare bank deposits by compiling data from cashiers, verifying and balancing receipts, and sending cash, checks": "onet-2499-prepare-bank-deposits-compiling-data",
  "Receive, record, and bank cash, checks, and vouchers": "onet-2500-receive-record-bank-cash-checks",
  "Calculate and prepare checks for utilities, taxes, and other payments": "onet-2501-calculate-prepare-checks-utilities-taxes",
  "Reconcile records of bank transactions": "onet-2503-reconcile-records-bank-transactions",
  "Prepare trial balances of books": "onet-2504-prepare-trial-balances-books",
  "Monitor status of loans and accounts to ensure that payments are up to date": "onet-2505-monitor-status-loans-accounts-payments",
  "Compile budget data and documents, based on estimated revenues and expenses and previous budgets": "onet-2507-compile-budget-data-documents-estimated",
  "Calculate costs of materials, overhead, and other expenses, based on estimates, quotations and price lists": "onet-2508-calculate-costs-overhead-expenses-estimates",
  "Match order forms with invoices, and record the necessary information": "onet-2509-match-order-forms-invoices-record",
  "Complete and submit tax forms and returns, workers' compensation forms, pension contribution forms": "onet-2510-complete-submit-tax-forms-returns"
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
