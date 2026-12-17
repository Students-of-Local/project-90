#!/usr/bin/env python3
"""Clean-room independent verifier for fin-gl-sepa-pain008-sdd-audit."""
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
    def fn_check_sepa(tid, d, u):
        keys = ("mandate", "sig", "seq", "req_date", "n", "total", "ctrl")
        if not isinstance(d, dict):
            return u.need(tid, list(keys))
        for k in keys:
            if k not in d:
                return u.need(tid, [k for k in keys if k not in d])
        vid = u.str_id(d["mandate"], 80)
        if vid is None:
            return u.inv(tid, "mandate")
        sd = u.parse_date(d["sig"])
        ed = u.parse_date(d["req_date"])
        if sd is None or ed is None:
            return u.inv(tid, "date")
        st = u.str_id(d["seq"], 8)
        if st != "FRST" and st != "RCUR":
            return u.inv(tid, "seqtp")
        cnt = u.int_in(d["n"], 1, 1000000)
        if cnt is None:
            return u.inv(tid, "count")
        tot = u.int_in(d["total"], 0, 10**15)
        ctl = u.int_in(d["ctrl"], 0, 10**15)
        if tot is None or ctl is None:
            return u.inv(tid, "amount")
        nd = 5 if st == "FRST" else 2
        ad = (ed - sd).days
        if ad < nd:
            return u.inv(tid, "lead_time")
        if tot != ctl:
            return u.inv(tid, "ctrlsum")
        return {"task_id": tid, "status": "valid", "required_lead_days": nd, "actual_lead_days": ad, "ctrl_sum_cents": tot}

    def fn_check_mt942(tid, d, u):
        keys = ("dn", "ds", "cn", "cs", "fl", "rdn", "rds", "rcn", "rcs")
        if not isinstance(d, dict):
            return u.need(tid, list(keys))
        for k in keys:
            if k not in d:
                return u.need(tid, [x for x in keys if x not in d])
        got = {}
        for k in keys:
            got[k] = u.int_in(d[k], 0, 10**15)
            if got[k] is None:
                return u.inv(tid, "number")
        if got["rdn"] != got["dn"] or got["rds"] != got["ds"]:
            return u.inv(tid, "ninety_d")
        if got["rcn"] != got["cn"] or got["rcs"] != got["cs"]:
            return u.inv(tid, "ninety_c")
        return {"task_id": tid, "status": "valid", "net_cents": got["cs"] - got["ds"], "debit_sum_cents": got["ds"], "credit_sum_cents": got["cs"]}

    def fn_check_mt950(tid, d, u):
        keys = ("open", "dc", "ds", "cc", "cs", "close", "ref", "lref")
        if not isinstance(d, dict):
            return u.need(tid, list(keys))
        for k in keys:
            if k not in d:
                return u.need(tid, [x for x in keys if x not in d])
        op = u.int_in(d["open"], -10**15, 10**15)
        dc = u.int_in(d["dc"], 0, 10**6)
        ds = u.int_in(d["ds"], 0, 10**15)
        cc = u.int_in(d["cc"], 0, 10**6)
        cs = u.int_in(d["cs"], 0, 10**15)
        cl = u.int_in(d["close"], -10**15, 10**15)
        if op is None or dc is None or ds is None or cc is None or cs is None or cl is None:
            return u.inv(tid, "number")
        rf = u.str_id(d["ref"], 80)
        lr = u.str_id(d["lref"], 80)
        if rf is None or lr is None:
            return u.inv(tid, "ref")
        if op + cs - ds != cl:
            return u.inv(tid, "balance")
        if rf != lr:
            return u.inv(tid, "ref_match")
        return {"task_id": tid, "status": "valid", "net_cents": cs - ds, "closing_cents": cl}

    def fn_check_three(tid, d, u):
        keys = ("assets", "liab", "equity", "ni", "cfo", "end_cash", "bs_cash", "prior_re", "end_re")
        if not isinstance(d, dict):
            return u.need(tid, list(keys))
        for k in keys:
            if k not in d:
                return u.need(tid, [x for x in keys if x not in d])
        a = u.int_in(d["assets"], 0, 10**15)
        l = u.int_in(d["liab"], 0, 10**15)
        e = u.int_in(d["equity"], 0, 10**15)
        ni = u.int_in(d["ni"], -10**15, 10**15)
        cfo = u.int_in(d["cfo"], -10**15, 10**15)
        ec = u.int_in(d["end_cash"], 0, 10**15)
        bc = u.int_in(d["bs_cash"], 0, 10**15)
        pr = u.int_in(d["prior_re"], -10**15, 10**15)
        er = u.int_in(d["end_re"], -10**15, 10**15)
        if a is None or l is None or e is None or ni is None or cfo is None or ec is None or bc is None or pr is None or er is None:
            return u.inv(tid, "number")
        if a != l + e:
            return u.inv(tid, "balance_sheet")
        if er != pr + ni:
            return u.inv(tid, "retained_earnings")
        if cfo != ni:
            return u.inv(tid, "cfo_top")
        if ec != bc:
            return u.inv(tid, "cash")
        return {"task_id": tid, "status": "valid", "assets_cents": a, "cash_cents": ec, "net_income_cents": ni}

    def fn_check_fx(tid, d, u):
        keys = ("amt", "exec_r", "bench_r")
        if not isinstance(d, dict):
            return u.need(tid, list(keys))
        for k in keys:
            if k not in d:
                return u.need(tid, [x for x in keys if x not in d])
        amt = u.int_in(d["amt"], 0, 10**15)
        if amt is None:
            return u.inv(tid, "amount")
        er = u.int_in(d["exec_r"], 0, 10**12)
        br = u.int_in(d["bench_r"], 0, 10**12)
        if er is None or br is None or er <= 0 or br <= 0:
            return u.inv(tid, "rate")
        return {"task_id": tid, "status": "valid", "spread_bps": u.div_he((er - br) * 10000, br), "spread_cents": u.div_he(amt * (er - br), br)}

    CHECK_FNS = {
        "fin-gl-sepa-pain008-sdd-audit": fn_check_sepa,
        "fin-gl-swift-mt942-intraday-wire": fn_check_mt942,
        "fin-gl-swift-mt950-nostro-tie": fn_check_mt950,
        "fin-gl-three-statement-tieout": fn_check_three,
        "fin-gl-wire-fx-spread-bps-audit": fn_check_fx,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_zba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_subs")
        req = ["parent_acct", "sweep_date", "parent_opening_cents", "subs"]
        missing = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d["parent_acct"]) is None or u.parse_date(d["sweep_date"]) is None:
            return u.inv(tid, "bad_subs")
        op = u.int_in(d["parent_opening_cents"], -10**15, 10**15)
        if op is None or not isinstance(d["subs"], str):
            return u.inv(tid, "bad_subs")
        items = d["subs"].split(",")
        if not items or len(items) > 50:
            return u.inv(tid, "bad_subs")
        ids = set()
        inflow = 0
        outflow = 0
        for it in items:
            ch = it.split(":")
            if len(ch) != 2:
                return u.inv(tid, "bad_subs")
            cid = u.str_id(ch[0])
            b = u.csv_int(ch[1], -10**15, 10**15)
            if cid is None or b is None or ch[0] in ids:
                return u.inv(tid, "bad_subs")
            ids.add(ch[0])
            inflow += b if b > 0 else 0
            outflow += -b if b < 0 else 0
        end = op + inflow - outflow
        if end < 0:
            return u.inv(tid, "bad_subs")
        return {"task_id": tid, "status": "valid", "sub_count": len(items),
                "total_swept_in_cents": inflow, "total_funded_cents": outflow,
                "parent_closing_cents": end, "all_zero_ending": True}

    def fn_check_ibr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_curve")
        req = ["curve_bps", "payments", "credit_spread_bps"]
        missing = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        curve = d["curve_bps"]
        pays = d["payments"]
        sp = u.int_in(d["credit_spread_bps"], 0, 100000)
        if sp is None or not isinstance(curve, str) or not isinstance(pays, str):
            return u.inv(tid, "bad_curve")
        xs = []
        ys = []
        for tok in curve.split(","):
            kv = tok.split(":")
            if len(kv) != 2:
                return u.inv(tid, "bad_curve")
            x = u.csv_int(kv[0], 1, 1200)
            y = u.csv_int(kv[1], 0, 100000)
            if x is None or y is None or (xs and x <= xs[-1]):
                return u.inv(tid, "bad_curve")
            xs.append(x)
            ys.append(y)
        if len(xs) < 2:
            return u.inv(tid, "bad_curve")
        total = 0
        weighted = 0
        cnt = 0
        for tok in pays.split(","):
            kv = tok.split(":")
            if len(kv) != 2:
                return u.inv(tid, "bad_curve")
            x = u.csv_int(kv[0], 1, 1200)
            amt = u.csv_int(kv[1], 1, 10**15)
            if x is None or amt is None:
                return u.inv(tid, "bad_curve")
            total += amt
            weighted += x * amt
            cnt += 1
        if cnt < 1 or total <= 0:
            return u.inv(tid, "bad_curve")
        if weighted < xs[0] * total or weighted > xs[-1] * total:
            return u.inv(tid, "bad_curve")
        lo = 0
        hi = len(xs) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if weighted >= xs[mid] * total:
                lo = mid
            else:
                hi = mid
        dx = xs[hi] - xs[lo]
        num = ys[lo] * total * dx + (ys[hi] - ys[lo]) * (weighted - xs[lo] * total)
        interp = u.div_he(num, total * dx)
        return {"task_id": tid, "status": "valid", "wad_months": u.div_he(weighted, total),
                "interp_bps": interp, "credit_spread_bps": sp, "ibr_bps": interp + sp}

    def fn_check_acv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_annual_fees")
        req = ["customer", "years", "setup_fee_cents", "annual_fees"]
        missing = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d["customer"]) is None:
            return u.inv(tid, "bad_annual_fees")
        yrs = u.int_in(d["years"], 1, 50)
        setup = u.int_in(d["setup_fee_cents"], 0, 10**15)
        raw = d["annual_fees"]
        if yrs is None or setup is None or not isinstance(raw, str):
            return u.inv(tid, "bad_annual_fees")
        fees = raw.split(",")
        if len(fees) != yrs:
            return u.inv(tid, "bad_annual_fees")
        vals = []
        for c in fees:
            v = u.csv_int(c, 0, 10**15)
            if v is None:
                return u.inv(tid, "bad_annual_fees")
            vals.append(v)
        tcv = setup + sum(vals)
        return {"task_id": tid, "status": "valid", "tcv_cents": tcv,
                "acv_cents": u.div_he(tcv, yrs), "y1_arr_cents": vals[0],
                "y1_cash_cents": vals[0] + setup}

    def fn_check_cadence(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_counts")
        req = ["monthly_counts", "annual_counts", "monthly_price_cents"]
        missing = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        price = u.int_in(d["monthly_price_cents"], 1, 10**12)
        rm = d["monthly_counts"]
        ra = d["annual_counts"]
        if price is None or not isinstance(rm, str) or not isinstance(ra, str):
            return u.inv(tid, "bad_counts")
        parsed = []
        for raw in (rm, ra):
            vals = []
            for tok in raw.split(","):
                v = u.csv_int(tok, 0, 10**12)
                if v is None:
                    return u.inv(tid, "bad_counts")
                vals.append(v)
            if not (2 <= len(vals) <= 25) or vals[0] <= 0:
                return u.inv(tid, "bad_counts")
            if any(vals[j] > vals[j - 1] for j in range(1, len(vals))):
                return u.inv(tid, "bad_counts")
            parsed.append(vals)
        m, a = parsed[0], parsed[1]
        mltv = u.div_he(price * sum(m[1:]), m[0])
        altv = u.div_he(12 * price * sum(a), a[0])
        return {"task_id": tid, "status": "valid", "monthly_ltv_cents": mltv,
                "annual_ltv_cents": altv, "ltv_diff_cents": altv - mltv,
                "monthly_survival_bps": [u.div_he(v * 10000, m[0]) for v in m],
                "annual_survival_bps": [u.div_he(v * 10000, a[0]) for v in a]}

    def fn_check_arr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "arr_bridge_mismatch")
        req = ["beginning_arr_cents", "ending_arr_cents", "customers"]
        missing = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        beg = u.int_in(d["beginning_arr_cents"], 0, 10**15)
        end_decl = u.int_in(d["ending_arr_cents"], 0, 10**15)
        raw = d["customers"]
        if beg is None or end_decl is None or not isinstance(raw, str):
            return u.inv(tid, "arr_bridge_mismatch")
        rows = raw.split(",")
        if not (1 <= len(rows) <= 100):
            return u.inv(tid, "arr_bridge_mismatch")
        ids = set()
        starts = 0
        ends = 0
        new = 0
        exp = 0
        con = 0
        churn = 0
        for row in rows:
            cols = row.split(":")
            if len(cols) != 3:
                return u.inv(tid, "arr_bridge_mismatch")
            cid = u.str_id(cols[0])
            s = u.csv_int(cols[1], 0, 10**15)
            e = u.csv_int(cols[2], 0, 10**15)
            if cid is None or s is None or e is None or cols[0] in ids:
                return u.inv(tid, "arr_bridge_mismatch")
            ids.add(cols[0])
            starts += s
            ends += e
            if s == 0:
                if e > 0:
                    new += e
            elif e == 0:
                churn += s
            elif e > s:
                exp += e - s
            elif e < s:
                con += s - e
        if starts != beg or ends != end_decl:
            return u.inv(tid, "arr_bridge_mismatch")
        if beg + new + exp - con - churn != end_decl:
            return u.inv(tid, "arr_bridge_mismatch")
        return {"task_id": tid, "status": "valid", "beginning_arr_cents": beg,
                "new_arr_cents": new, "expansion_cents": exp,
                "contraction_cents": con, "churn_cents": churn,
                "ending_arr_cents": end_decl, "bridge_ok": True}

    CHECK_FNS = {
        "fin-gl-zba-sweep-interco-pool": fn_check_zba,
        "fin-lease-asc842-ibr-curve-build": fn_check_ibr,
        "fin-saas-acv-vs-tcv-bookings": fn_check_acv,
        "fin-saas-annual-vs-monthly-surv": fn_check_cadence,
        "fin-saas-arr-mrr-waterfall-tie": fn_check_arr,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_cohort(tid, d, u):
        cid = u.str_id(d.get("cohort_id"), 80)
        if cid is None:
            return u.inv(tid, "bad_id")
        cac = u.int_in(d.get("cac_cents"), 0, 10**15)
        gm = u.int_in(d.get("gm_bps"), 0, 10000)
        if cac is None or gm is None:
            return u.inv(tid, "bad_int")
        mrrs = d.get("monthly_mrr_cents")
        if type(mrrs) is not list or len(mrrs) < 1 or len(mrrs) > 120:
            return u.inv(tid, "bad_list")
        clean = []
        for x in mrrs:
            v = u.int_in(x, 0, 10**15)
            if v is None:
                return u.inv(tid, "bad_list")
            clean.append(v)
        cum = 0
        pm = None
        if cac == 0:
            pm = 0
        else:
            for idx in range(len(clean)):
                cum = cum + u.div_he(clean[idx] * gm, 10000)
                if cum >= cac and pm is None:
                    pm = idx + 1
                    break
        return {"task_id": tid, "status": "valid", "cohort_id": cid, "gm_bps": gm,
                "payback_month": pm, "cumulative_gm_cents": cum}

    def fn_check_contraction(tid, d, u):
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
        contraction = down + seat
        loss = churn + contraction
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

    def fn_check_expansion(tid, d, u):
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
        seat_delta = (ns - os) * op
        price_uplift = (np - op) * ns
        total = cs + price_uplift + seat_delta
        if total != gross:
            return u.inv(tid, "expansion_mismatch")
        return {"task_id": tid, "status": "valid", "account_id": aid,
                "seat_expansion_cents": seat_delta, "price_uplift_cents": price_uplift,
                "crosssell_mrr_cents": cs, "gross_expansion_mrr_cents": total}

    def fn_check_fx(tid, d, u):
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

    def fn_check_hybrid(tid, d, u):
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

    CHECK_FNS = {
        "fin-saas-cohort-cum-gm-payback": fn_check_cohort,
        "fin-saas-contraction-downgrade": fn_check_contraction,
        "fin-saas-expansion-price-vs-seat": fn_check_expansion,
        "fin-saas-fx-constant-curr-arr": fn_check_fx,
        "fin-saas-hybrid-usage-arr-band": fn_check_hybrid,
    }
    return CHECK_FNS


def _init_b3():
    def check_bank(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        have_json = d.get("items") is not None
        have_csv = d.get("items_csv") is not None
        missing = []
        if not have_json and not have_csv:
            missing.append("items")
        if d.get("ecr_allowance_cents") is None:
            missing.append("ecr_allowance_cents")
        if missing:
            return u.need(tid, missing)
        ecr = u.int_in(d.get("ecr_allowance_cents"), 0, 10 ** 15)
        if ecr is None:
            return u.inv(tid, "bad_field")
        vals = []
        if have_json:
            arr = d.get("items")
            if not isinstance(arr, list) or not (1 <= len(arr) <= 50):
                return u.inv(tid, "bad_field")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_field")
                c = u.str_id(obj.get("code"), cap=80)
                v = u.int_in(obj.get("volume"), 0, 10 ** 9)
                p = u.int_in(obj.get("unit_price_cents"), 0, 10 ** 9)
                b = u.int_in(obj.get("billed_cents"), 0, 10 ** 15)
                if c is None or v is None or p is None or b is None:
                    return u.inv(tid, "bad_field")
                vals.append((v, p, b))
        else:
            header = ("code", "volume", "unit_price_cents", "billed_cents")
            out = u.parse_csv(d.get("items_csv"), header, max_rows=50)
            if not isinstance(out, list) or len(out) == 0:
                return u.inv(tid, "bad_field")
            idx = 0
            row0 = out[0]
            if isinstance(row0, (list, tuple)) and len(row0) == len(header) and tuple(str(x) for x in row0) == header:
                idx = 1
            for row in out[idx:]:
                if not isinstance(row, (list, tuple)) or len(row) != len(header):
                    return u.inv(tid, "bad_field")
                c = u.str_id(row[0], cap=80)
                v = u.csv_int(row[1], 0, 10 ** 9)
                p = u.csv_int(row[2], 0, 10 ** 9)
                b = u.csv_int(row[3], 0, 10 ** 15)
                if c is None or v is None or p is None or b is None:
                    return u.inv(tid, "bad_field")
                vals.append((v, p, b))
        if len(vals) == 0:
            return u.inv(tid, "bad_field")
        expected = sum(v * p for v, p, _ in vals)
        billed = sum(b for _, _, b in vals)
        net = billed - ecr
        return {
            "task_id": tid,
            "status": "valid",
            "expected_fees_cents": expected,
            "billed_fees_cents": billed,
            "ecr_allowance_cents": ecr,
            "net_billed_cents": net,
            "diff_cents": net - expected,
            "item_count": len(vals),
        }

    def check_bsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        fields = ("spot_cents", "strike_cents", "t_days", "r_bps", "q_bps", "sigma_bps")
        missing = []
        for k in fields:
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        spot = u.int_in(d.get("spot_cents"), 1, 10 ** 15)
        strike = u.int_in(d.get("strike_cents"), 1, 10 ** 15)
        t_days = u.int_in(d.get("t_days"), 1, 36500)
        r_bps = u.int_in(d.get("r_bps"), -100000, 100000)
        q_bps = u.int_in(d.get("q_bps"), -100000, 100000)
        sigma_bps = u.int_in(d.get("sigma_bps"), 1, 100000)
        if spot is None or strike is None or t_days is None or r_bps is None or q_bps is None or sigma_bps is None:
            return u.inv(tid, "bad_field")
        from decimal import Decimal, localcontext, ROUND_HALF_EVEN
        with localcontext() as ctx:
            ctx.prec = 90
            PI = Decimal("3.1415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421170679")
            def to_scaled(x, scale):
                return int((x * Decimal(scale)).to_integral_value(rounding=ROUND_HALF_EVEN))
            def erf_series(z):
                if z == 0:
                    return Decimal(0)
                if z > 7:
                    return Decimal(1)
                if z < -7:
                    return Decimal(-1)
                zz = z * z
                a = z
                s = z
                k = 0
                while k < 500:
                    k += 1
                    a = -a * zz / Decimal(k) * Decimal(2 * k - 1) / Decimal(2 * k + 1)
                    s += a
                    if abs(a) < Decimal("1e-80"):
                        break
                return Decimal(2) * s / PI.sqrt()
            def cdf(x):
                return (Decimal(1) + erf_series(x / Decimal(2).sqrt())) / Decimal(2)
            S = Decimal(spot) / Decimal(100)
            K = Decimal(strike) / Decimal(100)
            T = Decimal(t_days) / Decimal(365)
            r = Decimal(r_bps) / Decimal(10000)
            q = Decimal(q_bps) / Decimal(10000)
            sigma = Decimal(sigma_bps) / Decimal(10000)
            root_t = T.sqrt()
            d1 = ((S / K).ln() + (r - q + sigma * sigma / Decimal(2)) * T) / (sigma * root_t)
            d2 = d1 - sigma * root_t
            discount_q = (-q * T).exp()
            discount_r = (-r * T).exp()
            cdf_d1 = cdf(d1)
            cdf_d2 = cdf(d2)
            cdf_md1 = cdf(-d1)
            cdf_md2 = cdf(-d2)
            call = S * discount_q * cdf_d1 - K * discount_r * cdf_d2
            put = call - S * discount_q + K * discount_r
            pdf_d1 = (-d1 * d1 / Decimal(2)).exp() / (Decimal(2) * PI).sqrt()
            delta_call = discount_q * cdf_d1
            delta_put = delta_call - discount_q
            gamma = discount_q * pdf_d1 / (S * sigma * root_t)
            vega = S * discount_q * pdf_d1 * root_t
            theta_call = -(S * discount_q * pdf_d1 * sigma) / (Decimal(2) * root_t) - r * K * discount_r * cdf_d2 + q * S * discount_q * cdf_d1
            theta_put = -(S * discount_q * pdf_d1 * sigma) / (Decimal(2) * root_t) + r * K * discount_r * cdf_md2 - q * S * discount_q * cdf_md1
            rho_call = K * T * discount_r * cdf_d2
            rho_put = -K * T * discount_r * cdf_md2
            parity = call - put - (S * discount_q - K * discount_r)
            return {
                "task_id": tid,
                "status": "valid",
                "call_price_cents": to_scaled(call, 100),
                "put_price_cents": to_scaled(put, 100),
                "delta_call_scaled": to_scaled(delta_call, 1000000),
                "delta_put_scaled": to_scaled(delta_put, 1000000),
                "gamma_scaled": to_scaled(gamma, 1000000),
                "vega_scaled": to_scaled(vega, 1000000),
                "theta_call_scaled": to_scaled(theta_call, 1000000),
                "theta_put_scaled": to_scaled(theta_put, 1000000),
                "rho_call_scaled": to_scaled(rho_call, 1000000),
                "rho_put_scaled": to_scaled(rho_put, 1000000),
                "parity_diff_scaled": to_scaled(parity, 100000000),
            }

    def check_bond_accrued(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        fields = ("par_cents", "coupon_bps", "clean_price_cents", "last_date", "settle_date", "next_date")
        missing = []
        for k in fields:
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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
        def feb_last(dt):
            y = dt.year
            if y % 400 == 0 or (y % 4 == 0 and y % 100 != 0):
                return 29
            return 28
        def thirty_360(a, b):
            y1, m1, d1 = a.year, a.month, a.day
            y2, m2, d2 = b.year, b.month, b.day
            a_feb = (m1 == 2 and d1 == feb_last(a))
            b_feb = (m2 == 2 and d2 == feb_last(b))
            if d1 == 31:
                d1 = 30
            if d2 == 31 and d1 == 30:
                d2 = 30
            if a_feb:
                d1 = 30
            if a_feb and b_feb:
                d2 = 30
            return 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1)
        actual = (settle - last).days
        coupon_period = (nxt - last).days
        d30 = thirty_360(last, settle)
        a30 = u.div_he(par * coupon * d30, 10000 * 360)
        aicma = u.div_he(par * coupon * actual, 10000 * coupon_period)
        a360 = u.div_he(par * coupon * actual, 10000 * 360)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_price_cents": clean,
            "days_30_360": d30,
            "days_act_act": actual,
            "days_act_360": actual,
            "accrued_30_360_cents": a30,
            "accrued_act_act_cents": aicma,
            "accrued_act_360_cents": a360,
            "dirty_30_360_cents": clean + a30,
            "dirty_act_act_cents": clean + aicma,
            "dirty_act_360_cents": clean + a360,
        }

    def check_bond_ytm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        fields = ("par_cents", "coupon_bps", "years", "price_cents", "shock_bps")
        missing = []
        for k in fields:
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        par = u.int_in(d.get("par_cents"), 1, 10 ** 15)
        coupon_bps = u.int_in(d.get("coupon_bps"), 0, 100000)
        years = u.int_in(d.get("years"), 1, 50)
        price = u.int_in(d.get("price_cents"), 1, 10 ** 15)
        shock_bps = u.int_in(d.get("shock_bps"), -10000, 10000)
        if par is None or coupon_bps is None or years is None or price is None or shock_bps is None:
            return u.inv(tid, "bad_field")
        from decimal import Decimal, localcontext, ROUND_HALF_EVEN
        with localcontext() as ctx:
            ctx.prec = 70
            def scaled(x):
                return int((x * Decimal(1000000)).to_integral_value(rounding=ROUND_HALF_EVEN))
            target = Decimal(price)
            par_dec = Decimal(par)
            periods = 2 * years
            coupon = par_dec * Decimal(coupon_bps) / Decimal(20000)
            def pval(ann_yield):
                factor = Decimal(1) + ann_yield / Decimal(2)
                disc = Decimal(1) / factor
                acc = Decimal(0)
                for k in range(1, periods + 1):
                    cf = coupon if k < periods else coupon + par_dec
                    acc += cf * disc
                    disc = disc / factor
                return acc
            lower = Decimal("-1.99")
            upper = Decimal("10")
            if target < pval(upper) or target > pval(lower):
                return u.inv(tid, "bad_field")
            for _ in range(260):
                mid = (lower + upper) / Decimal(2)
                if pval(mid) > target:
                    lower = mid
                else:
                    upper = mid
            y = (lower + upper) / Decimal(2)
            factor = Decimal(1) + y / Decimal(2)
            disc = Decimal(1) / factor
            total_pv = Decimal(0)
            weighted = Decimal(0)
            convex_sum = Decimal(0)
            for k in range(1, periods + 1):
                cf = coupon if k < periods else coupon + par_dec
                pv = cf * disc
                total_pv += pv
                weighted += (Decimal(k) / Decimal(2)) * pv
                convex_sum += cf * Decimal(k) * Decimal(k + 1) * disc
                disc = disc / factor
            macaulay = weighted / total_pv
            modified = macaulay / factor
            convexity = convex_sum / (factor * factor) / (Decimal(4) * total_pv)
            dv01 = modified * target * Decimal("0.0001")
            delta_y = Decimal(shock_bps) / Decimal(10000)
            if y + delta_y <= Decimal("-1.99"):
                return u.inv(tid, "bad_field")
            shocked = pval(y + delta_y)
            actual = shocked - target
            predicted = -modified * target * delta_y + Decimal("0.5") * convexity * target * delta_y * delta_y
            error = actual - predicted
            return {
                "task_id": tid,
                "status": "valid",
                "ytm_bps_scaled": scaled(y * Decimal(10000)),
                "macaulay_duration_scaled": scaled(macaulay),
                "modified_duration_scaled": scaled(modified),
                "convexity_scaled": scaled(convexity),
                "dv01_cents_scaled": scaled(dv01),
                "actual_change_cents_scaled": scaled(actual),
                "predicted_change_cents_scaled": scaled(predicted),
                "shock_error_cents_scaled": scaled(error),
            }

    def check_brinson(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        arr = d.get("sectors")
        if arr is None:
            return u.need(tid, ["sectors"])
        if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
            return u.inv(tid, "bad_field")
        data = []
        for entry in arr:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_field")
            s = u.str_id(entry.get("sector"), cap=80)
            wp = u.int_in(entry.get("wp"), 0, 10000)
            wb = u.int_in(entry.get("wb"), 0, 10000)
            rp = u.int_in(entry.get("rp"), -100000, 100000)
            rb = u.int_in(entry.get("rb"), -100000, 100000)
            if s is None or wp is None or wb is None or rp is None or rb is None:
                return u.inv(tid, "bad_field")
            data.append((wp, wb, rp, rb))
        if sum(a for a, b, c, e in data) != 10000 or sum(b for a, b, c, e in data) != 10000:
            return u.inv(tid, "bad_field")
        allocation = 0
        selection = 0
        interaction = 0
        pr = 0
        br = 0
        for wp, wb, rp, rb in data:
            allocation += (wp - wb) * rb
            selection += wb * (rp - rb)
            interaction += (wp - wb) * (rp - rb)
            pr += wp * rp
            br += wb * rb
        active = pr - br
        return {
            "task_id": tid,
            "status": "valid",
            "allocation_scaled": allocation,
            "selection_scaled": selection,
            "interaction_scaled": interaction,
            "portfolio_return_scaled": pr,
            "benchmark_return_scaled": br,
            "active_return_scaled": active,
            "tie_diff_scaled": allocation + selection + interaction - active,
            "sector_count": len(data),
        }

    CHECK_FNS = {
        "fin-tres-bank-aa-822-fee-audit": check_bank,
        "fin-tres-black-scholes-greeks": check_bsm,
        "fin-tres-bond-accrued-clean-dirty": check_bond_accrued,
        "fin-tres-bond-ytm-dur-convexity": check_bond_ytm,
        "fin-tres-brinson-fachler-attrib": check_brinson,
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
