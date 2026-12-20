#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2511-maintain-inventory-records."""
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
  "onet-2511-maintain-inventory-records": "onet-2511-maintain-inventory-records",
  "onet-2514-prepare-purchase-orders-expense-reports": "onet-2514-prepare-purchase-orders-expense-reports",
  "onet-2515-process-issue-employee-paychecks-statements": "onet-2515-process-issue-employee-paychecks-statements",
  "onet-2516-compute-wages-deductions-enter-data": "onet-2516-compute-wages-deductions-enter-data",
  "onet-2517-compile-employee-time-production-payroll": "onet-2517-compile-employee-time-production-payroll",
  "onet-2518-review-time-sheets-charts-wage": "onet-2518-review-time-sheets-charts-wage",
  "onet-2519-verify-attendance-hours-worked-pay": "onet-2519-verify-attendance-hours-worked-pay",
  "onet-2520-record-employee-exemptions-transfers-resignations": "onet-2520-record-employee-exemptions-transfers-resignations",
  "onet-2521-issue-record-adjustments-pay-previous": "onet-2521-issue-record-adjustments-pay-previous",
  "onet-2527-complete-verify-process-forms-documentation": "onet-2527-complete-verify-process-forms-documentation",
  "onet-2528-prepare-balance-period-end-reports": "onet-2528-prepare-balance-period-end-reports",
  "onet-2529-compile-statistical-reports-statements-summaries": "onet-2529-compile-statistical-reports-statements-summaries",
  "onet-2540-calculate-costs-orders-charge-forward": "onet-2540-calculate-costs-orders-charge-forward",
  "onet-2541-check-shipments-they-arrive-orders": "onet-2541-check-shipments-they-arrive-orders",
  "onet-2546-monitor-house-inventory-movement-complete": "onet-2546-monitor-house-inventory-movement-complete",
  "onet-2549-balance-currency-coin-checks-cash": "onet-2549-balance-currency-coin-checks-cash",
  "onet-2552-examine-checks-endorsements-verify-dates": "onet-2552-examine-checks-endorsements-verify-dates",
  "onet-2555-identify-transaction-mistakes-debits-credits": "onet-2555-identify-transaction-mistakes-debits-credits",
  "onet-2565-sort-file-deposit-slips-checks": "onet-2565-sort-file-deposit-slips-checks",
  "onet-2573-issue-checks-bond-owners-settlement": "onet-2573-issue-checks-bond-owners-settlement"
}
REQ_FIELDS = {
  "onet-2511-maintain-inventory-records": [
    "beg_qty",
    "rcvd_qty",
    "sold_qty",
    "min_qty"
  ],
  "onet-2514-prepare-purchase-orders-expense-reports": [
    "po_lines",
    "exp_lines",
    "budget"
  ],
  "onet-2515-process-issue-employee-paychecks-statements": [
    "gross",
    "fed_tax",
    "state_tax",
    "ben_ded"
  ],
  "onet-2516-compute-wages-deductions-enter-data": [
    "hrs",
    "rate_cents",
    "pretax",
    "tax_bps"
  ],
  "onet-2517-compile-employee-time-production-payroll": [
    "units",
    "piece_cents",
    "base_cents"
  ],
  "onet-2518-review-time-sheets-charts-wage": [
    "logged_hrs",
    "paid_hrs",
    "rate_cents"
  ],
  "onet-2519-verify-attendance-hours-worked-pay": [
    "sched_days",
    "worked_days",
    "pto_days"
  ],
  "onet-2520-record-employee-exemptions-transfers-resignations": [
    "headcount",
    "hires",
    "terms"
  ],
  "onet-2521-issue-record-adjustments-pay-previous": [
    "old_rate",
    "new_rate",
    "retro_hrs"
  ],
  "onet-2527-complete-verify-process-forms-documentation": [
    "req_docs",
    "rcvd_docs",
    "verified_docs"
  ],
  "onet-2528-prepare-balance-period-end-reports": [
    "pay_reg",
    "bank_ach",
    "man_chk"
  ],
  "onet-2529-compile-statistical-reports-statements-summaries": [
    "emp_cnt",
    "tot_pay",
    "tot_ben"
  ],
  "onet-2540-calculate-costs-orders-charge-forward": [
    "units",
    "unit_cents",
    "freight",
    "handling"
  ],
  "onet-2541-check-shipments-they-arrive-orders": [
    "exp_qty",
    "rcvd_qty",
    "dmg_qty"
  ],
  "onet-2546-monitor-house-inventory-movement-complete": [
    "src_qty",
    "dst_qty",
    "move_qty"
  ],
  "onet-2549-balance-currency-coin-checks-cash": [
    "bills",
    "coins",
    "checks",
    "float_amt",
    "sales"
  ],
  "onet-2552-examine-checks-endorsements-verify-dates": [
    "age_days",
    "signed",
    "amt_match"
  ],
  "onet-2555-identify-transaction-mistakes-debits-credits": [
    "dr_sum",
    "cr_sum"
  ],
  "onet-2565-sort-file-deposit-slips-checks": [
    "slips",
    "checks",
    "per_folder"
  ],
  "onet-2573-issue-checks-bond-owners-settlement": [
    "par_cents",
    "coup_bps",
    "acc_days",
    "fee_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2511-maintain-inventory-records": [
    "beg_qty",
    "min_qty",
    "rcvd_qty",
    "sold_qty"
  ],
  "onet-2514-prepare-purchase-orders-expense-reports": [
    "budget",
    "exp_lines",
    "po_lines"
  ],
  "onet-2515-process-issue-employee-paychecks-statements": [
    "ben_ded",
    "fed_tax",
    "gross",
    "state_tax"
  ],
  "onet-2516-compute-wages-deductions-enter-data": [
    "hrs",
    "pretax",
    "rate_cents",
    "tax_bps"
  ],
  "onet-2517-compile-employee-time-production-payroll": [
    "base_cents",
    "piece_cents",
    "units"
  ],
  "onet-2518-review-time-sheets-charts-wage": [
    "logged_hrs",
    "paid_hrs",
    "rate_cents"
  ],
  "onet-2519-verify-attendance-hours-worked-pay": [
    "pto_days",
    "sched_days",
    "worked_days"
  ],
  "onet-2520-record-employee-exemptions-transfers-resignations": [
    "headcount",
    "hires",
    "terms"
  ],
  "onet-2521-issue-record-adjustments-pay-previous": [
    "new_rate",
    "old_rate",
    "retro_hrs"
  ],
  "onet-2527-complete-verify-process-forms-documentation": [
    "rcvd_docs",
    "req_docs",
    "verified_docs"
  ],
  "onet-2528-prepare-balance-period-end-reports": [
    "bank_ach",
    "man_chk",
    "pay_reg"
  ],
  "onet-2529-compile-statistical-reports-statements-summaries": [
    "emp_cnt",
    "tot_ben",
    "tot_pay"
  ],
  "onet-2540-calculate-costs-orders-charge-forward": [
    "freight",
    "handling",
    "unit_cents",
    "units"
  ],
  "onet-2541-check-shipments-they-arrive-orders": [
    "dmg_qty",
    "exp_qty",
    "rcvd_qty"
  ],
  "onet-2546-monitor-house-inventory-movement-complete": [
    "dst_qty",
    "move_qty",
    "src_qty"
  ],
  "onet-2549-balance-currency-coin-checks-cash": [
    "bills",
    "checks",
    "coins",
    "float_amt",
    "sales"
  ],
  "onet-2552-examine-checks-endorsements-verify-dates": [
    "age_days",
    "amt_match",
    "signed"
  ],
  "onet-2555-identify-transaction-mistakes-debits-credits": [
    "cr_sum",
    "dr_sum"
  ],
  "onet-2565-sort-file-deposit-slips-checks": [
    "checks",
    "per_folder",
    "slips"
  ],
  "onet-2573-issue-checks-bond-owners-settlement": [
    "acc_days",
    "coup_bps",
    "fee_cents",
    "par_cents"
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

    def fn_check_irec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["beg_qty"], 0, 10**7)
        r = u.int_in(d["rcvd_qty"], 0, 10**7)
        s = u.int_in(d["sold_qty"], 0, 10**7)
        m = u.int_in(d["min_qty"], 0, 10**7)
        if any(x is None for x in (b, r, s, m)) or s > b + r:
            return u.inv(tid, "bad_input")
        rem = b + r - s
        gap = m - rem if m > rem else 0
        return {
            "task_id": tid,
            "status": "valid",
            "end_qty": rem,
            "reorder": rem < m,
            "deficit": gap,
        }

    def fn_check_pexp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p_l = d["po_lines"]
        e_l = d["exp_lines"]
        cap = u.int_in(d["budget"], 1, 10**12)
        if cap is None or type(p_l) is not list or type(e_l) is not list or len(p_l) > 200 or len(e_l) > 200:
            return u.inv(tid, "bad_input")
        pv = []
        for item in p_l:
            v = u.int_in(item, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            pv.append(v)
        ev = []
        for item in e_l:
            v = u.int_in(item, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            ev.append(v)
        a, b = sum(pv), sum(ev)
        s = a + b
        return {
            "task_id": tid,
            "status": "valid",
            "po_sum": a,
            "exp_sum": b,
            "total_spend": s,
            "over_budget": s > cap,
        }

    def fn_check_pchk2(tid, d, u):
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
        g = u.int_in(d["gross"], 1, 10**11)
        f = u.int_in(d["fed_tax"], 0, 10**11)
        s = u.int_in(d["state_tax"], 0, 10**11)
        b = u.int_in(d["ben_ded"], 0, 10**11)
        if any(v is None for v in (g, f, s, b)) or f + s + b > g:
            return u.inv(tid, "bad_input")
        tot = f + s + b
        return {
            "task_id": tid,
            "status": "valid",
            "total_ded": tot,
            "net_pay": g - tot,
            "eff_bps": rhe(tot * 10000, g),
        }

    def fn_check_wded(tid, d, u):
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
        h = u.int_in(d["hrs"], 0, 200)
        r = u.int_in(d["rate_cents"], 1, 10**7)
        p = u.int_in(d["pretax"], 0, 10**10)
        t = u.int_in(d["tax_bps"], 0, 6000)
        if any(x is None for x in (h, r, p, t)):
            return u.inv(tid, "bad_input")
        gr = h * r
        if p > gr:
            return u.inv(tid, "bad_input")
        txb = gr - p
        wh = he(txb * t, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross": gr,
            "taxable": txb,
            "tax": wh,
            "net": txb - wh,
        }

    def fn_check_tprd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["units"], 0, 10**6)
        p = u.int_in(d["piece_cents"], 1, 10**7)
        b = u.int_in(d["base_cents"], 0, 10**10)
        if any(v is None for v in (n, p, b)):
            return u.inv(tid, "bad_input")
        bonus = n * p
        return {
            "task_id": tid,
            "status": "valid",
            "piece_pay": bonus,
            "total_pay": b + bonus,
        }

    CHECK_FNS = {
        "onet-2511-maintain-inventory-records": fn_check_irec,
        "onet-2514-prepare-purchase-orders-expense-reports": fn_check_pexp,
        "onet-2515-process-issue-employee-paychecks-statements": fn_check_pchk2,
        "onet-2516-compute-wages-deductions-enter-data": fn_check_wded,
        "onet-2517-compile-employee-time-production-payroll": fn_check_tprd,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_tsr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["logged_hrs"], 0, 400)
        p = u.int_in(d["paid_hrs"], 0, 400)
        r = u.int_in(d["rate_cents"], 1, 10**7)
        if any(v is None for v in (l, p, r)):
            return u.inv(tid, "bad_input")
        delta = l - p
        return {
            "task_id": tid,
            "status": "valid",
            "hrs_diff": delta,
            "adj_cents": l * r - p * r,
            "matched": l == p,
        }

    def fn_check_att(tid, d, u):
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
        s = u.int_in(d["sched_days"], 1, 366)
        w = u.int_in(d["worked_days"], 0, 366)
        p = u.int_in(d["pto_days"], 0, 366)
        if any(x is None for x in (s, w, p)) or w + p > s:
            return u.inv(tid, "bad_input")
        cov = w + p
        miss_d = s - cov
        return {
            "task_id": tid,
            "status": "valid",
            "unexcused": miss_d,
            "att_bps": rhe(cov * 10000, s),
            "full_att": miss_d == 0,
        }

    def fn_check_erec(tid, d, u):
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
        b = u.int_in(d["headcount"], 1, 10**6)
        i = u.int_in(d["hires"], 0, 10**6)
        o = u.int_in(d["terms"], 0, 10**6)
        if any(v is None for v in (b, i, o)) or o > b + i:
            return u.inv(tid, "bad_input")
        net = i - o
        return {
            "task_id": tid,
            "status": "valid",
            "end_hc": b + net,
            "net_change": net,
            "turn_bps": he(o * 10000, b),
        }

    def fn_check_padj(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["old_rate"], 1, 10**7)
        n = u.int_in(d["new_rate"], 1, 10**7)
        h = u.int_in(d["retro_hrs"], 0, 2000)
        if any(x is None for x in (o, n, h)):
            return u.inv(tid, "bad_input")
        step = n - o
        return {
            "task_id": tid,
            "status": "valid",
            "rate_diff": step,
            "retro_pay": n * h - o * h,
            "is_raise": n > o,
        }

    def fn_check_bdoc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["req_docs"], 1, 1000)
        b = u.int_in(d["rcvd_docs"], 0, 1000)
        c = u.int_in(d["verified_docs"], 0, 1000)
        if any(v is None for v in (a, b, c)) or b > a or c > b:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "missing_docs": a - b,
            "pending_ver": b - c,
            "complete": a == c,
        }

    CHECK_FNS = {
        "onet-2518-review-time-sheets-charts-wage": fn_check_tsr,
        "onet-2519-verify-attendance-hours-worked-pay": fn_check_att,
        "onet-2520-record-employee-exemptions-transfers-resignations": fn_check_erec,
        "onet-2521-issue-record-adjustments-pay-previous": fn_check_padj,
        "onet-2527-complete-verify-process-forms-documentation": fn_check_bdoc,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_pend(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["pay_reg"], 0, 10**12)
        a = u.int_in(d["bank_ach"], 0, 10**12)
        m = u.int_in(d["man_chk"], 0, 10**12)
        if any(x is None for x in (r, a, m)):
            return u.inv(tid, "bad_input")
        paid = a + m
        gap = r - paid
        return {
            "task_id": tid,
            "status": "valid",
            "disbursed": paid,
            "variance": gap,
            "reconciled": r == paid,
        }

    def fn_check_bstat(tid, d, u):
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
        n = u.int_in(d["emp_cnt"], 1, 10**6)
        p = u.int_in(d["tot_pay"], 1, 10**13)
        b = u.int_in(d["tot_ben"], 0, 10**13)
        if any(v is None for v in (n, p, b)):
            return u.inv(tid, "bad_input")
        tot = p + b
        return {
            "task_id": tid,
            "status": "valid",
            "tot_comp": tot,
            "avg_comp": rhe(tot, n),
            "ben_bps": rhe(b * 10000, p),
        }

    def fn_check_ocst(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["units"], 1, 10**6)
        p = u.int_in(d["unit_cents"], 1, 10**7)
        f = u.int_in(d["freight"], 0, 10**10)
        h = u.int_in(d["handling"], 0, 10**10)
        if any(x is None for x in (q, p, f, h)):
            return u.inv(tid, "bad_input")
        m = q * p
        all_c = m + f + h
        return {
            "task_id": tid,
            "status": "valid",
            "merch_cents": m,
            "landed_total": all_c,
            "landed_unit": he(all_c, q),
        }

    def fn_check_schk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exp_qty"], 1, 10**6)
        r = u.int_in(d["rcvd_qty"], 0, 10**6)
        b = u.int_in(d["dmg_qty"], 0, 10**6)
        if any(v is None for v in (e, r, b)) or b > r:
            return u.inv(tid, "bad_input")
        ok_q = r - b
        return {
            "task_id": tid,
            "status": "valid",
            "good_qty": ok_q,
            "short_qty": e - ok_q,
            "accepted": (r == e) and (b == 0),
        }

    def fn_check_imov(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["src_qty"], 0, 10**7)
        b = u.int_in(d["dst_qty"], 0, 10**7)
        m = u.int_in(d["move_qty"], 0, 10**7)
        if any(x is None for x in (a, b, m)) or m > a:
            return u.inv(tid, "bad_input")
        ns = a - m
        nd = b + m
        return {
            "task_id": tid,
            "status": "valid",
            "new_src": ns,
            "new_dst": nd,
            "total_qty": ns + nd,
        }

    CHECK_FNS = {
        "onet-2528-prepare-balance-period-end-reports": fn_check_pend,
        "onet-2529-compile-statistical-reports-statements-summaries": fn_check_bstat,
        "onet-2540-calculate-costs-orders-charge-forward": fn_check_ocst,
        "onet-2541-check-shipments-they-arrive-orders": fn_check_schk,
        "onet-2546-monitor-house-inventory-movement-complete": fn_check_imov,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_dbal(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["bills"], 0, 10**10)
        b = u.int_in(d["coins"], 0, 10**9)
        c = u.int_in(d["checks"], 0, 10**11)
        f = u.int_in(d["float_amt"], 0, 10**10)
        s = u.int_in(d["sales"], 0, 10**11)
        if any(v is None for v in (a, b, c, f, s)):
            return u.inv(tid, "bad_input")
        tot = a + b + c
        actual = tot - f
        diff = actual - s
        return {
            "task_id": tid,
            "status": "valid",
            "counted": tot,
            "net_sales": actual,
            "variance": diff,
            "balanced": actual == s,
        }

    def fn_check_cend(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        age = u.int_in(d["age_days"], 0, 3650)
        s = d["signed"]
        m = d["amt_match"]
        if age is None or type(s) is not bool or type(m) is not bool:
            return u.inv(tid, "bad_input")
        old = age >= 181
        accept = True if (s and m and not old) else False
        return {
            "task_id": tid,
            "status": "valid",
            "stale": old,
            "negotiable": accept,
        }

    def fn_check_berr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["dr_sum"], 0, 10**13)
        b = u.int_in(d["cr_sum"], 0, 10**13)
        if a is None or b is None:
            return u.inv(tid, "bad_input")
        gap = a - b if a >= b else b - a
        return {
            "task_id": tid,
            "status": "valid",
            "imbalance": gap,
            "transposition": (gap != 0) and (gap % 9 == 0),
            "slide_half": (gap != 0) and ((gap & 1) == 0),
        }

    def fn_check_dsrt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slips"], 0, 10**6)
        c = u.int_in(d["checks"], 0, 10**6)
        cap = u.int_in(d["per_folder"], 1, 10000)
        if any(x is None for x in (s, c, cap)):
            return u.inv(tid, "bad_input")
        n = s + c
        q, rem = divmod(n, cap)
        return {
            "task_id": tid,
            "status": "valid",
            "total_items": n,
            "folders": q + (1 if rem else 0),
        }

    def fn_check_bset(tid, d, u):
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
        p = u.int_in(d["par_cents"], 1, 10**12)
        r = u.int_in(d["coup_bps"], 0, 2000)
        dy = u.int_in(d["acc_days"], 0, 360)
        f = u.int_in(d["fee_cents"], 0, 10**9)
        if any(v is None for v in (p, r, dy, f)):
            return u.inv(tid, "bad_input")
        intr = rhe(p * r * dy, 360 * 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "accrued": intr,
            "net_settle": p + intr - f,
        }

    CHECK_FNS = {
        "onet-2549-balance-currency-coin-checks-cash": fn_check_dbal,
        "onet-2552-examine-checks-endorsements-verify-dates": fn_check_cend,
        "onet-2555-identify-transaction-mistakes-debits-credits": fn_check_berr,
        "onet-2565-sort-file-deposit-slips-checks": fn_check_dsrt,
        "onet-2573-issue-checks-bond-owners-settlement": fn_check_bset,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maintain inventory records": "onet-2511-maintain-inventory-records",
  "Prepare purchase orders and expense reports": "onet-2514-prepare-purchase-orders-expense-reports",
  "Process and issue employee paychecks and statements of earnings and deductions": "onet-2515-process-issue-employee-paychecks-statements",
  "Compute wages and deductions, and enter data into computers": "onet-2516-compute-wages-deductions-enter-data",
  "Compile employee time, production, and payroll data from time sheets and other records": "onet-2517-compile-employee-time-production-payroll",
  "Review time sheets, work charts, wage computation": "onet-2518-review-time-sheets-charts-wage",
  "Verify attendance, hours worked, and pay adjustments, and post information onto designated records": "onet-2519-verify-attendance-hours-worked-pay",
  "Record employee information": "onet-2520-record-employee-exemptions-transfers-resignations",
  "Issue and record adjustments to pay related to previous errors or retroactive increases": "onet-2521-issue-record-adjustments-pay-previous",
  "Complete, verify, and process forms and documentation for administration of benefits": "onet-2527-complete-verify-process-forms-documentation",
  "Prepare and balance period-end reports, and reconcile issued payrolls to bank statements": "onet-2528-prepare-balance-period-end-reports",
  "Compile statistical reports, statements, and summaries related to pay and benefits accounts": "onet-2529-compile-statistical-reports-statements-summaries",
  "Calculate costs of orders, and charge or forward invoices to appropriate accounts": "onet-2540-calculate-costs-orders-charge-forward",
  "Check shipments when they arrive": "onet-2541-check-shipments-they-arrive-orders",
  "Monitor in-house inventory movement and complete inventory transfer forms for bookkeeping purposes": "onet-2546-monitor-house-inventory-movement-complete",
  "Balance currency, coin, and checks in cash drawers at ends of shifts and calculate daily transactions": "onet-2549-balance-currency-coin-checks-cash",
  "Examine checks for endorsements and to verify other information": "onet-2552-examine-checks-endorsements-verify-dates",
  "Identify transaction mistakes when debits and credits do not balance": "onet-2555-identify-transaction-mistakes-debits-credits",
  "Sort and file deposit slips and checks": "onet-2565-sort-file-deposit-slips-checks",
  "Issue checks to bond owners in settlement of transactions": "onet-2573-issue-checks-bond-owners-settlement"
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
