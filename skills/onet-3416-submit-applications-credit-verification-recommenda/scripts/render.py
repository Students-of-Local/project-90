#!/usr/bin/env python3
"""Deterministic renderer for onet-3416-submit-applications-credit-verification-recommenda."""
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

    def fn_render_crd_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ap = u.int_in(d["apps"], 1, 10**6)
        vf = u.int_in(d["verified"], 1, 10**6)
        ra = u.int_in(d["rec_app"], 0, 10**6)
        mv = u.int_in(d["min_ver"], 1, 10**6)
        if None in (ap, vf, ra, mv) or vf > ap or ra > vf:
            return u.inv(tid, "bad_input")
        un = ap - vf
        ab = u.div_he(ra * 10000, vf)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified": un,
            "app_bps": ab,
            "ready_batch": vf >= mv,
        }

    def fn_render_ln_mkt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["leads"], 1, 10**6)
        rf = u.int_in(d["refs"], 0, 10**6)
        fn = u.int_in(d["funded"], 0, 10**6)
        al = u.int_in(d["avg_ln"], 1, 10**10)
        if None in (ld, rf, fn, al) or rf > ld or fn > ld:
            return u.inv(tid, "bad_input")
        rb = u.div_he(rf * 10000, ld)
        cb = u.div_he(fn * 10000, ld)
        return {
            "task_id": tid,
            "status": "valid",
            "ref_bps": rb,
            "conv_bps": cb,
            "fund_vol": fn * al,
        }

    def fn_render_opx_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        es = u.int_in(d["est_c"], 1, 10**12)
        ac = u.int_in(d["act_c"], 0, 10**12)
        tl = u.int_in(d["tol_bps"], 0, 5000)
        if None in (es, ac, tl):
            return u.inv(tid, "bad_input")
        vc = ac - es
        vb = u.div_he(vc * 10000, es)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": vc,
            "var_bps": vb,
            "within_tol": abs(vb) <= tl,
        }

    def fn_render_bud_adm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["bud_c"], 1, 10**12)
        sp = u.int_in(d["spent_c"], 0, 10**12)
        rq = u.int_in(d["req_c"], 1, 10**12)
        if None in (bd, sp, rq):
            return u.inv(tid, "bad_input")
        pj = sp + rq
        return {
            "task_id": tid,
            "status": "valid",
            "proj_spent": pj,
            "rem_bud": bd - pj,
            "approve": pj <= bd,
        }

    def fn_render_use_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["sales_c"], 1, 10**12)
        rn = u.int_in(d["rent_c"], 0, 10**12)
        pm = u.int_in(d["perm_c"], 0, 10**11)
        mt = u.int_in(d["maint_c"], 0, 10**12)
        if None in (sl, rn, pm, mt):
            return u.inv(tid, "bad_input")
        tr = sl + rn + pm
        mb = u.div_he(mt * 10000, tr)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_rev": tr,
            "net_ops": tr - mt,
            "maint_bps": mb,
        }

    RENDER_FNS = {
        "onet-3416-submit-applications-credit-verification-recommenda": fn_render_crd_sub,
        "onet-3425-analyze-potential-loan-markets-develop": fn_render_ln_mkt,
        "onet-7199-review-operational-expenses-budget-estimates": fn_render_opx_rev,
        "onet-7217-prepare-administer-budgets-approve-review": fn_render_bud_adm,
        "onet-7226-maintain-records-sales-rental-usage": fn_render_use_rec,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_prp_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 10**5)
        ru = u.int_in(d["rent_u"], 1, 10**8)
        vb = u.int_in(d["vac_bps"], 0, 10000)
        ox = u.int_in(d["opex_c"], 0, 10**12)
        if None in (un, ru, vb, ox):
            return u.inv(tid, "bad_input")
        gr = un * ru
        ef = gr - u.div_he(gr * vb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_rent": gr,
            "eff_inc": ef,
            "noi_cents": ef - ox,
        }

    def fn_render_saf_exh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cp = u.int_in(d["cap_c"], 1, 10**13)
        as_ = u.int_in(d["ast_c"], 1, 10**13)
        np = u.int_in(d["npl_c"], 0, 10**13)
        ln = u.int_in(d["loans_c"], 1, 10**13)
        if None in (cp, as_, np, ln) or np > ln:
            return u.inv(tid, "bad_input")
        lb = u.div_he(cp * 10000, as_)
        nb = u.div_he(np * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "lev_bps": lb,
            "npl_bps": nb,
            "sound": lb >= 800 and nb <= 300,
        }

    def fn_render_ma_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hp = u.int_in(d["hhi_pre"], 1, 10000)
        hc = u.int_in(d["hhi_chg"], 0, 5000)
        cb = u.int_in(d["cap_bps"], 0, 5000)
        if None in (hp, hc, cb) or hp + hc > 10000:
            return u.inv(tid, "bad_input")
        po = hp + hc
        co = po <= 1800 or hc <= 200
        return {
            "task_id": tid,
            "status": "valid",
            "hhi_post": po,
            "conc_ok": co,
            "approve": co and cb >= 1000,
        }

    def fn_render_dp_evl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["controls"], 1, 10**5)
        ps = u.int_in(d["pass_c"], 0, 10**5)
        hf = u.int_in(d["high_f"], 0, 10**5)
        if None in (ct, ps, hf) or ps > ct:
            return u.inv(tid, "bad_input")
        fl = ct - ps
        pb = u.div_he(ps * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": fl,
            "pass_bps": pb,
            "satisfactory": hf == 0 and pb >= 9000,
        }

    def fn_render_bp_est(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["mat_c"], 0, 10**11)
        lh = u.int_in(d["lab_hrs"], 1, 10**6)
        lr = u.int_in(d["lab_rt"], 1, 10**7)
        ec = u.int_in(d["eq_c"], 0, 10**11)
        if None in (mc, lh, lr, ec):
            return u.inv(tid, "bad_input")
        lc = lh * lr
        tc = mc + lc + ec
        dy = u.div_he(lh, 8)
        return {
            "task_id": tid,
            "status": "valid",
            "lab_cost": lc,
            "tot_cost": tc,
            "days_est": dy,
        }

    RENDER_FNS = {
        "onet-7228-prepare-detailed-budgets-financial-reports": fn_render_prp_bud,
        "onet-7319-prepare-reports-exhibits-supporting-schedules": fn_render_saf_exh,
        "onet-7326-review-applications-mergers-acquisitions-establish": fn_render_ma_rev,
        "onet-7328-evaluate-data-processing-applications-institutions": fn_render_dp_evl,
        "onet-80-analyze-blueprints-documentation-prepare-time": fn_render_bp_est,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_ce_ass(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cost_c"], 1, 10**12)
        uo = u.int_in(d["units_out"], 1, 10**7)
        bu = u.int_in(d["bench_u"], 1, 10**9)
        if None in (cs, uo, bu):
            return u.inv(tid, "bad_input")
        cu = u.div_he(cs, uo)
        return {
            "task_id": tid,
            "status": "valid",
            "cost_unit": cu,
            "diff_unit": cu - bu,
            "effective": cu <= bu,
        }

    def fn_render_stk_col(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shares"], 1, 10**7)
        px = u.int_in(d["px_c"], 1, 10**7)
        ln = u.int_in(d["loan_c"], 1, 10**12)
        mb = u.int_in(d["maint_bps"], 1000, 9500)
        if None in (sh, px, ln, mb):
            return u.inv(tid, "bad_input")
        mv = sh * px
        rv = u.div_he(ln * 10000, mb)
        cl = max(0, rv - mv)
        return {
            "task_id": tid,
            "status": "valid",
            "mkt_val": mv,
            "call_c": cl,
            "margin_call": mv < rv,
        }

    def fn_render_mgt_est(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["tasks"], 1, 10**5)
        ht = u.int_in(d["hrs_t"], 1, 1000)
        ts = u.int_in(d["team_sz"], 1, 500)
        rh = u.int_in(d["rate_hr"], 1, 10**7)
        if None in (tk, ht, ts, rh):
            return u.inv(tid, "bad_input")
        th = tk * ht
        cd = u.div_he(th, ts * 8)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_hrs": th,
            "cal_days": cd,
            "tot_cost": th * rh,
        }

    def fn_render_vnd_sel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ba = u.int_in(d["bid_a"], 1, 10**12)
        bb = u.int_in(d["bid_b"], 1, 10**12)
        es = u.int_in(d["est_c"], 1, 10**12)
        if None in (ba, bb, es):
            return u.inv(tid, "bad_input")
        lo = min(ba, bb)
        return {
            "task_id": tid,
            "status": "valid",
            "low_bid": lo,
            "spread": abs(ba - bb),
            "vs_est": lo - es,
            "pick_a": ba <= bb,
        }

    def fn_render_mke_buy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 10**7)
        mu = u.int_in(d["mat_u"], 0, 10**8)
        lu = u.int_in(d["lab_u"], 0, 10**8)
        fc = u.int_in(d["fixed_c"], 0, 10**11)
        bu = u.int_in(d["buy_u"], 1, 10**8)
        if None in (un, mu, lu, fc, bu):
            return u.inv(tid, "bad_input")
        mc = fc + un * (mu + lu)
        bc = un * bu
        return {
            "task_id": tid,
            "status": "valid",
            "make_c": mc,
            "buy_c": bc,
            "sav_c": abs(bc - mc),
            "prefer_make": mc <= bc,
        }

    RENDER_FNS = {
        "onet-81-assess-cost-effectiveness-products-projects": fn_render_ce_ass,
        "onet-8150-monitor-daily-stock-prices-compute": fn_render_stk_col,
        "onet-84-prepare-estimates-used-management-purposes": fn_render_mgt_est,
        "onet-85-prepare-estimates-use-selecting-vendors": fn_render_vnd_sel,
        "onet-86-review-material-labor-requirements-decide": fn_render_mke_buy,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_cst_stm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prior_c"], 0, 10**12)
        cr = u.int_in(d["curr_c"], 0, 10**12)
        by = u.int_in(d["bud_ytd"], 1, 10**12)
        if None in (pr, cr, by):
            return u.inv(tid, "bad_input")
        yt = pr + cr
        return {
            "task_id": tid,
            "status": "valid",
            "ytd_c": yt,
            "var_ytd": yt - by,
            "within_ytd": yt <= by,
        }

    def fn_render_sup_dir(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vn = u.int_in(d["vendors"], 1, 10**6)
        ac = u.int_in(d["active"], 0, 10**6)
        io = u.int_in(d["ins_ok"], 0, 10**6)
        vt = u.int_in(d["vetted"], 0, 10**6)
        if None in (vn, ac, io, vt) or ac > vn or io > vn or vt > vn:
            return u.inv(tid, "bad_input")
        inact = vn - ac
        rdy = min(ac, io, vt)
        rb = u.div_he(rdy * 10000, vn)
        return {
            "task_id": tid,
            "status": "valid",
            "inactive": inact,
            "ready_v": rdy,
            "ready_bps": rb,
        }

    def fn_render_ops_evl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kp = u.int_in(d["kpis"], 1, 1000)
        mk = u.int_in(d["met_kpis"], 0, 1000)
        ra = u.int_in(d["rev_act"], 0, 10**12)
        rt = u.int_in(d["rev_tgt"], 1, 10**12)
        if None in (kp, mk, ra, rt) or mk > kp:
            return u.inv(tid, "bad_input")
        kb = u.div_he(mk * 10000, kp)
        rb = u.div_he(ra * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "kpi_bps": kb,
            "rev_bps": rb,
            "exceeds": kb >= 8000 and rb >= 10000,
        }

    def fn_render_exp_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["bud_c"], 1, 10**12)
        ex = u.int_in(d["exp_c"], 0, 10**12)
        sc = u.int_in(d["stat_cnt"], 1, 10000)
        cc = u.int_in(d["comp_cnt"], 0, 10000)
        if None in (bd, ex, sc, cc) or cc > sc:
            return u.inv(tid, "bad_input")
        cb = u.div_he(cc * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": ex - bd,
            "comp_bps": cb,
            "clean_rpt": ex <= bd and cc == sc,
        }

    def fn_render_tax_fil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gi = u.int_in(d["gross_i"], 0, 10**12)
        dc = u.int_in(d["deduct_c"], 0, 10**12)
        tb = u.int_in(d["tax_bps"], 0, 6000)
        pc = u.int_in(d["paid_c"], 0, 10**12)
        if None in (gi, dc, tb, pc):
            return u.inv(tid, "bad_input")
        txi = max(0, gi - dc)
        td = u.div_he(txi * tb, 10000)
        bal = td - pc
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_i": txi,
            "tax_due": td,
            "bal_due": bal,
            "refund": bal < 0,
        }

    RENDER_FNS = {
        "onet-87-prepare-cost-expenditure-statements-documentation": fn_render_cst_stm,
        "onet-88-prepare-maintain-directory-suppliers-contractors": fn_render_sup_dir,
        "onet-8825-analyze-operations-evaluate-performance-company": fn_render_ops_evl,
        "onet-8834-prepare-present-reports-concerning-expenses": fn_render_exp_rpt,
        "onet-8855-prepare-file-annual-tax-returns": fn_render_tax_fil,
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
