#!/usr/bin/env python3
"""Deterministic renderer for fin-fpa-bank-nim-efficiency-tier1."""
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

    def fn_render_bk_nim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ii = u.int_in(d["int_inc"], 0, 10**12)
        ie = u.int_in(d["int_exp"], 0, 10**12)
        ea = u.int_in(d["earn_ast"], 1, 10**13)
        ox = u.int_in(d["opex"], 0, 10**12)
        fi = u.int_in(d["fee_inc"], 0, 10**12)
        if None in (ii, ie, ea, ox, fi):
            return u.inv(tid, "bad_input")
        nii = ii - ie
        rev = nii + fi
        if rev <= 0:
            return u.inv(tid, "bad_input")
        nim = u.div_he(nii * 10000, ea)
        eff = u.div_he(ox * 10000, rev)
        return {
            "task_id": tid,
            "status": "valid",
            "nii": nii,
            "nim_bps": nim,
            "eff_bps": eff,
        }

    def fn_render_ben_ms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        r1 = u.int_in(d["dsri_bps"], 1000, 50000)
        r2 = u.int_in(d["gmi_bps"], 1000, 50000)
        r3 = u.int_in(d["aqi_bps"], 1000, 50000)
        r4 = u.int_in(d["sgi_bps"], 1000, 50000)
        if None in (r1, r2, r3, r4):
            return u.inv(tid, "bad_input")
        avg = u.div_he(r1 + r2 + r3 + r4, 4)
        hi = sum(1 for v in (r1, r2, r3, r4) if v > 12000)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_idx": avg,
            "high_cnt": hi,
            "flag_manip": avg > 11500 or hi >= 3,
        }

    def fn_render_cm_mix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["cm_cents"], 1, 10**9)
        hu = u.int_in(d["hrs_unit"], 1, 10000)
        ah = u.int_in(d["avail_hrs"], 1, 10**7)
        md = u.int_in(d["max_dem"], 1, 10**7)
        if None in (cm, hu, ah, md):
            return u.inv(tid, "bad_input")
        cm_hr = u.div_he(cm, hu)
        opt = min(ah // hu, md)
        return {
            "task_id": tid,
            "status": "valid",
            "cm_per_hr": cm_hr,
            "opt_units": opt,
            "total_cm": opt * cm,
        }

    def fn_render_cpx_pi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ol = u.int_in(d["outlay"], 1, 10**12)
        pv = u.int_in(d["pv_inflow"], 0, 10**12)
        sv = u.int_in(d["salvage_pv"], 0, 10**11)
        if None in (ol, pv, sv):
            return u.inv(tid, "bad_input")
        tot = pv + sv
        npv = tot - ol
        pi = u.div_he(tot * 10000, ol)
        return {
            "task_id": tid,
            "status": "valid",
            "npv": npv,
            "pi_bps": pi,
            "accept": npv >= 0,
        }

    def fn_render_crd_ue(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["spend"], 1, 10**12)
        ib = u.int_in(d["ichg_bps"], 0, 1000)
        rb = u.int_in(d["rew_bps"], 0, 1000)
        lb = u.int_in(d["loss_bps"], 0, 5000)
        if None in (sp, ib, rb, lb):
            return u.inv(tid, "bad_input")
        ic = u.div_he(sp * ib, 10000)
        rw = u.div_he(sp * rb, 10000)
        ls = u.div_he(sp * lb, 10000)
        net = ic - rw - ls
        return {
            "task_id": tid,
            "status": "valid",
            "ichg_cents": ic,
            "net_econ": net,
            "profitable": net > 0,
        }

    RENDER_FNS = {
        "fin-fpa-bank-nim-efficiency-tier1": fn_render_bk_nim,
        "fin-fpa-beneish-mscore-8ratio": fn_render_ben_ms,
        "fin-fpa-bottleneck-cm-mix-opt": fn_render_cm_mix,
        "fin-fpa-capex-npv-irr-pi-payback": fn_render_cpx_pi,
        "fin-fpa-card-portfolio-unit-econ": fn_render_crd_ue,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_fx_tri(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ab = u.int_in(d["ab_bps"], 100, 10**6)
        bc = u.int_in(d["bc_bps"], 100, 10**6)
        ac = u.int_in(d["ac_bps"], 100, 10**7)
        if None in (ab, bc, ac):
            return u.inv(tid, "bad_input")
        imp = u.div_he(ab * bc, 10000)
        arb = ac - imp
        return {
            "task_id": tid,
            "status": "valid",
            "imp_ac": imp,
            "arb_bps": arb,
            "has_arb": abs(arb) >= 5,
        }

    def fn_render_ir_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nt = u.int_in(d["notional"], 1, 10**12)
        fb = u.int_in(d["flt_bps"], 0, 5000)
        cb = u.int_in(d["cap_bps"], 0, 5000)
        dy = u.int_in(d["days"], 1, 366)
        if None in (nt, fb, cb, dy):
            return u.inv(tid, "bad_input")
        exc = max(0, fb - cb)
        pay = u.div_he(nt * exc * dy, 3600000)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_bps": exc,
            "payoff": pay,
            "in_money": exc > 0,
        }

    def fn_render_lbo_su(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eb = u.int_in(d["ebitda"], 1, 10**11)
        mx = u.int_in(d["mult_x10"], 10, 500)
        dp = u.int_in(d["debt_pct"], 0, 95)
        fc = u.int_in(d["fee_cents"], 0, 10**11)
        if None in (eb, mx, dp, fc):
            return u.inv(tid, "bad_input")
        ev = u.div_he(eb * mx, 10)
        uses = ev + fc
        debt = u.div_he(ev * dp, 100)
        eq = uses - debt
        return {
            "task_id": tid,
            "status": "valid",
            "ev": ev,
            "debt": debt,
            "equity": eq,
        }

    def fn_render_sh_dd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["ret_bps"], -10000, 50000)
        rf = u.int_in(d["rf_bps"], 0, 5000)
        vl = u.int_in(d["vol_bps"], 1, 50000)
        pk = u.int_in(d["peak"], 1, 10**11)
        tr = u.int_in(d["trough"], 1, 10**11)
        if None in (rt, rf, vl, pk, tr) or tr > pk:
            return u.inv(tid, "bad_input")
        exc = rt - rf
        sh = u.div_he(exc * 100, vl)
        dd = u.div_he((pk - tr) * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_bps": exc,
            "sharpe_x100": sh,
            "max_dd_bps": dd,
        }

    def fn_render_sofr_ar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["principal"], 1, 10**12)
        sb = u.int_in(d["sofr_bps"], 0, 5000)
        mb = u.int_in(d["margin_bps"], 0, 5000)
        dy = u.int_in(d["days"], 1, 366)
        if None in (pr, sb, mb, dy):
            return u.inv(tid, "bad_input")
        rate = sb + mb
        ic = u.div_he(pr * rate * dy, 3600000)
        return {
            "task_id": tid,
            "status": "valid",
            "all_in_bps": rate,
            "int_cents": ic,
            "due_cents": pr + ic,
        }

    RENDER_FNS = {
        "fin-tres-fx-triangular-cross-mat": fn_render_fx_tri,
        "fin-tres-ir-cap-floor-black76": fn_render_ir_cap,
        "fin-tres-lbo-sources-uses-irr": fn_render_lbo_su,
        "fin-tres-sharpe-sortino-maxdd": fn_render_sh_dd,
        "fin-tres-sofr-compounded-arrears": fn_render_sofr_ar,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_tb_bey(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["face"], 1000, 10**11)
        db = u.int_in(d["disc_bps"], 1, 2000)
        dy = u.int_in(d["days"], 1, 360)
        if None in (fc, db, dy):
            return u.inv(tid, "bad_input")
        disc = u.div_he(fc * db * dy, 3600000)
        prc = fc - disc
        if prc <= 0:
            return u.inv(tid, "bad_input")
        bey = u.div_he(disc * 3650000, prc * dy)
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": disc,
            "price_cents": prc,
            "bey_bps": bey,
        }

    def fn_render_tips_cpi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["par"], 1000, 10**11)
        rc = u.int_in(d["ref_cpi"], 1000, 10**6)
        bc = u.int_in(d["base_cpi"], 1000, 10**6)
        rb = u.int_in(d["real_bps"], 0, 2000)
        if None in (pr, rc, bc, rb):
            return u.inv(tid, "bad_input")
        adj = u.div_he(pr * rc, bc)
        flr = max(pr, adj)
        cpn = u.div_he(adj * rb, 20000)
        return {
            "task_id": tid,
            "status": "valid",
            "adj_prin": adj,
            "floored_prin": flr,
            "semi_cpn": cpn,
        }

    def fn_render_wacc_cm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rf = u.int_in(d["rf_bps"], 0, 2000)
        bt = u.int_in(d["beta_x100"], 0, 500)
        ep = u.int_in(d["erp_bps"], 0, 2000)
        kd = u.int_in(d["kd_bps"], 0, 3000)
        tx = u.int_in(d["tax_bps"], 0, 6000)
        ew = u.int_in(d["eq_wt"], 0, 10000)
        if None in (rf, bt, ep, kd, tx, ew):
            return u.inv(tid, "bad_input")
        ke = rf + u.div_he(bt * ep, 100)
        kda = u.div_he(kd * (10000 - tx), 10000)
        wacc = u.div_he(ke * ew + kda * (10000 - ew), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "ke_bps": ke,
            "kd_after_tax": kda,
            "wacc_bps": wacc,
        }

    def fn_render_z_boot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        r1 = u.int_in(d["r1_bps"], 0, 3000)
        r2 = u.int_in(d["r2_bps"], 0, 3000)
        t1 = u.int_in(d["t1_yr"], 1, 30)
        t2 = u.int_in(d["t2_yr"], 2, 50)
        if None in (r1, r2, t1, t2) or t2 <= t1:
            return u.inv(tid, "bad_input")
        fwd = u.div_he(r2 * t2 - r1 * t1, t2 - t1)
        slp = r2 - r1
        return {
            "task_id": tid,
            "status": "valid",
            "fwd_bps": fwd,
            "slope_bps": slp,
            "inverted": r2 < r1,
        }

    def fn_render_bud_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["budget"], 1, 10**11)
        ac = u.int_in(d["actual"], 0, 10**11)
        rs = u.int_in(d["reserve"], 0, 10**10)
        if None in (bg, ac, rs):
            return u.inv(tid, "bad_input")
        var = ac - bg
        rem = max(0, rs - max(0, var))
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": var,
            "rem_reserve": rem,
            "over_budget": ac > bg,
        }

    RENDER_FNS = {
        "fin-tres-tbill-discount-bey": fn_render_tb_bey,
        "fin-tres-tips-cpi-index-ratio": fn_render_tips_cpi,
        "fin-tres-wacc-capm-unlevered": fn_render_wacc_cm,
        "fin-tres-zero-curve-bootstrap": fn_render_z_boot,
        "onet-1128-prepare-maintain-records-reports-budgets": fn_render_bud_rec,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_ln_ver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["income"], 1, 10**10)
        dm = u.int_in(d["debt_mo"], 0, 10**10)
        la = u.int_in(d["loan_amt"], 1, 10**11)
        ap = u.int_in(d["appraised"], 1, 10**11)
        if None in (ic, dm, la, ap):
            return u.inv(tid, "bad_input")
        dti = u.div_he(dm * 10000, ic)
        ltv = u.div_he(la * 10000, ap)
        return {
            "task_id": tid,
            "status": "valid",
            "dti_bps": dti,
            "ltv_bps": ltv,
            "clean_file": dti <= 4300 and ltv <= 8000,
        }

    def fn_render_int_cor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prin"], 1, 10**12)
        rb = u.int_in(d["rate_bps"], 0, 5000)
        dy = u.int_in(d["days"], 1, 366)
        bl = u.int_in(d["billed"], 0, 10**11)
        if None in (pr, rb, dy, bl):
            return u.inv(tid, "bad_input")
        ex = u.div_he(pr * rb * dy, 3600000)
        df = bl - ex
        return {
            "task_id": tid,
            "status": "valid",
            "exact_int": ex,
            "diff_cents": df,
            "has_err": df != 0,
        }

    def fn_render_mtg_cls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        la = u.int_in(d["loan_amt"], 1, 10**11)
        ob = u.int_in(d["orig_bps"], 0, 1000)
        tf = u.int_in(d["title_fee"], 0, 10**9)
        es = u.int_in(d["escrow"], 0, 10**9)
        if None in (la, ob, tf, es):
            return u.inv(tid, "bad_input")
        of = u.div_he(la * ob, 10000)
        ct = of + tf + es
        return {
            "task_id": tid,
            "status": "valid",
            "orig_fee": of,
            "close_tot": ct,
            "net_proc": la - ct,
        }

    def fn_render_uw_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fico"], 300, 850)
        lv = u.int_in(d["ltv_bps"], 100, 12000)
        dt = u.int_in(d["dti_bps"], 0, 10000)
        if None in (fc, lv, dt):
            return u.inv(tid, "bad_input")
        s_ok = fc >= 680
        r_ok = lv <= 8000 and dt <= 4300
        return {
            "task_id": tid,
            "status": "valid",
            "score_ok": s_ok,
            "ratio_ok": r_ok,
            "recommend": s_ok and r_ok,
        }

    def fn_render_prc_prp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["bid_cents"], 1, 10**11)
        es = u.int_in(d["est_cents"], 1, 10**11)
        tl = u.int_in(d["tol_bps"], 0, 5000)
        if None in (bd, es, tl):
            return u.inv(tid, "bad_input")
        df = bd - es
        vb = u.div_he(df * 10000, es)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_cents": df,
            "var_bps": vb,
            "reasonable": abs(vb) <= tl,
        }

    RENDER_FNS = {
        "onet-11291-verify-examine-accuracy-loan-application": fn_render_ln_ver,
        "onet-11299-calculate-review-correct-errors-interest": fn_render_int_cor,
        "onet-11303-schedule-conduct-closings-mortgage-transactions": fn_render_mtg_cls,
        "onet-11305-submit-loan-applications-recommendation-underwrit": fn_render_uw_sub,
        "onet-1145-analyze-price-proposals-financial-reports": fn_render_prc_prp,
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
