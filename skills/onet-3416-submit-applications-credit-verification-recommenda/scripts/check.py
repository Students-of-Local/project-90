#!/usr/bin/env python3
"""Clean-room independent verifier for onet-3416-submit-applications-credit-verification-recommenda."""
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
  "onet-3416-submit-applications-credit-verification-recommenda": "onet-3416-submit-applications-credit-verification-recommenda",
  "onet-3425-analyze-potential-loan-markets-develop": "onet-3425-analyze-potential-loan-markets-develop",
  "onet-7199-review-operational-expenses-budget-estimates": "onet-7199-review-operational-expenses-budget-estimates",
  "onet-7217-prepare-administer-budgets-approve-review": "onet-7217-prepare-administer-budgets-approve-review",
  "onet-7226-maintain-records-sales-rental-usage": "onet-7226-maintain-records-sales-rental-usage",
  "onet-7228-prepare-detailed-budgets-financial-reports": "onet-7228-prepare-detailed-budgets-financial-reports",
  "onet-7319-prepare-reports-exhibits-supporting-schedules": "onet-7319-prepare-reports-exhibits-supporting-schedules",
  "onet-7326-review-applications-mergers-acquisitions-establish": "onet-7326-review-applications-mergers-acquisitions-establish",
  "onet-7328-evaluate-data-processing-applications-institutions": "onet-7328-evaluate-data-processing-applications-institutions",
  "onet-80-analyze-blueprints-documentation-prepare-time": "onet-80-analyze-blueprints-documentation-prepare-time",
  "onet-81-assess-cost-effectiveness-products-projects": "onet-81-assess-cost-effectiveness-products-projects",
  "onet-8150-monitor-daily-stock-prices-compute": "onet-8150-monitor-daily-stock-prices-compute",
  "onet-84-prepare-estimates-used-management-purposes": "onet-84-prepare-estimates-used-management-purposes",
  "onet-85-prepare-estimates-use-selecting-vendors": "onet-85-prepare-estimates-use-selecting-vendors",
  "onet-86-review-material-labor-requirements-decide": "onet-86-review-material-labor-requirements-decide",
  "onet-87-prepare-cost-expenditure-statements-documentation": "onet-87-prepare-cost-expenditure-statements-documentation",
  "onet-88-prepare-maintain-directory-suppliers-contractors": "onet-88-prepare-maintain-directory-suppliers-contractors",
  "onet-8825-analyze-operations-evaluate-performance-company": "onet-8825-analyze-operations-evaluate-performance-company",
  "onet-8834-prepare-present-reports-concerning-expenses": "onet-8834-prepare-present-reports-concerning-expenses",
  "onet-8855-prepare-file-annual-tax-returns": "onet-8855-prepare-file-annual-tax-returns"
}
REQ_FIELDS = {
  "onet-3416-submit-applications-credit-verification-recommenda": [
    "apps",
    "verified",
    "rec_app",
    "min_ver"
  ],
  "onet-3425-analyze-potential-loan-markets-develop": [
    "leads",
    "refs",
    "funded",
    "avg_ln"
  ],
  "onet-7199-review-operational-expenses-budget-estimates": [
    "est_c",
    "act_c",
    "tol_bps"
  ],
  "onet-7217-prepare-administer-budgets-approve-review": [
    "bud_c",
    "spent_c",
    "req_c"
  ],
  "onet-7226-maintain-records-sales-rental-usage": [
    "sales_c",
    "rent_c",
    "perm_c",
    "maint_c"
  ],
  "onet-7228-prepare-detailed-budgets-financial-reports": [
    "units",
    "rent_u",
    "vac_bps",
    "opex_c"
  ],
  "onet-7319-prepare-reports-exhibits-supporting-schedules": [
    "cap_c",
    "ast_c",
    "npl_c",
    "loans_c"
  ],
  "onet-7326-review-applications-mergers-acquisitions-establish": [
    "hhi_pre",
    "hhi_chg",
    "cap_bps"
  ],
  "onet-7328-evaluate-data-processing-applications-institutions": [
    "controls",
    "pass_c",
    "high_f"
  ],
  "onet-80-analyze-blueprints-documentation-prepare-time": [
    "mat_c",
    "lab_hrs",
    "lab_rt",
    "eq_c"
  ],
  "onet-81-assess-cost-effectiveness-products-projects": [
    "cost_c",
    "units_out",
    "bench_u"
  ],
  "onet-8150-monitor-daily-stock-prices-compute": [
    "shares",
    "px_c",
    "loan_c",
    "maint_bps"
  ],
  "onet-84-prepare-estimates-used-management-purposes": [
    "tasks",
    "hrs_t",
    "team_sz",
    "rate_hr"
  ],
  "onet-85-prepare-estimates-use-selecting-vendors": [
    "bid_a",
    "bid_b",
    "est_c"
  ],
  "onet-86-review-material-labor-requirements-decide": [
    "units",
    "mat_u",
    "lab_u",
    "fixed_c",
    "buy_u"
  ],
  "onet-87-prepare-cost-expenditure-statements-documentation": [
    "prior_c",
    "curr_c",
    "bud_ytd"
  ],
  "onet-88-prepare-maintain-directory-suppliers-contractors": [
    "vendors",
    "active",
    "ins_ok",
    "vetted"
  ],
  "onet-8825-analyze-operations-evaluate-performance-company": [
    "kpis",
    "met_kpis",
    "rev_act",
    "rev_tgt"
  ],
  "onet-8834-prepare-present-reports-concerning-expenses": [
    "bud_c",
    "exp_c",
    "stat_cnt",
    "comp_cnt"
  ],
  "onet-8855-prepare-file-annual-tax-returns": [
    "gross_i",
    "deduct_c",
    "tax_bps",
    "paid_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-3416-submit-applications-credit-verification-recommenda": [
    "apps",
    "min_ver",
    "rec_app",
    "verified"
  ],
  "onet-3425-analyze-potential-loan-markets-develop": [
    "avg_ln",
    "funded",
    "leads",
    "refs"
  ],
  "onet-7199-review-operational-expenses-budget-estimates": [
    "act_c",
    "est_c",
    "tol_bps"
  ],
  "onet-7217-prepare-administer-budgets-approve-review": [
    "bud_c",
    "req_c",
    "spent_c"
  ],
  "onet-7226-maintain-records-sales-rental-usage": [
    "maint_c",
    "perm_c",
    "rent_c",
    "sales_c"
  ],
  "onet-7228-prepare-detailed-budgets-financial-reports": [
    "opex_c",
    "rent_u",
    "units",
    "vac_bps"
  ],
  "onet-7319-prepare-reports-exhibits-supporting-schedules": [
    "ast_c",
    "cap_c",
    "loans_c",
    "npl_c"
  ],
  "onet-7326-review-applications-mergers-acquisitions-establish": [
    "cap_bps",
    "hhi_chg",
    "hhi_pre"
  ],
  "onet-7328-evaluate-data-processing-applications-institutions": [
    "controls",
    "high_f",
    "pass_c"
  ],
  "onet-80-analyze-blueprints-documentation-prepare-time": [
    "eq_c",
    "lab_hrs",
    "lab_rt",
    "mat_c"
  ],
  "onet-81-assess-cost-effectiveness-products-projects": [
    "bench_u",
    "cost_c",
    "units_out"
  ],
  "onet-8150-monitor-daily-stock-prices-compute": [
    "loan_c",
    "maint_bps",
    "px_c",
    "shares"
  ],
  "onet-84-prepare-estimates-used-management-purposes": [
    "hrs_t",
    "rate_hr",
    "tasks",
    "team_sz"
  ],
  "onet-85-prepare-estimates-use-selecting-vendors": [
    "bid_a",
    "bid_b",
    "est_c"
  ],
  "onet-86-review-material-labor-requirements-decide": [
    "buy_u",
    "fixed_c",
    "lab_u",
    "mat_u",
    "units"
  ],
  "onet-87-prepare-cost-expenditure-statements-documentation": [
    "bud_ytd",
    "curr_c",
    "prior_c"
  ],
  "onet-88-prepare-maintain-directory-suppliers-contractors": [
    "active",
    "ins_ok",
    "vendors",
    "vetted"
  ],
  "onet-8825-analyze-operations-evaluate-performance-company": [
    "kpis",
    "met_kpis",
    "rev_act",
    "rev_tgt"
  ],
  "onet-8834-prepare-present-reports-concerning-expenses": [
    "bud_c",
    "comp_cnt",
    "exp_c",
    "stat_cnt"
  ],
  "onet-8855-prepare-file-annual-tax-returns": [
    "deduct_c",
    "gross_i",
    "paid_c",
    "tax_bps"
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

    def fn_check_crd_sub(tid, d, u):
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
        a = u.int_in(d["apps"], 1, 10**6)
        v = u.int_in(d["verified"], 1, 10**6)
        r = u.int_in(d["rec_app"], 0, 10**6)
        m = u.int_in(d["min_ver"], 1, 10**6)
        if any(x is None for x in (a, v, r, m)) or v > a or r > v:
            return u.inv(tid, "bad_input")
        pend = a - v
        rate = rhe(10000 * r, v)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified": pend,
            "app_bps": rate,
            "ready_batch": not (v < m),
        }

    def fn_check_ln_mkt(tid, d, u):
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
        l = u.int_in(d["leads"], 1, 10**6)
        r = u.int_in(d["refs"], 0, 10**6)
        f = u.int_in(d["funded"], 0, 10**6)
        a = u.int_in(d["avg_ln"], 1, 10**10)
        if any(v is None for v in (l, r, f, a)) or r > l or f > l:
            return u.inv(tid, "bad_input")
        rr = he(10000 * r, l)
        cr = he(10000 * f, l)
        vol = a * f
        return {
            "task_id": tid,
            "status": "valid",
            "ref_bps": rr,
            "conv_bps": cr,
            "fund_vol": vol,
        }

    def fn_check_opx_rev(tid, d, u):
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
        e = u.int_in(d["est_c"], 1, 10**12)
        a = u.int_in(d["act_c"], 0, 10**12)
        t = u.int_in(d["tol_bps"], 0, 5000)
        if any(x is None for x in (e, a, t)):
            return u.inv(tid, "bad_input")
        diff = a - e
        bps = rhe(10000 * diff, e)
        mag = bps if bps >= 0 else -bps
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": diff,
            "var_bps": bps,
            "within_tol": not (mag > t),
        }

    def fn_check_bud_adm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bud_c"], 1, 10**12)
        s = u.int_in(d["spent_c"], 0, 10**12)
        r = u.int_in(d["req_c"], 1, 10**12)
        if any(v is None for v in (b, s, r)):
            return u.inv(tid, "bad_input")
        tot = r + s
        left = b - tot
        return {
            "task_id": tid,
            "status": "valid",
            "proj_spent": tot,
            "rem_bud": left,
            "approve": left >= 0,
        }

    def fn_check_use_rec(tid, d, u):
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
        s = u.int_in(d["sales_c"], 1, 10**12)
        r = u.int_in(d["rent_c"], 0, 10**12)
        p = u.int_in(d["perm_c"], 0, 10**11)
        m = u.int_in(d["maint_c"], 0, 10**12)
        if any(x is None for x in (s, r, p, m)):
            return u.inv(tid, "bad_input")
        inc = p + r + s
        net = inc - m
        sh = he(10000 * m, inc)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_rev": inc,
            "net_ops": net,
            "maint_bps": sh,
        }

    CHECK_FNS = {
        "onet-3416-submit-applications-credit-verification-recommenda": fn_check_crd_sub,
        "onet-3425-analyze-potential-loan-markets-develop": fn_check_ln_mkt,
        "onet-7199-review-operational-expenses-budget-estimates": fn_check_opx_rev,
        "onet-7217-prepare-administer-budgets-approve-review": fn_check_bud_adm,
        "onet-7226-maintain-records-sales-rental-usage": fn_check_use_rec,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_prp_bud(tid, d, u):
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
        n = u.int_in(d["units"], 1, 10**5)
        r = u.int_in(d["rent_u"], 1, 10**8)
        v = u.int_in(d["vac_bps"], 0, 10000)
        o = u.int_in(d["opex_c"], 0, 10**12)
        if any(x is None for x in (n, r, v, o)):
            return u.inv(tid, "bad_input")
        pot = r * n
        vac = rhe(v * pot, 10000)
        net_i = pot - vac
        return {
            "task_id": tid,
            "status": "valid",
            "gross_rent": pot,
            "eff_inc": net_i,
            "noi_cents": net_i - o,
        }

    def fn_check_saf_exh(tid, d, u):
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
        c = u.int_in(d["cap_c"], 1, 10**13)
        a = u.int_in(d["ast_c"], 1, 10**13)
        p = u.int_in(d["npl_c"], 0, 10**13)
        l = u.int_in(d["loans_c"], 1, 10**13)
        if any(v is None for v in (c, a, p, l)) or p > l:
            return u.inv(tid, "bad_input")
        r1 = he(10000 * c, a)
        r2 = he(10000 * p, l)
        ok = not (r1 < 800 or r2 > 300)
        return {
            "task_id": tid,
            "status": "valid",
            "lev_bps": r1,
            "npl_bps": r2,
            "sound": ok,
        }

    def fn_check_ma_rev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["hhi_pre"], 1, 10000)
        c = u.int_in(d["hhi_chg"], 0, 5000)
        b = u.int_in(d["cap_bps"], 0, 5000)
        if any(x is None for x in (p, c, b)) or c + p > 10000:
            return u.inv(tid, "bad_input")
        aft = c + p
        mkt = not (aft > 1800 and c > 200)
        return {
            "task_id": tid,
            "status": "valid",
            "hhi_post": aft,
            "conc_ok": mkt,
            "approve": mkt and (not (b < 1000)),
        }

    def fn_check_dp_evl(tid, d, u):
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
        n = u.int_in(d["controls"], 1, 10**5)
        p = u.int_in(d["pass_c"], 0, 10**5)
        h = u.int_in(d["high_f"], 0, 10**5)
        if any(v is None for v in (n, p, h)) or p > n:
            return u.inv(tid, "bad_input")
        bad = n - p
        rate = rhe(10000 * p, n)
        ok = (h == 0) and (not (rate < 9000))
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": bad,
            "pass_bps": rate,
            "satisfactory": ok,
        }

    def fn_check_bp_est(tid, d, u):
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
        m = u.int_in(d["mat_c"], 0, 10**11)
        h = u.int_in(d["lab_hrs"], 1, 10**6)
        r = u.int_in(d["lab_rt"], 1, 10**7)
        e = u.int_in(d["eq_c"], 0, 10**11)
        if any(x is None for x in (m, h, r, e)):
            return u.inv(tid, "bad_input")
        pay = r * h
        all_c = e + pay + m
        shifts = he(h, 8)
        return {
            "task_id": tid,
            "status": "valid",
            "lab_cost": pay,
            "tot_cost": all_c,
            "days_est": shifts,
        }

    CHECK_FNS = {
        "onet-7228-prepare-detailed-budgets-financial-reports": fn_check_prp_bud,
        "onet-7319-prepare-reports-exhibits-supporting-schedules": fn_check_saf_exh,
        "onet-7326-review-applications-mergers-acquisitions-establish": fn_check_ma_rev,
        "onet-7328-evaluate-data-processing-applications-institutions": fn_check_dp_evl,
        "onet-80-analyze-blueprints-documentation-prepare-time": fn_check_bp_est,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_ce_ass(tid, d, u):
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
        c = u.int_in(d["cost_c"], 1, 10**12)
        n = u.int_in(d["units_out"], 1, 10**7)
        b = u.int_in(d["bench_u"], 1, 10**9)
        if any(x is None for x in (c, n, b)):
            return u.inv(tid, "bad_input")
        per = rhe(c, n)
        gap = per - b
        return {
            "task_id": tid,
            "status": "valid",
            "cost_unit": per,
            "diff_unit": gap,
            "effective": gap <= 0,
        }

    def fn_check_stk_col(tid, d, u):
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
        s = u.int_in(d["shares"], 1, 10**7)
        p = u.int_in(d["px_c"], 1, 10**7)
        l = u.int_in(d["loan_c"], 1, 10**12)
        m = u.int_in(d["maint_bps"], 1000, 9500)
        if any(v is None for v in (s, p, l, m)):
            return u.inv(tid, "bad_input")
        val = p * s
        need = he(10000 * l, m)
        gap = need - val if need > val else 0
        return {
            "task_id": tid,
            "status": "valid",
            "mkt_val": val,
            "call_c": gap,
            "margin_call": gap > 0,
        }

    def fn_check_mgt_est(tid, d, u):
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
        n = u.int_in(d["tasks"], 1, 10**5)
        h = u.int_in(d["hrs_t"], 1, 1000)
        s = u.int_in(d["team_sz"], 1, 500)
        r = u.int_in(d["rate_hr"], 1, 10**7)
        if any(x is None for x in (n, h, s, r)):
            return u.inv(tid, "bad_input")
        hrs = h * n
        days = rhe(hrs, 8 * s)
        bud = r * hrs
        return {
            "task_id": tid,
            "status": "valid",
            "tot_hrs": hrs,
            "cal_days": days,
            "tot_cost": bud,
        }

    def fn_check_vnd_sel(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["bid_a"], 1, 10**12)
        b = u.int_in(d["bid_b"], 1, 10**12)
        e = u.int_in(d["est_c"], 1, 10**12)
        if any(v is None for v in (a, b, e)):
            return u.inv(tid, "bad_input")
        win = a if a <= b else b
        gap = a - b if a >= b else b - a
        return {
            "task_id": tid,
            "status": "valid",
            "low_bid": win,
            "spread": gap,
            "vs_est": win - e,
            "pick_a": not (a > b),
        }

    def fn_check_mke_buy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["units"], 1, 10**7)
        m = u.int_in(d["mat_u"], 0, 10**8)
        l = u.int_in(d["lab_u"], 0, 10**8)
        f = u.int_in(d["fixed_c"], 0, 10**11)
        b = u.int_in(d["buy_u"], 1, 10**8)
        if any(x is None for x in (n, m, l, f, b)):
            return u.inv(tid, "bad_input")
        c_m = (l + m) * n + f
        c_b = b * n
        diff = c_b - c_m if c_b >= c_m else c_m - c_b
        return {
            "task_id": tid,
            "status": "valid",
            "make_c": c_m,
            "buy_c": c_b,
            "sav_c": diff,
            "prefer_make": not (c_m > c_b),
        }

    CHECK_FNS = {
        "onet-81-assess-cost-effectiveness-products-projects": fn_check_ce_ass,
        "onet-8150-monitor-daily-stock-prices-compute": fn_check_stk_col,
        "onet-84-prepare-estimates-used-management-purposes": fn_check_mgt_est,
        "onet-85-prepare-estimates-use-selecting-vendors": fn_check_vnd_sel,
        "onet-86-review-material-labor-requirements-decide": fn_check_mke_buy,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_cst_stm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prior_c"], 0, 10**12)
        c = u.int_in(d["curr_c"], 0, 10**12)
        b = u.int_in(d["bud_ytd"], 1, 10**12)
        if any(x is None for x in (p, c, b)):
            return u.inv(tid, "bad_input")
        tot = c + p
        diff = tot - b
        return {
            "task_id": tid,
            "status": "valid",
            "ytd_c": tot,
            "var_ytd": diff,
            "within_ytd": not (diff > 0),
        }

    def fn_check_sup_dir(tid, d, u):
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
        n = u.int_in(d["vendors"], 1, 10**6)
        a = u.int_in(d["active"], 0, 10**6)
        i = u.int_in(d["ins_ok"], 0, 10**6)
        t = u.int_in(d["vetted"], 0, 10**6)
        if any(v is None for v in (n, a, i, t)) or max(a, i, t) > n:
            return u.inv(tid, "bad_input")
        off = n - a
        low = sorted((a, i, t))[0]
        rate = rhe(10000 * low, n)
        return {
            "task_id": tid,
            "status": "valid",
            "inactive": off,
            "ready_v": low,
            "ready_bps": rate,
        }

    def fn_check_ops_evl(tid, d, u):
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
        k = u.int_in(d["kpis"], 1, 1000)
        m = u.int_in(d["met_kpis"], 0, 1000)
        a = u.int_in(d["rev_act"], 0, 10**12)
        t = u.int_in(d["rev_tgt"], 1, 10**12)
        if any(x is None for x in (k, m, a, t)) or m > k:
            return u.inv(tid, "bad_input")
        rk = he(10000 * m, k)
        rr = he(10000 * a, t)
        ok = not (rk < 8000 or rr < 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "kpi_bps": rk,
            "rev_bps": rr,
            "exceeds": ok,
        }

    def fn_check_exp_rpt(tid, d, u):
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
        b = u.int_in(d["bud_c"], 1, 10**12)
        e = u.int_in(d["exp_c"], 0, 10**12)
        s = u.int_in(d["stat_cnt"], 1, 10000)
        c = u.int_in(d["comp_cnt"], 0, 10000)
        if any(v is None for v in (b, e, s, c)) or c > s:
            return u.inv(tid, "bad_input")
        diff = e - b
        rate = rhe(10000 * c, s)
        ok = (diff <= 0) and (s == c)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": diff,
            "comp_bps": rate,
            "clean_rpt": ok,
        }

    def fn_check_tax_fil(tid, d, u):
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
        g = u.int_in(d["gross_i"], 0, 10**12)
        k = u.int_in(d["deduct_c"], 0, 10**12)
        r = u.int_in(d["tax_bps"], 0, 6000)
        p = u.int_in(d["paid_c"], 0, 10**12)
        if any(x is None for x in (g, k, r, p)):
            return u.inv(tid, "bad_input")
        base = g - k if g > k else 0
        liab = he(r * base, 10000)
        net = liab - p
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_i": base,
            "tax_due": liab,
            "bal_due": net,
            "refund": p > liab,
        }

    CHECK_FNS = {
        "onet-87-prepare-cost-expenditure-statements-documentation": fn_check_cst_stm,
        "onet-88-prepare-maintain-directory-suppliers-contractors": fn_check_sup_dir,
        "onet-8825-analyze-operations-evaluate-performance-company": fn_check_ops_evl,
        "onet-8834-prepare-present-reports-concerning-expenses": fn_check_exp_rpt,
        "onet-8855-prepare-file-annual-tax-returns": fn_check_tax_fil,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Submit applications to credit analysts for verification and recommendation": "onet-3416-submit-applications-credit-verification-recommenda",
  "Analyze potential loan markets and develop referral networks to locate prospects for loans": "onet-3425-analyze-potential-loan-markets-develop",
  "Review operational expenses, budget estimates, betting accounts, or collection reports for accuracy": "onet-7199-review-operational-expenses-budget-estimates",
  "Prepare and administer budgets, approve and review expenditures, and prepare financial reports": "onet-7217-prepare-administer-budgets-approve-review",
  "Maintain records of sales, rental or usage activity, special permits issued, maintenance and operating costs": "onet-7226-maintain-records-sales-rental-usage",
  "Prepare detailed budgets and financial reports for properties": "onet-7228-prepare-detailed-budgets-financial-reports",
  "Prepare reports, exhibits, and other supporting schedules that detail an institution's safety and soundness": "onet-7319-prepare-reports-exhibits-supporting-schedules",
  "Review applications for mergers, acquisitions, establishment of new institutions": "onet-7326-review-applications-mergers-acquisitions-establish",
  "Evaluate data processing applications for institutions under examination to develop recommendations": "onet-7328-evaluate-data-processing-applications-institutions",
  "Analyze blueprints and other documentation to prepare time, cost, materials, and labor estimates": "onet-80-analyze-blueprints-documentation-prepare-time",
  "Assess cost effectiveness of products, projects or services": "onet-81-assess-cost-effectiveness-products-projects",
  "Monitor daily stock prices and compute fluctuations to determine the need for additional collateral to secure loans": "onet-8150-monitor-daily-stock-prices-compute",
  "Prepare estimates used by management for purposes such as planning, organizing, and scheduling work": "onet-84-prepare-estimates-used-management-purposes",
  "Prepare estimates for use in selecting vendors or subcontractors": "onet-85-prepare-estimates-use-selecting-vendors",
  "Review material and labor requirements to decide whether it is more cost-effective": "onet-86-review-material-labor-requirements-decide",
  "Prepare cost and expenditure statements and other necessary documentation at regular intervals": "onet-87-prepare-cost-expenditure-statements-documentation",
  "Prepare and maintain a directory of suppliers, contractors and subcontractors": "onet-88-prepare-maintain-directory-suppliers-contractors",
  "Analyze operations to evaluate performance of a company or its staff in meeting objectives or": "onet-8825-analyze-operations-evaluate-performance-company",
  "Prepare or present reports concerning activities, expenses, budgets, government statutes or rulings": "onet-8834-prepare-present-reports-concerning-expenses",
  "Prepare and file annual tax returns or prepare financial information so that outside accountants can complete tax": "onet-8855-prepare-file-annual-tax-returns"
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
