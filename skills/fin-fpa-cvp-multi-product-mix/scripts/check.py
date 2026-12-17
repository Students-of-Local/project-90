#!/usr/bin/env python3
"""Clean-room independent verifier for fin-fpa-cvp-multi-product-mix."""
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
    def fn_check_cvp(tid, d, u):
        ks = ("fixed_cents", "bundle_a_units", "bundle_b_units", "price_a_cents", "price_b_cents", "var_a_cents", "var_b_cents", "planned_bundles")
        o = d if isinstance(d, dict) else {}
        ms = sorted([k for k in ks if k not in o or o.get(k) is None])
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
        if any(x is None for x in (f, qa, qb, pa, pb, va, vb, pl)):
            return u.inv(tid, "bad_input")
        rev = pa * qa + pb * qb
        vc = va * qa + vb * qb
        cm = rev - vc
        if cm <= 0:
            return u.inv(tid, "nonpositive_cm")
        return {"task_id": tid, "status": "valid", "bundle_price_cents": rev, "bundle_cm_cents": cm, "breakeven_units_ceil": (f - 1) // cm + 1 if f else 0, "breakeven_revenue_cents": u.div_he(f * rev, cm), "margin_of_safety_bps": u.div_he((pl * cm - f) * 10000, pl * cm)}

    def fn_check_doh(tid, d, u):
        ks = ("inv_a_cents", "cogs_a_cents", "doh_a", "inv_b_cents", "cogs_b_cents", "doh_b", "inv_c_cents", "cogs_c_cents", "doh_c")
        o = d if isinstance(d, dict) else {}
        ms = sorted([k for k in ks if k not in o or o.get(k) is None])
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
        if any(x is None for x in (ia, ca, da, ib, cb, db, ic, cc, dc)):
            return u.inv(tid, "bad_input")
        ea = ia - u.div_he(da * ca, 365)
        eb = ib - u.div_he(db * cb, 365)
        ec = ic - u.div_he(dc * cc, 365)
        ea = ea if ea > 0 else 0
        eb = eb if eb > 0 else 0
        ec = ec if ec > 0 else 0
        return {"task_id": tid, "status": "valid", "excess_a_cents": ea, "excess_b_cents": eb, "excess_c_cents": ec, "total_cash_release_cents": ea + eb + ec}

    def fn_check_dupont(tid, d, u):
        ks = ("ni_cents", "ebt_cents", "ebit_cents", "rev_cents", "assets_cents", "equity_cents")
        o = d if isinstance(d, dict) else {}
        ms = sorted([k for k in ks if k not in o or o.get(k) is None])
        if ms:
            return u.need(tid, ms)
        ni = u.int_in(o.get("ni_cents"), -10**15, 10**15)
        ebt = u.int_in(o.get("ebt_cents"), 1, 10**12)
        ebit = u.int_in(o.get("ebit_cents"), 1, 10**12)
        rev = u.int_in(o.get("rev_cents"), 1, 10**12)
        ast = u.int_in(o.get("assets_cents"), 1, 10**12)
        eq = u.int_in(o.get("equity_cents"), 1, 10**12)
        if any(x is None for x in (ni, ebt, ebit, rev, ast, eq)):
            return u.inv(tid, "bad_input")
        tb = u.div_he(ni * 1000000, ebt)
        ib = u.div_he(ebt * 1000000, ebit)
        em = u.div_he(ebit * 1000000, rev)
        at = u.div_he(rev * 1000000, ast)
        emul = u.div_he(ast * 1000000, eq)
        roe = u.div_he(ni * 1000000, eq)
        pn = ni * ebt * ebit * rev * ast
        pd = ebt * ebit * rev * ast * eq
        prod = u.div_he(pn * 1000000, pd)
        return {"task_id": tid, "status": "valid", "tax_burden_ppm": tb, "interest_burden_ppm": ib, "ebit_margin_ppm": em, "asset_turnover_ppm": at, "equity_multiplier_ppm": emul, "roe_ppm": roe, "proof_residual_ppm": prod - roe}

    def fn_check_bridge(tid, d, u):
        ks = ("budget_cents", "vol_cents", "price_cents", "mix_cents", "cogs_cents", "fx_cents", "opex_cents", "actual_cents")
        o = d if isinstance(d, dict) else {}
        ms = sorted([k for k in ks if k not in o or o.get(k) is None])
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
        if any(z is None for z in (b, v, p, m, c, f, x, a)):
            return u.inv(tid, "bad_input")
        drv = (v + p) + (m + c) + (f + x)
        br = b + drv
        res = a - br
        if res != 0:
            return u.inv(tid, "residual_nonzero")
        return {"task_id": tid, "status": "valid", "budget_cents": b, "drivers_sum_cents": drv, "bridge_ebitda_cents": br, "actual_cents": a, "variance_cents": a - b, "residual_cents": 0}

    def fn_check_ecom(tid, d, u):
        ks = ("gross_cents", "return_bps", "cogs_cents", "pick_cents", "ship_cents", "fee_bps", "fee_fixed_cents", "cac_cents")
        o = d if isinstance(d, dict) else {}
        ms = sorted([k for k in ks if k not in o or o.get(k) is None])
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
        if any(z is None for z in (g, r, c, pk, sh, fb, ff, cac)):
            return u.inv(tid, "bad_input")
        ref = u.div_he(r * g, 10000)
        net = g - ref
        fee = ff + u.div_he(fb * net, 10000)
        cost = c + pk + sh + cac + fee
        cm = net - cost
        bps = 0 if net == 0 else u.div_he(cm * 10000, net)
        return {"task_id": tid, "status": "valid", "refund_cents": ref, "net_revenue_cents": net, "merchant_fee_cents": fee, "total_cost_cents": cost, "order_cm_cents": cm, "order_cm_bps": bps}

    CHECK_FNS = {
        "fin-fpa-cvp-multi-product-mix": fn_check_cvp,
        "fin-fpa-dio-inventory-cash-free": fn_check_doh,
        "fin-fpa-dupont-5step-roe-decomp": fn_check_dupont,
        "fin-fpa-ebitda-driver-bridge": fn_check_bridge,
        "fin-fpa-ecom-order-unit-econ": fn_check_ecom,
    }
    return CHECK_FNS


def _init_b1():
    def check_flex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("s_units", "a_units", "s_price", "s_vcost", "a_rev", "a_vcost", "fixed")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in allowed:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        parsed = {}
        for k in allowed:
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            upper = 10 ** 9 if k in ("s_units", "a_units") else 10 ** 15
            n = u.int_in(raw, 0, upper)
            if n is None:
                return u.inv(tid, "bad_int")
            parsed[k] = n
        unit_cm = parsed["s_price"] - parsed["s_vcost"]
        sb = parsed["s_units"] * unit_cm - parsed["fixed"]
        fb = parsed["a_units"] * unit_cm - parsed["fixed"]
        ap = parsed["a_rev"] - parsed["a_vcost"] - parsed["fixed"]
        svv = fb - sb
        fbv = ap - fb
        sbv = ap - sb
        return {
            "task_id": tid,
            "status": "valid",
            "static_budget_cents": sb,
            "flex_budget_cents": fb,
            "actual_profit_cents": ap,
            "sales_volume_variance_cents": svv,
            "flexible_budget_variance_cents": fbv,
            "static_budget_variance_cents": sbv,
            "variance_sum_tie": sbv == svv + fbv,
        }

    def check_freight(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("orig", "dest", "lh_rev", "fuel_rev", "det_rev", "lh_cost", "fuel_cost", "det_cost")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        needed = []
        for k in allowed:
            if k not in d or d[k] is None:
                needed.append(k)
        if needed:
            return u.need(tid, needed)
        if not isinstance(d["orig"], str) or not isinstance(d["dest"], str):
            return u.inv(tid, "bad_str")
        o = u.str_id(d["orig"], 80)
        dst = u.str_id(d["dest"], 80)
        if o is None or dst is None:
            return u.inv(tid, "bad_str")
        rev_keys = ("lh_rev", "fuel_rev", "det_rev")
        cost_keys = ("lh_cost", "fuel_cost", "det_cost")
        revs = []
        costs = []
        for k in rev_keys:
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            n = u.int_in(raw, 0, 10 ** 15)
            if n is None:
                return u.inv(tid, "bad_int")
            revs.append(n)
        for k in cost_keys:
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            n = u.int_in(raw, 0, 10 ** 15)
            if n is None:
                return u.inv(tid, "bad_int")
            costs.append(n)
        total_revenue = revs[0] + revs[1] + revs[2]
        total_cost = costs[0] + costs[1] + costs[2]
        gm = total_revenue - total_cost
        bps = 0 if total_revenue == 0 else u.div_he(gm * 10000, total_revenue)
        return {
            "task_id": tid,
            "status": "valid",
            "lane": o + "-" + dst,
            "total_revenue_cents": total_revenue,
            "total_cost_cents": total_cost,
            "gross_margin_cents": gm,
            "gross_margin_bps": bps,
            "negative_margin_alert": gm < 0,
        }

    def check_funnel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("leads", "mql_bps", "sql_bps", "win_bps", "acv", "churn_bps", "exp_bps", "lag")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in allowed:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        p = {}
        for k in allowed:
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            if k == "leads":
                limit = 10 ** 9
            elif k == "acv":
                limit = 10 ** 12
            elif k == "lag":
                limit = 24
            else:
                limit = 10000
            n = u.int_in(raw, 0, limit)
            if n is None:
                return u.inv(tid, "bad_int")
            p[k] = n
        won_units = u.div_he(
            p["leads"] * p["mql_bps"] * p["sql_bps"] * p["win_bps"],
            10000 ** 3,
        )
        base_new = won_units * p["acv"]
        arr = 0
        t_new = 0
        t_exp = 0
        t_churn = 0
        t_bill = 0
        for month in range(24):
            add = base_new if month >= p["lag"] else 0
            exp = u.div_he(arr * p["exp_bps"], 10000)
            churn = u.div_he(arr * p["churn_bps"], 10000)
            arr = arr + add + exp - churn
            t_new = t_new + add
            t_exp = t_exp + exp
            t_churn = t_churn + churn
            t_bill = t_bill + u.div_he(arr, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "month_24_arr_cents": arr,
            "total_new_arr_cents": t_new,
            "total_expansion_cents": t_exp,
            "total_churn_cents": t_churn,
            "total_billings_cents": t_bill,
        }

    def check_grant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("bal", "pers", "fringe_bps", "indirect_bps", "start")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in allowed:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        p = {}
        for k in ("bal", "pers", "fringe_bps", "indirect_bps"):
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            if k == "bal":
                top = 10 ** 15
            elif k == "pers":
                top = 10 ** 12
            else:
                top = 10000
            n = u.int_in(raw, 0, top)
            if n is None:
                return u.inv(tid, "bad_int")
            p[k] = n
        if not isinstance(d["start"], str):
            return u.inv(tid, "bad_date")
        day = u.parse_date(d["start"])
        if day is None:
            return u.inv(tid, "bad_date")
        fr = u.div_he(p["pers"] * p["fringe_bps"], 10000)
        ind = u.div_he((p["pers"] + fr) * p["indirect_bps"], 10000)
        burn = p["pers"] + fr + ind
        if burn <= 0:
            return u.inv(tid, "zero_burn")
        if p["bal"] == 0:
            months = 0
        else:
            months = (p["bal"] + burn - 1) // burn
        offset = months - 1 if months > 0 else 0
        tm = day.year * 12 + (day.month - 1) + offset
        year = tm // 12
        month = tm % 12 + 1
        if year < 1 or year > 9999:
            return u.inv(tid, "date_overflow")
        return {
            "task_id": tid,
            "status": "valid",
            "monthly_burn_cents": burn,
            "exhaust_month": str(year).zfill(4) + "-" + str(month).zfill(2),
            "months_to_exhaust": months,
        }

    def check_hotel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("prop", "avail", "sold", "room_rev", "fb_rev", "other_rev", "rm_cost", "fb_cost", "oth_cost", "und_cost")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in allowed:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        if not isinstance(d["prop"], str):
            return u.inv(tid, "bad_str")
        name = u.str_id(d["prop"], 80)
        if name is None:
            return u.inv(tid, "bad_str")
        p = {}
        for k in ("avail", "sold", "room_rev", "fb_rev", "other_rev", "rm_cost", "fb_cost", "oth_cost", "und_cost"):
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_int")
            cap = 10 ** 9 if k in ("avail", "sold") else 10 ** 15
            n = u.int_in(raw, 0, cap)
            if n is None:
                return u.inv(tid, "bad_int")
            p[k] = n
        if p["avail"] <= 0:
            return u.inv(tid, "bad_int")
        if p["sold"] > p["avail"]:
            return u.inv(tid, "rooms_exceed_available")
        occ = u.div_he(p["sold"] * 10000, p["avail"])
        adr = 0 if p["sold"] == 0 else u.div_he(p["room_rev"], p["sold"])
        revpar = u.div_he(p["room_rev"], p["avail"])
        total = p["room_rev"] + p["fb_rev"] + p["other_rev"]
        trevpar = u.div_he(total, p["avail"])
        dept = p["room_rev"] - p["rm_cost"] + p["fb_rev"] - p["fb_cost"] + p["other_rev"] - p["oth_cost"]
        gop = total - p["rm_cost"] - p["fb_cost"] - p["oth_cost"] - p["und_cost"]
        goppar = u.div_he(gop, p["avail"])
        return {
            "task_id": tid,
            "status": "valid",
            "property": name,
            "occupancy_bps": occ,
            "adr_cents": adr,
            "revpar_cents": revpar,
            "trevpar_cents": trevpar,
            "goppar_cents": goppar,
            "total_revenue_cents": total,
            "dept_profit_cents": dept,
            "gop_cents": gop,
        }

    CHECK_FNS = {
        "fin-fpa-flex-budget-vol-var": check_flex,
        "fin-fpa-freight-lane-margin-qa": check_freight,
        "fin-fpa-funnel-bottomsup-arr-mod": check_funnel,
        "fin-fpa-grant-burn-exhaust-date": check_grant,
        "fin-fpa-hotel-revpar-adr-goppar": check_hotel,
    }
    return CHECK_FNS


def _init_b2():
    def chk_asc830(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("ap", "ar", "cash", "cogs", "debt", "eq", "hist", "ppe", "rev", "spot")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        v = {}
        for f in req:
            lo = 1 if f in ("hist", "spot") else 0
            hi = 100000 if f in ("hist", "spot") else 1000000000000
            x = u.int_in(d.get(f), lo, hi)
            if x is None:
                return u.inv(tid, "bad_type")
            v[f] = x
        a = u.div_he(v["cash"] * v["spot"], 10000) + u.div_he(v["ar"] * v["spot"], 10000) + u.div_he(v["ppe"] * v["hist"], 10000)
        l = u.div_he(v["ap"] * v["spot"], 10000) + u.div_he(v["debt"] * v["spot"], 10000)
        e = u.div_he(v["eq"] * v["hist"], 10000)
        inc = u.div_he(v["rev"] * v["spot"], 10000) - u.div_he(v["cogs"] * v["hist"], 10000)
        return {"task_id": tid, "status": "valid", "assets_tr": a, "liab_tr": l, "equity_tr": e, "income_tr": inc, "fx_plug": (a - l) - (e + inc)}

    def chk_aba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("acct", "bsb", "contra", "credit", "debit", "net", "txn")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        b = u.str_id(d.get("bsb"), 7)
        if b is None or len(b) != 7 or b[3] != "-" or not all("0" <= c <= "9" for c in b[:3] + b[4:]):
            return u.inv(tid, "bad_bsb")
        a = u.str_id(d.get("acct"), 8)
        if a is None or len(a) != 8 or not all("0" <= c <= "9" for c in a):
            return u.inv(tid, "bad_acct")
        t = u.int_in(d.get("txn"), 0, 99)
        dr = u.int_in(d.get("debit"), 0, 1000000000000)
        cr = u.int_in(d.get("credit"), 0, 1000000000000)
        co = u.int_in(d.get("contra"), 0, 1000000000000)
        ne = u.int_in(d.get("net"), -1000000000000, 1000000000000)
        if t is None or dr is None or cr is None or co is None or ne is None:
            return u.inv(tid, "bad_type")
        if t not in (13, 50, 53, 56, 57):
            return u.inv(tid, "bad_txn")
        if (t == 13 and co != cr) or (t != 13 and co != 0):
            return u.inv(tid, "bad_contra")
        if ne != cr - dr:
            return u.inv(tid, "bad_net")
        return {"task_id": tid, "status": "valid", "txn": t, "net_cents": ne, "contra_cents": co, "contra_ok": True}

    def chk_bacs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("acct", "amt", "contra", "eof1", "sort", "txn", "uhl1")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        s = u.str_id(d.get("sort"), 6)
        if s is None or len(s) != 6 or not all("0" <= c <= "9" for c in s):
            return u.inv(tid, "bad_sort")
        a = u.str_id(d.get("acct"), 8)
        if a is None or len(a) != 8 or not all("0" <= c <= "9" for c in a):
            return u.inv(tid, "bad_acct")
        t = u.int_in(d.get("txn"), 0, 99)
        am = u.int_in(d.get("amt"), 0, 1000000000000)
        co = u.int_in(d.get("contra"), 0, 1000000000000)
        uh = u.int_in(d.get("uhl1"), 0, 1000000000000)
        eo = u.int_in(d.get("eof1"), 0, 1000000000000)
        if t is None or am is None or co is None or uh is None or eo is None:
            return u.inv(tid, "bad_type")
        if t not in (17, 99):
            return u.inv(tid, "bad_txn")
        if (t == 99 and co != am) or (t == 17 and co != 0):
            return u.inv(tid, "bad_contra")
        if not (uh == eo == am):
            return u.inv(tid, "bad_total")
        return {"task_id": tid, "status": "valid", "txn": t, "amt_pence": am, "contra_pence": co, "total_pence": uh, "totals_tied": True}

    def chk_bai2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("amt", "cont", "expected", "net", "rec", "tcode")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        r = u.int_in(d.get("rec"), 0, 99)
        tc = u.int_in(d.get("tcode"), 0, 1000)
        am = u.int_in(d.get("amt"), -1000000000000, 1000000000000)
        ct = u.int_in(d.get("cont"), 0, 99)
        ne = u.int_in(d.get("net"), -1000000000000, 1000000000000)
        ex = u.int_in(d.get("expected"), -1000000000000, 1000000000000)
        if r is None or tc is None or am is None or ct is None or ne is None or ex is None:
            return u.inv(tid, "bad_type")
        if r not in (1, 2, 3, 16, 88, 49, 98, 99):
            return u.inv(tid, "bad_rec")
        if r in (1, 2, 3, 16):
            if tc not in (10, 45, 100, 400):
                return u.inv(tid, "bad_tcode")
        elif tc != 0:
            return u.inv(tid, "bad_tcode")
        if r == 88 and ct < 1:
            return u.inv(tid, "bad_cont")
        if r in (49, 98, 99) and ct != 0:
            return u.inv(tid, "bad_cont")
        if ne != ex:
            return u.inv(tid, "bad_control")
        return {"task_id": tid, "status": "valid", "rec": r, "type_code": tc, "amt": am, "cont": ct, "control_tied": True}

    def chk_atm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dep", "disp", "end", "open", "repl", "var")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        dp = u.int_in(d.get("dep"), 0, 1000000000000)
        ds = u.int_in(d.get("disp"), 0, 1000000000000)
        en = u.int_in(d.get("end"), 0, 1000000000000)
        op = u.int_in(d.get("open"), 0, 1000000000000)
        rp = u.int_in(d.get("repl"), 0, 1000000000000)
        vr = u.int_in(d.get("var"), -1000000000000, 1000000000000)
        if dp is None or ds is None or en is None or op is None or rp is None or vr is None:
            return u.inv(tid, "bad_type")
        cv = (op + rp) - (ds + dp) - en
        if cv != vr:
            return u.inv(tid, "unbalanced")
        return {"task_id": tid, "status": "valid", "computed_var": cv, "variance": vr, "balanced": True}

    CHECK_FNS = {
        "fin-gl-asc830-temporal-remeas": chk_asc830,
        "fin-gl-au-aba-becs-direct-entry": chk_aba,
        "fin-gl-bacs-uk-std18-contra": chk_bacs,
        "fin-gl-bai2-cash-position-parse": chk_bai2,
        "fin-gl-branch-atm-cit-recon": chk_atm,
    }
    return CHECK_FNS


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

    def chk_camt052(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("bank", "booked", "available")
        absent = [k for k in needed if k not in d or d[k] is None]
        if absent:
            return u.need(tid, sorted(absent))
        bank = d["bank"]
        if not isinstance(bank, str) or u.str_id(bank, 80) is None:
            return u.inv(tid, "invalid_input")
        vals = []
        for key in ("booked", "available"):
            txt = d[key]
            if not isinstance(txt, str) or not txt or len(txt) > 500:
                return u.inv(tid, "invalid_input")
            row = []
            for tok in txt.split(","):
                if not tok or len(tok) > 17:
                    return u.inv(tid, "invalid_input")
                neg = tok.startswith("-")
                body = tok[1:] if neg else tok
                if not body or not all("0" <= c <= "9" for c in body):
                    return u.inv(tid, "invalid_input")
                v = int(body) * (-1 if neg else 1)
                v = u.int_in(v, -1000000000000000, 1000000000000000)
                if v is None:
                    return u.inv(tid, "invalid_input")
                row.append(v)
            if not row or len(row) > 50:
                return u.inv(tid, "invalid_input")
            vals.append(row)
        if len(vals[0]) != len(vals[1]):
            return u.inv(tid, "invalid_input")
        bsum = sum(vals[0])
        asum = sum(vals[1])
        delta = bsum - asum
        return {"task_id": tid, "status": "valid", "booked_cents": bsum, "available_cents": asum, "float_cents": delta, "accounts": len(vals[0]), "tie": delta == bsum - asum}

    def chk_camt054(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("e2e", "uetr", "value_date", "credits", "debits")
        absent = [k for k in needed if k not in d or d[k] is None]
        if absent:
            return u.need(tid, sorted(absent))
        e1, e2 = d["e2e"], d["uetr"]
        if not isinstance(e1, str) or u.str_id(e1, 80) is None:
            return u.inv(tid, "invalid_input")
        if not isinstance(e2, str) or u.str_id(e2, 80) is None:
            return u.inv(tid, "invalid_input")
        if u.parse_date(d["value_date"]) is None:
            return u.inv(tid, "invalid_input")
        sums = []
        counts = []
        for key in ("credits", "debits"):
            txt = d[key]
            if not isinstance(txt, str) or not txt or len(txt) > 400:
                return u.inv(tid, "invalid_input")
            row = []
            for tok in txt.split(","):
                if not tok or len(tok) > 16 or not all("0" <= c <= "9" for c in tok):
                    return u.inv(tid, "invalid_input")
                v = u.int_in(int(tok), 0, 1000000000000000)
                if v is None:
                    return u.inv(tid, "invalid_input")
                row.append(v)
            if not row or len(row) > 50:
                return u.inv(tid, "invalid_input")
            sums.append(sum(row))
            counts.append(len(row))
        if "remit" in d and d["remit"] is not None:
            if not isinstance(d["remit"], str) or len(d["remit"]) > 200:
                return u.inv(tid, "invalid_input")
        cr, db = sums
        net = cr - db
        return {"task_id": tid, "status": "valid", "credits_cents": cr, "debits_cents": db, "net_cents": net, "items": counts[0] + counts[1], "uetr_ok": len(e2) >= 8, "tie": net == cr - db}

    def chk_cpa005(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("records",)
        absent = [k for k in needed if k not in d or d[k] is None]
        if absent:
            return u.need(tid, sorted(absent))
        recs = d["records"]
        if not isinstance(recs, str) or not recs or len(recs) > 2000:
            return u.inv(tid, "invalid_input")
        parts = recs.split("|")
        if len(parts) > 500:
            return u.inv(tid, "invalid_input")
        count = 0
        dsum = 0
        csum = 0
        trailer = None
        for pos, rec in enumerate(parts):
            fs = rec.split(",")
            kind = fs[0]
            if kind == "A":
                continue
            if kind in ("C", "D"):
                if len(fs) != 3:
                    return u.inv(tid, "invalid_input")
                if len(fs[1]) != 9 or not all("0" <= c <= "9" for c in fs[1]):
                    return u.inv(tid, "invalid_input")
                s = fs[2]
                if not s or len(s) > 16 or not all("0" <= c <= "9" for c in s):
                    return u.inv(tid, "invalid_input")
                v = u.int_in(int(s), 0, 1000000000000000)
                if v is None:
                    return u.inv(tid, "invalid_input")
                count += 1
                if kind == "C":
                    csum += v
                else:
                    dsum += v
            elif kind == "Z":
                if trailer is not None or pos != len(parts) - 1 or len(fs) != 4:
                    return u.inv(tid, "invalid_input")
                tv = []
                for s in fs[1:]:
                    if not s or len(s) > 16 or not all("0" <= c <= "9" for c in s):
                        return u.inv(tid, "invalid_input")
                    v = u.int_in(int(s), 0, 1000000000000000)
                    if v is None:
                        return u.inv(tid, "invalid_input")
                    tv.append(v)
                trailer = tuple(tv)
            else:
                return u.inv(tid, "invalid_input")
        if trailer is None or count == 0 or trailer != (count, dsum, csum):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "count": count, "debit_cents": dsum, "credit_cents": csum, "tie": True}

    def chk_kiting(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("transfers", "deposits")
        absent = [k for k in needed if k not in d or d[k] is None]
        if absent:
            return u.need(tid, sorted(absent))
        tr, de = d["transfers"], d["deposits"]
        if not isinstance(tr, str) or not isinstance(de, str) or not tr or not de or len(tr) > 2000 or len(de) > 2000:
            return u.inv(tid, "invalid_input")

        def okname(s):
            return isinstance(s, str) and 1 <= len(s) <= 20 and all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_" for c in s)

        nodes = set()
        out = {}
        indeg = {}
        edge_count = 0
        for tok in tr.split(";"):
            if tok.count(":") != 1:
                return u.inv(tid, "invalid_input")
            pair, amt_s = tok.split(":")
            if pair.count(">") != 1:
                return u.inv(tid, "invalid_input")
            src, dst = pair.split(">")
            if not okname(src) or not okname(dst):
                return u.inv(tid, "invalid_input")
            if not amt_s or len(amt_s) > 16 or not all("0" <= c <= "9" for c in amt_s):
                return u.inv(tid, "invalid_input")
            if u.int_in(int(amt_s), 0, 1000000000000000) is None:
                return u.inv(tid, "invalid_input")
            nodes.update((src, dst))
            out.setdefault(src, []).append(dst)
            indeg.setdefault(src, 0)
            indeg[dst] = indeg.get(dst, 0) + 1
            edge_count += 1
        dep_count = 0
        float_sum = 0
        for tok in de.split(";"):
            fs = tok.split(":")
            if len(fs) != 3:
                return u.inv(tid, "invalid_input")
            bank, amt_s, days_s = fs
            if not okname(bank):
                return u.inv(tid, "invalid_input")
            if not amt_s or len(amt_s) > 16 or not all("0" <= c <= "9" for c in amt_s):
                return u.inv(tid, "invalid_input")
            if not days_s or len(days_s) > 4 or not all("0" <= c <= "9" for c in days_s):
                return u.inv(tid, "invalid_input")
            amt = u.int_in(int(amt_s), 0, 1000000000000000)
            days = u.int_in(int(days_s), 0, 365)
            if amt is None or days is None:
                return u.inv(tid, "invalid_input")
            dep_count += 1
            if days > 0:
                float_sum += amt
        stack = [n for n in nodes if indeg.get(n, 0) == 0]
        done = 0
        while stack:
            n = stack.pop()
            done += 1
            for m in out.get(n, []):
                indeg[m] -= 1
                if indeg[m] == 0:
                    stack.append(m)
        has_cycle = done < len(nodes)
        return {"task_id": tid, "status": "valid", "edges": edge_count, "deposits": dep_count, "uncollected_cents": float_sum, "cycle": has_cycle, "kiting": has_cycle and float_sum > 0}

    def chk_x937(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("type25", "bundle70_count", "bundle70_cents", "cl90_count", "cl90_cents", "file99_count", "file99_cents")
        absent = [k for k in needed if k not in d or d[k] is None]
        if absent:
            return u.need(tid, sorted(absent))
        t25 = d["type25"]
        if not isinstance(t25, str) or not t25 or len(t25) > 400:
            return u.inv(tid, "invalid_input")
        vals = []
        for tok in t25.split(","):
            if not tok or len(tok) > 16 or not all("0" <= c <= "9" for c in tok):
                return u.inv(tid, "invalid_input")
            v = u.int_in(int(tok), 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            vals.append(v)
        if not vals or len(vals) > 200:
            return u.inv(tid, "invalid_input")
        n = len(vals)
        total = sum(vals)
        a = u.int_in(d["bundle70_count"], 0, 100000)
        b = u.int_in(d["bundle70_cents"], 0, 1000000000000000)
        c = u.int_in(d["cl90_count"], 0, 100000)
        e = u.int_in(d["cl90_cents"], 0, 1000000000000000)
        f = u.int_in(d["file99_count"], 0, 100000)
        g = u.int_in(d["file99_cents"], 0, 1000000000000000)
        if a is None or b is None or c is None or e is None or f is None or g is None:
            return u.inv(tid, "invalid_input")
        if (a, c, f) != (n, n, n) or (b, e, g) != (total, total, total):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "count": n, "cents": total, "tie": True}

    CHECK_FNS = {
        "fin-gl-camt052-intraday-float": chk_camt052,
        "fin-gl-camt054-intraday-notify": chk_camt054,
        "fin-gl-canadian-cpa005-eft": chk_cpa005,
        "fin-gl-check-kiting-float-scan": chk_kiting,
        "fin-gl-check21-x937-cashletter": chk_x937,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
