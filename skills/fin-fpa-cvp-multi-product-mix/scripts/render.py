#!/usr/bin/env python3
"""Deterministic renderer for fin-fpa-cvp-multi-product-mix."""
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
  "fin-fpa-cvp-multi-product-mix": "fin-fpa-cvp-multi-product-mix",
  "fin-fpa-dio-inventory-cash-free": "fin-fpa-dio-inventory-cash-free",
  "fin-fpa-dupont-5step-roe-decomp": "fin-fpa-dupont-5step-roe-decomp",
  "fin-fpa-ebitda-driver-bridge": "fin-fpa-ebitda-driver-bridge",
  "fin-fpa-ecom-order-unit-econ": "fin-fpa-ecom-order-unit-econ",
  "fin-fpa-flex-budget-vol-var": "fin-fpa-flex-budget-vol-var",
  "fin-fpa-freight-lane-margin-qa": "fin-fpa-freight-lane-margin-qa",
  "fin-fpa-funnel-bottomsup-arr-mod": "fin-fpa-funnel-bottomsup-arr-mod",
  "fin-fpa-grant-burn-exhaust-date": "fin-fpa-grant-burn-exhaust-date",
  "fin-fpa-hotel-revpar-adr-goppar": "fin-fpa-hotel-revpar-adr-goppar",
  "fin-gl-asc830-temporal-remeas": "fin-gl-asc830-temporal-remeas",
  "fin-gl-au-aba-becs-direct-entry": "fin-gl-au-aba-becs-direct-entry",
  "fin-gl-bacs-uk-std18-contra": "fin-gl-bacs-uk-std18-contra",
  "fin-gl-bai2-cash-position-parse": "fin-gl-bai2-cash-position-parse",
  "fin-gl-branch-atm-cit-recon": "fin-gl-branch-atm-cit-recon",
  "fin-gl-camt052-intraday-float": "fin-gl-camt052-intraday-float",
  "fin-gl-camt054-intraday-notify": "fin-gl-camt054-intraday-notify",
  "fin-gl-canadian-cpa005-eft": "fin-gl-canadian-cpa005-eft",
  "fin-gl-check-kiting-float-scan": "fin-gl-check-kiting-float-scan",
  "fin-gl-check21-x937-cashletter": "fin-gl-check21-x937-cashletter"
}
REQ_FIELDS = {
  "fin-fpa-cvp-multi-product-mix": [
    "fixed_cents",
    "bundle_a_units",
    "bundle_b_units",
    "price_a_cents",
    "price_b_cents",
    "var_a_cents",
    "var_b_cents",
    "planned_bundles"
  ],
  "fin-fpa-dio-inventory-cash-free": [
    "inv_a_cents",
    "cogs_a_cents",
    "doh_a",
    "inv_b_cents",
    "cogs_b_cents",
    "doh_b",
    "inv_c_cents",
    "cogs_c_cents",
    "doh_c"
  ],
  "fin-fpa-dupont-5step-roe-decomp": [
    "ni_cents",
    "ebt_cents",
    "ebit_cents",
    "rev_cents",
    "assets_cents",
    "equity_cents"
  ],
  "fin-fpa-ebitda-driver-bridge": [
    "budget_cents",
    "vol_cents",
    "price_cents",
    "mix_cents",
    "cogs_cents",
    "fx_cents",
    "opex_cents",
    "actual_cents"
  ],
  "fin-fpa-ecom-order-unit-econ": [
    "gross_cents",
    "return_bps",
    "cogs_cents",
    "pick_cents",
    "ship_cents",
    "fee_bps",
    "fee_fixed_cents",
    "cac_cents"
  ],
  "fin-fpa-flex-budget-vol-var": [
    "s_units",
    "a_units",
    "s_price",
    "s_vcost",
    "a_rev",
    "a_vcost",
    "fixed"
  ],
  "fin-fpa-freight-lane-margin-qa": [
    "orig",
    "dest",
    "lh_rev",
    "fuel_rev",
    "det_rev",
    "lh_cost",
    "fuel_cost",
    "det_cost"
  ],
  "fin-fpa-funnel-bottomsup-arr-mod": [
    "leads",
    "mql_bps",
    "sql_bps",
    "win_bps",
    "acv",
    "churn_bps",
    "exp_bps",
    "lag"
  ],
  "fin-fpa-grant-burn-exhaust-date": [
    "bal",
    "pers",
    "fringe_bps",
    "indirect_bps",
    "start"
  ],
  "fin-fpa-hotel-revpar-adr-goppar": [
    "prop",
    "avail",
    "sold",
    "room_rev",
    "fb_rev",
    "other_rev",
    "rm_cost",
    "fb_cost",
    "oth_cost",
    "und_cost"
  ],
  "fin-gl-asc830-temporal-remeas": [
    "ap",
    "ar",
    "cash",
    "cogs",
    "debt",
    "eq",
    "hist",
    "ppe",
    "rev",
    "spot"
  ],
  "fin-gl-au-aba-becs-direct-entry": [
    "acct",
    "bsb",
    "contra",
    "credit",
    "debit",
    "net",
    "txn"
  ],
  "fin-gl-bacs-uk-std18-contra": [
    "acct",
    "amt",
    "contra",
    "eof1",
    "sort",
    "txn",
    "uhl1"
  ],
  "fin-gl-bai2-cash-position-parse": [
    "amt",
    "cont",
    "expected",
    "net",
    "rec",
    "tcode"
  ],
  "fin-gl-branch-atm-cit-recon": [
    "dep",
    "disp",
    "end",
    "open",
    "repl",
    "var"
  ],
  "fin-gl-camt052-intraday-float": [
    "bank",
    "booked",
    "available"
  ],
  "fin-gl-camt054-intraday-notify": [
    "e2e",
    "uetr",
    "value_date",
    "credits",
    "debits"
  ],
  "fin-gl-canadian-cpa005-eft": [
    "records"
  ],
  "fin-gl-check-kiting-float-scan": [
    "transfers",
    "deposits"
  ],
  "fin-gl-check21-x937-cashletter": [
    "type25",
    "bundle70_count",
    "bundle70_cents",
    "cl90_count",
    "cl90_cents",
    "file99_count",
    "file99_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-fpa-cvp-multi-product-mix": [
    "bundle_a_units",
    "bundle_b_units",
    "fixed_cents",
    "planned_bundles",
    "price_a_cents",
    "price_b_cents",
    "var_a_cents",
    "var_b_cents"
  ],
  "fin-fpa-dio-inventory-cash-free": [
    "cogs_a_cents",
    "cogs_b_cents",
    "cogs_c_cents",
    "doh_a",
    "doh_b",
    "doh_c",
    "inv_a_cents",
    "inv_b_cents",
    "inv_c_cents"
  ],
  "fin-fpa-dupont-5step-roe-decomp": [
    "assets_cents",
    "ebit_cents",
    "ebt_cents",
    "equity_cents",
    "ni_cents",
    "rev_cents"
  ],
  "fin-fpa-ebitda-driver-bridge": [
    "actual_cents",
    "budget_cents",
    "cogs_cents",
    "fx_cents",
    "mix_cents",
    "opex_cents",
    "price_cents",
    "vol_cents"
  ],
  "fin-fpa-ecom-order-unit-econ": [
    "cac_cents",
    "cogs_cents",
    "fee_bps",
    "fee_fixed_cents",
    "gross_cents",
    "pick_cents",
    "return_bps",
    "ship_cents"
  ],
  "fin-fpa-flex-budget-vol-var": [
    "a_rev",
    "a_units",
    "a_vcost",
    "fixed",
    "s_price",
    "s_units",
    "s_vcost"
  ],
  "fin-fpa-freight-lane-margin-qa": [
    "dest",
    "det_cost",
    "det_rev",
    "fuel_cost",
    "fuel_rev",
    "lh_cost",
    "lh_rev",
    "orig"
  ],
  "fin-fpa-funnel-bottomsup-arr-mod": [
    "acv",
    "churn_bps",
    "exp_bps",
    "lag",
    "leads",
    "mql_bps",
    "sql_bps",
    "win_bps"
  ],
  "fin-fpa-grant-burn-exhaust-date": [
    "bal",
    "fringe_bps",
    "indirect_bps",
    "pers",
    "start"
  ],
  "fin-fpa-hotel-revpar-adr-goppar": [
    "avail",
    "fb_cost",
    "fb_rev",
    "oth_cost",
    "other_rev",
    "prop",
    "rm_cost",
    "room_rev",
    "sold",
    "und_cost"
  ],
  "fin-gl-asc830-temporal-remeas": [
    "ap",
    "ar",
    "cash",
    "cogs",
    "debt",
    "eq",
    "hist",
    "ppe",
    "rev",
    "spot"
  ],
  "fin-gl-au-aba-becs-direct-entry": [
    "acct",
    "bsb",
    "contra",
    "credit",
    "debit",
    "net",
    "txn"
  ],
  "fin-gl-bacs-uk-std18-contra": [
    "acct",
    "amt",
    "contra",
    "eof1",
    "sort",
    "txn",
    "uhl1"
  ],
  "fin-gl-bai2-cash-position-parse": [
    "amt",
    "cont",
    "expected",
    "net",
    "rec",
    "tcode"
  ],
  "fin-gl-branch-atm-cit-recon": [
    "dep",
    "disp",
    "end",
    "open",
    "repl",
    "var"
  ],
  "fin-gl-camt052-intraday-float": [
    "available",
    "bank",
    "booked"
  ],
  "fin-gl-camt054-intraday-notify": [
    "credits",
    "debits",
    "e2e",
    "remit",
    "uetr",
    "value_date"
  ],
  "fin-gl-canadian-cpa005-eft": [
    "records"
  ],
  "fin-gl-check-kiting-float-scan": [
    "deposits",
    "transfers"
  ],
  "fin-gl-check21-x937-cashletter": [
    "bundle70_cents",
    "bundle70_count",
    "cl90_cents",
    "cl90_count",
    "file99_cents",
    "file99_count",
    "type25"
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
    def fn_render_cvp(tid, d, u):
        ks = ("fixed_cents", "bundle_a_units", "bundle_b_units", "price_a_cents", "price_b_cents", "var_a_cents", "var_b_cents", "planned_bundles")
        o = d if isinstance(d, dict) else {}
        ms = sorted(k for k in ks if k not in o or o.get(k) is None)
        if ms:
            return u.need(tid, ms)
        f = u.int_in(o.get("fixed_cents"), 0, 10**12)
        qa = u.int_in(o.get("bundle_a_units"), 1, 10**6)
        qb = u.int_in(o.get("bundle_b_units"), 1, 10**6)
        pa = u.int_in(o.get("price_a_cents"), 0, 10**9)
        pb = u.int_in(o.get("price_b_cents"), 0, 10**9)
        va = u.int_in(o.get("var_a_cents"), 0, 10**9)
        vb = u.int_in(o.get("var_b_cents"), 0, 10**9)
        pl = u.int_in(o.get("planned_bundles"), 1, 10**9)
        if None in (f, qa, qb, pa, pb, va, vb, pl):
            return u.inv(tid, "bad_input")
        bp = qa * pa + qb * pb
        bv = qa * va + qb * vb
        cm = bp - bv
        if cm <= 0:
            return u.inv(tid, "nonpositive_cm")
        return {"task_id": tid, "status": "valid", "bundle_price_cents": bp, "bundle_cm_cents": cm, "breakeven_units_ceil": (f + cm - 1) // cm, "breakeven_revenue_cents": u.div_he(f * bp, cm), "margin_of_safety_bps": u.div_he((pl * cm - f) * 10000, pl * cm)}

    def fn_render_doh(tid, d, u):
        ks = ("inv_a_cents", "cogs_a_cents", "doh_a", "inv_b_cents", "cogs_b_cents", "doh_b", "inv_c_cents", "cogs_c_cents", "doh_c")
        o = d if isinstance(d, dict) else {}
        ms = sorted(k for k in ks if k not in o or o.get(k) is None)
        if ms:
            return u.need(tid, ms)
        ia = u.int_in(o.get("inv_a_cents"), 0, 10**12)
        ca = u.int_in(o.get("cogs_a_cents"), 1, 10**12)
        da = u.int_in(o.get("doh_a"), 0, 3650)
        ib = u.int_in(o.get("inv_b_cents"), 0, 10**12)
        cb = u.int_in(o.get("cogs_b_cents"), 1, 10**12)
        db = u.int_in(o.get("doh_b"), 0, 3650)
        ic = u.int_in(o.get("inv_c_cents"), 0, 10**12)
        cc = u.int_in(o.get("cogs_c_cents"), 1, 10**12)
        dc = u.int_in(o.get("doh_c"), 0, 3650)
        if None in (ia, ca, da, ib, cb, db, ic, cc, dc):
            return u.inv(tid, "bad_input")
        xa = max(0, ia - u.div_he(ca * da, 365))
        xb = max(0, ib - u.div_he(cb * db, 365))
        xc = max(0, ic - u.div_he(cc * dc, 365))
        return {"task_id": tid, "status": "valid", "excess_a_cents": xa, "excess_b_cents": xb, "excess_c_cents": xc, "total_cash_release_cents": xa + xb + xc}

    def fn_render_dupont(tid, d, u):
        ks = ("ni_cents", "ebt_cents", "ebit_cents", "rev_cents", "assets_cents", "equity_cents")
        o = d if isinstance(d, dict) else {}
        ms = sorted(k for k in ks if k not in o or o.get(k) is None)
        if ms:
            return u.need(tid, ms)
        ni = u.int_in(o.get("ni_cents"), -10**15, 10**15)
        ebt = u.int_in(o.get("ebt_cents"), 1, 10**12)
        ebit = u.int_in(o.get("ebit_cents"), 1, 10**12)
        rev = u.int_in(o.get("rev_cents"), 1, 10**12)
        ast = u.int_in(o.get("assets_cents"), 1, 10**12)
        eq = u.int_in(o.get("equity_cents"), 1, 10**12)
        if None in (ni, ebt, ebit, rev, ast, eq):
            return u.inv(tid, "bad_input")
        tb = u.div_he(ni * 1000000, ebt)
        ib = u.div_he(ebt * 1000000, ebit)
        em = u.div_he(ebit * 1000000, rev)
        at = u.div_he(rev * 1000000, ast)
        emul = u.div_he(ast * 1000000, eq)
        roe = u.div_he(ni * 1000000, eq)
        prod = u.div_he((ni * ebt * ebit * rev * ast) * 1000000, (ebt * ebit * rev * ast * eq))
        return {"task_id": tid, "status": "valid", "tax_burden_ppm": tb, "interest_burden_ppm": ib, "ebit_margin_ppm": em, "asset_turnover_ppm": at, "equity_multiplier_ppm": emul, "roe_ppm": roe, "proof_residual_ppm": prod - roe}

    def fn_render_bridge(tid, d, u):
        ks = ("budget_cents", "vol_cents", "price_cents", "mix_cents", "cogs_cents", "fx_cents", "opex_cents", "actual_cents")
        o = d if isinstance(d, dict) else {}
        ms = sorted(k for k in ks if k not in o or o.get(k) is None)
        if ms:
            return u.need(tid, ms)
        b = u.int_in(o.get("budget_cents"), -10**12, 10**12)
        v = u.int_in(o.get("vol_cents"), -10**12, 10**12)
        p = u.int_in(o.get("price_cents"), -10**12, 10**12)
        m = u.int_in(o.get("mix_cents"), -10**12, 10**12)
        c = u.int_in(o.get("cogs_cents"), -10**12, 10**12)
        f = u.int_in(o.get("fx_cents"), -10**12, 10**12)
        x = u.int_in(o.get("opex_cents"), -10**12, 10**12)
        a = u.int_in(o.get("actual_cents"), -10**12, 10**12)
        if None in (b, v, p, m, c, f, x, a):
            return u.inv(tid, "bad_input")
        drv = v + p + m + c + f + x
        br = b + drv
        res = a - br
        if res != 0:
            return u.inv(tid, "residual_nonzero")
        return {"task_id": tid, "status": "valid", "budget_cents": b, "drivers_sum_cents": drv, "bridge_ebitda_cents": br, "actual_cents": a, "variance_cents": a - b, "residual_cents": res}

    def fn_render_ecom(tid, d, u):
        ks = ("gross_cents", "return_bps", "cogs_cents", "pick_cents", "ship_cents", "fee_bps", "fee_fixed_cents", "cac_cents")
        o = d if isinstance(d, dict) else {}
        ms = sorted(k for k in ks if k not in o or o.get(k) is None)
        if ms:
            return u.need(tid, ms)
        g = u.int_in(o.get("gross_cents"), 1, 10**12)
        r = u.int_in(o.get("return_bps"), 0, 9999)
        c = u.int_in(o.get("cogs_cents"), 0, 10**12)
        pk = u.int_in(o.get("pick_cents"), 0, 10**12)
        sh = u.int_in(o.get("ship_cents"), 0, 10**12)
        fb = u.int_in(o.get("fee_bps"), 0, 10000)
        ff = u.int_in(o.get("fee_fixed_cents"), 0, 10**12)
        cac = u.int_in(o.get("cac_cents"), 0, 10**12)
        if None in (g, r, c, pk, sh, fb, ff, cac):
            return u.inv(tid, "bad_input")
        ref = u.div_he(g * r, 10000)
        net = g - ref
        fee = u.div_he(net * fb, 10000) + ff
        cost = c + pk + sh + fee + cac
        cm = net - cost
        bps = 0 if net == 0 else u.div_he(cm * 10000, net)
        return {"task_id": tid, "status": "valid", "refund_cents": ref, "net_revenue_cents": net, "merchant_fee_cents": fee, "total_cost_cents": cost, "order_cm_cents": cm, "order_cm_bps": bps}

    RENDER_FNS = {
        "fin-fpa-cvp-multi-product-mix": fn_render_cvp,
        "fin-fpa-dio-inventory-cash-free": fn_render_doh,
        "fin-fpa-dupont-5step-roe-decomp": fn_render_dupont,
        "fin-fpa-ebitda-driver-bridge": fn_render_bridge,
        "fin-fpa-ecom-order-unit-econ": fn_render_ecom,
    }
    return RENDER_FNS


def _init_b1():
    def render_flex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("s_units", "a_units", "s_price", "s_vcost", "a_rev", "a_vcost", "fixed")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in allowed:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in allowed:
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            hi = 10 ** 9 if (k == "s_units" or k == "a_units") else 10 ** 15
            v = u.int_in(raw, 0, hi)
            if v is None:
                return u.inv(tid, "bad_int")
            vals[k] = v
        cm = vals["s_price"] - vals["s_vcost"]
        static_budget = vals["s_units"] * cm - vals["fixed"]
        flex_budget = vals["a_units"] * cm - vals["fixed"]
        actual_profit = vals["a_rev"] - vals["a_vcost"] - vals["fixed"]
        sales_volume_var = flex_budget - static_budget
        flexible_budget_var = actual_profit - flex_budget
        static_budget_var = actual_profit - static_budget
        return {
            "task_id": tid,
            "status": "valid",
            "static_budget_cents": static_budget,
            "flex_budget_cents": flex_budget,
            "actual_profit_cents": actual_profit,
            "sales_volume_variance_cents": sales_volume_var,
            "flexible_budget_variance_cents": flexible_budget_var,
            "static_budget_variance_cents": static_budget_var,
            "variance_sum_tie": static_budget_var == sales_volume_var + flexible_budget_var,
        }

    def render_freight(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("orig", "dest", "lh_rev", "fuel_rev", "det_rev", "lh_cost", "fuel_cost", "det_cost")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in allowed:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if type(d["orig"]) is not str or type(d["dest"]) is not str:
            return u.inv(tid, "bad_str")
        orig = u.str_id(d["orig"], 80)
        dest = u.str_id(d["dest"], 80)
        if orig is None or dest is None:
            return u.inv(tid, "bad_str")
        vals = {}
        for k in ("lh_rev", "fuel_rev", "det_rev", "lh_cost", "fuel_cost", "det_cost"):
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            v = u.int_in(raw, 0, 10 ** 15)
            if v is None:
                return u.inv(tid, "bad_int")
            vals[k] = v
        total_rev = vals["lh_rev"] + vals["fuel_rev"] + vals["det_rev"]
        total_cost = vals["lh_cost"] + vals["fuel_cost"] + vals["det_cost"]
        margin = total_rev - total_cost
        margin_bps = 0 if total_rev == 0 else u.div_he(margin * 10000, total_rev)
        return {
            "task_id": tid,
            "status": "valid",
            "lane": orig + "-" + dest,
            "total_revenue_cents": total_rev,
            "total_cost_cents": total_cost,
            "gross_margin_cents": margin,
            "gross_margin_bps": margin_bps,
            "negative_margin_alert": margin < 0,
        }

    def render_funnel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("leads", "mql_bps", "sql_bps", "win_bps", "acv", "churn_bps", "exp_bps", "lag")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in allowed:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in allowed:
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            if k == "leads":
                hi = 10 ** 9
            elif k == "acv":
                hi = 10 ** 12
            elif k == "lag":
                hi = 24
            else:
                hi = 10000
            v = u.int_in(raw, 0, hi)
            if v is None:
                return u.inv(tid, "bad_int")
            vals[k] = v
        wins = u.div_he(
            vals["leads"] * vals["mql_bps"] * vals["sql_bps"] * vals["win_bps"],
            10000 ** 3,
        )
        monthly_new = wins * vals["acv"]
        arr = 0
        total_new = 0
        total_exp = 0
        total_churn = 0
        total_billings = 0
        for m in range(24):
            new_arr = monthly_new if m >= vals["lag"] else 0
            expansion = u.div_he(arr * vals["exp_bps"], 10000)
            churn = u.div_he(arr * vals["churn_bps"], 10000)
            arr = arr + new_arr + expansion - churn
            total_new = total_new + new_arr
            total_exp = total_exp + expansion
            total_churn = total_churn + churn
            total_billings = total_billings + u.div_he(arr, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "month_24_arr_cents": arr,
            "total_new_arr_cents": total_new,
            "total_expansion_cents": total_exp,
            "total_churn_cents": total_churn,
            "total_billings_cents": total_billings,
        }

    def render_grant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("bal", "pers", "fringe_bps", "indirect_bps", "start")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in allowed:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in ("bal", "pers", "fringe_bps", "indirect_bps"):
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            if k == "bal":
                hi = 10 ** 15
            elif k == "pers":
                hi = 10 ** 12
            else:
                hi = 10000
            v = u.int_in(raw, 0, hi)
            if v is None:
                return u.inv(tid, "bad_int")
            vals[k] = v
        if type(d["start"]) is not str:
            return u.inv(tid, "bad_date")
        dt = u.parse_date(d["start"])
        if dt is None:
            return u.inv(tid, "bad_date")
        fringe = u.div_he(vals["pers"] * vals["fringe_bps"], 10000)
        indirect = u.div_he((vals["pers"] + fringe) * vals["indirect_bps"], 10000)
        burn = vals["pers"] + fringe + indirect
        if burn <= 0:
            return u.inv(tid, "zero_burn")
        if vals["bal"] == 0:
            months = 0
            offset = 0
        else:
            months = (vals["bal"] + burn - 1) // burn
            offset = months - 1
        total_month = dt.year * 12 + (dt.month - 1) + offset
        ny = total_month // 12
        nm = total_month % 12 + 1
        if ny < 1 or ny > 9999:
            return u.inv(tid, "date_overflow")
        return {
            "task_id": tid,
            "status": "valid",
            "monthly_burn_cents": burn,
            "exhaust_month": str(ny).zfill(4) + "-" + str(nm).zfill(2),
            "months_to_exhaust": months,
        }

    def render_hotel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("prop", "avail", "sold", "room_rev", "fb_rev", "other_rev", "rm_cost", "fb_cost", "oth_cost", "und_cost")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in allowed:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if type(d["prop"]) is not str:
            return u.inv(tid, "bad_str")
        prop = u.str_id(d["prop"], 80)
        if prop is None:
            return u.inv(tid, "bad_str")
        vals = {}
        for k in allowed:
            if k == "prop":
                continue
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            hi = 10 ** 9 if (k == "avail" or k == "sold") else 10 ** 15
            v = u.int_in(raw, 0, hi)
            if v is None:
                return u.inv(tid, "bad_int")
            vals[k] = v
        if vals["avail"] <= 0:
            return u.inv(tid, "bad_int")
        if vals["sold"] > vals["avail"]:
            return u.inv(tid, "rooms_exceed_available")
        occ_bps = u.div_he(vals["sold"] * 10000, vals["avail"])
        adr = 0 if vals["sold"] == 0 else u.div_he(vals["room_rev"], vals["sold"])
        revpar = u.div_he(vals["room_rev"], vals["avail"])
        total_rev = vals["room_rev"] + vals["fb_rev"] + vals["other_rev"]
        trevpar = u.div_he(total_rev, vals["avail"])
        dept_profit = vals["room_rev"] - vals["rm_cost"] + vals["fb_rev"] - vals["fb_cost"] + vals["other_rev"] - vals["oth_cost"]
        gop = total_rev - vals["rm_cost"] - vals["fb_cost"] - vals["oth_cost"] - vals["und_cost"]
        goppar = u.div_he(gop, vals["avail"])
        return {
            "task_id": tid,
            "status": "valid",
            "property": prop,
            "occupancy_bps": occ_bps,
            "adr_cents": adr,
            "revpar_cents": revpar,
            "trevpar_cents": trevpar,
            "goppar_cents": goppar,
            "total_revenue_cents": total_rev,
            "dept_profit_cents": dept_profit,
            "gop_cents": gop,
        }

    RENDER_FNS = {
        "fin-fpa-flex-budget-vol-var": render_flex,
        "fin-fpa-freight-lane-margin-qa": render_freight,
        "fin-fpa-funnel-bottomsup-arr-mod": render_funnel,
        "fin-fpa-grant-burn-exhaust-date": render_grant,
        "fin-fpa-hotel-revpar-adr-goppar": render_hotel,
    }
    return RENDER_FNS


def _init_b2():
    def fn_asc830(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("ap", "ar", "cash", "cogs", "debt", "eq", "hist", "ppe", "rev", "spot")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        vals = {}
        for f in req:
            lo = 1 if f in ("hist", "spot") else 0
            hi = 100000 if f in ("hist", "spot") else 1000000000000
            v = u.int_in(d.get(f), lo, hi)
            if v is None:
                return u.inv(tid, "bad_type")
            vals[f] = v
        cash_tr = u.div_he(vals["cash"] * vals["spot"], 10000)
        ar_tr = u.div_he(vals["ar"] * vals["spot"], 10000)
        ap_tr = u.div_he(vals["ap"] * vals["spot"], 10000)
        debt_tr = u.div_he(vals["debt"] * vals["spot"], 10000)
        ppe_tr = u.div_he(vals["ppe"] * vals["hist"], 10000)
        eq_tr = u.div_he(vals["eq"] * vals["hist"], 10000)
        cogs_tr = u.div_he(vals["cogs"] * vals["hist"], 10000)
        rev_tr = u.div_he(vals["rev"] * vals["spot"], 10000)
        assets = cash_tr + ar_tr + ppe_tr
        liab = ap_tr + debt_tr
        income = rev_tr - cogs_tr
        plug = (assets - liab) - (eq_tr + income)
        return {"task_id": tid, "status": "valid", "assets_tr": assets, "liab_tr": liab, "equity_tr": eq_tr, "income_tr": income, "fx_plug": plug}

    def fn_aba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("acct", "bsb", "contra", "credit", "debit", "net", "txn")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        bsb = u.str_id(d.get("bsb"), 7)
        if bsb is None or len(bsb) != 7 or bsb[3] != "-" or not all("0" <= c <= "9" for c in bsb[:3] + bsb[4:]):
            return u.inv(tid, "bad_bsb")
        acct = u.str_id(d.get("acct"), 8)
        if acct is None or len(acct) != 8 or not all("0" <= c <= "9" for c in acct):
            return u.inv(tid, "bad_acct")
        txn = u.int_in(d.get("txn"), 0, 99)
        debit = u.int_in(d.get("debit"), 0, 1000000000000)
        credit = u.int_in(d.get("credit"), 0, 1000000000000)
        contra = u.int_in(d.get("contra"), 0, 1000000000000)
        net = u.int_in(d.get("net"), -1000000000000, 1000000000000)
        if txn is None or debit is None or credit is None or contra is None or net is None:
            return u.inv(tid, "bad_type")
        if txn not in (13, 50, 53, 56, 57):
            return u.inv(tid, "bad_txn")
        if txn == 13:
            if contra != credit:
                return u.inv(tid, "bad_contra")
        elif contra != 0:
            return u.inv(tid, "bad_contra")
        if net != credit - debit:
            return u.inv(tid, "bad_net")
        return {"task_id": tid, "status": "valid", "txn": txn, "net_cents": net, "contra_cents": contra, "contra_ok": True}

    def fn_bacs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("acct", "amt", "contra", "eof1", "sort", "txn", "uhl1")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        sort = u.str_id(d.get("sort"), 6)
        if sort is None or len(sort) != 6 or not all("0" <= c <= "9" for c in sort):
            return u.inv(tid, "bad_sort")
        acct = u.str_id(d.get("acct"), 8)
        if acct is None or len(acct) != 8 or not all("0" <= c <= "9" for c in acct):
            return u.inv(tid, "bad_acct")
        txn = u.int_in(d.get("txn"), 0, 99)
        amt = u.int_in(d.get("amt"), 0, 1000000000000)
        contra = u.int_in(d.get("contra"), 0, 1000000000000)
        uhl1 = u.int_in(d.get("uhl1"), 0, 1000000000000)
        eof1 = u.int_in(d.get("eof1"), 0, 1000000000000)
        if txn is None or amt is None or contra is None or uhl1 is None or eof1 is None:
            return u.inv(tid, "bad_type")
        if txn not in (17, 99):
            return u.inv(tid, "bad_txn")
        if (txn == 99 and contra != amt) or (txn == 17 and contra != 0):
            return u.inv(tid, "bad_contra")
        if uhl1 != eof1 or uhl1 != amt:
            return u.inv(tid, "bad_total")
        return {"task_id": tid, "status": "valid", "txn": txn, "amt_pence": amt, "contra_pence": contra, "total_pence": uhl1, "totals_tied": True}

    def fn_bai2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("amt", "cont", "expected", "net", "rec", "tcode")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        rec = u.int_in(d.get("rec"), 0, 99)
        tcode = u.int_in(d.get("tcode"), 0, 1000)
        amt = u.int_in(d.get("amt"), -1000000000000, 1000000000000)
        cont = u.int_in(d.get("cont"), 0, 99)
        net = u.int_in(d.get("net"), -1000000000000, 1000000000000)
        expected = u.int_in(d.get("expected"), -1000000000000, 1000000000000)
        if rec is None or tcode is None or amt is None or cont is None or net is None or expected is None:
            return u.inv(tid, "bad_type")
        if rec not in (1, 2, 3, 16, 88, 49, 98, 99):
            return u.inv(tid, "bad_rec")
        if rec in (1, 2, 3, 16):
            if tcode not in (10, 45, 100, 400):
                return u.inv(tid, "bad_tcode")
        elif tcode != 0:
            return u.inv(tid, "bad_tcode")
        if rec == 88 and cont < 1:
            return u.inv(tid, "bad_cont")
        if rec in (49, 98, 99) and cont != 0:
            return u.inv(tid, "bad_cont")
        if net != expected:
            return u.inv(tid, "bad_control")
        return {"task_id": tid, "status": "valid", "rec": rec, "type_code": tcode, "amt": amt, "cont": cont, "control_tied": True}

    def fn_atm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dep", "disp", "end", "open", "repl", "var")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        dep = u.int_in(d.get("dep"), 0, 1000000000000)
        disp = u.int_in(d.get("disp"), 0, 1000000000000)
        end = u.int_in(d.get("end"), 0, 1000000000000)
        open_ = u.int_in(d.get("open"), 0, 1000000000000)
        repl = u.int_in(d.get("repl"), 0, 1000000000000)
        var = u.int_in(d.get("var"), -1000000000000, 1000000000000)
        if dep is None or disp is None or end is None or open_ is None or repl is None or var is None:
            return u.inv(tid, "bad_type")
        computed = open_ + repl - disp - dep - end
        if computed != var:
            return u.inv(tid, "unbalanced")
        return {"task_id": tid, "status": "valid", "computed_var": computed, "variance": var, "balanced": True}

    RENDER_FNS = {
        "fin-gl-asc830-temporal-remeas": fn_asc830,
        "fin-gl-au-aba-becs-direct-entry": fn_aba,
        "fin-gl-bacs-uk-std18-contra": fn_bacs,
        "fin-gl-bai2-cash-position-parse": fn_bai2,
        "fin-gl-branch-atm-cit-recon": fn_atm,
    }
    return RENDER_FNS


def _init_b3():
    def _p_int_list(txt, u, max_items=50, limit=1000000000000000):
        if not isinstance(txt, str) or not txt or len(txt) > 500:
            return None
        out = []
        for tok in txt.split(","):
            if not tok or len(tok) > 17:
                return None
            if tok[0] == "-":
                body = tok[1:]
                neg = True
            else:
                body = tok
                neg = False
            if not body or not all("0" <= ch <= "9" for ch in body):
                return None
            v = int(body)
            if neg:
                v = -v
            v = u.int_in(v, -limit, limit)
            if v is None:
                return None
            out.append(v)
        if not out or len(out) > max_items:
            return None
        return out

    def fn_camt052(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("bank", "booked", "available")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        bank = d["bank"]
        if not isinstance(bank, str) or u.str_id(bank, 80) is None:
            return u.inv(tid, "invalid_input")

        def parse(txt):
            if not isinstance(txt, str) or not txt or len(txt) > 500:
                return None
            out = []
            for tok in txt.split(","):
                if not tok or len(tok) > 17:
                    return None
                neg = tok[0] == "-"
                body = tok[1:] if neg else tok
                if not body or not all("0" <= ch <= "9" for ch in body):
                    return None
                v = int(body)
                if neg:
                    v = -v
                v2 = u.int_in(v, -1000000000000000, 1000000000000000)
                if v2 is None:
                    return None
                out.append(v2)
            if not out or len(out) > 50:
                return None
            return out

        b = parse(d["booked"])
        a = parse(d["available"])
        if b is None or a is None or len(b) != len(a):
            return u.inv(tid, "invalid_input")
        bt = sum(b)
        at = sum(a)
        fl = bt - at
        return {"task_id": tid, "status": "valid", "booked_cents": bt, "available_cents": at, "float_cents": fl, "accounts": len(b), "tie": fl == bt - at}

    def fn_camt054(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("e2e", "uetr", "value_date", "credits", "debits")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        e2e = d["e2e"]
        uetr = d["uetr"]
        if not isinstance(e2e, str) or u.str_id(e2e, 80) is None:
            return u.inv(tid, "invalid_input")
        if not isinstance(uetr, str) or u.str_id(uetr, 80) is None:
            return u.inv(tid, "invalid_input")
        vd = u.parse_date(d["value_date"])
        if vd is None:
            return u.inv(tid, "invalid_input")

        def parse(txt):
            if not isinstance(txt, str) or not txt or len(txt) > 400:
                return None
            out = []
            for tok in txt.split(","):
                if not tok or len(tok) > 16 or not all("0" <= ch <= "9" for ch in tok):
                    return None
                v = u.int_in(int(tok), 0, 1000000000000000)
                if v is None:
                    return None
                out.append(v)
            if not out or len(out) > 50:
                return None
            return out

        c = parse(d["credits"])
        db = parse(d["debits"])
        if c is None or db is None:
            return u.inv(tid, "invalid_input")
        if "remit" in d and d["remit"] is not None:
            if not isinstance(d["remit"], str) or len(d["remit"]) > 200:
                return u.inv(tid, "invalid_input")
        ct = sum(c)
        dt = sum(db)
        net = ct - dt
        return {"task_id": tid, "status": "valid", "credits_cents": ct, "debits_cents": dt, "net_cents": net, "items": len(c) + len(db), "uetr_ok": len(uetr) >= 8, "tie": net == ct - dt}

    def fn_cpa005(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("records",)
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        recs = d["records"]
        if not isinstance(recs, str) or not recs or len(recs) > 2000:
            return u.inv(tid, "invalid_input")
        parts = recs.split("|")
        if len(parts) > 500:
            return u.inv(tid, "invalid_input")
        cnt = 0
        deb = 0
        cre = 0
        zc = zd = zcr = None
        zseen = 0
        for idx, rec in enumerate(parts):
            fs = rec.split(",")
            typ = fs[0]
            if typ == "A":
                if len(fs) < 1:
                    return u.inv(tid, "invalid_input")
            elif typ == "C" or typ == "D":
                if len(fs) != 3:
                    return u.inv(tid, "invalid_input")
                acct = fs[1]
                if len(acct) != 9 or not all("0" <= ch <= "9" for ch in acct):
                    return u.inv(tid, "invalid_input")
                amt_s = fs[2]
                if not amt_s or len(amt_s) > 16 or not all("0" <= ch <= "9" for ch in amt_s):
                    return u.inv(tid, "invalid_input")
                amt = u.int_in(int(amt_s), 0, 1000000000000000)
                if amt is None:
                    return u.inv(tid, "invalid_input")
                cnt += 1
                if typ == "C":
                    cre += amt
                else:
                    deb += amt
            elif typ == "Z":
                if len(fs) != 4 or idx != len(parts) - 1:
                    return u.inv(tid, "invalid_input")
                zseen += 1
                vals = []
                for s in fs[1:]:
                    if not s or len(s) > 16 or not all("0" <= ch <= "9" for ch in s):
                        return u.inv(tid, "invalid_input")
                    v = u.int_in(int(s), 0, 1000000000000000)
                    if v is None:
                        return u.inv(tid, "invalid_input")
                    vals.append(v)
                zc, zd, zcr = vals
            else:
                return u.inv(tid, "invalid_input")
        if zseen != 1 or cnt == 0 or zc != cnt or zd != deb or zcr != cre:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "count": cnt, "debit_cents": deb, "credit_cents": cre, "tie": True}

    def fn_kiting(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("transfers", "deposits")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        tr = d["transfers"]
        de = d["deposits"]
        if not isinstance(tr, str) or not isinstance(de, str) or not tr or not de or len(tr) > 2000 or len(de) > 2000:
            return u.inv(tid, "invalid_input")

        def bank_ok(s):
            return isinstance(s, str) and 1 <= len(s) <= 20 and all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_" for c in s)

        nodes = set()
        adj = {}
        indeg = {}
        edges = 0
        for tok in tr.split(";"):
            if tok.count(":") != 1:
                return u.inv(tid, "invalid_input")
            left, amt_s = tok.split(":")
            if left.count(">") != 1:
                return u.inv(tid, "invalid_input")
            src, dst = left.split(">")
            if not bank_ok(src) or not bank_ok(dst):
                return u.inv(tid, "invalid_input")
            if not amt_s or len(amt_s) > 16 or not all("0" <= ch <= "9" for ch in amt_s):
                return u.inv(tid, "invalid_input")
            if u.int_in(int(amt_s), 0, 1000000000000000) is None:
                return u.inv(tid, "invalid_input")
            nodes.add(src)
            nodes.add(dst)
            adj.setdefault(src, []).append(dst)
            indeg[src] = indeg.get(src, 0)
            indeg[dst] = indeg.get(dst, 0) + 1
            edges += 1
        deposits = 0
        uncollected = 0
        for tok in de.split(";"):
            fs = tok.split(":")
            if len(fs) != 3:
                return u.inv(tid, "invalid_input")
            bank, amt_s, days_s = fs
            if not bank_ok(bank):
                return u.inv(tid, "invalid_input")
            if not amt_s or len(amt_s) > 16 or not all("0" <= ch <= "9" for ch in amt_s):
                return u.inv(tid, "invalid_input")
            if not days_s or len(days_s) > 4 or not all("0" <= ch <= "9" for ch in days_s):
                return u.inv(tid, "invalid_input")
            amt = u.int_in(int(amt_s), 0, 1000000000000000)
            days = u.int_in(int(days_s), 0, 365)
            if amt is None or days is None:
                return u.inv(tid, "invalid_input")
            deposits += 1
            if days > 0:
                uncollected += amt
        q = [n for n in nodes if indeg.get(n, 0) == 0]
        seen = 0
        while q:
            n = q.pop()
            seen += 1
            for m in adj.get(n, []):
                indeg[m] -= 1
                if indeg[m] == 0:
                    q.append(m)
        cycle = seen < len(nodes)
        return {"task_id": tid, "status": "valid", "edges": edges, "deposits": deposits, "uncollected_cents": uncollected, "cycle": cycle, "kiting": cycle and uncollected > 0}

    def fn_x937(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("type25", "bundle70_count", "bundle70_cents", "cl90_count", "cl90_cents", "file99_count", "file99_cents")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        t25 = d["type25"]
        if not isinstance(t25, str) or not t25 or len(t25) > 400:
            return u.inv(tid, "invalid_input")
        amts = []
        for tok in t25.split(","):
            if not tok or len(tok) > 16 or not all("0" <= ch <= "9" for ch in tok):
                return u.inv(tid, "invalid_input")
            v = u.int_in(int(tok), 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            amts.append(v)
        if not amts or len(amts) > 200:
            return u.inv(tid, "invalid_input")
        cnt = len(amts)
        tot = sum(amts)
        b70c = u.int_in(d["bundle70_count"], 0, 100000)
        b70m = u.int_in(d["bundle70_cents"], 0, 1000000000000000)
        c90c = u.int_in(d["cl90_count"], 0, 100000)
        c90m = u.int_in(d["cl90_cents"], 0, 1000000000000000)
        f99c = u.int_in(d["file99_count"], 0, 100000)
        f99m = u.int_in(d["file99_cents"], 0, 1000000000000000)
        if None in (b70c, b70m, c90c, c90m, f99c, f99m):
            return u.inv(tid, "invalid_input")
        if b70c != cnt or c90c != cnt or f99c != cnt or b70m != tot or c90m != tot or f99m != tot:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "count": cnt, "cents": tot, "tie": True}

    RENDER_FNS = {
        "fin-gl-camt052-intraday-float": fn_camt052,
        "fin-gl-camt054-intraday-notify": fn_camt054,
        "fin-gl-canadian-cpa005-eft": fn_cpa005,
        "fin-gl-check-kiting-float-scan": fn_kiting,
        "fin-gl-check21-x937-cashletter": fn_x937,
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
