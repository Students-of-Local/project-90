#!/usr/bin/env python3
"""Deterministic renderer for fin-tres-13week-actual-variance."""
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
  "fin-tres-13week-actual-variance": "fin-tres-13week-actual-variance",
  "fin-tres-13week-direct-cashflow": "fin-tres-13week-direct-cashflow",
  "fin-tres-409a-opm-black-scholes": "fin-tres-409a-opm-black-scholes",
  "fin-tres-arm-rate-cap-shock-sim": "fin-tres-arm-rate-cap-shock-sim",
  "fin-tres-balloon-io-loan-sched": "fin-tres-balloon-io-loan-sched",
  "fin-tres-dcf-ufcf-ev-equity-br": "fin-tres-dcf-ufcf-ev-equity-br",
  "fin-tres-ecf-cash-sweep-prepay": "fin-tres-ecf-cash-sweep-prepay",
  "fin-tres-ecr-vs-mmf-sweep-yield": "fin-tres-ecr-vs-mmf-sweep-yield",
  "fin-tres-exit-liq-pref-waterfall": "fin-tres-exit-liq-pref-waterfall",
  "fin-tres-fx-hedge-ratio-collar": "fin-tres-fx-hedge-ratio-collar",
  "fin-tres-ma-accretion-dilution": "fin-tres-ma-accretion-dilution",
  "fin-tres-ma-nwc-peg-closing-adj": "fin-tres-ma-nwc-peg-closing-adj",
  "fin-tres-mirr-reinvest-compare": "fin-tres-mirr-reinvest-compare",
  "fin-tres-muni-sinking-fund-bond": "fin-tres-muni-sinking-fund-bond",
  "fin-tres-notional-pool-ic-int": "fin-tres-notional-pool-ic-int",
  "fin-tres-option-pool-shuffle": "fin-tres-option-pool-shuffle",
  "fin-tres-pe-american-clawback": "fin-tres-pe-american-clawback",
  "fin-tres-pe-european-waterfall": "fin-tres-pe-european-waterfall",
  "fin-tres-revolver-leverage-grid": "fin-tres-revolver-leverage-grid",
  "fin-tres-sba-7a-504-blend-loan": "fin-tres-sba-7a-504-blend-loan"
}
REQ_FIELDS = {
  "fin-tres-13week-actual-variance": [
    "forecast_cents",
    "actual_cents",
    "timing_cents"
  ],
  "fin-tres-13week-direct-cashflow": [
    "open",
    "recv",
    "disb",
    "rev"
  ],
  "fin-tres-409a-opm-black-scholes": [
    "eq",
    "liq",
    "ps",
    "cs",
    "dlom"
  ],
  "fin-tres-arm-rate-cap-shock-sim": [
    "principal",
    "index",
    "margin",
    "start",
    "init_cap",
    "per_cap",
    "life_cap",
    "floor",
    "months",
    "scen"
  ],
  "fin-tres-balloon-io-loan-sched": [
    "principal",
    "rate",
    "io",
    "amort",
    "balloon"
  ],
  "fin-tres-dcf-ufcf-ev-equity-br": [
    "ufcfs",
    "wacc_bps",
    "tgr_bps",
    "exit_x100",
    "net_debt",
    "shares",
    "midyear"
  ],
  "fin-tres-ecf-cash-sweep-prepay": [
    "ebitda",
    "capex",
    "wc_delta",
    "cash_tax",
    "cash_int",
    "vol_prepay",
    "term_loan",
    "tot_debt"
  ],
  "fin-tres-ecr-vs-mmf-sweep-yield": [
    "bal",
    "days",
    "ecr_bps",
    "res_bps",
    "fees",
    "mmf_bps",
    "sweep_bps"
  ],
  "fin-tres-exit-liq-pref-waterfall": [
    "x",
    "si",
    "ss",
    "sm",
    "sc",
    "ai",
    "ash",
    "am",
    "ac",
    "bi",
    "bsh",
    "bm",
    "bc",
    "cs"
  ],
  "fin-tres-fx-hedge-ratio-collar": [
    "ccy",
    "qtr",
    "fc",
    "fwds",
    "collars",
    "lo_bps",
    "hi_bps"
  ],
  "fin-tres-ma-accretion-dilution": [
    "as_of",
    "acq_ni",
    "tgt_ni",
    "acq_sh",
    "cash",
    "stock",
    "debt",
    "price",
    "c_rate",
    "d_rate",
    "da",
    "tax",
    "syn"
  ],
  "fin-tres-ma-nwc-peg-closing-adj": [
    "as_of",
    "ca",
    "cash",
    "cl",
    "st_debt",
    "txn",
    "peg",
    "base"
  ],
  "fin-tres-mirr-reinvest-compare": [
    "as_of",
    "out",
    "cf1",
    "cf2",
    "cf3",
    "fr",
    "rr"
  ],
  "fin-tres-muni-sinking-fund-bond": [
    "as_of",
    "total",
    "serial",
    "coupon",
    "ser_yrs",
    "term_yrs"
  ],
  "fin-tres-notional-pool-ic-int": [
    "as_of",
    "b1",
    "b2",
    "b3",
    "pc",
    "pd",
    "ic",
    "id"
  ],
  "fin-tres-option-pool-shuffle": [
    "pre",
    "inv",
    "sh",
    "bps"
  ],
  "fin-tres-pe-american-clawback": [
    "cap",
    "gain",
    "loss",
    "esc_bps"
  ],
  "fin-tres-pe-european-waterfall": [
    "cap",
    "dist",
    "yrs",
    "pref_bps"
  ],
  "fin-tres-revolver-leverage-grid": [
    "ebitda",
    "debt",
    "drawn",
    "undrawn",
    "lc",
    "sofr_bps",
    "days"
  ],
  "fin-tres-sba-7a-504-blend-loan": [
    "cost",
    "noi",
    "bank_bps",
    "cdc_bps",
    "bank_n",
    "cdc_n",
    "g_bps",
    "s_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-tres-13week-actual-variance": [
    "actual_cents",
    "forecast_cents",
    "timing_cents"
  ],
  "fin-tres-13week-direct-cashflow": [
    "disb",
    "open",
    "recv",
    "rev"
  ],
  "fin-tres-409a-opm-black-scholes": [
    "cs",
    "dlom",
    "eq",
    "liq",
    "ps"
  ],
  "fin-tres-arm-rate-cap-shock-sim": [
    "floor",
    "index",
    "init_cap",
    "life_cap",
    "margin",
    "months",
    "per_cap",
    "principal",
    "scen",
    "start"
  ],
  "fin-tres-balloon-io-loan-sched": [
    "amort",
    "balloon",
    "io",
    "principal",
    "rate"
  ],
  "fin-tres-dcf-ufcf-ev-equity-br": [
    "exit_x100",
    "midyear",
    "net_debt",
    "shares",
    "tgr_bps",
    "ufcfs",
    "wacc_bps"
  ],
  "fin-tres-ecf-cash-sweep-prepay": [
    "capex",
    "cash_int",
    "cash_tax",
    "ebitda",
    "term_loan",
    "tot_debt",
    "vol_prepay",
    "wc_delta"
  ],
  "fin-tres-ecr-vs-mmf-sweep-yield": [
    "bal",
    "days",
    "ecr_bps",
    "fees",
    "mmf_bps",
    "res_bps",
    "sweep_bps"
  ],
  "fin-tres-exit-liq-pref-waterfall": [
    "ac",
    "ai",
    "am",
    "ash",
    "bc",
    "bi",
    "bm",
    "bsh",
    "cs",
    "sc",
    "si",
    "sm",
    "ss",
    "x"
  ],
  "fin-tres-fx-hedge-ratio-collar": [
    "ccy",
    "collars",
    "fc",
    "fwds",
    "hi_bps",
    "lo_bps",
    "qtr"
  ],
  "fin-tres-ma-accretion-dilution": [
    "acq_ni",
    "acq_sh",
    "as_of",
    "c_rate",
    "cash",
    "d_rate",
    "da",
    "debt",
    "price",
    "stock",
    "syn",
    "tax",
    "tgt_ni"
  ],
  "fin-tres-ma-nwc-peg-closing-adj": [
    "as_of",
    "base",
    "ca",
    "cash",
    "cl",
    "peg",
    "st_debt",
    "txn"
  ],
  "fin-tres-mirr-reinvest-compare": [
    "as_of",
    "cf1",
    "cf2",
    "cf3",
    "fr",
    "out",
    "rr"
  ],
  "fin-tres-muni-sinking-fund-bond": [
    "as_of",
    "coupon",
    "ser_yrs",
    "serial",
    "term_yrs",
    "total"
  ],
  "fin-tres-notional-pool-ic-int": [
    "as_of",
    "b1",
    "b2",
    "b3",
    "ic",
    "id",
    "pc",
    "pd"
  ],
  "fin-tres-option-pool-shuffle": [
    "bps",
    "inv",
    "pre",
    "sh"
  ],
  "fin-tres-pe-american-clawback": [
    "cap",
    "esc_bps",
    "gain",
    "loss"
  ],
  "fin-tres-pe-european-waterfall": [
    "cap",
    "dist",
    "pref_bps",
    "yrs"
  ],
  "fin-tres-revolver-leverage-grid": [
    "days",
    "debt",
    "drawn",
    "ebitda",
    "lc",
    "sofr_bps",
    "undrawn"
  ],
  "fin-tres-sba-7a-504-blend-loan": [
    "bank_bps",
    "bank_n",
    "cdc_bps",
    "cdc_n",
    "cost",
    "g_bps",
    "noi",
    "s_bps"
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
        miss = [k for k in req if k != jf and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_t1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("forecast_cents", "actual_cents", "timing_cents")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        b = u.int_in(d["forecast_cents"], 0, 10**15)
        a = u.int_in(d["actual_cents"], 0, 10**15)
        t = u.int_in(d["timing_cents"], -10**15, 10**15)
        if b is None or a is None or t is None:
            return u.inv(tid, "bad_input")
        var = a - b
        perm = var - t
        return {"task_id": tid, "status": "valid", "forecast_cents": b, "actual_cents": a,
                "variance_cents": var, "timing_cents": t, "permanent_cents": perm,
                "reconciles": (b + t + perm) == a}

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("open", "recv", "disb", "rev")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        o = u.int_in(d["open"], 0, 10**15)
        if o is None:
            return u.inv(tid, "bad_input")
        vals = {}
        for key, lo in (("recv", 0), ("disb", 0), ("rev", -10**12)):
            v = d[key]
            if not isinstance(v, list) or len(v) != 13:
                return u.inv(tid, "bad_input")
            out = []
            for el in v:
                x = u.int_in(el, lo, 10**12)
                if x is None:
                    return u.inv(tid, "bad_input")
                out.append(x)
            vals[key] = out
        r = vals["recv"]
        p = vals["disb"]
        v = vals["rev"]
        bal = o
        weekly = []
        for i in range(13):
            bal = bal + r[i] - p[i] + v[i]
            weekly.append(bal)
        return {"task_id": tid, "status": "valid", "opening_cash_cents": o,
                "total_receipts_cents": sum(r), "total_disbursements_cents": sum(p),
                "total_revolver_cents": sum(v), "ending_cash_cents": bal,
                "min_ending_cents": min(weekly), "weekly_ending_cents": weekly}

    def fn_render_t3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("eq", "liq", "ps", "cs", "dlom")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        eq = u.int_in(d["eq"], 0, 10**18)
        liq = u.int_in(d["liq"], 0, 10**18)
        ps = u.int_in(d["ps"], 1, 10**12)
        cs = u.int_in(d["cs"], 1, 10**12)
        dlom = u.int_in(d["dlom"], 0, 10000)
        if eq is None or liq is None or ps is None or cs is None or dlom is None:
            return u.inv(tid, "bad_input")
        pref_value = eq if eq < liq else liq
        common_value = eq - pref_value
        pref_price = u.div_he(pref_value, ps)
        common_price = u.div_he(common_value, cs)
        adjusted = u.div_he(common_price * (10000 - dlom), 10000)
        return {"task_id": tid, "status": "valid", "pref_price_cents": pref_price,
                "common_price_cents": common_price, "dlom_adjusted_common_cents": adjusted,
                "pref_value_cents": pref_value, "common_value_cents": common_value,
                "breakpoint_cents": liq}

    def fn_render_t4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("principal", "index", "margin", "start", "init_cap", "per_cap", "life_cap", "floor", "months", "scen")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        principal = u.int_in(d["principal"], 1, 10**18)
        index = u.int_in(d["index"], 0, 20000)
        margin = u.int_in(d["margin"], 0, 10000)
        start = u.int_in(d["start"], 0, 20000)
        init_cap = u.int_in(d["init_cap"], 0, 20000)
        per_cap = u.int_in(d["per_cap"], 0, 20000)
        life_cap = u.int_in(d["life_cap"], 0, 20000)
        floor = u.int_in(d["floor"], 0, 20000)
        months = u.int_in(d["months"], 1, 480)
        sc = d["scen"]
        if (principal is None or index is None or margin is None or start is None or
                init_cap is None or per_cap is None or life_cap is None or floor is None or
                months is None or not isinstance(sc, list) or not (1 <= len(sc) <= 20)):
            return u.inv(tid, "bad_input")
        scen = []
        for el in sc:
            z = u.int_in(el, 0, 20000)
            if z is None:
                return u.inv(tid, "bad_input")
            scen.append(z)
        prev = start
        life_limit = start + life_cap
        rates = []
        for j in range(len(scen)):
            target = scen[j] + margin
            cap = init_cap if j == 0 else per_cap
            r = target
            if r > prev + cap:
                r = prev + cap
            if r > life_limit:
                r = life_limit
            if r < floor:
                r = floor
            rates.append(r)
            prev = r
        final_rate = rates[-1]
        b = final_rate
        n = months
        if b == 0:
            payment = u.div_he(principal, n)
        else:
            hi = pow(120000 + b, n)
            lo = pow(120000, n)
            payment = u.div_he(principal * b * hi, 120000 * (hi - lo))
        interest = u.div_he(principal * b, 120000)
        return {"task_id": tid, "status": "valid", "reset_rates_bps": rates,
                "final_rate_bps": final_rate, "payment_cents": payment,
                "first_interest_cents": interest,
                "first_principal_cents": payment - interest}

    def fn_render_t5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("principal", "rate", "io", "amort", "balloon")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        p = u.int_in(d["principal"], 1, 10**18)
        rate = u.int_in(d["rate"], 0, 20000)
        io = u.int_in(d["io"], 0, 480)
        amort = u.int_in(d["amort"], 1, 480)
        balloon = u.int_in(d["balloon"], 0, 960)
        if p is None or rate is None or io is None or amort is None or balloon is None:
            return u.inv(tid, "bad_input")
        if balloon < io or balloon > io + amort:
            return u.inv(tid, "bad_input")
        io_pay = u.div_he(p * rate, 120000)
        if rate == 0:
            amort_pay = u.div_he(p, amort)
        else:
            up = pow(120000 + rate, amort)
            dn = pow(120000, amort)
            amort_pay = u.div_he(p * rate * up, 120000 * (up - dn))
        k = balloon - io
        if rate == 0:
            bal = u.div_he(p * (amort - k), amort)
        else:
            up = pow(120000 + rate, amort)
            dn = pow(120000, amort)
            rem_num = up - pow(120000 + rate, k) * pow(120000, amort - k)
            bal = u.div_he(p * rem_num, up - dn)
        total = io_pay * io + amort_pay * k + bal
        return {"task_id": tid, "status": "valid", "io_payment_cents": io_pay,
                "amort_payment_cents": amort_pay, "amort_payments_made": k,
                "balloon_balance_cents": bal, "total_paid_cents": total,
                "final_balance_cents": 0}

    RENDER_FNS = {
        "fin-tres-13week-actual-variance": fn_render_t1,
        "fin-tres-13week-direct-cashflow": fn_render_t2,
        "fin-tres-409a-opm-black-scholes": fn_render_t3,
        "fin-tres-arm-rate-cap-shock-sim": fn_render_t4,
        "fin-tres-balloon-io-loan-sched": fn_render_t5,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_dcf(tid, d, u):
        from fractions import Fraction
        f = d.get("ufcfs")
        if type(f) is not list or len(f) != 5 or any(u.int_in(v, -10**12, 10**12) is None for v in f):
            return u.inv(tid, "bad_ufcfs")
        w = u.int_in(d.get("wacc_bps"), 1, 10000)
        if w is None:
            return u.inv(tid, "bad_wacc")
        t = u.int_in(d.get("tgr_bps"), -500, 3000)
        if t is None:
            return u.inv(tid, "bad_tgr")
        xm = u.int_in(d.get("exit_x100"), 0, 5000)
        if xm is None:
            return u.inv(tid, "bad_exit_x")
        nd = u.int_in(d.get("net_debt"), -10**12, 10**12)
        if nd is None:
            return u.inv(tid, "bad_net_debt")
        sh = u.int_in(d.get("shares"), 1, 10**9)
        if sh is None:
            return u.inv(tid, "bad_shares")
        my = u.int_in(d.get("midyear"), 0, 1)
        if my is None:
            return u.inv(tid, "bad_midyear")
        if xm == 0 and w <= t:
            return u.inv(tid, "bad_term")
        rate = Fraction(10000 + w, 10000)
        dfs = []
        if my:
            df = Fraction(1, 1) / (1 + Fraction(w, 20000))
            for _ in range(5):
                dfs.append(df)
                df = df / rate
        else:
            df = Fraction(1, 1)
            for _ in range(5):
                df = df / rate
                dfs.append(df)
        pv = sum((Fraction(f[i]) * dfs[i] for i in range(5)), Fraction(0))
        if xm > 0:
            tv = Fraction(f[4] * xm, 100)
        else:
            g = Fraction(t, 10000)
            tv = Fraction(f[4]) * (1 + g) / (rate - 1 - g)
        pvtv = tv * dfs[4]
        rnd = lambda q: u.div_he(q.numerator, q.denominator)
        pvu = rnd(pv)
        pvt = rnd(pvtv)
        ev = pvu + pvt
        eq = ev - nd
        ps = u.div_he(eq, sh)
        return {"task_id": tid, "status": "valid", "pv_ufcf_cents": pvu, "pv_tv_cents": pvt,
                "ev_cents": ev, "equity_cents": eq, "per_share_cents": ps}

    def fn_render_ecf(tid, d, u):
        eb = u.int_in(d.get("ebitda"), 1, 10**12)
        if eb is None:
            return u.inv(tid, "bad_ebitda")
        cx = u.int_in(d.get("capex"), 0, 10**12)
        if cx is None:
            return u.inv(tid, "bad_capex")
        wc = u.int_in(d.get("wc_delta"), -10**12, 10**12)
        if wc is None:
            return u.inv(tid, "bad_wc_delta")
        tx = u.int_in(d.get("cash_tax"), 0, 10**12)
        if tx is None:
            return u.inv(tid, "bad_cash_tax")
        it = u.int_in(d.get("cash_int"), 0, 10**12)
        if it is None:
            return u.inv(tid, "bad_cash_int")
        vp = u.int_in(d.get("vol_prepay"), 0, 10**12)
        if vp is None:
            return u.inv(tid, "bad_vol_prepay")
        tl = u.int_in(d.get("term_loan"), 0, 10**12)
        if tl is None:
            return u.inv(tid, "bad_term_loan")
        td = u.int_in(d.get("tot_debt"), 0, 10**12)
        if td is None:
            return u.inv(tid, "bad_tot_debt")
        ecf = eb - cx - wc - tx - it
        avail = ecf - vp
        lev = u.div_he(td * 10000, eb)
        pct = 50 if lev >= 40000 else (25 if lev >= 30000 else 0)
        sweep = u.div_he(max(0, avail) * pct, 100) if pct else 0
        pay = min(sweep, tl)
        return {"task_id": tid, "status": "valid", "ecf_cents": ecf, "avail_after_vol_cents": avail,
                "leverage_bps": lev, "sweep_pct": pct, "sweep_cents": sweep,
                "paydown_cents": pay, "ending_loan_cents": tl - pay}

    def fn_render_ecr(tid, d, u):
        from fractions import Fraction
        bal = u.int_in(d.get("bal"), 0, 10**12)
        if bal is None:
            return u.inv(tid, "bad_bal")
        days = u.int_in(d.get("days"), 1, 366)
        if days is None:
            return u.inv(tid, "bad_days")
        ecr = u.int_in(d.get("ecr_bps"), 0, 10000)
        if ecr is None:
            return u.inv(tid, "bad_ecr")
        res = u.int_in(d.get("res_bps"), 0, 10000)
        if res is None:
            return u.inv(tid, "bad_res")
        fees = u.int_in(d.get("fees"), 0, 10**12)
        if fees is None:
            return u.inv(tid, "bad_fees")
        mmf = u.int_in(d.get("mmf_bps"), 0, 10000)
        if mmf is None:
            return u.inv(tid, "bad_mmf")
        sw = u.int_in(d.get("sweep_bps"), 0, 10000)
        if sw is None:
            return u.inv(tid, "bad_sweep")
        yr = Fraction(days, 365)
        ecr_q = Fraction(bal) * Fraction(ecr, 10000) * yr
        ecr_c = u.div_he(ecr_q.numerator, ecr_q.denominator)
        off = min(fees, ecr_c)
        inv_q = Fraction(bal) * Fraction(10000 - res, 10000)
        inv_c = u.div_he(inv_q.numerator, inv_q.denominator)
        gross = inv_q * Fraction(mmf, 10000) * yr
        sfee = inv_q * Fraction(sw, 10000) * yr
        net_q = gross - sfee
        net_c = u.div_he(net_q.numerator, net_q.denominator)
        adv = net_c - off
        return {"task_id": tid, "status": "valid", "ecr_credit_cents": ecr_c, "ecr_offset_cents": off,
                "net_bank_cost_cents": fees - off, "mmf_investable_cents": inv_c,
                "mmf_net_yield_cents": net_c, "mmf_advantage_cents": adv, "mmf_better": 1 if adv > 0 else 0}

    def fn_render_liq(tid, d, u):
        from fractions import Fraction as F
        x = u.int_in(d.get("x"), 0, 10**12)
        if x is None:
            return u.inv(tid, "bad_x")
        inv = {}
        sh = {}
        mult = {}
        cap = {}
        for k, ik, sk, mk, ck in (("seed", "si", "ss", "sm", "sc"), ("a", "ai", "ash", "am", "ac"),
                                  ("b", "bi", "bsh", "bm", "bc")):
            iv = u.int_in(d.get(ik), 0, 10**12)
            if iv is None:
                return u.inv(tid, "bad_" + ik)
            sv = u.int_in(d.get(sk), 0, 10**9)
            if sv is None:
                return u.inv(tid, "bad_" + sk)
            mv = u.int_in(d.get(mk), 0, 1000)
            if mv is None or mv not in (100, 200):
                return u.inv(tid, "bad_" + mk)
            cv = u.int_in(d.get(ck), 0, 1000)
            if cv is None:
                return u.inv(tid, "bad_" + ck)
            inv[k], sh[k], mult[k], cap[k] = iv, sv, mv, cv
        cs = u.int_in(d.get("cs"), 0, 10**9)
        if cs is None:
            return u.inv(tid, "bad_cs")
        sh["common"] = cs
        total_sh = cs + sh["seed"] + sh["a"] + sh["b"]
        if total_sh <= 0:
            return u.inv(tid, "bad_shares")
        pay = {"common": F(0), "seed": F(0), "a": F(0), "b": F(0)}
        rem = F(x)
        caps = {"common": None}
        def _wf(ch):
            py, rm, cp = {"common": F(0), "seed": F(0), "a": F(0), "b": F(0)}, F(x), {"common": None, "seed": None, "a": None, "b": None}
            for c in ("b", "a", "seed"):
                if ch[c]:
                    ca = F(inv[c] * cap[c], 100) if cap[c] > 0 else None
                    am = min(F(inv[c] * mult[c], 100), ca) if ca is not None else F(inv[c] * mult[c], 100)
                    pd = min(am, rm); py[c] += pd; rm -= pd; cp[c] = max(F(0), ca - pd) if ca is not None else None
            ac = [c for c in ("common", "seed", "a", "b") if sh[c] > 0]
            for _ in range(32):
                ts = sum(sh[c] for c in ac)
                if rm <= 0 or ts <= 0: break
                sp, nx, ct = F(0), [], False
                for c in ac:
                    tv, cb = rm * F(sh[c], ts), cp[c]
                    if cb is not None and tv >= cb: py[c] += cb; sp += cb; cp[c] = F(0); ct = True
                    else: py[c] += tv; sp += tv; cp[c] = (cb - tv) if cb is not None else None; nx.append(c)
                rm -= sp
                if not ct: break
                ac = [c for c in nx if sh[c] > 0]
            if rm > 0: py["common"] += rm
            return py
        parts = {c: (inv[c] > 0) for c in ("b", "a", "seed")}
        for _ in range(4):
            cur, chg = _wf(parts), False
            for c in ("b", "a", "seed"):
                if parts[c] and cap[c] > 0 and _wf({**parts, c: False})[c] > cur[c]:
                    parts[c] = False; chg = True; break
            if not chg: break
        for k in ("b", "a", "seed"):
            pref = F(inv[k] * mult[k], 100)
            part = parts[k]
            if part:
                amt = pref
                if cap[k] > 0:
                    ca = F(inv[k] * cap[k], 100)
                    if amt > ca:
                        amt = ca
                paid = amt if amt <= rem else rem
                pay[k] += paid
                rem -= paid
                caps[k] = (F(inv[k] * cap[k], 100) - paid) if cap[k] > 0 else None
                if caps[k] is not None and caps[k] < 0:
                    caps[k] = F(0)
            else:
                caps[k] = None
        active = [k for k in ("common", "seed", "a", "b") if sh[k] > 0]
        funds = rem
        rounds = 0
        while funds > 0 and rounds < 32:
            rounds += 1
            tsh = sum(sh[k] for k in active)
            if tsh <= 0:
                break
            tent = {k: funds * F(sh[k], tsh) for k in active}
            spent = F(0)
            nxt = []
            cut = False
            for k in active:
                tv = tent[k]
                cb = caps.get(k)
                if cb is not None and tv >= cb:
                    pay[k] += cb
                    spent += cb
                    caps[k] = F(0)
                    cut = True
                else:
                    pay[k] += tv
                    spent += tv
                    if cb is not None:
                        caps[k] = cb - tv
                    nxt.append(k)
            funds -= spent
            if not cut:
                break
            active = [k for k in nxt if sh[k] > 0]
        if funds > 0:
            pay["common"] += funds
        order = ("common", "seed", "a", "b")
        fl = {}
        rms = {}
        for k in order:
            v = pay[k]
            fq = v.numerator // v.denominator
            fl[k] = fq
            rms[k] = v - fq
        deficit = x - sum(fl.values())
        ranked = sorted(order, key=lambda k: (-rms[k], order.index(k)))
        for k in ranked[:deficit]:
            fl[k] += 1
        tot = sum(fl.values())
        return {"task_id": tid, "status": "valid", "seed_cents": fl["seed"], "a_cents": fl["a"],
                "b_cents": fl["b"], "common_cents": fl["common"], "sum_cents": tot,
                "seed_participates": 1 if parts["seed"] else 0,
                "a_participates": 1 if parts["a"] else 0,
                "b_participates": 1 if parts["b"] else 0}

    def fn_render_fx(tid, d, u):
        from fractions import Fraction
        ccy = u.str_id(d.get("ccy"), 8)
        if ccy is None:
            return u.inv(tid, "bad_ccy")
        qtr = u.int_in(d.get("qtr"), 1, 4)
        if qtr is None:
            return u.inv(tid, "bad_qtr")
        fc = u.int_in(d.get("fc"), 1, 10**12)
        if fc is None:
            return u.inv(tid, "bad_fc")
        fw = d.get("fwds")
        co = d.get("collars")
        if type(fw) is not list or len(fw) > 20 or any(u.int_in(v, 0, 10**12) is None for v in fw):
            return u.inv(tid, "bad_fwds")
        if type(co) is not list or len(co) > 20 or any(u.int_in(v, 0, 10**12) is None for v in co):
            return u.inv(tid, "bad_collars")
        lo = u.int_in(d.get("lo_bps"), 0, 20000)
        if lo is None:
            return u.inv(tid, "bad_lo")
        hi = u.int_in(d.get("hi_bps"), 0, 20000)
        if hi is None or hi < lo:
            return u.inv(tid, "bad_hi")
        hedged = sum(fw) + sum(co)
        ratio = u.div_he(hedged * 10000, fc)
        return {"task_id": tid, "status": "valid", "ccy": ccy, "quarter": qtr,
                "forecast_cents": fc, "hedged_cents": hedged, "hedge_ratio_bps": ratio,
                "in_band": 1 if lo <= ratio <= hi else 0,
                "excess_bps": max(0, ratio - hi), "shortfall_bps": max(0, lo - ratio)}

    RENDER_FNS = {
        "fin-tres-dcf-ufcf-ev-equity-br": fn_render_dcf,
        "fin-tres-ecf-cash-sweep-prepay": fn_render_ecf,
        "fin-tres-ecr-vs-mmf-sweep-yield": fn_render_ecr,
        "fin-tres-exit-liq-pref-waterfall": fn_render_liq,
        "fin-tres-fx-hedge-ratio-collar": fn_render_fx,
    }
    return RENDER_FNS


def _init_b2():
    def render_ma_acc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        ks = ("as_of", "acq_ni", "tgt_ni", "acq_sh", "cash", "stock", "debt", "price", "c_rate", "d_rate", "da", "tax", "syn")
        miss = [k for k in ks if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        spec = (("acq_ni", 0, 10**15), ("tgt_ni", -10**15, 10**15), ("acq_sh", 1, 10**15), ("cash", 0, 10**15), ("stock", 0, 10**15), ("debt", 0, 10**15), ("price", 1, 10**12), ("c_rate", 0, 10000), ("d_rate", 0, 10000), ("da", 0, 10**15), ("tax", 0, 10000), ("syn", -10**15, 10**15))
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        ns = u.div_he(v["stock"], v["price"])
        pre = v["syn"] - u.div_he(v["cash"] * v["c_rate"], 10000) - u.div_he(v["debt"] * v["d_rate"], 10000) - v["da"]
        pni = v["acq_ni"] + v["tgt_ni"] + u.div_he(pre * (10000 - v["tax"]), 10000)
        eps = u.div_he(pni, v["acq_sh"] + ns)
        base = u.div_he(v["acq_ni"], v["acq_sh"])
        acc = 0 if base == 0 else u.div_he((eps - base) * 10000, base)
        return {"task_id": tid, "status": "valid", "proforma_net_income": pni, "new_shares": ns, "proforma_eps": eps, "accretion_bp": acc}

    def render_nwc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        ks = ("as_of", "ca", "cash", "cl", "st_debt", "txn", "peg", "base")
        miss = [k for k in ks if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        spec = (("ca", -10**15, 10**15), ("cash", -10**15, 10**15), ("cl", -10**15, 10**15), ("st_debt", -10**15, 10**15), ("txn", -10**15, 10**15), ("peg", -10**15, 10**15), ("base", 0, 10**15))
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        closing = v["ca"] - v["cash"] - v["cl"] + v["st_debt"] + v["txn"]
        true_up = closing - v["peg"]
        return {"task_id": tid, "status": "valid", "closing_nwc": closing, "true_up": true_up, "adjusted_price": v["base"] + true_up}

    def render_mirr(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        ks = ("as_of", "out", "cf1", "cf2", "cf3", "fr", "rr")
        miss = [k for k in ks if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        spec = (("out", 0, 10**15), ("cf1", -10**15, 10**15), ("cf2", -10**15, 10**15), ("cf3", -10**15, 10**15), ("fr", 0, 10000), ("rr", 0, 10000))
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        pv = 0
        fv = 0
        for t, cf in enumerate((-v["out"], v["cf1"], v["cf2"], v["cf3"])):
            if cf < 0:
                x = -cf
                for _ in range(t): x = u.div_he(x * 10000, 10000 + v["fr"])
                pv += x
            elif cf > 0:
                x = cf
                for _ in range(3 - t): x = u.div_he(x * (10000 + v["rr"]), 10000)
                fv += x
        if pv <= 0 or fv <= 0: return u.inv(tid, "bad_input")
        rhs = fv * (10000 ** 3)
        lo, hi = 0, 10000
        while hi ** 3 * pv < rhs: hi *= 2
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if mid ** 3 * pv <= rhs: lo = mid
            else: hi = mid - 1
        y = lo
        c = ((2 * y + 1) ** 3) * pv
        r = 8 * rhs
        if c < r or (c == r and y % 2 == 1): y += 1
        return {"task_id": tid, "status": "valid", "pv_negatives": pv, "fv_positives": fv, "mirr_bp": y - 10000}

    def render_muni(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        ks = ("as_of", "total", "serial", "coupon", "ser_yrs", "term_yrs")
        miss = [k for k in ks if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        spec = (("total", 1, 10**15), ("serial", 0, 10**15), ("coupon", 0, 10000), ("ser_yrs", 1, 1000), ("term_yrs", 1, 1000))
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        if v["serial"] > v["total"]: return u.inv(tid, "bad_input")
        ser = u.div_he(v["serial"], v["ser_yrs"])
        sink = u.div_he(v["total"] - v["serial"], v["term_yrs"])
        n = max(v["ser_yrs"], v["term_yrs"])
        if v["coupon"] == 0:
            lvl = u.div_he(v["total"], n)
        else:
            q = 10000 + v["coupon"]
            qn = q ** n
            lvl = u.div_he(v["total"] * v["coupon"] * qn, 10000 * (qn - 10000 ** n))
        return {"task_id": tid, "status": "valid", "serial_annual": ser, "sinker_annual": sink, "level_ds": lvl}

    def render_pool(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        ks = ("as_of", "b1", "b2", "b3", "pc", "pd", "ic", "id")
        miss = [k for k in ks if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        spec = (("b1", -10**15, 10**15), ("b2", -10**15, 10**15), ("b3", -10**15, 10**15), ("pc", 0, 10000), ("pd", 0, 10000), ("ic", 0, 10000), ("id", 0, 10000))
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[k] = x
        allocs = []
        for b in (v["b1"], v["b2"], v["b3"]):
            if b > 0: allocs.append(u.div_he(b * v["ic"], 10000))
            elif b < 0: allocs.append(-u.div_he((-b) * v["id"], 10000))
            else: allocs.append(0)
        net = v["b1"] + v["b2"] + v["b3"]
        bank = u.div_he(net * v["pc"], 10000) if net > 0 else (-u.div_he((-net) * v["pd"], 10000) if net < 0 else 0)
        net_ic = allocs[0] + allocs[1] + allocs[2]
        return {"task_id": tid, "status": "valid", "alloc_1": allocs[0], "alloc_2": allocs[1], "alloc_3": allocs[2], "bank_net": bank, "treasury_residual": bank - net_ic}

    RENDER_FNS = {
        "fin-tres-ma-accretion-dilution": render_ma_acc,
        "fin-tres-ma-nwc-peg-closing-adj": render_nwc,
        "fin-tres-mirr-reinvest-compare": render_mirr,
        "fin-tres-muni-sinking-fund-bond": render_muni,
        "fin-tres-notional-pool-ic-int": render_pool,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_postmoney(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("pre", "inv", "sh", "bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pre = u.int_in(d["pre"], 1, 10**15)
        inv = u.int_in(d["inv"], 1, 10**15)
        sh = u.int_in(d["sh"], 1, 10**15)
        bps = u.int_in(d["bps"], 0, 9999)
        if pre is None or inv is None or sh is None or bps is None:
            return u.inv(tid, "bad_input")
        den = 10000 * pre - bps * (pre + inv)
        if den <= 0:
            return u.inv(tid, "bad_input")
        pool = u.div_he(bps * (pre + inv) * sh, den)
        base = sh + pool
        price = u.div_he(pre * 1000000, base)
        if price <= 0:
            return u.inv(tid, "bad_input")
        new_sh = u.div_he(inv * base, pre)
        total = base + new_sh
        return {
            "task_id": tid, "status": "valid", "pool_shares": pool,
            "investor_shares": new_sh, "total_shares": total,
            "price_micros": price,
            "investor_pct_bps": u.div_he(new_sh * 10000, total),
            "founder_pct_bps": u.div_he(sh * 10000, total),
        }

    def fn_render_clawback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cap", "gain", "loss", "esc_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cap = u.int_in(d["cap"], 1, 10**15)
        gain = u.int_in(d["gain"], 0, 10**15)
        loss = u.int_in(d["loss"], 0, 10**15)
        esc_bps = u.int_in(d["esc_bps"], 0, 10000)
        if cap is None or gain is None or loss is None or esc_bps is None:
            return u.inv(tid, "bad_input")
        hurdle = u.div_he(cap * 800, 10000)
        prov = u.div_he(gain * 2000, 10000)
        escrow = u.div_he(prov * esc_bps, 10000)
        paid = prov - escrow
        net = gain - loss
        ent = u.div_he(max(0, net - hurdle) * 2000, 10000)
        claw = max(0, prov - ent)
        from_esc = min(escrow, claw)
        return {
            "task_id": tid, "status": "valid", "hurdle_cents": hurdle,
            "provisional_carry_cents": prov, "escrow_cents": escrow,
            "carry_paid_cents": paid, "clawback_cents": claw,
            "escrow_release_cents": escrow - from_esc,
            "additional_clawback_cents": claw - from_esc,
            "final_carry_cents": prov - claw,
        }

    def fn_render_euro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cap", "dist", "yrs", "pref_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cap = u.int_in(d["cap"], 1, 10**15)
        dist = u.int_in(d["dist"], 0, 10**15)
        yrs = u.int_in(d["yrs"], 1, 40)
        pref_bps = u.int_in(d["pref_bps"], 0, 5000)
        if cap is None or dist is None or yrs is None or pref_bps is None:
            return u.inv(tid, "bad_input")
        pref_total = u.div_he(cap * pow(10000 + pref_bps, yrs), pow(10000, yrs))
        pref_due = pref_total - cap
        cap_ret = min(dist, cap)
        rem = dist - cap_ret
        pref_paid = min(rem, pref_due)
        rem -= pref_paid
        catch = min(rem, u.div_he(pref_paid * 2000, 8000))
        rem -= catch
        gp_split = u.div_he(rem * 2000, 10000)
        lp_split = rem - gp_split
        return {
            "task_id": tid, "status": "valid", "capital_returned_cents": cap_ret,
            "preferred_paid_cents": pref_paid, "catchup_cents": catch,
            "lp_split_cents": lp_split, "gp_split_cents": gp_split,
            "lp_total_cents": cap_ret + pref_paid + lp_split,
            "gp_total_cents": catch + gp_split,
        }

    def fn_render_revolver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("ebitda", "debt", "drawn", "undrawn", "lc", "sofr_bps", "days")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ebitda = u.int_in(d["ebitda"], 1, 10**15)
        debt = u.int_in(d["debt"], 0, 10**16)
        drawn = u.int_in(d["drawn"], 0, 10**15)
        undrawn = u.int_in(d["undrawn"], 0, 10**15)
        lc = u.int_in(d["lc"], 0, 10**15)
        sofr = u.int_in(d["sofr_bps"], 0, 5000)
        days = u.int_in(d["days"], 1, 366)
        if ebitda is None or debt is None or drawn is None or undrawn is None or lc is None or sofr is None or days is None:
            return u.inv(tid, "bad_input")
        lev = u.div_he(debt * 10000, ebitda)
        if lev <= 20000:
            margin, uf = 150, 25
        elif lev <= 30000:
            margin, uf = 200, 30
        elif lev <= 40000:
            margin, uf = 250, 35
        else:
            margin, uf = 300, 40
        interest = u.div_he(drawn * (sofr + margin) * days, 3600000)
        unused = u.div_he(undrawn * uf * days, 3600000)
        lcfee = u.div_he(lc * 125 * days, 3600000)
        return {
            "task_id": tid, "status": "valid", "leverage_bps": lev,
            "margin_bps": margin, "unused_bps": uf,
            "interest_cents": interest, "unused_fee_cents": unused,
            "lc_fee_cents": lcfee, "total_fee_cents": interest + unused + lcfee,
        }

    def fn_render_sba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cost", "noi", "bank_bps", "cdc_bps", "bank_n", "cdc_n", "g_bps", "s_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cost = u.int_in(d["cost"], 1, 10**14)
        noi = u.int_in(d["noi"], 0, 10**14)
        bank_bps = u.int_in(d["bank_bps"], 0, 3000)
        cdc_bps = u.int_in(d["cdc_bps"], 0, 3000)
        bank_n = u.int_in(d["bank_n"], 1, 480)
        cdc_n = u.int_in(d["cdc_n"], 1, 480)
        g_bps = u.int_in(d["g_bps"], 0, 500)
        s_bps = u.int_in(d["s_bps"], 0, 1000)
        if cost is None or noi is None or bank_bps is None or cdc_bps is None or bank_n is None or cdc_n is None or g_bps is None or s_bps is None:
            return u.inv(tid, "bad_input")
        def pay(principal, bps, n):
            if bps == 0:
                return 0
            b = 120000
            q = b + bps
            qn = pow(q, n)
            bn = pow(b, n)
            return u.div_he(principal * bps * qn, b * (qn - bn))
        bank_loan = u.div_he(cost * 5000, 10000)
        cdc_loan = u.div_he(cost * 4000, 10000)
        equity = cost - bank_loan - cdc_loan
        guaranty = u.div_he(cdc_loan * g_bps, 10000)
        bank_pay = pay(bank_loan, bank_bps, bank_n)
        cdc_pay = pay(cdc_loan, cdc_bps + s_bps, cdc_n)
        monthly = bank_pay + cdc_pay
        annual = monthly * 12
        dscr = 0 if annual == 0 else u.div_he(noi * 10000, annual)
        return {
            "task_id": tid, "status": "valid", "bank_loan_cents": bank_loan,
            "cdc_loan_cents": cdc_loan, "equity_cents": equity,
            "guaranty_fee_cents": guaranty, "bank_payment_cents": bank_pay,
            "cdc_payment_cents": cdc_pay, "monthly_ds_cents": monthly,
            "annual_ds_cents": annual, "dscr_bps": dscr,
        }

    RENDER_FNS = {
        "fin-tres-option-pool-shuffle": fn_render_postmoney,
        "fin-tres-pe-american-clawback": fn_render_clawback,
        "fin-tres-pe-european-waterfall": fn_render_euro,
        "fin-tres-revolver-leverage-grid": fn_render_revolver,
        "fin-tres-sba-7a-504-blend-loan": fn_render_sba,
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
