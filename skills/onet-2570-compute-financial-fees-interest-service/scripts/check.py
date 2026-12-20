#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2570-compute-financial-fees-interest-service."""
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
  "onet-2570-compute-financial-fees-interest-service": "onet-2570-compute-financial-fees-interest-service",
  "onet-2636-perform-patient-services-answering-telephone": "onet-2636-perform-patient-services-answering-telephone",
  "onet-2637-prepare-reports-provide-answers-response": "onet-2637-prepare-reports-provide-answers-response",
  "onet-2641-collect-analyze-data-studying-old": "onet-2641-collect-analyze-data-studying-old",
  "onet-3233-monitor-analyze-sales-promotion-results": "onet-3233-monitor-analyze-sales-promotion-results",
  "onet-33-develop-budgets-approve-expenditures-supplies": "onet-33-develop-budgets-approve-expenditures-supplies",
  "onet-3326-prepare-submit-budget-estimates-progress": "onet-3326-prepare-submit-budget-estimates-progress",
  "onet-3362-perform-multifactor-data-cost-analyses": "onet-3362-perform-multifactor-data-cost-analyses",
  "onet-3397-match-appropriations-programs-appropriations-broad": "onet-3397-match-appropriations-programs-appropriations-broad",
  "onet-3399-summarize-budgets-submit-recommendations-approval": "onet-3399-summarize-budgets-submit-recommendations-approval",
  "onet-34-review-processing-schedules-production-orders": "onet-34-review-processing-schedules-production-orders",
  "onet-3401-review-operating-budgets-analyze-trends": "onet-3401-review-operating-budgets-analyze-trends",
  "onet-3402-examine-budget-estimates-completeness-accuracy": "onet-3402-examine-budget-estimates-completeness-accuracy",
  "onet-3403-perform-cost-benefit-analyses-compare": "onet-3403-perform-cost-benefit-analyses-compare",
  "onet-3404-interpret-budget-directives-establish-policies": "onet-3404-interpret-budget-directives-establish-policies",
  "onet-3407-approve-loans-specified-limits-refer": "onet-3407-approve-loans-specified-limits-refer",
  "onet-3409-analyze-applicants-financial-status-credit": "onet-3409-analyze-applicants-financial-status-credit",
  "onet-3412-review-update-credit-loan-files": "onet-3412-review-update-credit-loan-files",
  "onet-3413-review-loan-agreements-they-complete": "onet-3413-review-loan-agreements-they-complete",
  "onet-3414-compute-payment-schedules": "onet-3414-compute-payment-schedules"
}
REQ_FIELDS = {
  "onet-2570-compute-financial-fees-interest-service": [
    "bal_c",
    "rate_bps",
    "svc_fee",
    "late_fee"
  ],
  "onet-2636-perform-patient-services-answering-telephone": [
    "chg_c",
    "ins_bps",
    "copay_c"
  ],
  "onet-2637-prepare-reports-provide-answers-response": [
    "tickets",
    "resolved",
    "avg_hrs",
    "sla_hrs"
  ],
  "onet-2641-collect-analyze-data-studying-old": [
    "old_cnt",
    "new_cnt",
    "err_cnt"
  ],
  "onet-3233-monitor-analyze-sales-promotion-results": [
    "promo_c",
    "base_rev",
    "promo_rev",
    "mgn_bps"
  ],
  "onet-33-develop-budgets-approve-expenditures-supplies": [
    "bud_c",
    "sup_c",
    "mat_c",
    "hr_c"
  ],
  "onet-3326-prepare-submit-budget-estimates-progress": [
    "tot_bud",
    "spent",
    "pct_work"
  ],
  "onet-3362-perform-multifactor-data-cost-analyses": [
    "lab_c",
    "mat_c",
    "eng_c",
    "units"
  ],
  "onet-3397-match-appropriations-programs-appropriations-broad": [
    "broad_c",
    "prog_a",
    "prog_b",
    "prog_c"
  ],
  "onet-3399-summarize-budgets-submit-recommendations-approval": [
    "req_c",
    "cap_c",
    "prio_sc"
  ],
  "onet-34-review-processing-schedules-production-orders": [
    "orders",
    "unit_ord",
    "on_hand",
    "safety"
  ],
  "onet-3401-review-operating-budgets-analyze-trends": [
    "yr1_b",
    "yr2_b",
    "yr3_b"
  ],
  "onet-3402-examine-budget-estimates-completeness-accuracy": [
    "lines",
    "complete",
    "math_err"
  ],
  "onet-3403-perform-cost-benefit-analyses-compare": [
    "ben_a",
    "cst_a",
    "ben_b",
    "cst_b"
  ],
  "onet-3404-interpret-budget-directives-establish-policies": [
    "base_bud",
    "cut_bps",
    "exempt_c"
  ],
  "onet-3407-approve-loans-specified-limits-refer": [
    "req_amt",
    "off_lim",
    "fico"
  ],
  "onet-3409-analyze-applicants-financial-status-credit": [
    "net_inc",
    "prop_val",
    "loan_amt",
    "fico"
  ],
  "onet-3412-review-update-credit-loan-files": [
    "files",
    "updated",
    "stale_f"
  ],
  "onet-3413-review-loan-agreements-they-complete": [
    "clauses",
    "checked",
    "errors"
  ],
  "onet-3414-compute-payment-schedules": [
    "prin",
    "apr_bps",
    "term_mo"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2570-compute-financial-fees-interest-service": [
    "bal_c",
    "late_fee",
    "rate_bps",
    "svc_fee"
  ],
  "onet-2636-perform-patient-services-answering-telephone": [
    "chg_c",
    "copay_c",
    "ins_bps"
  ],
  "onet-2637-prepare-reports-provide-answers-response": [
    "avg_hrs",
    "resolved",
    "sla_hrs",
    "tickets"
  ],
  "onet-2641-collect-analyze-data-studying-old": [
    "err_cnt",
    "new_cnt",
    "old_cnt"
  ],
  "onet-3233-monitor-analyze-sales-promotion-results": [
    "base_rev",
    "mgn_bps",
    "promo_c",
    "promo_rev"
  ],
  "onet-33-develop-budgets-approve-expenditures-supplies": [
    "bud_c",
    "hr_c",
    "mat_c",
    "sup_c"
  ],
  "onet-3326-prepare-submit-budget-estimates-progress": [
    "pct_work",
    "spent",
    "tot_bud"
  ],
  "onet-3362-perform-multifactor-data-cost-analyses": [
    "eng_c",
    "lab_c",
    "mat_c",
    "units"
  ],
  "onet-3397-match-appropriations-programs-appropriations-broad": [
    "broad_c",
    "prog_a",
    "prog_b",
    "prog_c"
  ],
  "onet-3399-summarize-budgets-submit-recommendations-approval": [
    "cap_c",
    "prio_sc",
    "req_c"
  ],
  "onet-34-review-processing-schedules-production-orders": [
    "on_hand",
    "orders",
    "safety",
    "unit_ord"
  ],
  "onet-3401-review-operating-budgets-analyze-trends": [
    "yr1_b",
    "yr2_b",
    "yr3_b"
  ],
  "onet-3402-examine-budget-estimates-completeness-accuracy": [
    "complete",
    "lines",
    "math_err"
  ],
  "onet-3403-perform-cost-benefit-analyses-compare": [
    "ben_a",
    "ben_b",
    "cst_a",
    "cst_b"
  ],
  "onet-3404-interpret-budget-directives-establish-policies": [
    "base_bud",
    "cut_bps",
    "exempt_c"
  ],
  "onet-3407-approve-loans-specified-limits-refer": [
    "fico",
    "off_lim",
    "req_amt"
  ],
  "onet-3409-analyze-applicants-financial-status-credit": [
    "fico",
    "loan_amt",
    "net_inc",
    "prop_val"
  ],
  "onet-3412-review-update-credit-loan-files": [
    "files",
    "stale_f",
    "updated"
  ],
  "onet-3413-review-loan-agreements-they-complete": [
    "checked",
    "clauses",
    "errors"
  ],
  "onet-3414-compute-payment-schedules": [
    "apr_bps",
    "prin",
    "term_mo"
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

    def fn_check_fin_fee(tid, d, u):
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
        b = u.int_in(d["bal_c"], 1, 10**12)
        r = u.int_in(d["rate_bps"], 0, 5000)
        s = u.int_in(d["svc_fee"], 0, 10**8)
        l = u.int_in(d["late_fee"], 0, 10**8)
        if any(x is None for x in (b, r, s, l)):
            return u.inv(tid, "bad_input")
        mo_i = rhe(r * b, 120000)
        fees = l + s + mo_i
        return {
            "task_id": tid,
            "status": "valid",
            "int_cents": mo_i,
            "tot_chg": fees,
            "new_bal": fees + b,
        }

    def fn_check_pat_svc(tid, d, u):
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
        c = u.int_in(d["chg_c"], 1, 10**10)
        b = u.int_in(d["ins_bps"], 0, 10000)
        p = u.int_in(d["copay_c"], 0, 10**8)
        if any(v is None for v in (c, b, p)):
            return u.inv(tid, "bad_input")
        cov = he(b * c, 10000)
        due = p + (c - cov)
        return {
            "task_id": tid,
            "status": "valid",
            "ins_pay": cov,
            "pat_due": due,
            "ins_covers_most": not (b < 5000),
        }

    def fn_check_iss_rpt(tid, d, u):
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
        t = u.int_in(d["tickets"], 1, 10**6)
        r = u.int_in(d["resolved"], 0, 10**6)
        a = u.int_in(d["avg_hrs"], 1, 10000)
        s = u.int_in(d["sla_hrs"], 1, 10000)
        if any(x is None for x in (t, r, a, s)) or r > t:
            return u.inv(tid, "bad_input")
        rem = t - r
        rate = rhe(10000 * r, t)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": rem,
            "res_bps": rate,
            "sla_ok": not (a > s),
        }

    def fn_check_arc_dat(tid, d, u):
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
        o = u.int_in(d["old_cnt"], 1, 10**7)
        n = u.int_in(d["new_cnt"], 0, 10**7)
        e = u.int_in(d["err_cnt"], 0, 10**7)
        if any(v is None for v in (o, n, e)):
            return u.inv(tid, "bad_input")
        all_r = n + o
        if e > all_r:
            return u.inv(tid, "bad_input")
        rate = he(10000 * e, all_r)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_rec": all_r,
            "err_bps": rate,
            "quality_ok": not (rate > 100),
        }

    def fn_check_prm_res(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sg * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["promo_c"], 1, 10**11)
        b = u.int_in(d["base_rev"], 1, 10**12)
        p = u.int_in(d["promo_rev"], 1, 10**12)
        m = u.int_in(d["mgn_bps"], 1, 10000)
        if any(x is None for x in (c, b, p, m)):
            return u.inv(tid, "bad_input")
        gain = p - b
        prof = rhe(m * gain, 10000)
        net = prof - c
        return {
            "task_id": tid,
            "status": "valid",
            "rev_lift": gain,
            "net_promo": net,
            "effective": prof > c,
        }

    CHECK_FNS = {
        "onet-2570-compute-financial-fees-interest-service": fn_check_fin_fee,
        "onet-2636-perform-patient-services-answering-telephone": fn_check_pat_svc,
        "onet-2637-prepare-reports-provide-answers-response": fn_check_iss_rpt,
        "onet-2641-collect-analyze-data-studying-old": fn_check_arc_dat,
        "onet-3233-monitor-analyze-sales-promotion-results": fn_check_prm_res,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_sup_bud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bud_c"], 1, 10**12)
        s = u.int_in(d["sup_c"], 0, 10**11)
        m = u.int_in(d["mat_c"], 0, 10**11)
        h = u.int_in(d["hr_c"], 0, 10**11)
        if any(x is None for x in (b, s, m, h)):
            return u.inv(tid, "bad_input")
        ask = h + m + s
        left = b - ask
        return {
            "task_id": tid,
            "status": "valid",
            "tot_req": ask,
            "rem_bud": left,
            "approve": left >= 0,
        }

    def fn_check_prg_bud(tid, d, u):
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
        b = u.int_in(d["tot_bud"], 1, 10**12)
        s = u.int_in(d["spent"], 0, 10**12)
        p = u.int_in(d["pct_work"], 1, 100)
        if any(v is None for v in (b, s, p)):
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * s, b)
        proj = rhe(100 * s, p)
        return {
            "task_id": tid,
            "status": "valid",
            "burn_bps": rate,
            "est_eac": proj,
            "on_budget": not (proj > b),
        }

    def fn_check_mfc_anl(tid, d, u):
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
        l = u.int_in(d["lab_c"], 1, 10**11)
        m = u.int_in(d["mat_c"], 0, 10**11)
        e = u.int_in(d["eng_c"], 0, 10**11)
        n = u.int_in(d["units"], 1, 10**7)
        if any(x is None for x in (l, m, e, n)):
            return u.inv(tid, "bad_input")
        sum_c = e + m + l
        per = he(sum_c, n)
        sh = he(10000 * l, sum_c)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cost": sum_c,
            "unit_cost": per,
            "lab_bps": sh,
        }

    def fn_check_app_mch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["broad_c"], 1, 10**12)
        p1 = u.int_in(d["prog_a"], 0, 10**12)
        p2 = u.int_in(d["prog_b"], 0, 10**12)
        p3 = u.int_in(d["prog_c"], 0, 10**12)
        if any(v is None for v in (b, p1, p2, p3)):
            return u.inv(tid, "bad_input")
        tot = p3 + p2 + p1
        rem = b - tot
        return {
            "task_id": tid,
            "status": "valid",
            "alloc_c": tot,
            "unalloc_c": rem,
            "valid_match": rem >= 0,
        }

    def fn_check_bud_sum(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_c"], 1, 10**12)
        c = u.int_in(d["cap_c"], 1, 10**12)
        s = u.int_in(d["prio_sc"], 0, 100)
        if any(x is None for x in (r, c, s)):
            return u.inv(tid, "bad_input")
        trim = r - c if r > c else 0
        fund = c if r > c else r
        ok = (trim == 0) and (not (s < 70))
        return {
            "task_id": tid,
            "status": "valid",
            "cut_c": trim,
            "rec_amt": fund,
            "approve_full": ok,
        }

    CHECK_FNS = {
        "onet-33-develop-budgets-approve-expenditures-supplies": fn_check_sup_bud,
        "onet-3326-prepare-submit-budget-estimates-progress": fn_check_prg_bud,
        "onet-3362-perform-multifactor-data-cost-analyses": fn_check_mfc_anl,
        "onet-3397-match-appropriations-programs-appropriations-broad": fn_check_app_mch,
        "onet-3399-summarize-budgets-submit-recommendations-approval": fn_check_bud_sum,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_prd_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["orders"], 1, 10**5)
        q = u.int_in(d["unit_ord"], 1, 10**5)
        h = u.int_in(d["on_hand"], 0, 10**9)
        s = u.int_in(d["safety"], 0, 10**8)
        if any(x is None for x in (n, q, h, s)):
            return u.inv(tid, "bad_input")
        tot = s + q * n
        buy = tot - h if tot > h else 0
        return {
            "task_id": tid,
            "status": "valid",
            "req_units": tot,
            "to_buy": buy,
            "sufficient": buy == 0,
        }

    def fn_check_op_trnd(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sg * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["yr1_b"], 1, 10**12)
        b = u.int_in(d["yr2_b"], 1, 10**12)
        c = u.int_in(d["yr3_b"], 1, 10**12)
        if any(v is None for v in (a, b, c)):
            return u.inv(tid, "bad_input")
        span = c - a
        step = rhe(span, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_chg": step,
            "tot_chg": span,
            "accel": (c - b) > (b - a),
        }

    def fn_check_bud_chk(tid, d, u):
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
        l = u.int_in(d["lines"], 1, 10**5)
        c = u.int_in(d["complete"], 0, 10**5)
        e = u.int_in(d["math_err"], 0, 10**5)
        if any(x is None for x in (l, c, e)) or c > l:
            return u.inv(tid, "bad_input")
        gap = l - c
        rate = he(10000 * c, l)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_ln": gap,
            "comp_bps": rate,
            "pass_exm": (gap + e) == 0,
        }

    def fn_check_cba_cmp(tid, d, u):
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
        b1 = u.int_in(d["ben_a"], 1, 10**12)
        c1 = u.int_in(d["cst_a"], 1, 10**12)
        b2 = u.int_in(d["ben_b"], 1, 10**12)
        c2 = u.int_in(d["cst_b"], 1, 10**12)
        if any(v is None for v in (b1, c1, b2, c2)):
            return u.inv(tid, "bad_input")
        r1 = rhe(100 * b1, c1)
        r2 = rhe(100 * b2, c2)
        return {
            "task_id": tid,
            "status": "valid",
            "bcr_a_x100": r1,
            "bcr_b_x100": r2,
            "pick_a": not (r1 < r2),
        }

    def fn_check_dir_pol(tid, d, u):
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
        b = u.int_in(d["base_bud"], 1, 10**12)
        r = u.int_in(d["cut_bps"], 0, 5000)
        e = u.int_in(d["exempt_c"], 0, 10**12)
        if any(x is None for x in (b, r, e)) or e > b:
            return u.inv(tid, "bad_input")
        elig = b - e
        trim = he(r * elig, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "cuttable": elig,
            "req_cut": trim,
            "new_cap": b - trim,
        }

    CHECK_FNS = {
        "onet-34-review-processing-schedules-production-orders": fn_check_prd_inv,
        "onet-3401-review-operating-budgets-analyze-trends": fn_check_op_trnd,
        "onet-3402-examine-budget-estimates-completeness-accuracy": fn_check_bud_chk,
        "onet-3403-perform-cost-benefit-analyses-compare": fn_check_cba_cmp,
        "onet-3404-interpret-budget-directives-establish-policies": fn_check_dir_pol,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_ln_lim(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_amt"], 1, 10**12)
        l = u.int_in(d["off_lim"], 1, 10**12)
        f = u.int_in(d["fico"], 300, 850)
        if any(x is None for x in (r, l, f)):
            return u.inv(tid, "bad_input")
        exc = r - l if r > l else 0
        return {
            "task_id": tid,
            "status": "valid",
            "over_lim": exc,
            "direct_app": (exc == 0) and (not (f < 680)),
            "refer_mgmt": exc > 0,
        }

    def fn_check_app_fsb(tid, d, u):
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
        i = u.int_in(d["net_inc"], 1, 10**11)
        p = u.int_in(d["prop_val"], 1, 10**12)
        l = u.int_in(d["loan_amt"], 1, 10**12)
        f = u.int_in(d["fico"], 300, 850)
        if any(v is None for v in (i, p, l, f)):
            return u.inv(tid, "bad_input")
        r_ltv = rhe(10000 * l, p)
        r_lti = rhe(100 * l, i)
        ok = not (r_ltv > 8000 or r_lti > 400 or f < 660)
        return {
            "task_id": tid,
            "status": "valid",
            "ltv_bps": r_ltv,
            "lti_x100": r_lti,
            "feasible": ok,
        }

    def fn_check_ln_fil(tid, d, u):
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
        n = u.int_in(d["files"], 1, 10**6)
        p = u.int_in(d["updated"], 0, 10**6)
        s = u.int_in(d["stale_f"], 0, 10**6)
        if any(x is None for x in (n, p, s)) or p > n or s > n:
            return u.inv(tid, "bad_input")
        rem = n - p
        rate = he(10000 * p, n)
        return {
            "task_id": tid,
            "status": "valid",
            "pending": rem,
            "upd_bps": rate,
            "current": (rem + s) == 0,
        }

    def fn_check_ln_agr(tid, d, u):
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
        n = u.int_in(d["clauses"], 1, 10**5)
        c = u.int_in(d["checked"], 0, 10**5)
        e = u.int_in(d["errors"], 0, 10**5)
        if any(v is None for v in (n, c, e)) or c > n or e > c:
            return u.inv(tid, "bad_input")
        rem = n - c
        rate = rhe(10000 * e, n)
        return {
            "task_id": tid,
            "status": "valid",
            "unchecked": rem,
            "err_bps": rate,
            "ready_sig": (rem + e) == 0,
        }

    def fn_check_pay_sch(tid, d, u):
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
        p = u.int_in(d["prin"], 1, 10**12)
        r = u.int_in(d["apr_bps"], 0, 5000)
        m = u.int_in(d["term_mo"], 1, 480)
        if any(x is None for x in (p, r, m)):
            return u.inv(tid, "bad_input")
        ic = he(r * p, 120000)
        pc = he(p, m)
        return {
            "task_id": tid,
            "status": "valid",
            "mo_int": ic,
            "mo_prin": pc,
            "first_pay": ic + pc,
        }

    CHECK_FNS = {
        "onet-3407-approve-loans-specified-limits-refer": fn_check_ln_lim,
        "onet-3409-analyze-applicants-financial-status-credit": fn_check_app_fsb,
        "onet-3412-review-update-credit-loan-files": fn_check_ln_fil,
        "onet-3413-review-loan-agreements-they-complete": fn_check_ln_agr,
        "onet-3414-compute-payment-schedules": fn_check_pay_sch,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Compute financial fees, interest, and service charges": "onet-2570-compute-financial-fees-interest-service",
  "Perform patient services, such as answering the telephone or assisting patients with financial or medical questions": "onet-2636-perform-patient-services-answering-telephone",
  "Prepare reports to provide answers in response to specific problems": "onet-2637-prepare-reports-provide-answers-response",
  "Collect and analyze data, such as studying old records": "onet-2641-collect-analyze-data-studying-old",
  "Monitor and analyze sales promotion results to determine cost effectiveness of promotion campaigns": "onet-3233-monitor-analyze-sales-promotion-results",
  "Develop budgets or approve expenditures for supplies, materials, or human resources, ensuring that materials": "onet-33-develop-budgets-approve-expenditures-supplies",
  "Prepare and submit budget estimates, progress reports, or cost tracking reports": "onet-3326-prepare-submit-budget-estimates-progress",
  "Perform multifactor data and cost analyses that may be used": "onet-3362-perform-multifactor-data-cost-analyses",
  "Match appropriations for specific programs with appropriations for broader programs": "onet-3397-match-appropriations-programs-appropriations-broad",
  "Summarize budgets and submit recommendations for the approval or disapproval of funds requests": "onet-3399-summarize-budgets-submit-recommendations-approval",
  "Review processing schedules or production orders to make decisions concerning inventory requirements": "onet-34-review-processing-schedules-production-orders",
  "Review operating budgets to analyze trends affecting budget needs": "onet-3401-review-operating-budgets-analyze-trends",
  "Examine budget estimates for completeness, accuracy, and conformance with procedures and regulations": "onet-3402-examine-budget-estimates-completeness-accuracy",
  "Perform cost-benefit analyses to compare operating programs, review financial requests": "onet-3403-perform-cost-benefit-analyses-compare",
  "Interpret budget directives and establish policies for carrying out directives": "onet-3404-interpret-budget-directives-establish-policies",
  "Approve loans within specified limits, and refer loan applications outside those limits to management for approval": "onet-3407-approve-loans-specified-limits-refer",
  "Analyze applicants' financial status, credit, and property evaluations to determine feasibility of granting loans": "onet-3409-analyze-applicants-financial-status-credit",
  "Review and update credit and loan files": "onet-3412-review-update-credit-loan-files",
  "Review loan agreements to ensure that they are complete and accurate according to policy": "onet-3413-review-loan-agreements-they-complete",
  "Compute payment schedules": "onet-3414-compute-payment-schedules"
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
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
