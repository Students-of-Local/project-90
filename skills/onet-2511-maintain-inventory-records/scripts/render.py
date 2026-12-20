#!/usr/bin/env python3
"""Deterministic renderer for onet-2511-maintain-inventory-records."""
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

    def fn_render_irec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["beg_qty"], 0, 10**7)
        rc = u.int_in(d["rcvd_qty"], 0, 10**7)
        sl = u.int_in(d["sold_qty"], 0, 10**7)
        mn = u.int_in(d["min_qty"], 0, 10**7)
        if None in (bg, rc, sl, mn) or sl > bg + rc:
            return u.inv(tid, "bad_input")
        end_q = bg + rc - sl
        return {
            "task_id": tid,
            "status": "valid",
            "end_qty": end_q,
            "reorder": end_q < mn,
            "deficit": max(0, mn - end_q),
        }

    def fn_render_pexp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = d["po_lines"]
        el = d["exp_lines"]
        bg = u.int_in(d["budget"], 1, 10**12)
        if bg is None or not isinstance(pl, list) or not isinstance(el, list) or len(pl) > 200 or len(el) > 200:
            return u.inv(tid, "bad_input")
        sp, se = 0, 0
        for x in pl:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            sp += xi
        for x in el:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            se += xi
        tot = sp + se
        return {
            "task_id": tid,
            "status": "valid",
            "po_sum": sp,
            "exp_sum": se,
            "total_spend": tot,
            "over_budget": tot > bg,
        }

    def fn_render_pchk2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gr = u.int_in(d["gross"], 1, 10**11)
        ft = u.int_in(d["fed_tax"], 0, 10**11)
        st = u.int_in(d["state_tax"], 0, 10**11)
        bd = u.int_in(d["ben_ded"], 0, 10**11)
        if None in (gr, ft, st, bd) or ft + st + bd > gr:
            return u.inv(tid, "bad_input")
        ded = ft + st + bd
        return {
            "task_id": tid,
            "status": "valid",
            "total_ded": ded,
            "net_pay": gr - ded,
            "eff_bps": u.div_he(ded * 10000, gr),
        }

    def fn_render_wded(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hr = u.int_in(d["hrs"], 0, 200)
        rc = u.int_in(d["rate_cents"], 1, 10**7)
        pt = u.int_in(d["pretax"], 0, 10**10)
        tb = u.int_in(d["tax_bps"], 0, 6000)
        if None in (hr, rc, pt, tb):
            return u.inv(tid, "bad_input")
        gross = hr * rc
        if pt > gross:
            return u.inv(tid, "bad_input")
        taxable = gross - pt
        tax = u.div_he(taxable * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross": gross,
            "taxable": taxable,
            "tax": tax,
            "net": taxable - tax,
        }

    def fn_render_tprd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 0, 10**6)
        pc = u.int_in(d["piece_cents"], 1, 10**7)
        bc = u.int_in(d["base_cents"], 0, 10**10)
        if None in (un, pc, bc):
            return u.inv(tid, "bad_input")
        piece_pay = un * pc
        return {
            "task_id": tid,
            "status": "valid",
            "piece_pay": piece_pay,
            "total_pay": bc + piece_pay,
        }

    RENDER_FNS = {
        "onet-2511-maintain-inventory-records": fn_render_irec,
        "onet-2514-prepare-purchase-orders-expense-reports": fn_render_pexp,
        "onet-2515-process-issue-employee-paychecks-statements": fn_render_pchk2,
        "onet-2516-compute-wages-deductions-enter-data": fn_render_wded,
        "onet-2517-compile-employee-time-production-payroll": fn_render_tprd,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_tsr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lg = u.int_in(d["logged_hrs"], 0, 400)
        pd = u.int_in(d["paid_hrs"], 0, 400)
        rc = u.int_in(d["rate_cents"], 1, 10**7)
        if None in (lg, pd, rc):
            return u.inv(tid, "bad_input")
        dh = lg - pd
        return {
            "task_id": tid,
            "status": "valid",
            "hrs_diff": dh,
            "adj_cents": dh * rc,
            "matched": dh == 0,
        }

    def fn_render_att(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sd = u.int_in(d["sched_days"], 1, 366)
        wd = u.int_in(d["worked_days"], 0, 366)
        pt = u.int_in(d["pto_days"], 0, 366)
        if None in (sd, wd, pt) or wd + pt > sd:
            return u.inv(tid, "bad_input")
        unexc = sd - wd - pt
        return {
            "task_id": tid,
            "status": "valid",
            "unexcused": unexc,
            "att_bps": u.div_he((wd + pt) * 10000, sd),
            "full_att": unexc == 0,
        }

    def fn_render_erec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hc = u.int_in(d["headcount"], 1, 10**6)
        hr = u.int_in(d["hires"], 0, 10**6)
        tm = u.int_in(d["terms"], 0, 10**6)
        if None in (hc, hr, tm) or tm > hc + hr:
            return u.inv(tid, "bad_input")
        end_hc = hc + hr - tm
        return {
            "task_id": tid,
            "status": "valid",
            "end_hc": end_hc,
            "net_change": hr - tm,
            "turn_bps": u.div_he(tm * 10000, hc),
        }

    def fn_render_padj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ol = u.int_in(d["old_rate"], 1, 10**7)
        nw = u.int_in(d["new_rate"], 1, 10**7)
        rh = u.int_in(d["retro_hrs"], 0, 2000)
        if None in (ol, nw, rh):
            return u.inv(tid, "bad_input")
        dr = nw - ol
        return {
            "task_id": tid,
            "status": "valid",
            "rate_diff": dr,
            "retro_pay": dr * rh,
            "is_raise": dr > 0,
        }

    def fn_render_bdoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_docs"], 1, 1000)
        rc = u.int_in(d["rcvd_docs"], 0, 1000)
        vr = u.int_in(d["verified_docs"], 0, 1000)
        if None in (rq, rc, vr) or rc > rq or vr > rc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "missing_docs": rq - rc,
            "pending_ver": rc - vr,
            "complete": vr == rq,
        }

    RENDER_FNS = {
        "onet-2518-review-time-sheets-charts-wage": fn_render_tsr,
        "onet-2519-verify-attendance-hours-worked-pay": fn_render_att,
        "onet-2520-record-employee-exemptions-transfers-resignations": fn_render_erec,
        "onet-2521-issue-record-adjustments-pay-previous": fn_render_padj,
        "onet-2527-complete-verify-process-forms-documentation": fn_render_bdoc,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_pend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["pay_reg"], 0, 10**12)
        ba = u.int_in(d["bank_ach"], 0, 10**12)
        mc = u.int_in(d["man_chk"], 0, 10**12)
        if None in (pr, ba, mc):
            return u.inv(tid, "bad_input")
        disb = ba + mc
        diff = pr - disb
        return {
            "task_id": tid,
            "status": "valid",
            "disbursed": disb,
            "variance": diff,
            "reconciled": diff == 0,
        }

    def fn_render_bstat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["emp_cnt"], 1, 10**6)
        tp = u.int_in(d["tot_pay"], 1, 10**13)
        tb = u.int_in(d["tot_ben"], 0, 10**13)
        if None in (ec, tp, tb):
            return u.inv(tid, "bad_input")
        comp = tp + tb
        return {
            "task_id": tid,
            "status": "valid",
            "tot_comp": comp,
            "avg_comp": u.div_he(comp, ec),
            "ben_bps": u.div_he(tb * 10000, tp),
        }

    def fn_render_ocst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 10**6)
        uc = u.int_in(d["unit_cents"], 1, 10**7)
        fr = u.int_in(d["freight"], 0, 10**10)
        hn = u.int_in(d["handling"], 0, 10**10)
        if None in (un, uc, fr, hn):
            return u.inv(tid, "bad_input")
        merch = un * uc
        tot = merch + fr + hn
        return {
            "task_id": tid,
            "status": "valid",
            "merch_cents": merch,
            "landed_total": tot,
            "landed_unit": u.div_he(tot, un),
        }

    def fn_render_schk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exp_qty"], 1, 10**6)
        rc = u.int_in(d["rcvd_qty"], 0, 10**6)
        dm = u.int_in(d["dmg_qty"], 0, 10**6)
        if None in (ex, rc, dm) or dm > rc:
            return u.inv(tid, "bad_input")
        good = rc - dm
        return {
            "task_id": tid,
            "status": "valid",
            "good_qty": good,
            "short_qty": ex - good,
            "accepted": good == ex and dm == 0,
        }

    def fn_render_imov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sq = u.int_in(d["src_qty"], 0, 10**7)
        dq = u.int_in(d["dst_qty"], 0, 10**7)
        mq = u.int_in(d["move_qty"], 0, 10**7)
        if None in (sq, dq, mq) or mq > sq:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "new_src": sq - mq,
            "new_dst": dq + mq,
            "total_qty": sq + dq,
        }

    RENDER_FNS = {
        "onet-2528-prepare-balance-period-end-reports": fn_render_pend,
        "onet-2529-compile-statistical-reports-statements-summaries": fn_render_bstat,
        "onet-2540-calculate-costs-orders-charge-forward": fn_render_ocst,
        "onet-2541-check-shipments-they-arrive-orders": fn_render_schk,
        "onet-2546-monitor-house-inventory-movement-complete": fn_render_imov,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_dbal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bills"], 0, 10**10)
        cn = u.int_in(d["coins"], 0, 10**9)
        ck = u.int_in(d["checks"], 0, 10**11)
        fl = u.int_in(d["float_amt"], 0, 10**10)
        sl = u.int_in(d["sales"], 0, 10**11)
        if None in (bl, cn, ck, fl, sl):
            return u.inv(tid, "bad_input")
        counted = bl + cn + ck
        net_drw = counted - fl
        var = net_drw - sl
        return {
            "task_id": tid,
            "status": "valid",
            "counted": counted,
            "net_sales": net_drw,
            "variance": var,
            "balanced": var == 0,
        }

    def fn_render_cend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ag = u.int_in(d["age_days"], 0, 3650)
        sg = d["signed"]
        am = d["amt_match"]
        if ag is None or not isinstance(sg, bool) or not isinstance(am, bool):
            return u.inv(tid, "bad_input")
        stale = ag > 180
        ok = (not stale) and sg and am
        return {
            "task_id": tid,
            "status": "valid",
            "stale": stale,
            "negotiable": ok,
        }

    def fn_render_berr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["dr_sum"], 0, 10**13)
        cr = u.int_in(d["cr_sum"], 0, 10**13)
        if None in (dr, cr):
            return u.inv(tid, "bad_input")
        diff = abs(dr - cr)
        return {
            "task_id": tid,
            "status": "valid",
            "imbalance": diff,
            "transposition": diff > 0 and diff % 9 == 0,
            "slide_half": diff > 0 and diff % 2 == 0,
        }

    def fn_render_dsrt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["slips"], 0, 10**6)
        ck = u.int_in(d["checks"], 0, 10**6)
        pf = u.int_in(d["per_folder"], 1, 10000)
        if None in (sl, ck, pf):
            return u.inv(tid, "bad_input")
        tot = sl + ck
        folders = (tot + pf - 1) // pf if tot > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_items": tot,
            "folders": folders,
        }

    def fn_render_bset(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["par_cents"], 1, 10**12)
        cb = u.int_in(d["coup_bps"], 0, 2000)
        ad = u.int_in(d["acc_days"], 0, 360)
        fe = u.int_in(d["fee_cents"], 0, 10**9)
        if None in (pr, cb, ad, fe):
            return u.inv(tid, "bad_input")
        acc = u.div_he(pr * cb * ad, 3600000)
        return {
            "task_id": tid,
            "status": "valid",
            "accrued": acc,
            "net_settle": pr + acc - fe,
        }

    RENDER_FNS = {
        "onet-2549-balance-currency-coin-checks-cash": fn_render_dbal,
        "onet-2552-examine-checks-endorsements-verify-dates": fn_render_cend,
        "onet-2555-identify-transaction-mistakes-debits-credits": fn_render_berr,
        "onet-2565-sort-file-deposit-slips-checks": fn_render_dsrt,
        "onet-2573-issue-checks-bond-owners-settlement": fn_render_bset,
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
