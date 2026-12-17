#!/usr/bin/env python3
"""Deterministic renderer for fin-gl-sepa-pain008-sdd-audit."""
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
  "fin-gl-sepa-pain008-sdd-audit": "fin-gl-sepa-pain008-sdd-audit",
  "fin-gl-swift-mt942-intraday-wire": "fin-gl-swift-mt942-intraday-wire",
  "fin-gl-swift-mt950-nostro-tie": "fin-gl-swift-mt950-nostro-tie",
  "fin-gl-three-statement-tieout": "fin-gl-three-statement-tieout",
  "fin-gl-wire-fx-spread-bps-audit": "fin-gl-wire-fx-spread-bps-audit",
  "fin-gl-zba-sweep-interco-pool": "fin-gl-zba-sweep-interco-pool",
  "fin-lease-asc842-ibr-curve-build": "fin-lease-asc842-ibr-curve-build",
  "fin-saas-acv-vs-tcv-bookings": "fin-saas-acv-vs-tcv-bookings",
  "fin-saas-annual-vs-monthly-surv": "fin-saas-annual-vs-monthly-surv",
  "fin-saas-arr-mrr-waterfall-tie": "fin-saas-arr-mrr-waterfall-tie",
  "fin-saas-cohort-cum-gm-payback": "fin-saas-cohort-cum-gm-payback",
  "fin-saas-contraction-downgrade": "fin-saas-contraction-downgrade",
  "fin-saas-expansion-price-vs-seat": "fin-saas-expansion-price-vs-seat",
  "fin-saas-fx-constant-curr-arr": "fin-saas-fx-constant-curr-arr",
  "fin-saas-hybrid-usage-arr-band": "fin-saas-hybrid-usage-arr-band",
  "fin-tres-bank-aa-822-fee-audit": "fin-tres-bank-aa-822-fee-audit",
  "fin-tres-black-scholes-greeks": "fin-tres-black-scholes-greeks",
  "fin-tres-bond-accrued-clean-dirty": "fin-tres-bond-accrued-clean-dirty",
  "fin-tres-bond-ytm-dur-convexity": "fin-tres-bond-ytm-dur-convexity",
  "fin-tres-brinson-fachler-attrib": "fin-tres-brinson-fachler-attrib"
}
REQ_FIELDS = {
  "fin-gl-sepa-pain008-sdd-audit": [
    "mandate",
    "sig",
    "seq",
    "req_date",
    "n",
    "total",
    "ctrl"
  ],
  "fin-gl-swift-mt942-intraday-wire": [
    "dn",
    "ds",
    "cn",
    "cs",
    "fl",
    "rdn",
    "rds",
    "rcn",
    "rcs"
  ],
  "fin-gl-swift-mt950-nostro-tie": [
    "open",
    "dc",
    "ds",
    "cc",
    "cs",
    "close",
    "ref",
    "lref"
  ],
  "fin-gl-three-statement-tieout": [
    "assets",
    "liab",
    "equity",
    "ni",
    "cfo",
    "end_cash",
    "bs_cash",
    "prior_re",
    "end_re"
  ],
  "fin-gl-wire-fx-spread-bps-audit": [
    "amt",
    "exec_r",
    "bench_r"
  ],
  "fin-gl-zba-sweep-interco-pool": [
    "parent_acct",
    "sweep_date",
    "parent_opening_cents",
    "subs"
  ],
  "fin-lease-asc842-ibr-curve-build": [
    "curve_bps",
    "payments",
    "credit_spread_bps"
  ],
  "fin-saas-acv-vs-tcv-bookings": [
    "customer",
    "years",
    "setup_fee_cents",
    "annual_fees"
  ],
  "fin-saas-annual-vs-monthly-surv": [
    "monthly_counts",
    "annual_counts",
    "monthly_price_cents"
  ],
  "fin-saas-arr-mrr-waterfall-tie": [
    "beginning_arr_cents",
    "ending_arr_cents",
    "customers"
  ],
  "fin-saas-cohort-cum-gm-payback": [
    "cohort_id",
    "cac_cents",
    "gm_bps",
    "monthly_mrr_cents"
  ],
  "fin-saas-contraction-downgrade": [
    "customer_id",
    "prior_mrr_cents",
    "seat_reduction_cents",
    "downgrade_cents",
    "churn_cents",
    "credit_memo_cents",
    "new_mrr_cents"
  ],
  "fin-saas-expansion-price-vs-seat": [
    "account_id",
    "old_price_cents",
    "new_price_cents",
    "old_seats",
    "new_seats",
    "crosssell_mrr_cents",
    "gross_expansion_mrr_cents"
  ],
  "fin-saas-fx-constant-curr-arr": [
    "entity_id",
    "usd_arr_cents",
    "local_arr_cents",
    "prior_fx_rate_ppm",
    "spot_fx_rate_ppm",
    "reported_arr_cents"
  ],
  "fin-saas-hybrid-usage-arr-band": [
    "contract_id",
    "committed_arr_cents",
    "trailing_3m_usage_cents",
    "volatility_bps",
    "min_commit_arr_cents"
  ],
  "fin-tres-bank-aa-822-fee-audit": [
    "items",
    "ecr_allowance_cents"
  ],
  "fin-tres-black-scholes-greeks": [
    "spot_cents",
    "strike_cents",
    "t_days",
    "r_bps",
    "q_bps",
    "sigma_bps"
  ],
  "fin-tres-bond-accrued-clean-dirty": [
    "par_cents",
    "coupon_bps",
    "clean_price_cents",
    "last_date",
    "settle_date",
    "next_date"
  ],
  "fin-tres-bond-ytm-dur-convexity": [
    "par_cents",
    "coupon_bps",
    "years",
    "price_cents",
    "shock_bps"
  ],
  "fin-tres-brinson-fachler-attrib": [
    "sectors"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-gl-sepa-pain008-sdd-audit": [
    "ctrl",
    "mandate",
    "n",
    "req_date",
    "seq",
    "sig",
    "total"
  ],
  "fin-gl-swift-mt942-intraday-wire": [
    "cn",
    "cs",
    "dn",
    "ds",
    "fl",
    "rcn",
    "rcs",
    "rdn",
    "rds"
  ],
  "fin-gl-swift-mt950-nostro-tie": [
    "cc",
    "close",
    "cs",
    "dc",
    "ds",
    "lref",
    "open",
    "ref"
  ],
  "fin-gl-three-statement-tieout": [
    "assets",
    "bs_cash",
    "cfo",
    "end_cash",
    "end_re",
    "equity",
    "liab",
    "ni",
    "prior_re"
  ],
  "fin-gl-wire-fx-spread-bps-audit": [
    "amt",
    "bench_r",
    "exec_r"
  ],
  "fin-gl-zba-sweep-interco-pool": [
    "parent_acct",
    "parent_opening_cents",
    "subs",
    "sweep_date"
  ],
  "fin-lease-asc842-ibr-curve-build": [
    "credit_spread_bps",
    "curve_bps",
    "payments"
  ],
  "fin-saas-acv-vs-tcv-bookings": [
    "annual_fees",
    "customer",
    "setup_fee_cents",
    "years"
  ],
  "fin-saas-annual-vs-monthly-surv": [
    "annual_counts",
    "monthly_counts",
    "monthly_price_cents"
  ],
  "fin-saas-arr-mrr-waterfall-tie": [
    "beginning_arr_cents",
    "customers",
    "ending_arr_cents"
  ],
  "fin-saas-cohort-cum-gm-payback": [
    "cac_cents",
    "cohort_id",
    "gm_bps",
    "monthly_mrr_cents"
  ],
  "fin-saas-contraction-downgrade": [
    "churn_cents",
    "credit_memo_cents",
    "customer_id",
    "downgrade_cents",
    "new_mrr_cents",
    "prior_mrr_cents",
    "seat_reduction_cents"
  ],
  "fin-saas-expansion-price-vs-seat": [
    "account_id",
    "crosssell_mrr_cents",
    "gross_expansion_mrr_cents",
    "new_price_cents",
    "new_seats",
    "old_price_cents",
    "old_seats"
  ],
  "fin-saas-fx-constant-curr-arr": [
    "entity_id",
    "local_arr_cents",
    "prior_fx_rate_ppm",
    "reported_arr_cents",
    "spot_fx_rate_ppm",
    "usd_arr_cents"
  ],
  "fin-saas-hybrid-usage-arr-band": [
    "committed_arr_cents",
    "contract_id",
    "min_commit_arr_cents",
    "trailing_3m_usage_cents",
    "volatility_bps"
  ],
  "fin-tres-bank-aa-822-fee-audit": [
    "ecr_allowance_cents",
    "items",
    "items_csv"
  ],
  "fin-tres-black-scholes-greeks": [
    "q_bps",
    "r_bps",
    "sigma_bps",
    "spot_cents",
    "strike_cents",
    "t_days"
  ],
  "fin-tres-bond-accrued-clean-dirty": [
    "clean_price_cents",
    "coupon_bps",
    "last_date",
    "next_date",
    "par_cents",
    "settle_date"
  ],
  "fin-tres-bond-ytm-dur-convexity": [
    "coupon_bps",
    "par_cents",
    "price_cents",
    "shock_bps",
    "years"
  ],
  "fin-tres-brinson-fachler-attrib": [
    "sectors"
  ]
}.items()}
CSV_MODES = {
  "fin-tres-bank-aa-822-fee-audit": [
    "items",
    "items_csv"
  ]
}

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
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_sepa(tid, d, u):
        req = ("mandate", "sig", "seq", "req_date", "n", "total", "ctrl")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        mandate = u.str_id(d["mandate"], 80)
        sig = u.parse_date(d["sig"])
        rd = u.parse_date(d["req_date"])
        seq = u.str_id(d["seq"], 8)
        n = u.int_in(d["n"], 1, 1000000)
        total = u.int_in(d["total"], 0, 10**15)
        ctrl = u.int_in(d["ctrl"], 0, 10**15)
        if mandate is None:
            return u.inv(tid, "mandate")
        if sig is None or rd is None:
            return u.inv(tid, "date")
        if seq not in ("FRST", "RCUR"):
            return u.inv(tid, "seqtp")
        if n is None:
            return u.inv(tid, "count")
        if total is None or ctrl is None:
            return u.inv(tid, "amount")
        days = (rd - sig).days
        need = 5 if seq == "FRST" else 2
        if days < need:
            return u.inv(tid, "lead_time")
        if total != ctrl:
            return u.inv(tid, "ctrlsum")
        return {"task_id": tid, "status": "valid", "required_lead_days": need, "actual_lead_days": days, "ctrl_sum_cents": total}

    def fn_render_mt942(tid, d, u):
        req = ("dn", "ds", "cn", "cs", "fl", "rdn", "rds", "rcn", "rcs")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in req:
            v = u.int_in(d[k], 0, 10**15)
            if v is None:
                return u.inv(tid, "number")
            vals.append(v)
        dn, ds, cn, cs, fl, rdn, rds, rcn, rcs = vals
        if rdn != dn or rds != ds:
            return u.inv(tid, "ninety_d")
        if rcn != cn or rcs != cs:
            return u.inv(tid, "ninety_c")
        return {"task_id": tid, "status": "valid", "net_cents": cs - ds, "debit_sum_cents": ds, "credit_sum_cents": cs}

    def fn_render_mt950(tid, d, u):
        req = ("open", "dc", "ds", "cc", "cs", "close", "ref", "lref")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        op = u.int_in(d["open"], -10**15, 10**15)
        dc = u.int_in(d["dc"], 0, 10**6)
        ds = u.int_in(d["ds"], 0, 10**15)
        cc = u.int_in(d["cc"], 0, 10**6)
        cs = u.int_in(d["cs"], 0, 10**15)
        cl = u.int_in(d["close"], -10**15, 10**15)
        ref = u.str_id(d["ref"], 80)
        lref = u.str_id(d["lref"], 80)
        if op is None or dc is None or ds is None or cc is None or cs is None or cl is None:
            return u.inv(tid, "number")
        if ref is None or lref is None:
            return u.inv(tid, "ref")
        if op + cs - ds != cl:
            return u.inv(tid, "balance")
        if ref != lref:
            return u.inv(tid, "ref_match")
        return {"task_id": tid, "status": "valid", "net_cents": cs - ds, "closing_cents": cl}

    def fn_render_three(tid, d, u):
        req = ("assets", "liab", "equity", "ni", "cfo", "end_cash", "bs_cash", "prior_re", "end_re")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        assets = u.int_in(d["assets"], 0, 10**15)
        liab = u.int_in(d["liab"], 0, 10**15)
        equity = u.int_in(d["equity"], 0, 10**15)
        ni = u.int_in(d["ni"], -10**15, 10**15)
        cfo = u.int_in(d["cfo"], -10**15, 10**15)
        ec = u.int_in(d["end_cash"], 0, 10**15)
        bc = u.int_in(d["bs_cash"], 0, 10**15)
        pre = u.int_in(d["prior_re"], -10**15, 10**15)
        ere = u.int_in(d["end_re"], -10**15, 10**15)
        if None in (assets, liab, equity, ni, cfo, ec, bc, pre, ere):
            return u.inv(tid, "number")
        if assets != liab + equity:
            return u.inv(tid, "balance_sheet")
        if ere != pre + ni:
            return u.inv(tid, "retained_earnings")
        if cfo != ni:
            return u.inv(tid, "cfo_top")
        if ec != bc:
            return u.inv(tid, "cash")
        return {"task_id": tid, "status": "valid", "assets_cents": assets, "cash_cents": ec, "net_income_cents": ni}

    def fn_render_fx(tid, d, u):
        req = ("amt", "exec_r", "bench_r")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        amt = u.int_in(d["amt"], 0, 10**15)
        er = u.int_in(d["exec_r"], 0, 10**12)
        br = u.int_in(d["bench_r"], 0, 10**12)
        if amt is None:
            return u.inv(tid, "amount")
        if er is None or br is None or er <= 0 or br <= 0:
            return u.inv(tid, "rate")
        bps = u.div_he((er - br) * 10000, br)
        cost = u.div_he(amt * (er - br), br)
        return {"task_id": tid, "status": "valid", "spread_bps": bps, "spread_cents": cost}

    RENDER_FNS = {
        "fin-gl-sepa-pain008-sdd-audit": fn_render_sepa,
        "fin-gl-swift-mt942-intraday-wire": fn_render_mt942,
        "fin-gl-swift-mt950-nostro-tie": fn_render_mt950,
        "fin-gl-three-statement-tieout": fn_render_three,
        "fin-gl-wire-fx-spread-bps-audit": fn_render_fx,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_zba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_subs")
        req = ("parent_acct", "sweep_date", "parent_opening_cents", "subs")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, miss)
        acct = u.str_id(d["parent_acct"])
        dt = u.parse_date(d["sweep_date"])
        opening = u.int_in(d["parent_opening_cents"], -10**15, 10**15)
        raw = d["subs"]
        if acct is None or dt is None or opening is None or not isinstance(raw, str):
            return u.inv(tid, "bad_subs")
        parts = raw.split(",")
        if len(parts) < 1 or len(parts) > 50:
            return u.inv(tid, "bad_subs")
        seen = set()
        tin = 0
        tout = 0
        for p in parts:
            f = p.split(":")
            if len(f) != 2:
                return u.inv(tid, "bad_subs")
            sid = u.str_id(f[0])
            bal = u.csv_int(f[1], -10**15, 10**15)
            if sid is None or bal is None or sid in seen:
                return u.inv(tid, "bad_subs")
            seen.add(sid)
            if bal > 0:
                tin += bal
            else:
                tout += -bal
        closing = opening + tin - tout
        if closing < 0:
            return u.inv(tid, "bad_subs")
        return {"task_id": tid, "status": "valid", "sub_count": len(parts),
                "total_swept_in_cents": tin, "total_funded_cents": tout,
                "parent_closing_cents": closing, "all_zero_ending": True}

    def fn_render_ibr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_curve")
        req = ("curve_bps", "payments", "credit_spread_bps")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, miss)
        raw_c = d["curve_bps"]
        raw_p = d["payments"]
        spread = u.int_in(d["credit_spread_bps"], 0, 100000)
        if spread is None or not isinstance(raw_c, str) or not isinstance(raw_p, str):
            return u.inv(tid, "bad_curve")
        pts = []
        for tok in raw_c.split(","):
            f = tok.split(":")
            if len(f) != 2:
                return u.inv(tid, "bad_curve")
            m = u.csv_int(f[0], 1, 1200)
            y = u.csv_int(f[1], 0, 100000)
            if m is None or y is None:
                return u.inv(tid, "bad_curve")
            if pts and m <= pts[-1][0]:
                return u.inv(tid, "bad_curve")
            pts.append((m, y))
        if len(pts) < 2:
            return u.inv(tid, "bad_curve")
        sum_a = 0
        wsum = 0
        n_pay = 0
        for tok in raw_p.split(","):
            f = tok.split(":")
            if len(f) != 2:
                return u.inv(tid, "bad_curve")
            m = u.csv_int(f[0], 1, 1200)
            a = u.csv_int(f[1], 1, 10**15)
            if m is None or a is None:
                return u.inv(tid, "bad_curve")
            sum_a += a
            wsum += m * a
            n_pay += 1
        if n_pay < 1 or sum_a <= 0:
            return u.inv(tid, "bad_curve")
        if wsum < pts[0][0] * sum_a or wsum > pts[-1][0] * sum_a:
            return u.inv(tid, "bad_curve")
        interp = None
        for i in range(len(pts) - 1):
            m0, y0 = pts[i]
            m1, y1 = pts[i + 1]
            if m0 * sum_a <= wsum <= m1 * sum_a:
                num = y0 * sum_a * (m1 - m0) + (y1 - y0) * (wsum - m0 * sum_a)
                den = sum_a * (m1 - m0)
                interp = u.div_he(num, den)
                break
        if interp is None:
            return u.inv(tid, "bad_curve")
        wad = u.div_he(wsum, sum_a)
        return {"task_id": tid, "status": "valid", "wad_months": wad,
                "interp_bps": interp, "credit_spread_bps": spread, "ibr_bps": interp + spread}

    def fn_render_acv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_annual_fees")
        req = ("customer", "years", "setup_fee_cents", "annual_fees")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, miss)
        cust = u.str_id(d["customer"])
        yrs = u.int_in(d["years"], 1, 50)
        setup = u.int_in(d["setup_fee_cents"], 0, 10**15)
        raw = d["annual_fees"]
        if cust is None or yrs is None or setup is None or not isinstance(raw, str):
            return u.inv(tid, "bad_annual_fees")
        cells = raw.split(",")
        if len(cells) != yrs:
            return u.inv(tid, "bad_annual_fees")
        fees = []
        tot = 0
        for c in cells:
            v = u.csv_int(c, 0, 10**15)
            if v is None:
                return u.inv(tid, "bad_annual_fees")
            fees.append(v)
            tot += v
        tcv = tot + setup
        return {"task_id": tid, "status": "valid", "tcv_cents": tcv,
                "acv_cents": u.div_he(tcv, yrs), "y1_arr_cents": fees[0],
                "y1_cash_cents": fees[0] + setup}

    def fn_render_cadence(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_counts")
        req = ("monthly_counts", "annual_counts", "monthly_price_cents")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, miss)
        price = u.int_in(d["monthly_price_cents"], 1, 10**12)
        rm = d["monthly_counts"]
        ra = d["annual_counts"]
        if price is None or not isinstance(rm, str) or not isinstance(ra, str):
            return u.inv(tid, "bad_counts")
        seqs = []
        for raw in (rm, ra):
            vals = []
            for tok in raw.split(","):
                v = u.csv_int(tok, 0, 10**12)
                if v is None:
                    return u.inv(tid, "bad_counts")
                vals.append(v)
            if len(vals) < 2 or len(vals) > 25 or vals[0] <= 0:
                return u.inv(tid, "bad_counts")
            for j in range(1, len(vals)):
                if vals[j] > vals[j - 1]:
                    return u.inv(tid, "bad_counts")
            seqs.append(vals)
        m, a = seqs
        mbps = [u.div_he(v * 10000, m[0]) for v in m]
        abps = [u.div_he(v * 10000, a[0]) for v in a]
        mltv = u.div_he(price * sum(m[1:]), m[0])
        altv = u.div_he(12 * price * sum(a), a[0])
        return {"task_id": tid, "status": "valid", "monthly_ltv_cents": mltv,
                "annual_ltv_cents": altv, "ltv_diff_cents": altv - mltv,
                "monthly_survival_bps": mbps, "annual_survival_bps": abps}

    def fn_render_arr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "arr_bridge_mismatch")
        req = ("beginning_arr_cents", "ending_arr_cents", "customers")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, miss)
        beg = u.int_in(d["beginning_arr_cents"], 0, 10**15)
        end_decl = u.int_in(d["ending_arr_cents"], 0, 10**15)
        raw = d["customers"]
        if beg is None or end_decl is None or not isinstance(raw, str):
            return u.inv(tid, "arr_bridge_mismatch")
        parts = raw.split(",")
        if len(parts) < 1 or len(parts) > 100:
            return u.inv(tid, "arr_bridge_mismatch")
        seen = set()
        ssum = 0
        esum = 0
        new = 0
        exp = 0
        con = 0
        churn = 0
        for p in parts:
            f = p.split(":")
            if len(f) != 3:
                return u.inv(tid, "arr_bridge_mismatch")
            cid = u.str_id(f[0])
            s = u.csv_int(f[1], 0, 10**15)
            e = u.csv_int(f[2], 0, 10**15)
            if cid is None or s is None or e is None or cid in seen:
                return u.inv(tid, "arr_bridge_mismatch")
            seen.add(cid)
            ssum += s
            esum += e
            if s == 0 and e > 0:
                new += e
            elif s > 0 and e == 0:
                churn += s
            elif s > 0 and e > s:
                exp += e - s
            elif s > 0 and e > 0 and e < s:
                con += s - e
        if ssum != beg or esum != end_decl:
            return u.inv(tid, "arr_bridge_mismatch")
        if beg + new + exp - con - churn != end_decl:
            return u.inv(tid, "arr_bridge_mismatch")
        return {"task_id": tid, "status": "valid", "beginning_arr_cents": beg,
                "new_arr_cents": new, "expansion_cents": exp,
                "contraction_cents": con, "churn_cents": churn,
                "ending_arr_cents": end_decl, "bridge_ok": True}

    RENDER_FNS = {
        "fin-gl-zba-sweep-interco-pool": fn_render_zba,
        "fin-lease-asc842-ibr-curve-build": fn_render_ibr,
        "fin-saas-acv-vs-tcv-bookings": fn_render_acv,
        "fin-saas-annual-vs-monthly-surv": fn_render_cadence,
        "fin-saas-arr-mrr-waterfall-tie": fn_render_arr,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_cohort(tid, d, u):
        cid = u.str_id(d.get("cohort_id"), 80)
        if cid is None:
            return u.inv(tid, "bad_id")
        cac = u.int_in(d.get("cac_cents"), 0, 10**15)
        gm = u.int_in(d.get("gm_bps"), 0, 10000)
        if cac is None or gm is None:
            return u.inv(tid, "bad_int")
        mrrs = d.get("monthly_mrr_cents")
        if type(mrrs) is not list or not (1 <= len(mrrs) <= 120):
            return u.inv(tid, "bad_list")
        vals = []
        for x in mrrs:
            v = u.int_in(x, 0, 10**15)
            if v is None:
                return u.inv(tid, "bad_list")
            vals.append(v)
        cum = 0
        pm = None
        if cac == 0:
            pm = 0
        else:
            for i, v in enumerate(vals, 1):
                cum += u.div_he(v * gm, 10000)
                if cum >= cac:
                    pm = i
                    break
        return {"task_id": tid, "status": "valid", "cohort_id": cid, "gm_bps": gm,
                "payback_month": pm, "cumulative_gm_cents": cum}

    def fn_render_contraction(tid, d, u):
        cust = u.str_id(d.get("customer_id"), 80)
        if cust is None:
            return u.inv(tid, "bad_id")
        prior = u.int_in(d.get("prior_mrr_cents"), 0, 10**15)
        seat = u.int_in(d.get("seat_reduction_cents"), 0, 10**15)
        down = u.int_in(d.get("downgrade_cents"), 0, 10**15)
        churn = u.int_in(d.get("churn_cents"), 0, 10**15)
        memo = u.int_in(d.get("credit_memo_cents"), 0, 10**15)
        new = u.int_in(d.get("new_mrr_cents"), 0, 10**15)
        if prior is None or seat is None or down is None or churn is None or memo is None or new is None:
            return u.inv(tid, "bad_int")
        contraction = seat + down
        loss = contraction + churn
        expected = prior - loss
        if expected < 0:
            return u.inv(tid, "mrr_bridge")
        if new != expected:
            return u.inv(tid, "waterfall_mismatch")
        if memo != contraction:
            return u.inv(tid, "credit_memo_mismatch")
        return {"task_id": tid, "status": "valid", "customer_id": cust,
                "contraction_mrr_cents": contraction, "churn_mrr_cents": churn,
                "total_mrr_loss_cents": loss, "expected_new_mrr_cents": expected,
                "credit_memo_ok": True, "waterfall_ok": True}

    def fn_render_expansion(tid, d, u):
        aid = u.str_id(d.get("account_id"), 80)
        if aid is None:
            return u.inv(tid, "bad_id")
        op = u.int_in(d.get("old_price_cents"), 0, 10**12)
        np = u.int_in(d.get("new_price_cents"), 0, 10**12)
        os = u.int_in(d.get("old_seats"), 0, 10**9)
        ns = u.int_in(d.get("new_seats"), 0, 10**9)
        cs = u.int_in(d.get("crosssell_mrr_cents"), 0, 10**15)
        gross = u.int_in(d.get("gross_expansion_mrr_cents"), 0, 10**18)
        if op is None or np is None or os is None or ns is None or cs is None or gross is None:
            return u.inv(tid, "bad_int")
        seat_delta = op * (ns - os)
        price_uplift = (np - op) * ns
        total = seat_delta + price_uplift + cs
        if total != gross:
            return u.inv(tid, "expansion_mismatch")
        return {"task_id": tid, "status": "valid", "account_id": aid,
                "seat_expansion_cents": seat_delta, "price_uplift_cents": price_uplift,
                "crosssell_mrr_cents": cs, "gross_expansion_mrr_cents": total}

    def fn_render_fx(tid, d, u):
        eid = u.str_id(d.get("entity_id"), 80)
        if eid is None:
            return u.inv(tid, "bad_id")
        usd = u.int_in(d.get("usd_arr_cents"), 0, 10**15)
        local = u.int_in(d.get("local_arr_cents"), 0, 10**15)
        pr = u.int_in(d.get("prior_fx_rate_ppm"), 1, 10**12)
        sp = u.int_in(d.get("spot_fx_rate_ppm"), 1, 10**12)
        rep = u.int_in(d.get("reported_arr_cents"), 0, 10**30)
        if usd is None or local is None or pr is None or sp is None or rep is None:
            return u.inv(tid, "bad_int")
        prior_total = usd + u.div_he(local * pr, 1000000)
        spot_total = usd + u.div_he(local * sp, 1000000)
        if rep != spot_total:
            return u.inv(tid, "fx_mismatch")
        return {"task_id": tid, "status": "valid", "entity_id": eid,
                "constant_currency_arr_cents": prior_total, "spot_arr_cents": spot_total,
                "fx_delta_cents": spot_total - prior_total, "reported_arr_cents": rep}

    def fn_render_hybrid(tid, d, u):
        cid = u.str_id(d.get("contract_id"), 80)
        if cid is None:
            return u.inv(tid, "bad_id")
        base = u.int_in(d.get("committed_arr_cents"), 0, 10**15)
        usage90 = u.int_in(d.get("trailing_3m_usage_cents"), 0, 10**15)
        vol = u.int_in(d.get("volatility_bps"), 0, 10000)
        floor = u.int_in(d.get("min_commit_arr_cents"), 0, 10**18)
        if base is None or usage90 is None or vol is None or floor is None:
            return u.inv(tid, "bad_int")
        usage_arr = usage90 * 4
        hybrid = base + usage_arr
        applied = hybrid < floor
        reportable = floor if applied else hybrid
        band = u.div_he(usage_arr * vol, 10000)
        low = reportable - band
        if low < 0:
            low = 0
        return {"task_id": tid, "status": "valid", "contract_id": cid,
                "committed_arr_cents": base, "usage_arr_cents": usage_arr,
                "hybrid_arr_cents": hybrid, "floor_applied": applied,
                "reportable_arr_cents": reportable, "volatility_band_cents": band,
                "band_low_cents": low, "band_high_cents": reportable + band}

    RENDER_FNS = {
        "fin-saas-cohort-cum-gm-payback": fn_render_cohort,
        "fin-saas-contraction-downgrade": fn_render_contraction,
        "fin-saas-expansion-price-vs-seat": fn_render_expansion,
        "fin-saas-fx-constant-curr-arr": fn_render_fx,
        "fin-saas-hybrid-usage-arr-band": fn_render_hybrid,
    }
    return RENDER_FNS


def _init_b3():
    def render_bank(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        has_items = (d.get("items") is not None) or (d.get("items_csv") is not None)
        miss = []
        if not has_items:
            miss.append("items")
        if d.get("ecr_allowance_cents") is None:
            miss.append("ecr_allowance_cents")
        if miss:
            return u.need(tid, miss)
        ecr = u.int_in(d.get("ecr_allowance_cents"), 0, 10 ** 15)
        if ecr is None:
            return u.inv(tid, "bad_field")
        rows = []
        if d.get("items") is not None:
            raw_items = d.get("items")
            if not isinstance(raw_items, list) or len(raw_items) < 1 or len(raw_items) > 50:
                return u.inv(tid, "bad_field")
            for it in raw_items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_field")
                code = u.str_id(it.get("code"), cap=80)
                vol = u.int_in(it.get("volume"), 0, 10 ** 9)
                price = u.int_in(it.get("unit_price_cents"), 0, 10 ** 9)
                billed = u.int_in(it.get("billed_cents"), 0, 10 ** 15)
                if code is None or vol is None or price is None or billed is None:
                    return u.inv(tid, "bad_field")
                rows.append((vol, price, billed))
        else:
            hdr = ("code", "volume", "unit_price_cents", "billed_cents")
            parsed = u.parse_csv(d.get("items_csv"), hdr, max_rows=50)
            if not isinstance(parsed, list) or len(parsed) < 1:
                return u.inv(tid, "bad_field")
            start = 0
            first = parsed[0]
            if isinstance(first, (list, tuple)) and len(first) == 4 and all(str(first[i]) == hdr[i] for i in range(4)):
                start = 1
            for r in parsed[start:]:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_field")
                code = u.str_id(r[0], cap=80)
                vol = u.csv_int(r[1], 0, 10 ** 9)
                price = u.csv_int(r[2], 0, 10 ** 9)
                billed = u.csv_int(r[3], 0, 10 ** 15)
                if code is None or vol is None or price is None or billed is None:
                    return u.inv(tid, "bad_field")
                rows.append((vol, price, billed))
        if len(rows) < 1:
            return u.inv(tid, "bad_field")
        expected = 0
        billed_total = 0
        for vol, price, billed in rows:
            expected += vol * price
            billed_total += billed
        net = billed_total - ecr
        return {
            "task_id": tid,
            "status": "valid",
            "expected_fees_cents": expected,
            "billed_fees_cents": billed_total,
            "ecr_allowance_cents": ecr,
            "net_billed_cents": net,
            "diff_cents": net - expected,
            "item_count": len(rows),
        }

    def render_bsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("spot_cents", "strike_cents", "t_days", "r_bps", "q_bps", "sigma_bps")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        spot = u.int_in(d.get("spot_cents"), 1, 10 ** 15)
        strike = u.int_in(d.get("strike_cents"), 1, 10 ** 15)
        t_days = u.int_in(d.get("t_days"), 1, 36500)
        r_bps = u.int_in(d.get("r_bps"), -100000, 100000)
        q_bps = u.int_in(d.get("q_bps"), -100000, 100000)
        sigma_bps = u.int_in(d.get("sigma_bps"), 1, 100000)
        if None in (spot, strike, t_days, r_bps, q_bps, sigma_bps):
            return u.inv(tid, "bad_field")
        from decimal import Decimal, localcontext, ROUND_HALF_EVEN
        with localcontext() as ctx:
            ctx.prec = 90
            pi = Decimal("3.1415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421170679")
            def qint(x, scale):
                return int((x * Decimal(scale)).to_integral_value(rounding=ROUND_HALF_EVEN))
            def erf(z):
                if z == 0:
                    return Decimal(0)
                if z > 7:
                    return Decimal(1)
                if z < -7:
                    return Decimal(-1)
                z2 = z * z
                term = z
                total = z
                n = 0
                limit = Decimal("1e-80")
                while n < 500:
                    n += 1
                    term = -term * z2 / Decimal(n) * Decimal(2 * n - 1) / Decimal(2 * n + 1)
                    total += term
                    if abs(term) < limit:
                        break
                return (Decimal(2) / pi.sqrt()) * total
            def ncdf(x):
                return (Decimal(1) + erf(x / Decimal(2).sqrt())) / Decimal(2)
            S = Decimal(spot) / Decimal(100)
            K = Decimal(strike) / Decimal(100)
            T = Decimal(t_days) / Decimal(365)
            r = Decimal(r_bps) / Decimal(10000)
            q = Decimal(q_bps) / Decimal(10000)
            sig = Decimal(sigma_bps) / Decimal(10000)
            sqT = T.sqrt()
            d1 = ((S / K).ln() + (r - q + sig * sig / Decimal(2)) * T) / (sig * sqT)
            d2 = d1 - sig * sqT
            eq = (-q * T).exp()
            er = (-r * T).exp()
            nd1 = ncdf(d1)
            nd2 = ncdf(d2)
            nnd1 = ncdf(-d1)
            nnd2 = ncdf(-d2)
            call = S * eq * nd1 - K * er * nd2
            put = call - S * eq + K * er
            density = (-d1 * d1 / Decimal(2)).exp() / (Decimal(2) * pi).sqrt()
            delta_c = eq * nd1
            delta_p = delta_c - eq
            gamma = eq * density / (S * sig * sqT)
            vega = S * eq * density * sqT
            theta_c = -(S * eq * density * sig) / (Decimal(2) * sqT) - r * K * er * nd2 + q * S * eq * nd1
            theta_p = -(S * eq * density * sig) / (Decimal(2) * sqT) + r * K * er * nnd2 - q * S * eq * nnd1
            rho_c = K * T * er * nd2
            rho_p = -K * T * er * nnd2
            parity = call - put - (S * eq - K * er)
            return {
                "task_id": tid,
                "status": "valid",
                "call_price_cents": qint(call, 100),
                "put_price_cents": qint(put, 100),
                "delta_call_scaled": qint(delta_c, 1000000),
                "delta_put_scaled": qint(delta_p, 1000000),
                "gamma_scaled": qint(gamma, 1000000),
                "vega_scaled": qint(vega, 1000000),
                "theta_call_scaled": qint(theta_c, 1000000),
                "theta_put_scaled": qint(theta_p, 1000000),
                "rho_call_scaled": qint(rho_c, 1000000),
                "rho_put_scaled": qint(rho_p, 1000000),
                "parity_diff_scaled": qint(parity, 100000000),
            }

    def render_bond_accrued(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("par_cents", "coupon_bps", "clean_price_cents", "last_date", "settle_date", "next_date")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        par = u.int_in(d.get("par_cents"), 1, 10 ** 15)
        coupon = u.int_in(d.get("coupon_bps"), 0, 100000)
        clean = u.int_in(d.get("clean_price_cents"), 0, 10 ** 15)
        last = u.parse_date(d.get("last_date"))
        settle = u.parse_date(d.get("settle_date"))
        nxt = u.parse_date(d.get("next_date"))
        if par is None or coupon is None or clean is None or last is None or settle is None or nxt is None:
            return u.inv(tid, "bad_field")
        if not (last < settle < nxt):
            return u.inv(tid, "bad_field")
        def last_feb(dt):
            y = dt.year
            leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
            return 29 if leap else 28
        def days_360(start, end):
            y1, m1, d1 = start.year, start.month, start.day
            y2, m2, d2 = end.year, end.month, end.day
            s_feb = (m1 == 2 and d1 == last_feb(start))
            e_feb = (m2 == 2 and d2 == last_feb(end))
            if d1 == 31:
                d1 = 30
            if d2 == 31 and d1 == 30:
                d2 = 30
            if s_feb:
                d1 = 30
            if e_feb and s_feb:
                d2 = 30
            return 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)
        act_days = (settle - last).days
        period_days = (nxt - last).days
        d30 = days_360(last, settle)
        acc30 = u.div_he(par * coupon * d30, 10000 * 360)
        acc_icma = u.div_he(par * coupon * act_days, 10000 * period_days)
        acc_a360 = u.div_he(par * coupon * act_days, 10000 * 360)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_price_cents": clean,
            "days_30_360": d30,
            "days_act_act": act_days,
            "days_act_360": act_days,
            "accrued_30_360_cents": acc30,
            "accrued_act_act_cents": acc_icma,
            "accrued_act_360_cents": acc_a360,
            "dirty_30_360_cents": clean + acc30,
            "dirty_act_act_cents": clean + acc_icma,
            "dirty_act_360_cents": clean + acc_a360,
        }

    def render_bond_ytm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("par_cents", "coupon_bps", "years", "price_cents", "shock_bps")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        par = u.int_in(d.get("par_cents"), 1, 10 ** 15)
        coupon_bps = u.int_in(d.get("coupon_bps"), 0, 100000)
        years = u.int_in(d.get("years"), 1, 50)
        price = u.int_in(d.get("price_cents"), 1, 10 ** 15)
        shock_bps = u.int_in(d.get("shock_bps"), -10000, 10000)
        if None in (par, coupon_bps, years, price, shock_bps):
            return u.inv(tid, "bad_field")
        from decimal import Decimal, localcontext, ROUND_HALF_EVEN
        with localcontext() as ctx:
            ctx.prec = 70
            def qint(x):
                return int((x * Decimal(1000000)).to_integral_value(rounding=ROUND_HALF_EVEN))
            P = Decimal(price)
            parD = Decimal(par)
            n = 2 * years
            cpn = parD * Decimal(coupon_bps) / Decimal(20000)
            def price_at(y):
                base = Decimal(1) + y / Decimal(2)
                df = Decimal(1) / base
                total = Decimal(0)
                for k in range(1, n + 1):
                    flow = cpn if k < n else cpn + parD
                    total += flow * df
                    df = df / base
                return total
            lo = Decimal("-1.99")
            hi = Decimal("10")
            if P < price_at(hi) or P > price_at(lo):
                return u.inv(tid, "bad_field")
            for _ in range(260):
                mid = (lo + hi) / Decimal(2)
                if price_at(mid) > P:
                    lo = mid
                else:
                    hi = mid
            y = (lo + hi) / Decimal(2)
            base = Decimal(1) + y / Decimal(2)
            df = Decimal(1) / base
            pv_total = Decimal(0)
            mac_num = Decimal(0)
            conv_num = Decimal(0)
            for k in range(1, n + 1):
                flow = cpn if k < n else cpn + parD
                pv = flow * df
                pv_total += pv
                mac_num += (Decimal(k) / Decimal(2)) * pv
                conv_num += flow * Decimal(k) * Decimal(k + 1) * df
                df = df / base
            mac = mac_num / pv_total
            mod = mac / base
            conv = conv_num / (base * base) / (Decimal(4) * pv_total)
            dv01 = mod * P * Decimal("0.0001")
            dy = Decimal(shock_bps) / Decimal(10000)
            if y + dy <= Decimal("-1.99"):
                return u.inv(tid, "bad_field")
            p_shock = price_at(y + dy)
            actual_chg = p_shock - P
            pred_chg = -mod * P * dy + Decimal("0.5") * conv * P * dy * dy
            err = actual_chg - pred_chg
            return {
                "task_id": tid,
                "status": "valid",
                "ytm_bps_scaled": qint(y * Decimal(10000)),
                "macaulay_duration_scaled": qint(mac),
                "modified_duration_scaled": qint(mod),
                "convexity_scaled": qint(conv),
                "dv01_cents_scaled": qint(dv01),
                "actual_change_cents_scaled": qint(actual_chg),
                "predicted_change_cents_scaled": qint(pred_chg),
                "shock_error_cents_scaled": qint(err),
            }

    def render_brinson(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        if d.get("sectors") is None:
            return u.need(tid, ["sectors"])
        sectors = d.get("sectors")
        if not isinstance(sectors, list) or len(sectors) < 1 or len(sectors) > 50:
            return u.inv(tid, "bad_field")
        parsed = []
        for row in sectors:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_field")
            name = u.str_id(row.get("sector"), cap=80)
            wp = u.int_in(row.get("wp"), 0, 10000)
            wb = u.int_in(row.get("wb"), 0, 10000)
            rp = u.int_in(row.get("rp"), -100000, 100000)
            rb = u.int_in(row.get("rb"), -100000, 100000)
            if name is None or wp is None or wb is None or rp is None or rb is None:
                return u.inv(tid, "bad_field")
            parsed.append((wp, wb, rp, rb))
        if sum(x[0] for x in parsed) != 10000 or sum(x[1] for x in parsed) != 10000:
            return u.inv(tid, "bad_field")
        alloc = 0
        sel = 0
        inter = 0
        port = 0
        bench = 0
        for wp, wb, rp, rb in parsed:
            alloc += (wp - wb) * rb
            sel += wb * (rp - rb)
            inter += (wp - wb) * (rp - rb)
            port += wp * rp
            bench += wb * rb
        active = port - bench
        return {
            "task_id": tid,
            "status": "valid",
            "allocation_scaled": alloc,
            "selection_scaled": sel,
            "interaction_scaled": inter,
            "portfolio_return_scaled": port,
            "benchmark_return_scaled": bench,
            "active_return_scaled": active,
            "tie_diff_scaled": alloc + sel + inter - active,
            "sector_count": len(parsed),
        }

    RENDER_FNS = {
        "fin-tres-bank-aa-822-fee-audit": render_bank,
        "fin-tres-black-scholes-greeks": render_bsm,
        "fin-tres-bond-accrued-clean-dirty": render_bond_accrued,
        "fin-tres-bond-ytm-dur-convexity": render_bond_ytm,
        "fin-tres-brinson-fachler-attrib": render_brinson,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
