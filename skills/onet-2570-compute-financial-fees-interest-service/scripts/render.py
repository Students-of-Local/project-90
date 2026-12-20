#!/usr/bin/env python3
"""Deterministic renderer for onet-2570-compute-financial-fees-interest-service."""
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

    def fn_render_fin_fee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bal_c"], 1, 10**12)
        rb = u.int_in(d["rate_bps"], 0, 5000)
        sf = u.int_in(d["svc_fee"], 0, 10**8)
        lf = u.int_in(d["late_fee"], 0, 10**8)
        if None in (bl, rb, sf, lf):
            return u.inv(tid, "bad_input")
        ic = u.div_he(bl * rb, 120000)
        tc = ic + sf + lf
        return {
            "task_id": tid,
            "status": "valid",
            "int_cents": ic,
            "tot_chg": tc,
            "new_bal": bl + tc,
        }

    def fn_render_pat_svc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cg = u.int_in(d["chg_c"], 1, 10**10)
        ib = u.int_in(d["ins_bps"], 0, 10000)
        cp = u.int_in(d["copay_c"], 0, 10**8)
        if None in (cg, ib, cp):
            return u.inv(tid, "bad_input")
        ip = u.div_he(cg * ib, 10000)
        pr = cg - ip
        return {
            "task_id": tid,
            "status": "valid",
            "ins_pay": ip,
            "pat_due": pr + cp,
            "ins_covers_most": ib >= 5000,
        }

    def fn_render_iss_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["tickets"], 1, 10**6)
        rs = u.int_in(d["resolved"], 0, 10**6)
        ah = u.int_in(d["avg_hrs"], 1, 10000)
        sh = u.int_in(d["sla_hrs"], 1, 10000)
        if None in (tk, rs, ah, sh) or rs > tk:
            return u.inv(tid, "bad_input")
        op = tk - rs
        rb = u.div_he(rs * 10000, tk)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": op,
            "res_bps": rb,
            "sla_ok": ah <= sh,
        }

    def fn_render_arc_dat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["old_cnt"], 1, 10**7)
        nc = u.int_in(d["new_cnt"], 0, 10**7)
        ec = u.int_in(d["err_cnt"], 0, 10**7)
        if None in (oc, nc, ec) or ec > oc + nc:
            return u.inv(tid, "bad_input")
        tot = oc + nc
        eb = u.div_he(ec * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_rec": tot,
            "err_bps": eb,
            "quality_ok": eb <= 100,
        }

    def fn_render_prm_res(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["promo_c"], 1, 10**11)
        br = u.int_in(d["base_rev"], 1, 10**12)
        pr = u.int_in(d["promo_rev"], 1, 10**12)
        mb = u.int_in(d["mgn_bps"], 1, 10000)
        if None in (pc, br, pr, mb):
            return u.inv(tid, "bad_input")
        lf = pr - br
        gp = u.div_he(lf * mb, 10000)
        np = gp - pc
        return {
            "task_id": tid,
            "status": "valid",
            "rev_lift": lf,
            "net_promo": np,
            "effective": np > 0,
        }

    RENDER_FNS = {
        "onet-2570-compute-financial-fees-interest-service": fn_render_fin_fee,
        "onet-2636-perform-patient-services-answering-telephone": fn_render_pat_svc,
        "onet-2637-prepare-reports-provide-answers-response": fn_render_iss_rpt,
        "onet-2641-collect-analyze-data-studying-old": fn_render_arc_dat,
        "onet-3233-monitor-analyze-sales-promotion-results": fn_render_prm_res,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_sup_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["bud_c"], 1, 10**12)
        sp = u.int_in(d["sup_c"], 0, 10**11)
        mt = u.int_in(d["mat_c"], 0, 10**11)
        hr = u.int_in(d["hr_c"], 0, 10**11)
        if None in (bd, sp, mt, hr):
            return u.inv(tid, "bad_input")
        tr = sp + mt + hr
        return {
            "task_id": tid,
            "status": "valid",
            "tot_req": tr,
            "rem_bud": bd - tr,
            "approve": tr <= bd,
        }

    def fn_render_prg_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tot_bud"], 1, 10**12)
        sp = u.int_in(d["spent"], 0, 10**12)
        pw = u.int_in(d["pct_work"], 1, 100)
        if None in (tb, sp, pw):
            return u.inv(tid, "bad_input")
        bb = u.div_he(sp * 10000, tb)
        ec = u.div_he(sp * 100, pw)
        return {
            "task_id": tid,
            "status": "valid",
            "burn_bps": bb,
            "est_eac": ec,
            "on_budget": ec <= tb,
        }

    def fn_render_mfc_anl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["lab_c"], 1, 10**11)
        mc = u.int_in(d["mat_c"], 0, 10**11)
        ec = u.int_in(d["eng_c"], 0, 10**11)
        un = u.int_in(d["units"], 1, 10**7)
        if None in (lc, mc, ec, un):
            return u.inv(tid, "bad_input")
        tc = lc + mc + ec
        uc = u.div_he(tc, un)
        lb = u.div_he(lc * 10000, tc)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cost": tc,
            "unit_cost": uc,
            "lab_bps": lb,
        }

    def fn_render_app_mch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["broad_c"], 1, 10**12)
        pa = u.int_in(d["prog_a"], 0, 10**12)
        pb = u.int_in(d["prog_b"], 0, 10**12)
        pc = u.int_in(d["prog_c"], 0, 10**12)
        if None in (bc, pa, pb, pc):
            return u.inv(tid, "bad_input")
        al = pa + pb + pc
        return {
            "task_id": tid,
            "status": "valid",
            "alloc_c": al,
            "unalloc_c": bc - al,
            "valid_match": al <= bc,
        }

    def fn_render_bud_sum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_c"], 1, 10**12)
        cp = u.int_in(d["cap_c"], 1, 10**12)
        ps = u.int_in(d["prio_sc"], 0, 100)
        if None in (rq, cp, ps):
            return u.inv(tid, "bad_input")
        ct = max(0, rq - cp)
        rc = min(rq, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "cut_c": ct,
            "rec_amt": rc,
            "approve_full": rq <= cp and ps >= 70,
        }

    RENDER_FNS = {
        "onet-33-develop-budgets-approve-expenditures-supplies": fn_render_sup_bud,
        "onet-3326-prepare-submit-budget-estimates-progress": fn_render_prg_bud,
        "onet-3362-perform-multifactor-data-cost-analyses": fn_render_mfc_anl,
        "onet-3397-match-appropriations-programs-appropriations-broad": fn_render_app_mch,
        "onet-3399-summarize-budgets-submit-recommendations-approval": fn_render_bud_sum,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_prd_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 10**5)
        uo = u.int_in(d["unit_ord"], 1, 10**5)
        oh = u.int_in(d["on_hand"], 0, 10**9)
        sf = u.int_in(d["safety"], 0, 10**8)
        if None in (od, uo, oh, sf):
            return u.inv(tid, "bad_input")
        nd = od * uo + sf
        tb = max(0, nd - oh)
        return {
            "task_id": tid,
            "status": "valid",
            "req_units": nd,
            "to_buy": tb,
            "sufficient": oh >= nd,
        }

    def fn_render_op_trnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        y1 = u.int_in(d["yr1_b"], 1, 10**12)
        y2 = u.int_in(d["yr2_b"], 1, 10**12)
        y3 = u.int_in(d["yr3_b"], 1, 10**12)
        if None in (y1, y2, y3):
            return u.inv(tid, "bad_input")
        d1 = y2 - y1
        d2 = y3 - y2
        av = u.div_he(y3 - y1, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_chg": av,
            "tot_chg": y3 - y1,
            "accel": d2 > d1,
        }

    def fn_render_bud_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["lines"], 1, 10**5)
        cm = u.int_in(d["complete"], 0, 10**5)
        me = u.int_in(d["math_err"], 0, 10**5)
        if None in (ln, cm, me) or cm > ln:
            return u.inv(tid, "bad_input")
        ms = ln - cm
        cb = u.div_he(cm * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_ln": ms,
            "comp_bps": cb,
            "pass_exm": ms == 0 and me == 0,
        }

    def fn_render_cba_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ba = u.int_in(d["ben_a"], 1, 10**12)
        ca = u.int_in(d["cst_a"], 1, 10**12)
        bb = u.int_in(d["ben_b"], 1, 10**12)
        cb = u.int_in(d["cst_b"], 1, 10**12)
        if None in (ba, ca, bb, cb):
            return u.inv(tid, "bad_input")
        ra = u.div_he(ba * 100, ca)
        rb = u.div_he(bb * 100, cb)
        return {
            "task_id": tid,
            "status": "valid",
            "bcr_a_x100": ra,
            "bcr_b_x100": rb,
            "pick_a": ra >= rb,
        }

    def fn_render_dir_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bb = u.int_in(d["base_bud"], 1, 10**12)
        cb = u.int_in(d["cut_bps"], 0, 5000)
        ex = u.int_in(d["exempt_c"], 0, 10**12)
        if None in (bb, cb, ex) or ex > bb:
            return u.inv(tid, "bad_input")
        ct = bb - ex
        rc = u.div_he(ct * cb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "cuttable": ct,
            "req_cut": rc,
            "new_cap": bb - rc,
        }

    RENDER_FNS = {
        "onet-34-review-processing-schedules-production-orders": fn_render_prd_inv,
        "onet-3401-review-operating-budgets-analyze-trends": fn_render_op_trnd,
        "onet-3402-examine-budget-estimates-completeness-accuracy": fn_render_bud_chk,
        "onet-3403-perform-cost-benefit-analyses-compare": fn_render_cba_cmp,
        "onet-3404-interpret-budget-directives-establish-policies": fn_render_dir_pol,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_ln_lim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ra = u.int_in(d["req_amt"], 1, 10**12)
        ol = u.int_in(d["off_lim"], 1, 10**12)
        fc = u.int_in(d["fico"], 300, 850)
        if None in (ra, ol, fc):
            return u.inv(tid, "bad_input")
        ov = max(0, ra - ol)
        return {
            "task_id": tid,
            "status": "valid",
            "over_lim": ov,
            "direct_app": ra <= ol and fc >= 680,
            "refer_mgmt": ra > ol,
        }

    def fn_render_app_fsb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ni = u.int_in(d["net_inc"], 1, 10**11)
        pv = u.int_in(d["prop_val"], 1, 10**12)
        la = u.int_in(d["loan_amt"], 1, 10**12)
        fc = u.int_in(d["fico"], 300, 850)
        if None in (ni, pv, la, fc):
            return u.inv(tid, "bad_input")
        ltv = u.div_he(la * 10000, pv)
        lti = u.div_he(la * 100, ni)
        return {
            "task_id": tid,
            "status": "valid",
            "ltv_bps": ltv,
            "lti_x100": lti,
            "feasible": ltv <= 8000 and lti <= 400 and fc >= 660,
        }

    def fn_render_ln_fil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files"], 1, 10**6)
        up = u.int_in(d["updated"], 0, 10**6)
        st = u.int_in(d["stale_f"], 0, 10**6)
        if None in (fl, up, st) or up > fl or st > fl:
            return u.inv(tid, "bad_input")
        pn = fl - up
        ub = u.div_he(up * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "pending": pn,
            "upd_bps": ub,
            "current": pn == 0 and st == 0,
        }

    def fn_render_ln_agr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clauses"], 1, 10**5)
        ch = u.int_in(d["checked"], 0, 10**5)
        er = u.int_in(d["errors"], 0, 10**5)
        if None in (cl, ch, er) or ch > cl or er > ch:
            return u.inv(tid, "bad_input")
        uc = cl - ch
        eb = u.div_he(er * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "unchecked": uc,
            "err_bps": eb,
            "ready_sig": uc == 0 and er == 0,
        }

    def fn_render_pay_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prin"], 1, 10**12)
        ab = u.int_in(d["apr_bps"], 0, 5000)
        tm = u.int_in(d["term_mo"], 1, 480)
        if None in (pr, ab, tm):
            return u.inv(tid, "bad_input")
        mi = u.div_he(pr * ab, 120000)
        mp = u.div_he(pr, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "mo_int": mi,
            "mo_prin": mp,
            "first_pay": mp + mi,
        }

    RENDER_FNS = {
        "onet-3407-approve-loans-specified-limits-refer": fn_render_ln_lim,
        "onet-3409-analyze-applicants-financial-status-credit": fn_render_app_fsb,
        "onet-3412-review-update-credit-loan-files": fn_render_ln_fil,
        "onet-3413-review-loan-agreements-they-complete": fn_render_ln_agr,
        "onet-3414-compute-payment-schedules": fn_render_pay_sch,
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
