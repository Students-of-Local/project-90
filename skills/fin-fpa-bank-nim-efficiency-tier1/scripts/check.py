#!/usr/bin/env python3
"""Clean-room independent verifier for fin-fpa-bank-nim-efficiency-tier1."""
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
  "fin-fpa-bank-nim-efficiency-tier1": "fin-fpa-bank-nim-efficiency-tier1",
  "fin-fpa-beneish-mscore-8ratio": "fin-fpa-beneish-mscore-8ratio",
  "fin-fpa-bottleneck-cm-mix-opt": "fin-fpa-bottleneck-cm-mix-opt",
  "fin-fpa-capex-npv-irr-pi-payback": "fin-fpa-capex-npv-irr-pi-payback",
  "fin-fpa-card-portfolio-unit-econ": "fin-fpa-card-portfolio-unit-econ",
  "fin-tres-fx-triangular-cross-mat": "fin-tres-fx-triangular-cross-mat",
  "fin-tres-ir-cap-floor-black76": "fin-tres-ir-cap-floor-black76",
  "fin-tres-lbo-sources-uses-irr": "fin-tres-lbo-sources-uses-irr",
  "fin-tres-sharpe-sortino-maxdd": "fin-tres-sharpe-sortino-maxdd",
  "fin-tres-sofr-compounded-arrears": "fin-tres-sofr-compounded-arrears",
  "fin-tres-tbill-discount-bey": "fin-tres-tbill-discount-bey",
  "fin-tres-tips-cpi-index-ratio": "fin-tres-tips-cpi-index-ratio",
  "fin-tres-wacc-capm-unlevered": "fin-tres-wacc-capm-unlevered",
  "fin-tres-zero-curve-bootstrap": "fin-tres-zero-curve-bootstrap",
  "onet-1128-prepare-maintain-records-reports-budgets": "onet-1128-prepare-maintain-records-reports-budgets",
  "onet-11291-verify-examine-accuracy-loan-application": "onet-11291-verify-examine-accuracy-loan-application",
  "onet-11299-calculate-review-correct-errors-interest": "onet-11299-calculate-review-correct-errors-interest",
  "onet-11303-schedule-conduct-closings-mortgage-transactions": "onet-11303-schedule-conduct-closings-mortgage-transactions",
  "onet-11305-submit-loan-applications-recommendation-underwrit": "onet-11305-submit-loan-applications-recommendation-underwrit",
  "onet-1145-analyze-price-proposals-financial-reports": "onet-1145-analyze-price-proposals-financial-reports"
}
REQ_FIELDS = {
  "fin-fpa-bank-nim-efficiency-tier1": [
    "int_inc",
    "int_exp",
    "earn_ast",
    "opex",
    "fee_inc"
  ],
  "fin-fpa-beneish-mscore-8ratio": [
    "dsri_bps",
    "gmi_bps",
    "aqi_bps",
    "sgi_bps"
  ],
  "fin-fpa-bottleneck-cm-mix-opt": [
    "cm_cents",
    "hrs_unit",
    "avail_hrs",
    "max_dem"
  ],
  "fin-fpa-capex-npv-irr-pi-payback": [
    "outlay",
    "pv_inflow",
    "salvage_pv"
  ],
  "fin-fpa-card-portfolio-unit-econ": [
    "spend",
    "ichg_bps",
    "rew_bps",
    "loss_bps"
  ],
  "fin-tres-fx-triangular-cross-mat": [
    "ab_bps",
    "bc_bps",
    "ac_bps"
  ],
  "fin-tres-ir-cap-floor-black76": [
    "notional",
    "flt_bps",
    "cap_bps",
    "days"
  ],
  "fin-tres-lbo-sources-uses-irr": [
    "ebitda",
    "mult_x10",
    "debt_pct",
    "fee_cents"
  ],
  "fin-tres-sharpe-sortino-maxdd": [
    "ret_bps",
    "rf_bps",
    "vol_bps",
    "peak",
    "trough"
  ],
  "fin-tres-sofr-compounded-arrears": [
    "principal",
    "sofr_bps",
    "margin_bps",
    "days"
  ],
  "fin-tres-tbill-discount-bey": [
    "face",
    "disc_bps",
    "days"
  ],
  "fin-tres-tips-cpi-index-ratio": [
    "par",
    "ref_cpi",
    "base_cpi",
    "real_bps"
  ],
  "fin-tres-wacc-capm-unlevered": [
    "rf_bps",
    "beta_x100",
    "erp_bps",
    "kd_bps",
    "tax_bps",
    "eq_wt"
  ],
  "fin-tres-zero-curve-bootstrap": [
    "r1_bps",
    "r2_bps",
    "t1_yr",
    "t2_yr"
  ],
  "onet-1128-prepare-maintain-records-reports-budgets": [
    "budget",
    "actual",
    "reserve"
  ],
  "onet-11291-verify-examine-accuracy-loan-application": [
    "income",
    "debt_mo",
    "loan_amt",
    "appraised"
  ],
  "onet-11299-calculate-review-correct-errors-interest": [
    "prin",
    "rate_bps",
    "days",
    "billed"
  ],
  "onet-11303-schedule-conduct-closings-mortgage-transactions": [
    "loan_amt",
    "orig_bps",
    "title_fee",
    "escrow"
  ],
  "onet-11305-submit-loan-applications-recommendation-underwrit": [
    "fico",
    "ltv_bps",
    "dti_bps"
  ],
  "onet-1145-analyze-price-proposals-financial-reports": [
    "bid_cents",
    "est_cents",
    "tol_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-fpa-bank-nim-efficiency-tier1": [
    "earn_ast",
    "fee_inc",
    "int_exp",
    "int_inc",
    "opex"
  ],
  "fin-fpa-beneish-mscore-8ratio": [
    "aqi_bps",
    "dsri_bps",
    "gmi_bps",
    "sgi_bps"
  ],
  "fin-fpa-bottleneck-cm-mix-opt": [
    "avail_hrs",
    "cm_cents",
    "hrs_unit",
    "max_dem"
  ],
  "fin-fpa-capex-npv-irr-pi-payback": [
    "outlay",
    "pv_inflow",
    "salvage_pv"
  ],
  "fin-fpa-card-portfolio-unit-econ": [
    "ichg_bps",
    "loss_bps",
    "rew_bps",
    "spend"
  ],
  "fin-tres-fx-triangular-cross-mat": [
    "ab_bps",
    "ac_bps",
    "bc_bps"
  ],
  "fin-tres-ir-cap-floor-black76": [
    "cap_bps",
    "days",
    "flt_bps",
    "notional"
  ],
  "fin-tres-lbo-sources-uses-irr": [
    "debt_pct",
    "ebitda",
    "fee_cents",
    "mult_x10"
  ],
  "fin-tres-sharpe-sortino-maxdd": [
    "peak",
    "ret_bps",
    "rf_bps",
    "trough",
    "vol_bps"
  ],
  "fin-tres-sofr-compounded-arrears": [
    "days",
    "margin_bps",
    "principal",
    "sofr_bps"
  ],
  "fin-tres-tbill-discount-bey": [
    "days",
    "disc_bps",
    "face"
  ],
  "fin-tres-tips-cpi-index-ratio": [
    "base_cpi",
    "par",
    "real_bps",
    "ref_cpi"
  ],
  "fin-tres-wacc-capm-unlevered": [
    "beta_x100",
    "eq_wt",
    "erp_bps",
    "kd_bps",
    "rf_bps",
    "tax_bps"
  ],
  "fin-tres-zero-curve-bootstrap": [
    "r1_bps",
    "r2_bps",
    "t1_yr",
    "t2_yr"
  ],
  "onet-1128-prepare-maintain-records-reports-budgets": [
    "actual",
    "budget",
    "reserve"
  ],
  "onet-11291-verify-examine-accuracy-loan-application": [
    "appraised",
    "debt_mo",
    "income",
    "loan_amt"
  ],
  "onet-11299-calculate-review-correct-errors-interest": [
    "billed",
    "days",
    "prin",
    "rate_bps"
  ],
  "onet-11303-schedule-conduct-closings-mortgage-transactions": [
    "escrow",
    "loan_amt",
    "orig_bps",
    "title_fee"
  ],
  "onet-11305-submit-loan-applications-recommendation-underwrit": [
    "dti_bps",
    "fico",
    "ltv_bps"
  ],
  "onet-1145-analyze-price-proposals-financial-reports": [
    "bid_cents",
    "est_cents",
    "tol_bps"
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

    def fn_check_bk_nim(tid, d, u):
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
        i1 = u.int_in(d["int_inc"], 0, 10**12)
        i2 = u.int_in(d["int_exp"], 0, 10**12)
        ea = u.int_in(d["earn_ast"], 1, 10**13)
        op = u.int_in(d["opex"], 0, 10**12)
        fe = u.int_in(d["fee_inc"], 0, 10**12)
        if any(x is None for x in (i1, i2, ea, op, fe)):
            return u.inv(tid, "bad_input")
        net_i = i1 - i2
        tot_r = fe + net_i
        if tot_r < 1:
            return u.inv(tid, "bad_input")
        nm = rhe(10000 * net_i, ea)
        ef = rhe(10000 * op, tot_r)
        return {
            "task_id": tid,
            "status": "valid",
            "nii": net_i,
            "nim_bps": nm,
            "eff_bps": ef,
        }

    def fn_check_ben_ms(tid, d, u):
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
        a = u.int_in(d["dsri_bps"], 1000, 50000)
        b = u.int_in(d["gmi_bps"], 1000, 50000)
        c = u.int_in(d["aqi_bps"], 1000, 50000)
        e = u.int_in(d["sgi_bps"], 1000, 50000)
        if any(v is None for v in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        mean_v = he(e + c + b + a, 4)
        n_hi = int(a > 12000) + int(b > 12000) + int(c > 12000) + int(e > 12000)
        flag = not (mean_v <= 11500 and n_hi < 3)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_idx": mean_v,
            "high_cnt": n_hi,
            "flag_manip": flag,
        }

    def fn_check_cm_mix(tid, d, u):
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
        c = u.int_in(d["cm_cents"], 1, 10**9)
        h = u.int_in(d["hrs_unit"], 1, 10000)
        a = u.int_in(d["avail_hrs"], 1, 10**7)
        m = u.int_in(d["max_dem"], 1, 10**7)
        if any(x is None for x in (c, h, a, m)):
            return u.inv(tid, "bad_input")
        rate = rhe(c, h)
        cap = a // h
        qty = cap if cap < m else m
        return {
            "task_id": tid,
            "status": "valid",
            "cm_per_hr": rate,
            "opt_units": qty,
            "total_cm": c * qty,
        }

    def fn_check_cpx_pi(tid, d, u):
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
        o = u.int_in(d["outlay"], 1, 10**12)
        p = u.int_in(d["pv_inflow"], 0, 10**12)
        s = u.int_in(d["salvage_pv"], 0, 10**11)
        if any(v is None for v in (o, p, s)):
            return u.inv(tid, "bad_input")
        inflow = s + p
        net = inflow - o
        idx = he(10000 * inflow, o)
        return {
            "task_id": tid,
            "status": "valid",
            "npv": net,
            "pi_bps": idx,
            "accept": inflow >= o,
        }

    def fn_check_crd_ue(tid, d, u):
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
        s = u.int_in(d["spend"], 1, 10**12)
        i = u.int_in(d["ichg_bps"], 0, 1000)
        r = u.int_in(d["rew_bps"], 0, 1000)
        l = u.int_in(d["loss_bps"], 0, 5000)
        if any(x is None for x in (s, i, r, l)):
            return u.inv(tid, "bad_input")
        rev = rhe(i * s, 10000)
        cost = rhe(r * s, 10000) + rhe(l * s, 10000)
        prof = rev - cost
        return {
            "task_id": tid,
            "status": "valid",
            "ichg_cents": rev,
            "net_econ": prof,
            "profitable": rev > cost,
        }

    CHECK_FNS = {
        "fin-fpa-bank-nim-efficiency-tier1": fn_check_bk_nim,
        "fin-fpa-beneish-mscore-8ratio": fn_check_ben_ms,
        "fin-fpa-bottleneck-cm-mix-opt": fn_check_cm_mix,
        "fin-fpa-capex-npv-irr-pi-payback": fn_check_cpx_pi,
        "fin-fpa-card-portfolio-unit-econ": fn_check_crd_ue,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_fx_tri(tid, d, u):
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
        x = u.int_in(d["ab_bps"], 100, 10**6)
        y = u.int_in(d["bc_bps"], 100, 10**6)
        z = u.int_in(d["ac_bps"], 100, 10**7)
        if any(v is None for v in (x, y, z)):
            return u.inv(tid, "bad_input")
        cross = rhe(y * x, 10000)
        spread = z - cross
        mag = spread if spread >= 0 else -spread
        return {
            "task_id": tid,
            "status": "valid",
            "imp_ac": cross,
            "arb_bps": spread,
            "has_arb": mag >= 5,
        }

    def fn_check_ir_cap(tid, d, u):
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
        n = u.int_in(d["notional"], 1, 10**12)
        f = u.int_in(d["flt_bps"], 0, 5000)
        c = u.int_in(d["cap_bps"], 0, 5000)
        t = u.int_in(d["days"], 1, 366)
        if any(v is None for v in (n, f, c, t)):
            return u.inv(tid, "bad_input")
        diff = f - c if f > c else 0
        amt = he(diff * t * n, 3600000)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_bps": diff,
            "payoff": amt,
            "in_money": f > c,
        }

    def fn_check_lbo_su(tid, d, u):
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
        e = u.int_in(d["ebitda"], 1, 10**11)
        m = u.int_in(d["mult_x10"], 10, 500)
        p = u.int_in(d["debt_pct"], 0, 95)
        f = u.int_in(d["fee_cents"], 0, 10**11)
        if any(x is None for x in (e, m, p, f)):
            return u.inv(tid, "bad_input")
        val = rhe(m * e, 10)
        dbt = rhe(p * val, 100)
        spon = (val - dbt) + f
        return {
            "task_id": tid,
            "status": "valid",
            "ev": val,
            "debt": dbt,
            "equity": spon,
        }

    def fn_check_sh_dd(tid, d, u):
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
        r = u.int_in(d["ret_bps"], -10000, 50000)
        f = u.int_in(d["rf_bps"], 0, 5000)
        v = u.int_in(d["vol_bps"], 1, 50000)
        p = u.int_in(d["peak"], 1, 10**11)
        t = u.int_in(d["trough"], 1, 10**11)
        if any(x is None for x in (r, f, v, p, t)) or t > p:
            return u.inv(tid, "bad_input")
        alpha = r - f
        sr = rhe(100 * alpha, v)
        drop = rhe((p - t) * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_bps": alpha,
            "sharpe_x100": sr,
            "max_dd_bps": drop,
        }

    def fn_check_sofr_ar(tid, d, u):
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
        p = u.int_in(d["principal"], 1, 10**12)
        s = u.int_in(d["sofr_bps"], 0, 5000)
        m = u.int_in(d["margin_bps"], 0, 5000)
        t = u.int_in(d["days"], 1, 366)
        if any(x is None for x in (p, s, m, t)):
            return u.inv(tid, "bad_input")
        bps = m + s
        acc = he(t * bps * p, 3600000)
        return {
            "task_id": tid,
            "status": "valid",
            "all_in_bps": bps,
            "int_cents": acc,
            "due_cents": acc + p,
        }

    CHECK_FNS = {
        "fin-tres-fx-triangular-cross-mat": fn_check_fx_tri,
        "fin-tres-ir-cap-floor-black76": fn_check_ir_cap,
        "fin-tres-lbo-sources-uses-irr": fn_check_lbo_su,
        "fin-tres-sharpe-sortino-maxdd": fn_check_sh_dd,
        "fin-tres-sofr-compounded-arrears": fn_check_sofr_ar,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_tb_bey(tid, d, u):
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
        f = u.int_in(d["face"], 1000, 10**11)
        r = u.int_in(d["disc_bps"], 1, 2000)
        t = u.int_in(d["days"], 1, 360)
        if any(x is None for x in (f, r, t)):
            return u.inv(tid, "bad_input")
        dc = rhe(t * r * f, 3600000)
        px = f - dc
        if px < 1:
            return u.inv(tid, "bad_input")
        yld = rhe(dc * 365 * 10000, t * px)
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": dc,
            "price_cents": px,
            "bey_bps": yld,
        }

    def fn_check_tips_cpi(tid, d, u):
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
        p = u.int_in(d["par"], 1000, 10**11)
        c1 = u.int_in(d["ref_cpi"], 1000, 10**6)
        c0 = u.int_in(d["base_cpi"], 1000, 10**6)
        r = u.int_in(d["real_bps"], 0, 2000)
        if any(v is None for v in (p, c1, c0, r)):
            return u.inv(tid, "bad_input")
        inf_p = he(c1 * p, c0)
        redemp = inf_p if inf_p > p else p
        semi = he(r * inf_p, 20000)
        return {
            "task_id": tid,
            "status": "valid",
            "adj_prin": inf_p,
            "floored_prin": redemp,
            "semi_cpn": semi,
        }

    def fn_check_wacc_cm(tid, d, u):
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
        r = u.int_in(d["rf_bps"], 0, 2000)
        b = u.int_in(d["beta_x100"], 0, 500)
        e = u.int_in(d["erp_bps"], 0, 2000)
        k = u.int_in(d["kd_bps"], 0, 3000)
        t = u.int_in(d["tax_bps"], 0, 6000)
        w = u.int_in(d["eq_wt"], 0, 10000)
        if any(x is None for x in (r, b, e, k, t, w)):
            return u.inv(tid, "bad_input")
        ceq = r + rhe(e * b, 100)
        cdbt = rhe((10000 - t) * k, 10000)
        dw = 10000 - w
        blend = rhe(dw * cdbt + w * ceq, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "ke_bps": ceq,
            "kd_after_tax": cdbt,
            "wacc_bps": blend,
        }

    def fn_check_z_boot(tid, d, u):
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
        a = u.int_in(d["r1_bps"], 0, 3000)
        b = u.int_in(d["r2_bps"], 0, 3000)
        y1 = u.int_in(d["t1_yr"], 1, 30)
        y2 = u.int_in(d["t2_yr"], 2, 50)
        if any(v is None for v in (a, b, y1, y2)) or y1 >= y2:
            return u.inv(tid, "bad_input")
        dt = y2 - y1
        imp = rhe(y2 * b - y1 * a, dt)
        diff = b - a
        return {
            "task_id": tid,
            "status": "valid",
            "fwd_bps": imp,
            "slope_bps": diff,
            "inverted": diff < 0,
        }

    def fn_check_bud_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["budget"], 1, 10**11)
        a = u.int_in(d["actual"], 0, 10**11)
        r = u.int_in(d["reserve"], 0, 10**10)
        if any(x is None for x in (b, a, r)):
            return u.inv(tid, "bad_input")
        delta = a - b
        over = delta if delta > 0 else 0
        left = r - over if r > over else 0
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": delta,
            "rem_reserve": left,
            "over_budget": delta > 0,
        }

    CHECK_FNS = {
        "fin-tres-tbill-discount-bey": fn_check_tb_bey,
        "fin-tres-tips-cpi-index-ratio": fn_check_tips_cpi,
        "fin-tres-wacc-capm-unlevered": fn_check_wacc_cm,
        "fin-tres-zero-curve-bootstrap": fn_check_z_boot,
        "onet-1128-prepare-maintain-records-reports-budgets": fn_check_bud_rec,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_ln_ver(tid, d, u):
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
        i = u.int_in(d["income"], 1, 10**10)
        m = u.int_in(d["debt_mo"], 0, 10**10)
        l = u.int_in(d["loan_amt"], 1, 10**11)
        a = u.int_in(d["appraised"], 1, 10**11)
        if any(x is None for x in (i, m, l, a)):
            return u.inv(tid, "bad_input")
        r_dti = rhe(10000 * m, i)
        r_ltv = rhe(10000 * l, a)
        ok = not (r_dti > 4300 or r_ltv > 8000)
        return {
            "task_id": tid,
            "status": "valid",
            "dti_bps": r_dti,
            "ltv_bps": r_ltv,
            "clean_file": ok,
        }

    def fn_check_int_cor(tid, d, u):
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
        p = u.int_in(d["prin"], 1, 10**12)
        r = u.int_in(d["rate_bps"], 0, 5000)
        t = u.int_in(d["days"], 1, 366)
        b = u.int_in(d["billed"], 0, 10**11)
        if any(v is None for v in (p, r, t, b)):
            return u.inv(tid, "bad_input")
        calc = he(t * r * p, 3600000)
        gap = b - calc
        return {
            "task_id": tid,
            "status": "valid",
            "exact_int": calc,
            "diff_cents": gap,
            "has_err": not (gap == 0),
        }

    def fn_check_mtg_cls(tid, d, u):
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
        l = u.int_in(d["loan_amt"], 1, 10**11)
        o = u.int_in(d["orig_bps"], 0, 1000)
        t = u.int_in(d["title_fee"], 0, 10**9)
        e = u.int_in(d["escrow"], 0, 10**9)
        if any(x is None for x in (l, o, t, e)):
            return u.inv(tid, "bad_input")
        fee = rhe(o * l, 10000)
        costs = e + t + fee
        return {
            "task_id": tid,
            "status": "valid",
            "orig_fee": fee,
            "close_tot": costs,
            "net_proc": l - costs,
        }

    def fn_check_uw_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fico"], 300, 850)
        l = u.int_in(d["ltv_bps"], 100, 12000)
        t = u.int_in(d["dti_bps"], 0, 10000)
        if any(v is None for v in (f, l, t)):
            return u.inv(tid, "bad_input")
        a = not (f < 680)
        b = not (l > 8000 or t > 4300)
        return {
            "task_id": tid,
            "status": "valid",
            "score_ok": a,
            "ratio_ok": b,
            "recommend": a and b,
        }

    def fn_check_prc_prp(tid, d, u):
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
        b = u.int_in(d["bid_cents"], 1, 10**11)
        e = u.int_in(d["est_cents"], 1, 10**11)
        t = u.int_in(d["tol_bps"], 0, 5000)
        if any(x is None for x in (b, e, t)):
            return u.inv(tid, "bad_input")
        delta = b - e
        bps = rhe(10000 * delta, e)
        mag = bps if bps >= 0 else -bps
        return {
            "task_id": tid,
            "status": "valid",
            "diff_cents": delta,
            "var_bps": bps,
            "reasonable": not (mag > t),
        }

    CHECK_FNS = {
        "onet-11291-verify-examine-accuracy-loan-application": fn_check_ln_ver,
        "onet-11299-calculate-review-correct-errors-interest": fn_check_int_cor,
        "onet-11303-schedule-conduct-closings-mortgage-transactions": fn_check_mtg_cls,
        "onet-11305-submit-loan-applications-recommendation-underwrit": fn_check_uw_sub,
        "onet-1145-analyze-price-proposals-financial-reports": fn_check_prc_prp,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Bank interest income/exp, earning assets, non-int OpEx & RWA to NIM/Eff": "fin-fpa-bank-nim-efficiency-tier1",
  "2-year comparative BS/IS/SCF data to 8-variable Beneish M-Score flag": "fin-fpa-beneish-mscore-8ratio",
  "SKU contribution margins + bottleneck machine hours & demand caps to mix": "fin-fpa-bottleneck-cm-mix-opt",
  "Capex outlays + MACRS tax shield + salvage + cash flows to NPV/IRR/PI": "fin-fpa-capex-npv-irr-pi-payback",
  "Cardholder spend, interchange bps, revolve APR, rewards & loss % to ROA": "fin-fpa-card-portfolio-unit-econ",
  "Base currency FX quotes to cross-rate matrix & triangular arb spread": "fin-tres-fx-triangular-cross-mat",
  "Floating loan notional + cap strike + Black-76 vol to caplet schedule": "fin-tres-ir-cap-floor-black76",
  "Entry EBITDA multiple, TLA/TLB/mezz debt & fees to LBO Sources=Uses & IRR": "fin-tres-lbo-sources-uses-irr",
  "Monthly fund vs benchmark returns + Rf to Sharpe, Sortino & Max Drawdown": "fin-tres-sharpe-sortino-maxdd",
  "Daily NY Fed SOFR rates + lookback shift + margin bps to compounded int": "fin-tres-sofr-compounded-arrears",
  "T-bill face value, bank discount yield & maturity days (Act/360) to BEY": "fin-tres-tbill-discount-bey",
  "TIPS par, real coupon & daily CPI-U index ratio to inflation principal": "fin-tres-tips-cpi-index-ratio",
  "Risk-free rate, levered beta, ERP, debt yield & tax rate to WACC table": "fin-tres-wacc-capm-unlevered",
  "Par Treasury/swap yield curve to bootstrapped zero-coupon & fwd rates": "fin-tres-zero-curve-bootstrap",
  "Prepare and maintain records and reports, such as budgets, personnel records, or training manuals": "onet-1128-prepare-maintain-records-reports-budgets",
  "Verify and examine information and accuracy of loan application and closing documents": "onet-11291-verify-examine-accuracy-loan-application",
  "Calculate, review, and correct errors on interest, principal, payment, and closing costs": "onet-11299-calculate-review-correct-errors-interest",
  "Schedule and conduct closings of mortgage transactions": "onet-11303-schedule-conduct-closings-mortgage-transactions",
  "Submit loan applications with recommendation for underwriting approval": "onet-11305-submit-loan-applications-recommendation-underwrit",
  "Analyze price proposals, financial reports, and other data and information to determine reasonable prices": "onet-1145-analyze-price-proposals-financial-reports"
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
