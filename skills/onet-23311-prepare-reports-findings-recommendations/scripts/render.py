#!/usr/bin/env python3
"""Deterministic renderer for onet-23311-prepare-reports-findings-recommendations."""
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

    def fn_render_frpt2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iss = u.int_in(d["issues"], 1, 10000)
        cr = u.int_in(d["crit_cnt"], 0, 10000)
        cl = u.int_in(d["closed_cnt"], 0, 10000)
        if None in (iss, cr, cl) or cr > iss or cl > iss:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cl * 10000, iss)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": iss - cl,
            "close_bps": cbps,
            "urgent": cr > 0 and cl < iss,
        }

    def fn_render_ptax2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gp = u.int_in(d["gross_pay"], 0, 10**12)
        fb = u.int_in(d["fica_bps"], 0, 2000)
        fw = u.int_in(d["fed_wh"], 0, 10**12)
        if None in (gp, fb, fw):
            return u.inv(tid, "bad_input")
        emp_f = u.div_he(gp * fb, 10000)
        tot_dep = fw + 2 * emp_f
        return {
            "task_id": tid,
            "status": "valid",
            "emp_fica": emp_f,
            "er_fica": emp_f,
            "total_deposit": tot_dep,
        }

    def fn_render_strc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ab = u.int_in(d["acct_bal"], 0, 10**12)
        tf = u.int_in(d["trace_fee"], 0, 10**8)
        hb = u.int_in(d["hit_bps"], 0, 10000)
        if None in (ab, tf, hb):
            return u.inv(tid, "bad_input")
        ev = u.div_he(ab * hb, 10000) - tf
        return {
            "task_id": tid,
            "status": "valid",
            "exp_net": ev,
            "pursue": ev > 0,
        }

    def fn_render_pchk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 10**7)
        er = u.int_in(d["errors"], 0, 10**7)
        mb = u.int_in(d["max_bps"], 0, 10000)
        if None in (en, er, mb) or er > en:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(er * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_cnt": en - er,
            "err_bps": ebps,
            "passed": ebps <= mb,
        }

    def fn_render_fsum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rv = d["rev_list"]
        ex = d["exp_list"]
        if not isinstance(rv, list) or not isinstance(ex, list) or len(rv) > 200 or len(ex) > 200:
            return u.inv(tid, "bad_input")
        sr, se = 0, 0
        for x in rv:
            xi = u.int_in(x, 0, 10**11)
            if xi is None:
                return u.inv(tid, "bad_input")
            sr += xi
        for x in ex:
            xi = u.int_in(x, 0, 10**11)
            if xi is None:
                return u.inv(tid, "bad_input")
            se += xi
        net = sr - se
        return {
            "task_id": tid,
            "status": "valid",
            "total_rev": sr,
            "total_exp": se,
            "net_inc": net,
            "surplus": net >= 0,
        }

    RENDER_FNS = {
        "onet-23311-prepare-reports-findings-recommendations": fn_render_frpt2,
        "onet-23954-prepare-file-payroll-tax-returns": fn_render_ptax2,
        "onet-2483-trace-delinquent-customers-new-addresses": fn_render_strc,
        "onet-2486-check-figures-postings-documents-correct": fn_render_pchk,
        "onet-2490-classify-record-summarize-numerical-financial": fn_render_fsum,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_biss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bs = u.int_in(d["base_cents"], 0, 10**11)
        lt = u.int_in(d["late_cents"], 0, 10**10)
        tb = u.int_in(d["tax_bps"], 0, 3000)
        if None in (bs, lt, tb):
            return u.inv(tid, "bad_input")
        tax = u.div_he(bs * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_cents": tax,
            "total_bill": bs + tax + lt,
        }

    def fn_render_scmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = d["vals"]
        if not isinstance(vs, list) or not (1 <= len(vs) <= 200):
            return u.inv(tid, "bad_input")
        nums = []
        for x in vs:
            xi = u.int_in(x, -10**10, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            nums.append(xi)
        tot = sum(nums)
        return {
            "task_id": tid,
            "status": "valid",
            "cnt": len(nums),
            "total": tot,
            "mean": u.div_he(tot, len(nums)),
            "span": max(nums) - min(nums),
        }

    def fn_render_dcode(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dp = u.int_in(d["dept_id"], 10, 99)
        am = u.int_in(d["amt_cents"], 1, 10**11)
        cp = u.int_in(d["cap_cents"], 1, 10**11)
        if None in (dp, am, cp):
            return u.inv(tid, "bad_input")
        over = am > cp
        tier = "exec" if over else "std"
        return {
            "task_id": tid,
            "status": "valid",
            "gl_prefix": dp * 100 + (90 if over else 10),
            "approval": tier,
            "needs_signoff": over,
        }

    def fn_render_drec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sa = u.int_in(d["sys_a"], -10**12, 10**12)
        sb = u.int_in(d["sys_b"], -10**12, 10**12)
        tl = u.int_in(d["tol_cents"], 0, 10**9)
        if None in (sa, sb, tl):
            return u.inv(tid, "bad_input")
        gap = sa - sb
        return {
            "task_id": tid,
            "status": "valid",
            "gap": gap,
            "abs_gap": abs(gap),
            "flag_report": abs(gap) > tl,
        }

    def fn_render_fcal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["principal"], 1, 10**12)
        ap = u.int_in(d["apr_bps"], 0, 5000)
        dy = u.int_in(d["days"], 0, 3650)
        if None in (pr, ap, dy):
            return u.inv(tid, "bad_input")
        intr = u.div_he(pr * ap * dy, 3650000)
        return {
            "task_id": tid,
            "status": "valid",
            "interest": intr,
            "payoff": pr + intr,
        }

    RENDER_FNS = {
        "onet-2491-calculate-prepare-issue-bills-invoices": fn_render_biss,
        "onet-2492-compile-statistical-financial-accounting-auditing": fn_render_scmp,
        "onet-2493-code-documents-according-company": fn_render_dcode,
        "onet-2496-reconcile-note-report-discrepancies-found": fn_render_drec,
        "onet-2497-perform-financial-calculations-amounts-due": fn_render_fcal,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_bdep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cash_cents"], 0, 10**11)
        pt = u.int_in(d["pos_total"], 0, 10**11)
        cl = d["chk_list"]
        if cs is None or pt is None or not isinstance(cl, list) or len(cl) > 200:
            return u.inv(tid, "bad_input")
        chks = 0
        for x in cl:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            chks += xi
        dep = cs + chks
        var = dep - pt
        return {
            "task_id": tid,
            "status": "valid",
            "chk_sum": chks,
            "deposit": dep,
            "over_short": var,
            "exact": var == 0,
        }

    def fn_render_crec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cash"], 0, 10**11)
        ck = u.int_in(d["checks"], 0, 10**11)
        vc = u.int_in(d["vouchers"], 0, 10**11)
        fe = u.int_in(d["fee_cents"], 0, 10**8)
        if None in (cs, ck, vc, fe):
            return u.inv(tid, "bad_input")
        gross = cs + ck + vc
        return {
            "task_id": tid,
            "status": "valid",
            "gross_rcpt": gross,
            "bank_dep": cs + ck,
            "net_dep": cs + ck - fe,
        }

    def fn_render_cprp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ut = u.int_in(d["util_cents"], 0, 10**11)
        tx = u.int_in(d["tax_cents"], 0, 10**11)
        ot = u.int_in(d["other_cents"], 0, 10**11)
        av = u.int_in(d["avail_cents"], 0, 10**12)
        if None in (ut, tx, ot, av):
            return u.inv(tid, "bad_input")
        tot = ut + tx + ot
        return {
            "task_id": tid,
            "status": "valid",
            "total_checks": tot,
            "rem_cash": av - tot,
            "funded": av >= tot,
        }

    def fn_render_brec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["beg_bal"], -10**12, 10**12)
        dp = u.int_in(d["deposits"], 0, 10**12)
        wd = u.int_in(d["withdrawals"], 0, 10**12)
        se = u.int_in(d["stmt_end"], -10**12, 10**12)
        if None in (bg, dp, wd, se):
            return u.inv(tid, "bad_input")
        exp = bg + dp - wd
        return {
            "task_id": tid,
            "status": "valid",
            "calc_end": exp,
            "diff": se - exp,
            "matched": se == exp,
        }

    def fn_render_tbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dl = d["dr_list"]
        cl = d["cr_list"]
        if not isinstance(dl, list) or not isinstance(cl, list) or not (1 <= len(dl) <= 200) or not (1 <= len(cl) <= 200):
            return u.inv(tid, "bad_input")
        sd, sc = 0, 0
        for x in dl:
            xi = u.int_in(x, 0, 10**11)
            if xi is None:
                return u.inv(tid, "bad_input")
            sd += xi
        for x in cl:
            xi = u.int_in(x, 0, 10**11)
            if xi is None:
                return u.inv(tid, "bad_input")
            sc += xi
        return {
            "task_id": tid,
            "status": "valid",
            "tot_dr": sd,
            "tot_cr": sc,
            "out_of_bal": sd - sc,
            "in_balance": sd == sc,
        }

    RENDER_FNS = {
        "onet-2499-prepare-bank-deposits-compiling-data": fn_render_bdep,
        "onet-2500-receive-record-bank-cash-checks": fn_render_crec,
        "onet-2501-calculate-prepare-checks-utilities-taxes": fn_render_cprp,
        "onet-2503-reconcile-records-bank-transactions": fn_render_brec,
        "onet-2504-prepare-trial-balances-books": fn_render_tbl,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_lmon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["sched_pmt"], 1, 10**11)
        pp = u.int_in(d["paid_pmt"], 0, 10**11)
        gd = u.int_in(d["grace_days"], 0, 60)
        dl = u.int_in(d["days_late"], 0, 3650)
        if None in (sp, pp, gd, dl):
            return u.inv(tid, "bad_input")
        short = max(0, sp - pp)
        delinq = short > 0 or dl > gd
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall": short,
            "delinquent": delinq,
        }

    def fn_render_bcmp2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        er = u.int_in(d["est_rev"], 0, 10**12)
        ee = u.int_in(d["est_exp"], 0, 10**12)
        pn = u.int_in(d["prior_net"], -10**12, 10**12)
        if None in (er, ee, pn):
            return u.inv(tid, "bad_input")
        proj = er - ee
        chg = proj - pn
        return {
            "task_id": tid,
            "status": "valid",
            "proj_net": proj,
            "yoy_delta": chg,
            "improving": chg >= 0,
        }

    def fn_render_oest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["mat_cents"], 0, 10**11)
        lb = u.int_in(d["labor_cents"], 0, 10**11)
        ob = u.int_in(d["ovh_bps"], 0, 20000)
        if None in (mt, lb, ob):
            return u.inv(tid, "bad_input")
        direct = mt + lb
        ovh = u.div_he(direct * ob, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "direct_cost": direct,
            "overhead": ovh,
            "total_est": direct + ovh,
        }

    def fn_render_pinv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oq = u.int_in(d["ord_qty"], 1, 10**6)
        iq = u.int_in(d["inv_qty"], 0, 10**6)
        ou = u.int_in(d["ord_unit"], 1, 10**7)
        iu = u.int_in(d["inv_unit"], 1, 10**7)
        if None in (oq, iq, ou, iu):
            return u.inv(tid, "bad_input")
        ord_t = oq * ou
        inv_t = iq * iu
        return {
            "task_id": tid,
            "status": "valid",
            "ord_total": ord_t,
            "inv_total": inv_t,
            "diff_cents": inv_t - ord_t,
            "exact_match": oq == iq and ou == iu,
        }

    def fn_render_tsub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wg = u.int_in(d["wages"], 0, 10**12)
        wb = u.int_in(d["wc_bps"], 0, 2000)
        pb = u.int_in(d["pen_bps"], 0, 3000)
        if None in (wg, wb, pb):
            return u.inv(tid, "bad_input")
        wc = u.div_he(wg * wb, 10000)
        pn = u.div_he(wg * pb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "wc_due": wc,
            "pension_due": pn,
            "total_remit": wc + pn,
        }

    RENDER_FNS = {
        "onet-2505-monitor-status-loans-accounts-payments": fn_render_lmon,
        "onet-2507-compile-budget-data-documents-estimated": fn_render_bcmp2,
        "onet-2508-calculate-costs-overhead-expenses-estimates": fn_render_oest,
        "onet-2509-match-order-forms-invoices-record": fn_render_pinv,
        "onet-2510-complete-submit-tax-forms-returns": fn_render_tsub,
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
