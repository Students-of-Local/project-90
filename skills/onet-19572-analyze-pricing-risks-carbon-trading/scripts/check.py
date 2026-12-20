#!/usr/bin/env python3
"""Clean-room independent verifier for onet-19572-analyze-pricing-risks-carbon-trading."""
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
  "onet-19572-analyze-pricing-risks-carbon-trading": "onet-19572-analyze-pricing-risks-carbon-trading",
  "onet-19576-develop-tools-assess-green-technologies": "onet-19576-develop-tools-assess-green-technologies",
  "onet-19997-identify-cost-reduction-process-improvement": "onet-19997-identify-cost-reduction-process-improvement",
  "onet-20000-design-comprehensive-supply-chains-minimize": "onet-20000-design-comprehensive-supply-chains-minimize",
  "onet-20141-process-loan-applications": "onet-20141-process-loan-applications",
  "onet-20168-monitor-financial-details-cash-flow": "onet-20168-monitor-financial-details-cash-flow",
  "onet-20172-prepare-budgets-bids-contracts": "onet-20172-prepare-budgets-bids-contracts",
  "onet-20175-review-recommend-approve-contracts-cost": "onet-20175-review-recommend-approve-contracts-cost",
  "onet-20188-monitor-financial-market-trends-client": "onet-20188-monitor-financial-market-trends-client",
  "onet-20338-evaluate-construction-methods-cost-effectiveness": "onet-20338-evaluate-construction-methods-cost-effectiveness",
  "onet-20476-monitor-training-costs-prepare-budget": "onet-20476-monitor-training-costs-prepare-budget",
  "onet-20699-review-financial-statements-sales-activity": "onet-20699-review-financial-statements-sales-activity",
  "onet-20719-prepare-reports-investigations-equal-opportunity": "onet-20719-prepare-reports-investigations-equal-opportunity",
  "onet-20846-collect-historical-cost-data-estimate": "onet-20846-collect-historical-cost-data-estimate",
  "onet-20948-forecast-material-costs-develop-standard": "onet-20948-forecast-material-costs-develop-standard",
  "onet-21039-develop-cost-reduction-strategies-savings": "onet-21039-develop-cost-reduction-strategies-savings",
  "onet-21251-develop-fundraising-activity-plans-maximize": "onet-21251-develop-fundraising-activity-plans-maximize",
  "onet-21306-review-financial-reports-efficiency-quality": "onet-21306-review-financial-reports-efficiency-quality",
  "onet-21314-prepare-operational-risk-reports-management": "onet-21314-prepare-operational-risk-reports-management",
  "onet-21315-evaluate-data-pertaining-costs-plan": "onet-21315-evaluate-data-pertaining-costs-plan"
}
REQ_FIELDS = {
  "onet-19572-analyze-pricing-risks-carbon-trading": [
    "tons",
    "spot_c",
    "fwd_c",
    "var_bps"
  ],
  "onet-19576-develop-tools-assess-green-technologies": [
    "capex",
    "grant_c",
    "co2_t",
    "yr_sav"
  ],
  "onet-19997-identify-cost-reduction-process-improvement": [
    "old_unit",
    "new_unit",
    "vol_yr",
    "setup_c"
  ],
  "onet-20000-design-comprehensive-supply-chains-minimize": [
    "miles",
    "g_per_mi",
    "rate_mi",
    "loads"
  ],
  "onet-20141-process-loan-applications": [
    "req_amt",
    "docs_req",
    "docs_got",
    "fico"
  ],
  "onet-20168-monitor-financial-details-cash-flow": [
    "beg_cash",
    "receipts",
    "disb",
    "min_cash"
  ],
  "onet-20172-prepare-budgets-bids-contracts": [
    "mat_c",
    "lab_c",
    "oh_bps",
    "mgn_bps"
  ],
  "onet-20175-review-recommend-approve-contracts-cost": [
    "est_c",
    "bid_c",
    "auth_lim"
  ],
  "onet-20188-monitor-financial-market-trends-client": [
    "idx_prev",
    "idx_curr",
    "beta_x100",
    "port_v"
  ],
  "onet-20338-evaluate-construction-methods-cost-effectiveness": [
    "sqft",
    "m1_sqft",
    "m2_sqft",
    "m1_days",
    "m2_days"
  ],
  "onet-20476-monitor-training-costs-prepare-budget": [
    "budget",
    "spent",
    "staff",
    "trained"
  ],
  "onet-20699-review-financial-statements-sales-activity": [
    "gross_s",
    "returns",
    "disc_c",
    "quota"
  ],
  "onet-20719-prepare-reports-investigations-equal-opportunity": [
    "claims",
    "closed",
    "subst",
    "avg_days"
  ],
  "onet-20846-collect-historical-cost-data-estimate": [
    "y1_c",
    "y2_c",
    "y3_c",
    "inf_bps"
  ],
  "onet-20948-forecast-material-costs-develop-standard": [
    "qty_u",
    "std_p",
    "act_p"
  ],
  "onet-21039-develop-cost-reduction-strategies-savings": [
    "base_exp",
    "tgt_bps",
    "ach_sav"
  ],
  "onet-21251-develop-fundraising-activity-plans-maximize": [
    "donors",
    "avg_gift",
    "evt_cost"
  ],
  "onet-21306-review-financial-reports-efficiency-quality": [
    "sec_bud",
    "sec_act",
    "inc_cnt",
    "sla_met"
  ],
  "onet-21314-prepare-operational-risk-reports-management": [
    "events",
    "gross_l",
    "ins_rec",
    "cap_res"
  ],
  "onet-21315-evaluate-data-pertaining-costs-plan": [
    "dept_cnt",
    "avg_cost",
    "grw_bps",
    "cap_bud"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-19572-analyze-pricing-risks-carbon-trading": [
    "fwd_c",
    "spot_c",
    "tons",
    "var_bps"
  ],
  "onet-19576-develop-tools-assess-green-technologies": [
    "capex",
    "co2_t",
    "grant_c",
    "yr_sav"
  ],
  "onet-19997-identify-cost-reduction-process-improvement": [
    "new_unit",
    "old_unit",
    "setup_c",
    "vol_yr"
  ],
  "onet-20000-design-comprehensive-supply-chains-minimize": [
    "g_per_mi",
    "loads",
    "miles",
    "rate_mi"
  ],
  "onet-20141-process-loan-applications": [
    "docs_got",
    "docs_req",
    "fico",
    "req_amt"
  ],
  "onet-20168-monitor-financial-details-cash-flow": [
    "beg_cash",
    "disb",
    "min_cash",
    "receipts"
  ],
  "onet-20172-prepare-budgets-bids-contracts": [
    "lab_c",
    "mat_c",
    "mgn_bps",
    "oh_bps"
  ],
  "onet-20175-review-recommend-approve-contracts-cost": [
    "auth_lim",
    "bid_c",
    "est_c"
  ],
  "onet-20188-monitor-financial-market-trends-client": [
    "beta_x100",
    "idx_curr",
    "idx_prev",
    "port_v"
  ],
  "onet-20338-evaluate-construction-methods-cost-effectiveness": [
    "m1_days",
    "m1_sqft",
    "m2_days",
    "m2_sqft",
    "sqft"
  ],
  "onet-20476-monitor-training-costs-prepare-budget": [
    "budget",
    "spent",
    "staff",
    "trained"
  ],
  "onet-20699-review-financial-statements-sales-activity": [
    "disc_c",
    "gross_s",
    "quota",
    "returns"
  ],
  "onet-20719-prepare-reports-investigations-equal-opportunity": [
    "avg_days",
    "claims",
    "closed",
    "subst"
  ],
  "onet-20846-collect-historical-cost-data-estimate": [
    "inf_bps",
    "y1_c",
    "y2_c",
    "y3_c"
  ],
  "onet-20948-forecast-material-costs-develop-standard": [
    "act_p",
    "qty_u",
    "std_p"
  ],
  "onet-21039-develop-cost-reduction-strategies-savings": [
    "ach_sav",
    "base_exp",
    "tgt_bps"
  ],
  "onet-21251-develop-fundraising-activity-plans-maximize": [
    "avg_gift",
    "donors",
    "evt_cost"
  ],
  "onet-21306-review-financial-reports-efficiency-quality": [
    "inc_cnt",
    "sec_act",
    "sec_bud",
    "sla_met"
  ],
  "onet-21314-prepare-operational-risk-reports-management": [
    "cap_res",
    "events",
    "gross_l",
    "ins_rec"
  ],
  "onet-21315-evaluate-data-pertaining-costs-plan": [
    "avg_cost",
    "cap_bud",
    "dept_cnt",
    "grw_bps"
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

    def fn_check_crb_trd(tid, d, u):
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
        t = u.int_in(d["tons"], 1, 10**7)
        s = u.int_in(d["spot_c"], 1, 10**7)
        f = u.int_in(d["fwd_c"], 1, 10**7)
        v = u.int_in(d["var_bps"], 0, 5000)
        if any(x is None for x in (t, s, f, v)):
            return u.inv(tid, "bad_input")
        val = s * t
        diff = f - s
        risk = rhe(v * val, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "notional": val,
            "basis_c": diff,
            "var_cents": risk,
        }

    def fn_check_grn_tch(tid, d, u):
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
        c = u.int_in(d["capex"], 1, 10**12)
        g = u.int_in(d["grant_c"], 0, 10**12)
        t = u.int_in(d["co2_t"], 1, 10**8)
        s = u.int_in(d["yr_sav"], 1, 10**11)
        if any(v is None for v in (c, g, t, s)):
            return u.inv(tid, "bad_input")
        out = c - g if c > g else 0
        abate = he(out, t)
        yrs = he(10 * out, s)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cap": out,
            "cost_ton": abate,
            "pay_x10": yrs,
        }

    def fn_check_log_opt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["old_unit"], 1, 10**8)
        n = u.int_in(d["new_unit"], 1, 10**8)
        v = u.int_in(d["vol_yr"], 1, 10**7)
        s = u.int_in(d["setup_c"], 0, 10**11)
        if any(x is None for x in (o, n, v, s)):
            return u.inv(tid, "bad_input")
        sav = v * (o - n)
        net = sav - s
        return {
            "task_id": tid,
            "status": "valid",
            "yr_sav": sav,
            "net_yr1": net,
            "worth_it": sav > s,
        }

    def fn_check_eco_chn(tid, d, u):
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
        m = u.int_in(d["miles"], 1, 10**6)
        g = u.int_in(d["g_per_mi"], 1, 10**5)
        r = u.int_in(d["rate_mi"], 1, 10**6)
        l = u.int_in(d["loads"], 1, 10**5)
        if any(v is None for v in (m, g, r, l)):
            return u.inv(tid, "bad_input")
        dist = l * m
        em = rhe(g * dist, 1000)
        frt = r * dist
        return {
            "task_id": tid,
            "status": "valid",
            "total_mi": dist,
            "co2_kg": em,
            "total_cost": frt,
        }

    def fn_check_ln_prc(tid, d, u):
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
        a = u.int_in(d["req_amt"], 1, 10**11)
        r = u.int_in(d["docs_req"], 1, 100)
        g = u.int_in(d["docs_got"], 0, 100)
        f = u.int_in(d["fico"], 300, 850)
        if any(x is None for x in (a, r, g, f)) or g > r:
            return u.inv(tid, "bad_input")
        gap = r - g
        pct = he(10000 * g, r)
        ok = not (gap > 0 or f < 640)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_docs": gap,
            "doc_bps": pct,
            "ready_uw": ok,
        }

    CHECK_FNS = {
        "onet-19572-analyze-pricing-risks-carbon-trading": fn_check_crb_trd,
        "onet-19576-develop-tools-assess-green-technologies": fn_check_grn_tch,
        "onet-19997-identify-cost-reduction-process-improvement": fn_check_log_opt,
        "onet-20000-design-comprehensive-supply-chains-minimize": fn_check_eco_chn,
        "onet-20141-process-loan-applications": fn_check_ln_prc,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_cf_mon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["beg_cash"], 0, 10**12)
        r = u.int_in(d["receipts"], 0, 10**12)
        p = u.int_in(d["disb"], 0, 10**12)
        m = u.int_in(d["min_cash"], 0, 10**12)
        if any(x is None for x in (b, r, p, m)):
            return u.inv(tid, "bad_input")
        bal = (r + b) - p
        gap = bal - m
        return {
            "task_id": tid,
            "status": "valid",
            "end_cash": bal,
            "buf_cents": gap,
            "healthy": gap >= 0,
        }

    def fn_check_bid_prp(tid, d, u):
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
        m = u.int_in(d["mat_c"], 0, 10**11)
        l = u.int_in(d["lab_c"], 0, 10**11)
        o = u.int_in(d["oh_bps"], 0, 5000)
        g = u.int_in(d["mgn_bps"], 0, 5000)
        if any(v is None for v in (m, l, o, g)):
            return u.inv(tid, "bad_input")
        base = l + m
        tot = base + rhe(o * base, 10000)
        quote = tot + rhe(g * tot, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "direct_cost": base,
            "total_cost": tot,
            "bid_price": quote,
        }

    def fn_check_cnt_app(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["est_c"], 1, 10**12)
        b = u.int_in(d["bid_c"], 1, 10**12)
        l = u.int_in(d["auth_lim"], 1, 10**12)
        if any(x is None for x in (e, b, l)):
            return u.inv(tid, "bad_input")
        delta = b - e
        in_lim = not (b > l)
        ok = in_lim and (delta <= 0)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": delta,
            "within_auth": in_lim,
            "approve": ok,
        }

    def fn_check_mkt_trn(tid, d, u):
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
        p0 = u.int_in(d["idx_prev"], 1, 10**8)
        p1 = u.int_in(d["idx_curr"], 1, 10**8)
        b = u.int_in(d["beta_x100"], 0, 500)
        v = u.int_in(d["port_v"], 1, 10**12)
        if any(x is None for x in (p0, p1, b, v)):
            return u.inv(tid, "bad_input")
        chg = rhe(10000 * (p1 - p0), p0)
        adj = rhe(b * chg, 100)
        imp = rhe(adj * v, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "idx_bps": chg,
            "exp_bps": adj,
            "est_pnl": imp,
        }

    def fn_check_cst_mth(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["sqft"], 1, 10**7)
        r1 = u.int_in(d["m1_sqft"], 1, 10**7)
        r2 = u.int_in(d["m2_sqft"], 1, 10**7)
        t1 = u.int_in(d["m1_days"], 1, 5000)
        t2 = u.int_in(d["m2_days"], 1, 5000)
        if any(x is None for x in (a, r1, r2, t1, t2)):
            return u.inv(tid, "bad_input")
        tot1 = r1 * a
        tot2 = r2 * a
        diff = tot1 - tot2
        win = not (tot2 > tot1 or t2 > t1)
        return {
            "task_id": tid,
            "status": "valid",
            "m1_cost": tot1,
            "m2_cost": tot2,
            "m2_sav": diff,
            "m2_better": win,
        }

    CHECK_FNS = {
        "onet-20168-monitor-financial-details-cash-flow": fn_check_cf_mon,
        "onet-20172-prepare-budgets-bids-contracts": fn_check_bid_prp,
        "onet-20175-review-recommend-approve-contracts-cost": fn_check_cnt_app,
        "onet-20188-monitor-financial-market-trends-client": fn_check_mkt_trn,
        "onet-20338-evaluate-construction-methods-cost-effectiveness": fn_check_cst_mth,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_trn_bud(tid, d, u):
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
        b = u.int_in(d["budget"], 1, 10**11)
        s = u.int_in(d["spent"], 0, 10**11)
        n = u.int_in(d["staff"], 1, 10**6)
        t = u.int_in(d["trained"], 1, 10**6)
        if any(x is None for x in (b, s, n, t)) or t > n:
            return u.inv(tid, "bad_input")
        left = b - s
        unit = rhe(s, t)
        rate = rhe(10000 * t, n)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_bud": left,
            "cost_per": unit,
            "cov_bps": rate,
        }

    def fn_check_sls_rev(tid, d, u):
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
        g = u.int_in(d["gross_s"], 1, 10**12)
        r = u.int_in(d["returns"], 0, 10**12)
        c = u.int_in(d["disc_c"], 0, 10**12)
        q = u.int_in(d["quota"], 1, 10**12)
        if any(v is None for v in (g, r, c, q)) or c + r > g:
            return u.inv(tid, "bad_input")
        net = g - (r + c)
        pct = he(10000 * net, q)
        return {
            "task_id": tid,
            "status": "valid",
            "net_sales": net,
            "att_bps": pct,
            "hit_quota": not (net < q),
        }

    def fn_check_eeo_rpt(tid, d, u):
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
        n = u.int_in(d["claims"], 1, 10**5)
        c = u.int_in(d["closed"], 0, 10**5)
        s = u.int_in(d["subst"], 0, 10**5)
        t = u.int_in(d["avg_days"], 1, 1000)
        if any(x is None for x in (n, c, s, t)) or c > n or s > c:
            return u.inv(tid, "bad_input")
        rem = n - c
        rate = rhe(10000 * c, n)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": rem,
            "close_bps": rate,
            "sla_ok": not (t > 45),
        }

    def fn_check_hst_cst(tid, d, u):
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
        a = u.int_in(d["y1_c"], 1, 10**11)
        b = u.int_in(d["y2_c"], 1, 10**11)
        c = u.int_in(d["y3_c"], 1, 10**11)
        r = u.int_in(d["inf_bps"], 0, 5000)
        if any(v is None for v in (a, b, c, r)):
            return u.inv(tid, "bad_input")
        mean_c = he(c + b + a, 3)
        proj = mean_c + he(r * mean_c, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_cost": mean_c,
            "est_next": proj,
            "rising": c - a > 0,
        }

    def fn_check_mat_std(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["qty_u"], 1, 10**7)
        s = u.int_in(d["std_p"], 1, 10**8)
        a = u.int_in(d["act_p"], 1, 10**8)
        if any(x is None for x in (q, s, a)):
            return u.inv(tid, "bad_input")
        base = s * q
        var = q * (a - s)
        return {
            "task_id": tid,
            "status": "valid",
            "std_tot": base,
            "price_var": var,
            "unfavorable": var > 0,
        }

    CHECK_FNS = {
        "onet-20476-monitor-training-costs-prepare-budget": fn_check_trn_bud,
        "onet-20699-review-financial-statements-sales-activity": fn_check_sls_rev,
        "onet-20719-prepare-reports-investigations-equal-opportunity": fn_check_eeo_rpt,
        "onet-20846-collect-historical-cost-data-estimate": fn_check_hst_cst,
        "onet-20948-forecast-material-costs-develop-standard": fn_check_mat_std,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_cst_red(tid, d, u):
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
        b = u.int_in(d["base_exp"], 1, 10**12)
        t = u.int_in(d["tgt_bps"], 1, 5000)
        a = u.int_in(d["ach_sav"], 0, 10**12)
        if any(x is None for x in (b, t, a)):
            return u.inv(tid, "bad_input")
        goal = rhe(t * b, 10000)
        short = goal - a if goal > a else 0
        return {
            "task_id": tid,
            "status": "valid",
            "tgt_sav": goal,
            "sav_gap": short,
            "met_tgt": short == 0,
        }

    def fn_check_fnd_pln(tid, d, u):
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
        n = u.int_in(d["donors"], 1, 10**6)
        g = u.int_in(d["avg_gift"], 1, 10**9)
        c = u.int_in(d["evt_cost"], 1, 10**11)
        if any(v is None for v in (n, g, c)):
            return u.inv(tid, "bad_input")
        tot = g * n
        prof = tot - c
        ret = rhe(100 * prof, c)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_rev": tot,
            "net_rev": prof,
            "roi_x100": ret,
        }

    def fn_check_sec_fin(tid, d, u):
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
        b = u.int_in(d["sec_bud"], 1, 10**11)
        a = u.int_in(d["sec_act"], 0, 10**11)
        n = u.int_in(d["inc_cnt"], 1, 10**5)
        m = u.int_in(d["sla_met"], 0, 10**5)
        if any(x is None for x in (b, a, n, m)) or m > n:
            return u.inv(tid, "bad_input")
        diff = a - b
        rate = he(10000 * m, n)
        ok = not (diff > 0 or rate < 9000)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": diff,
            "sla_bps": rate,
            "pass_ops": ok,
        }

    def fn_check_opr_rsk(tid, d, u):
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
        e = u.int_in(d["events"], 1, 10**5)
        g = u.int_in(d["gross_l"], 1, 10**12)
        r = u.int_in(d["ins_rec"], 0, 10**12)
        c = u.int_in(d["cap_res"], 0, 10**12)
        if any(v is None for v in (e, g, r, c)) or g <= r:
            return u.inv(tid, "bad_input")
        loss = g - r
        ratio = rhe(10000 * c, loss)
        return {
            "task_id": tid,
            "status": "valid",
            "net_loss": loss,
            "cov_bps": ratio,
            "covered": not (c < loss),
        }

    def fn_check_cst_pln(tid, d, u):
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
        n = u.int_in(d["dept_cnt"], 1, 1000)
        a = u.int_in(d["avg_cost"], 1, 10**10)
        g = u.int_in(d["grw_bps"], 0, 5000)
        c = u.int_in(d["cap_bud"], 1, 10**12)
        if any(x is None for x in (n, a, g, c)):
            return u.inv(tid, "bad_input")
        sub = a * n
        nxt = sub + he(g * sub, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_tot": sub,
            "plan_tot": nxt,
            "within_cap": not (nxt > c),
        }

    CHECK_FNS = {
        "onet-21039-develop-cost-reduction-strategies-savings": fn_check_cst_red,
        "onet-21251-develop-fundraising-activity-plans-maximize": fn_check_fnd_pln,
        "onet-21306-review-financial-reports-efficiency-quality": fn_check_sec_fin,
        "onet-21314-prepare-operational-risk-reports-management": fn_check_opr_rsk,
        "onet-21315-evaluate-data-pertaining-costs-plan": fn_check_cst_pln,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Analyze pricing or risks of carbon trading products": "onet-19572-analyze-pricing-risks-carbon-trading",
  "Develop tools to assess green technologies or green financial products": "onet-19576-develop-tools-assess-green-technologies",
  "Identify cost-reduction or process-improvement logistic opportunities": "onet-19997-identify-cost-reduction-process-improvement",
  "Design comprehensive supply chains that minimize environmental impacts or costs": "onet-20000-design-comprehensive-supply-chains-minimize",
  "Process loan applications": "onet-20141-process-loan-applications",
  "Monitor financial activities and details": "onet-20168-monitor-financial-details-cash-flow",
  "Prepare budgets, bids, or contracts": "onet-20172-prepare-budgets-bids-contracts",
  "Review, recommend, or approve contracts or cost estimates": "onet-20175-review-recommend-approve-contracts-cost",
  "Monitor financial market trends to ensure that client plans are responsive": "onet-20188-monitor-financial-market-trends-client",
  "Evaluate construction methods and determine cost-effectiveness of plans, using computer models": "onet-20338-evaluate-construction-methods-cost-effectiveness",
  "Monitor training costs and prepare budget reports to justify expenditures": "onet-20476-monitor-training-costs-prepare-budget",
  "Review financial statements, sales or activity reports": "onet-20699-review-financial-statements-sales-activity",
  "Prepare reports related to investigations of equal opportunity complaints": "onet-20719-prepare-reports-investigations-equal-opportunity",
  "Collect historical cost data to estimate costs for current or future products": "onet-20846-collect-historical-cost-data-estimate",
  "Forecast material costs or develop standard cost lists": "onet-20948-forecast-material-costs-develop-standard",
  "Develop cost reduction strategies and savings plans": "onet-21039-develop-cost-reduction-strategies-savings",
  "Develop fundraising activity plans that maximize participation or contributions and minimize costs": "onet-21251-develop-fundraising-activity-plans-maximize",
  "Review financial reports to ensure efficiency and quality of security operations": "onet-21306-review-financial-reports-efficiency-quality",
  "Prepare operational or risk reports for management analysis": "onet-21314-prepare-operational-risk-reports-management",
  "Evaluate data pertaining to costs to plan budgets": "onet-21315-evaluate-data-pertaining-costs-plan"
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
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
