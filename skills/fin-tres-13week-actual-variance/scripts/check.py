#!/usr/bin/env python3
"""Clean-room independent verifier for fin-tres-13week-actual-variance."""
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
    def fn_check_t1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("forecast_cents", "actual_cents", "timing_cents")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        f = u.int_in(d["forecast_cents"], 0, 10**15)
        a = u.int_in(d["actual_cents"], 0, 10**15)
        t = u.int_in(d["timing_cents"], -10**15, 10**15)
        if f is None or a is None or t is None:
            return u.inv(tid, "bad_input")
        variance = a - f
        permanent = a - f - t
        return {"task_id": tid, "status": "valid", "forecast_cents": f, "actual_cents": a,
                "variance_cents": variance, "timing_cents": t, "permanent_cents": permanent,
                "reconciles": (f + t + permanent) == a}

    def fn_check_t2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("open", "recv", "disb", "rev")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        open_cash = u.int_in(d["open"], 0, 10**15)
        if open_cash is None:
            return u.inv(tid, "bad_input")
        parsed = []
        for key in ("recv", "disb", "rev"):
            lo = -10**12 if key == "rev" else 0
            seq = d[key]
            if not isinstance(seq, list) or len(seq) != 13:
                return u.inv(tid, "bad_input")
            nums = []
            for item in seq:
                z = u.int_in(item, lo, 10**12)
                if z is None:
                    return u.inv(tid, "bad_input")
                nums.append(z)
            parsed.append(nums)
        recv, disb, rev = parsed
        running = open_cash
        weeks = []
        for idx in range(13):
            running += recv[idx] - disb[idx] + rev[idx]
            weeks.append(running)
        return {"task_id": tid, "status": "valid", "opening_cash_cents": open_cash,
                "total_receipts_cents": sum(recv), "total_disbursements_cents": sum(disb),
                "total_revolver_cents": sum(rev), "ending_cash_cents": running,
                "min_ending_cents": min(weeks), "weekly_ending_cents": weeks}

    def fn_check_t3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("eq", "liq", "ps", "cs", "dlom")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        equity = u.int_in(d["eq"], 0, 10**18)
        liq = u.int_in(d["liq"], 0, 10**18)
        ps = u.int_in(d["ps"], 1, 10**12)
        cs = u.int_in(d["cs"], 1, 10**12)
        dlom = u.int_in(d["dlom"], 0, 10000)
        if equity is None or liq is None or ps is None or cs is None or dlom is None:
            return u.inv(tid, "bad_input")
        pref_value = min(equity, liq)
        common_value = equity - pref_value
        pref_price = u.div_he(pref_value, ps)
        common_price = u.div_he(common_value, cs)
        adjusted = u.div_he(common_price * (10000 - dlom), 10000)
        return {"task_id": tid, "status": "valid", "pref_price_cents": pref_price,
                "common_price_cents": common_price, "dlom_adjusted_common_cents": adjusted,
                "pref_value_cents": pref_value, "common_value_cents": common_value,
                "breakpoint_cents": liq}

    def fn_check_t4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("principal", "index", "margin", "start", "init_cap", "per_cap", "life_cap", "floor", "months", "scen")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        p = u.int_in(d["principal"], 1, 10**18)
        idx = u.int_in(d["index"], 0, 20000)
        m = u.int_in(d["margin"], 0, 10000)
        st = u.int_in(d["start"], 0, 20000)
        ic = u.int_in(d["init_cap"], 0, 20000)
        pc = u.int_in(d["per_cap"], 0, 20000)
        lc = u.int_in(d["life_cap"], 0, 20000)
        fl = u.int_in(d["floor"], 0, 20000)
        n = u.int_in(d["months"], 1, 480)
        raw = d["scen"]
        if (p is None or idx is None or m is None or st is None or ic is None or
                pc is None or lc is None or fl is None or n is None or
                not isinstance(raw, list) or len(raw) < 1 or len(raw) > 20):
            return u.inv(tid, "bad_input")
        scen = []
        for item in raw:
            z = u.int_in(item, 0, 20000)
            if z is None:
                return u.inv(tid, "bad_input")
            scen.append(z)
        prev = st
        cap_life = st + lc
        rates = []
        for pos in range(len(scen)):
            cand = scen[pos] + m
            step_cap = ic if pos == 0 else pc
            ceiling = prev + step_cap
            if cand > ceiling:
                cand = ceiling
            if cand > cap_life:
                cand = cap_life
            if cand < fl:
                cand = fl
            rates.append(cand)
            prev = cand
        rate = rates[-1]
        if rate == 0:
            pay = u.div_he(p, n)
        else:
            up = pow(120000 + rate, n)
            dn = pow(120000, n)
            pay = u.div_he(p * rate * up, 120000 * (up - dn))
        interest = u.div_he(p * rate, 120000)
        return {"task_id": tid, "status": "valid", "reset_rates_bps": rates,
                "final_rate_bps": rate, "payment_cents": pay,
                "first_interest_cents": interest,
                "first_principal_cents": pay - interest}

    def fn_check_t5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("principal", "rate", "io", "amort", "balloon")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        principal = u.int_in(d["principal"], 1, 10**18)
        rate = u.int_in(d["rate"], 0, 20000)
        io = u.int_in(d["io"], 0, 480)
        amort = u.int_in(d["amort"], 1, 480)
        balloon = u.int_in(d["balloon"], 0, 960)
        if principal is None or rate is None or io is None or amort is None or balloon is None:
            return u.inv(tid, "bad_input")
        if balloon < io or balloon > io + amort:
            return u.inv(tid, "bad_input")
        io_payment = u.div_he(principal * rate, 120000)
        if rate == 0:
            amort_payment = u.div_he(principal, amort)
            k = balloon - io
            balance = u.div_he(principal * (amort - k), amort)
        else:
            top = pow(120000 + rate, amort)
            bot = pow(120000, amort)
            amort_payment = u.div_he(principal * rate * top, 120000 * (top - bot))
            k = balloon - io
            remain_num = top - pow(120000 + rate, k) * pow(120000, amort - k)
            balance = u.div_he(principal * remain_num, top - bot)
        total = io_payment * io + amort_payment * k + balance
        return {"task_id": tid, "status": "valid", "io_payment_cents": io_payment,
                "amort_payment_cents": amort_payment, "amort_payments_made": k,
                "balloon_balance_cents": balance, "total_paid_cents": total,
                "final_balance_cents": 0}

    CHECK_FNS = {
        "fin-tres-13week-actual-variance": fn_check_t1,
        "fin-tres-13week-direct-cashflow": fn_check_t2,
        "fin-tres-409a-opm-black-scholes": fn_check_t3,
        "fin-tres-arm-rate-cap-shock-sim": fn_check_t4,
        "fin-tres-balloon-io-loan-sched": fn_check_t5,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_dcf(tid, d, u):
        from fractions import Fraction as F
        arr = d.get("ufcfs")
        if type(arr) is not list or len(arr) != 5:
            return u.inv(tid, "bad_ufcfs")
        for z in arr:
            if u.int_in(z, -10**12, 10**12) is None:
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
        base = F(10000 + w, 10000)
        if my == 1:
            f0 = F(20000, 20000 + w)
            facs = [f0, f0 / base, f0 / base / base, f0 / base / base / base, f0 / base / base / base / base]
        else:
            facs = [F(10000, 10000 + w), F(10000, 10000 + w) / base, F(10000, 10000 + w) / base / base,
                    F(10000, 10000 + w) / base / base / base, F(10000, 10000 + w) / base / base / base / base]
        pv_total = F(0)
        for i in range(5):
            pv_total += F(arr[i]) * facs[i]
        if xm == 0:
            gr = F(t, 10000)
            tv_amt = F(arr[4]) * (1 + gr) / (base - 1 - gr)
        else:
            tv_amt = F(arr[4]) * F(xm, 100)
        pv_tv_q = tv_amt * facs[4]
        a = u.div_he(pv_total.numerator, pv_total.denominator)
        b = u.div_he(pv_tv_q.numerator, pv_tv_q.denominator)
        ev = a + b
        eq = ev - nd
        return {"task_id": tid, "status": "valid", "pv_ufcf_cents": a, "pv_tv_cents": b,
                "ev_cents": ev, "equity_cents": eq, "per_share_cents": u.div_he(eq, sh)}

    def fn_check_ecf(tid, d, u):
        vals = {}
        specs = [("ebitda", 1, 10**12, "bad_ebitda"), ("capex", 0, 10**12, "bad_capex"),
                 ("wc_delta", -10**12, 10**12, "bad_wc_delta"), ("cash_tax", 0, 10**12, "bad_cash_tax"),
                 ("cash_int", 0, 10**12, "bad_cash_int"), ("vol_prepay", 0, 10**12, "bad_vol_prepay"),
                 ("term_loan", 0, 10**12, "bad_term_loan"), ("tot_debt", 0, 10**12, "bad_tot_debt")]
        for key, lo, hi, code in specs:
            v = u.int_in(d.get(key), lo, hi)
            if v is None:
                return u.inv(tid, code)
            vals[key] = v
        excess = vals["ebitda"] - vals["capex"] - vals["wc_delta"] - vals["cash_tax"] - vals["cash_int"]
        after = excess - vals["vol_prepay"]
        lev_bps = u.div_he(vals["tot_debt"] * 10000, vals["ebitda"])
        tier = 0
        if lev_bps >= 40000:
            tier = 50
        elif lev_bps >= 30000:
            tier = 25
        swept = u.div_he(after * tier, 100) if (tier > 0 and after > 0) else 0
        mand = swept if swept <= vals["term_loan"] else vals["term_loan"]
        return {"task_id": tid, "status": "valid", "ecf_cents": excess, "avail_after_vol_cents": after,
                "leverage_bps": lev_bps, "sweep_pct": tier, "sweep_cents": swept,
                "paydown_cents": mand, "ending_loan_cents": vals["term_loan"] - mand}

    def fn_check_ecr(tid, d, u):
        from fractions import Fraction as F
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
        q = F(bal, 1) * F(days, 365)
        credit_q = q * F(ecr, 10000)
        credit = u.div_he(credit_q.numerator, credit_q.denominator)
        offset = credit if credit < fees else fees
        base_q = F(bal * (10000 - res), 10000)
        inv_c = u.div_he(base_q.numerator, base_q.denominator)
        net_q = base_q * F(days, 365) * F(mmf - sw, 10000)
        net_c = u.div_he(net_q.numerator, net_q.denominator)
        diff = net_c - offset
        return {"task_id": tid, "status": "valid", "ecr_credit_cents": credit, "ecr_offset_cents": offset,
                "net_bank_cost_cents": fees - offset, "mmf_investable_cents": inv_c,
                "mmf_net_yield_cents": net_c, "mmf_advantage_cents": diff, "mmf_better": 1 if diff > 0 else 0}

    def fn_check_liq(tid, d, u):
        from fractions import Fraction as F
        x = u.int_in(d.get("x"), 0, 10**12)
        if x is None:
            return u.inv(tid, "bad_x")
        data = {}
        keys = (("seed", "si", "ss", "sm", "sc"), ("a", "ai", "ash", "am", "ac"), ("b", "bi", "bsh", "bm", "bc"))
        for k, ik, sk, mk, ck in keys:
            iv = u.int_in(d.get(ik), 0, 10**12)
            if iv is None:
                return u.inv(tid, "bad_" + ik)
            sv = u.int_in(d.get(sk), 0, 10**9)
            if sv is None:
                return u.inv(tid, "bad_" + sk)
            mv = u.int_in(d.get(mk), 0, 1000)
            if mv is None or (mv != 100 and mv != 200):
                return u.inv(tid, "bad_" + mk)
            cv = u.int_in(d.get(ck), 0, 1000)
            if cv is None:
                return u.inv(tid, "bad_" + ck)
            data[k] = (iv, sv, mv, cv)
        cs = u.int_in(d.get("cs"), 0, 10**9)
        if cs is None:
            return u.inv(tid, "bad_cs")
        shares = {"common": cs, "seed": data["seed"][1], "a": data["a"][1], "b": data["b"][1]}
        tot_sh = sum(shares.values())
        if tot_sh <= 0:
            return u.inv(tid, "bad_shares")
        payout = {"common": F(0), "seed": F(0), "a": F(0), "b": F(0)}
        remain = F(x)
        ceiling = {"common": None, "seed": None, "a": None, "b": None}
        def _sim_c(ch):
            py, rm, cp = {"common": F(0), "seed": F(0), "a": F(0), "b": F(0)}, F(x), {"common": None, "seed": None, "a": None, "b": None}
            for c in ("b", "a", "seed"):
                ci, cs_, cm, cc = data[c]
                if ch[c]:
                    ca = F(ci * cc, 100) if cc > 0 else None
                    am = min(F(ci * cm, 100), ca) if ca is not None else F(ci * cm, 100)
                    pd = min(am, rm); py[c] += pd; rm -= pd; cp[c] = max(F(0), ca - pd) if ca is not None else None
            ac = [c for c in ("common", "seed", "a", "b") if shares[c] > 0]
            for _ in range(32):
                ts = sum(shares[c] for c in ac)
                if rm <= 0 or ts <= 0: break
                sp, nx, ct = F(0), [], False
                for c in ac:
                    tv, cb = rm * F(shares[c], ts), cp[c]
                    if cb is not None and tv >= cb: py[c] += cb; sp += cb; cp[c] = F(0); ct = True
                    else: py[c] += tv; sp += tv; cp[c] = (cb - tv) if cb is not None else None; nx.append(c)
                rm -= sp
                if not ct: break
                ac = [c for c in nx if shares[c] > 0]
            if rm > 0: py["common"] += rm
            return py
        flags = {c: (data[c][0] > 0) for c in ("b", "a", "seed")}
        for _ in range(4):
            cur, chg = _sim_c(flags), False
            for c in ("b", "a", "seed"):
                if flags[c] and data[c][3] > 0 and _sim_c({**flags, c: False})[c] > cur[c]:
                    flags[c] = False; chg = True; break
            if not chg: break
        for k in ("b", "a", "seed"):
            iv, sv, mv, cv = data[k]
            preference = F(iv * mv, 100)
            if flags[k]:
                take = preference
                cap_q = F(iv * cv, 100) if cv > 0 else None
                if cap_q is not None and take > cap_q:
                    take = cap_q
                if take > remain:
                    take = remain
                payout[k] += take
                remain -= take
                if cap_q is not None:
                    left = cap_q - take
                    ceiling[k] = left if left > 0 else F(0)
            else:
                flags[k] = False
        room = remain
        live = [k for k in ("common", "seed", "a", "b") if shares[k] > 0]
        for _ in range(32):
            if room <= 0:
                break
            sw = sum(shares[k] for k in live)
            if sw <= 0:
                break
            trial = {k: room * F(shares[k], sw) for k in live}
            used = F(0)
            keep = []
            hit = False
            for k in live:
                val = trial[k]
                lim = ceiling[k]
                if lim is not None and val >= lim:
                    payout[k] += lim
                    used += lim
                    ceiling[k] = F(0)
                    hit = True
                else:
                    payout[k] += val
                    used += val
                    if lim is not None:
                        ceiling[k] = lim - val
                    keep.append(k)
            room -= used
            if not hit:
                break
            live = [k for k in keep if shares[k] > 0]
        if room > 0:
            payout["common"] += room
        seq = ("common", "seed", "a", "b")
        cents = {}
        frac_part = {}
        for k in seq:
            qv = payout[k]
            whole = qv.numerator // qv.denominator
            cents[k] = whole
            frac_part[k] = qv - whole
        left = x - sum(cents.values())
        order = sorted(seq, key=lambda k: (-frac_part[k], seq.index(k)))
        for k in order[:left]:
            cents[k] += 1
        return {"task_id": tid, "status": "valid", "seed_cents": cents["seed"], "a_cents": cents["a"],
                "b_cents": cents["b"], "common_cents": cents["common"],
                "sum_cents": sum(cents.values()),
                "seed_participates": 1 if flags["seed"] else 0,
                "a_participates": 1 if flags["a"] else 0,
                "b_participates": 1 if flags["b"] else 0}

    def fn_check_fx(tid, d, u):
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
        if type(fw) is not list or len(fw) > 20:
            return u.inv(tid, "bad_fwds")
        for z in fw:
            if u.int_in(z, 0, 10**12) is None:
                return u.inv(tid, "bad_fwds")
        co = d.get("collars")
        if type(co) is not list or len(co) > 20:
            return u.inv(tid, "bad_collars")
        for z in co:
            if u.int_in(z, 0, 10**12) is None:
                return u.inv(tid, "bad_collars")
        lo = u.int_in(d.get("lo_bps"), 0, 20000)
        if lo is None:
            return u.inv(tid, "bad_lo")
        hi = u.int_in(d.get("hi_bps"), 0, 20000)
        if hi is None or hi < lo:
            return u.inv(tid, "bad_hi")
        total = sum(fw) + sum(co)
        bps = u.div_he(total * 10000, fc)
        band = 1 if (lo <= bps and bps <= hi) else 0
        return {"task_id": tid, "status": "valid", "ccy": ccy, "quarter": qtr,
                "forecast_cents": fc, "hedged_cents": total, "hedge_ratio_bps": bps,
                "in_band": band, "excess_bps": (bps - hi) if bps > hi else 0,
                "shortfall_bps": (lo - bps) if bps < lo else 0}

    CHECK_FNS = {
        "fin-tres-dcf-ufcf-ev-equity-br": fn_check_dcf,
        "fin-tres-ecf-cash-sweep-prepay": fn_check_ecf,
        "fin-tres-ecr-vs-mmf-sweep-yield": fn_check_ecr,
        "fin-tres-exit-liq-pref-waterfall": fn_check_liq,
        "fin-tres-fx-hedge-ratio-collar": fn_check_fx,
    }
    return CHECK_FNS


def _init_b2():
    def check_ma_acc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("as_of", "acq_ni", "tgt_ni", "acq_sh", "cash", "stock", "debt", "price", "c_rate", "d_rate", "da", "tax", "syn")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing: return u.need(tid, missing)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        bounds = (("acq_ni", 0, 10**15), ("tgt_ni", -10**15, 10**15), ("acq_sh", 1, 10**15), ("cash", 0, 10**15), ("stock", 0, 10**15), ("debt", 0, 10**15), ("price", 1, 10**12), ("c_rate", 0, 10000), ("d_rate", 0, 10000), ("da", 0, 10**15), ("tax", 0, 10000), ("syn", -10**15, 10**15))
        w = {}
        for k, lo, hi in bounds:
            y = u.int_in(d[k], lo, hi)
            if y is None: return u.inv(tid, "bad_input")
            w[k] = y
        added_sh = u.div_he(w["stock"], w["price"])
        interest = u.div_he(w["cash"] * w["c_rate"], 10000) + u.div_he(w["debt"] * w["d_rate"], 10000)
        pre_tax = w["syn"] - interest - w["da"]
        ni = w["acq_ni"] + w["tgt_ni"] + u.div_he(pre_tax * (10000 - w["tax"]), 10000)
        eps = u.div_he(ni, w["acq_sh"] + added_sh)
        old_eps = u.div_he(w["acq_ni"], w["acq_sh"])
        bp = 0 if old_eps == 0 else u.div_he((eps - old_eps) * 10000, old_eps)
        return {"task_id": tid, "status": "valid", "proforma_net_income": ni, "new_shares": added_sh, "proforma_eps": eps, "accretion_bp": bp}

    def check_nwc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("as_of", "ca", "cash", "cl", "st_debt", "txn", "peg", "base")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing: return u.need(tid, missing)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        bounds = (("ca", -10**15, 10**15), ("cash", -10**15, 10**15), ("cl", -10**15, 10**15), ("st_debt", -10**15, 10**15), ("txn", -10**15, 10**15), ("peg", -10**15, 10**15), ("base", 0, 10**15))
        w = {}
        for k, lo, hi in bounds:
            y = u.int_in(d[k], lo, hi)
            if y is None: return u.inv(tid, "bad_input")
            w[k] = y
        nwc = (w["ca"] - w["cash"]) - (w["cl"] - w["st_debt"] - w["txn"])
        adj = nwc - w["peg"]
        return {"task_id": tid, "status": "valid", "closing_nwc": nwc, "true_up": adj, "adjusted_price": w["base"] + adj}

    def check_mirr(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("as_of", "out", "cf1", "cf2", "cf3", "fr", "rr")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing: return u.need(tid, missing)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        bounds = (("out", 0, 10**15), ("cf1", -10**15, 10**15), ("cf2", -10**15, 10**15), ("cf3", -10**15, 10**15), ("fr", 0, 10000), ("rr", 0, 10000))
        w = {}
        for k, lo, hi in bounds:
            y = u.int_in(d[k], lo, hi)
            if y is None: return u.inv(tid, "bad_input")
            w[k] = y
        pv_neg = 0
        fv_pos = 0
        flows = (-w["out"], w["cf1"], w["cf2"], w["cf3"])
        for idx in range(4):
            val = flows[idx]
            if val < 0:
                amt = -val
                for _ in range(idx): amt = u.div_he(amt * 10000, 10000 + w["fr"])
                pv_neg += amt
            elif val > 0:
                amt = val
                for _ in range(3 - idx): amt = u.div_he(amt * (10000 + w["rr"]), 10000)
                fv_pos += amt
        if pv_neg <= 0 or fv_pos <= 0: return u.inv(tid, "bad_input")
        right = fv_pos * (10000 ** 3)
        low, high = 0, 10000
        while high ** 3 * pv_neg < right: high *= 2
        while low < high:
            mid = (low + high + 1) // 2
            if mid ** 3 * pv_neg <= right: low = mid
            else: high = mid - 1
        root = low
        lhs_mid = ((2 * root + 1) ** 3) * pv_neg
        rhs_mid = 8 * right
        if lhs_mid < rhs_mid or (lhs_mid == rhs_mid and root % 2 == 1): root += 1
        return {"task_id": tid, "status": "valid", "pv_negatives": pv_neg, "fv_positives": fv_pos, "mirr_bp": root - 10000}

    def check_muni(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("as_of", "total", "serial", "coupon", "ser_yrs", "term_yrs")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing: return u.need(tid, missing)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        bounds = (("total", 1, 10**15), ("serial", 0, 10**15), ("coupon", 0, 10000), ("ser_yrs", 1, 1000), ("term_yrs", 1, 1000))
        w = {}
        for k, lo, hi in bounds:
            y = u.int_in(d[k], lo, hi)
            if y is None: return u.inv(tid, "bad_input")
            w[k] = y
        if w["serial"] > w["total"]: return u.inv(tid, "bad_input")
        s_annual = u.div_he(w["serial"], w["ser_yrs"])
        k_annual = u.div_he(w["total"] - w["serial"], w["term_yrs"])
        years = max(w["ser_yrs"], w["term_yrs"])
        if w["coupon"] == 0:
            payment = u.div_he(w["total"], years)
        else:
            factor = 10000 + w["coupon"]
            factor_n = factor ** years
            payment = u.div_he(w["total"] * w["coupon"] * factor_n, 10000 * (factor_n - 10000 ** years))
        return {"task_id": tid, "status": "valid", "serial_annual": s_annual, "sinker_annual": k_annual, "level_ds": payment}

    def check_pool(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("as_of", "b1", "b2", "b3", "pc", "pd", "ic", "id")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing: return u.need(tid, missing)
        if not isinstance(d["as_of"], str) or u.parse_date(d["as_of"]) is None: return u.inv(tid, "bad_input")
        bounds = (("b1", -10**15, 10**15), ("b2", -10**15, 10**15), ("b3", -10**15, 10**15), ("pc", 0, 10000), ("pd", 0, 10000), ("ic", 0, 10000), ("id", 0, 10000))
        w = {}
        for k, lo, hi in bounds:
            y = u.int_in(d[k], lo, hi)
            if y is None: return u.inv(tid, "bad_input")
            w[k] = y
        one = u.div_he(w["b1"] * w["ic"], 10000) if w["b1"] > 0 else (-u.div_he((-w["b1"]) * w["id"], 10000) if w["b1"] < 0 else 0)
        two = u.div_he(w["b2"] * w["ic"], 10000) if w["b2"] > 0 else (-u.div_he((-w["b2"]) * w["id"], 10000) if w["b2"] < 0 else 0)
        three = u.div_he(w["b3"] * w["ic"], 10000) if w["b3"] > 0 else (-u.div_he((-w["b3"]) * w["id"], 10000) if w["b3"] < 0 else 0)
        net_pool = w["b1"] + w["b2"] + w["b3"]
        bank_net = u.div_he(net_pool * w["pc"], 10000) if net_pool > 0 else (-u.div_he((-net_pool) * w["pd"], 10000) if net_pool < 0 else 0)
        ic_net = one + two + three
        return {"task_id": tid, "status": "valid", "alloc_1": one, "alloc_2": two, "alloc_3": three, "bank_net": bank_net, "treasury_residual": bank_net - ic_net}

    CHECK_FNS = {
        "fin-tres-ma-accretion-dilution": check_ma_acc,
        "fin-tres-ma-nwc-peg-closing-adj": check_nwc,
        "fin-tres-mirr-reinvest-compare": check_mirr,
        "fin-tres-muni-sinking-fund-bond": check_muni,
        "fin-tres-notional-pool-ic-int": check_pool,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_postmoney(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("pre", "inv", "sh", "bps")
        missing = []
        for k in fields:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        pre = u.int_in(d["pre"], 1, 10**15)
        inv = u.int_in(d["inv"], 1, 10**15)
        sh = u.int_in(d["sh"], 1, 10**15)
        bps = u.int_in(d["bps"], 0, 9999)
        if pre is None or inv is None or sh is None or bps is None:
            return u.inv(tid, "bad_input")
        denom = 10000 * pre - bps * (pre + inv)
        if denom <= 0:
            return u.inv(tid, "bad_input")
        pool = u.div_he(bps * (pre + inv) * sh, denom)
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

    def fn_check_clawback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("cap", "gain", "loss", "esc_bps") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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
        ent = u.div_he(max(0, gain - loss - hurdle) * 2000, 10000)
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

    def fn_check_euro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("cap", "dist", "yrs", "pref_bps") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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

    def fn_check_revolver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("ebitda", "debt", "drawn", "undrawn", "lc", "sofr_bps", "days") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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

    def fn_check_sba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("cost", "noi", "bank_bps", "cdc_bps", "bank_n", "cdc_n", "g_bps", "s_bps") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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

    CHECK_FNS = {
        "fin-tres-option-pool-shuffle": fn_check_postmoney,
        "fin-tres-pe-american-clawback": fn_check_clawback,
        "fin-tres-pe-european-waterfall": fn_check_euro,
        "fin-tres-revolver-leverage-grid": fn_check_revolver,
        "fin-tres-sba-7a-504-blend-loan": fn_check_sba,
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
