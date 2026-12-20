#!/usr/bin/env python3
"""Clean-room independent verifier for onet-1151-maintain-review-computerized-manual-records."""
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
  "onet-1151-maintain-review-computerized-manual-records": "onet-1151-maintain-review-computerized-manual-records",
  "onet-1217-maintain-records-event-aspects-financial": "onet-1217-maintain-records-event-aspects-financial",
  "onet-1250-analyze-credit-data-financial-statements": "onet-1250-analyze-credit-data-financial-statements",
  "onet-1251-prepare-reports-include-degree-risk": "onet-1251-prepare-reports-include-degree-risk",
  "onet-1252-evaluate-customer-records-recommend-payment": "onet-1252-evaluate-customer-records-recommend-payment",
  "onet-1254-complete-loan-applications-credit-analyses": "onet-1254-complete-loan-applications-credit-analyses",
  "onet-1255-generate-financial-ratios-computer-programs": "onet-1255-generate-financial-ratios-computer-programs",
  "onet-1257-compare-liquidity-profitability-credit-histories": "onet-1257-compare-liquidity-profitability-credit-histories",
  "onet-1259-analyze-financial-data-income-growth": "onet-1259-analyze-financial-data-income-growth",
  "onet-12871-manage-business-financial-affairs-clients": "onet-12871-manage-business-financial-affairs-clients",
  "onet-12890-prepare-correspondence-reports-inspections-invest": "onet-12890-prepare-correspondence-reports-inspections-invest",
  "onet-12891-examine-records-reports-documents-establish": "onet-12891-examine-records-reports-documents-establish",
  "onet-12904-analyze-financial-obtained-clients-strategies": "onet-12904-analyze-financial-obtained-clients-strategies",
  "onet-12909-implement-financial-planning-recommendations-refe": "onet-12909-implement-financial-planning-recommendations-refe",
  "onet-12913-prepare-interpret-clients-investment-performance": "onet-12913-prepare-interpret-clients-investment-performance",
  "onet-12919-conduct-seminars-workshops-financial-planning": "onet-12919-conduct-seminars-workshops-financial-planning",
  "onet-15370-create-maintain-sustainability-program-documents": "onet-15370-create-maintain-sustainability-program-documents",
  "onet-15373-write-distribute-financial-environmental-impact": "onet-15373-write-distribute-financial-environmental-impact",
  "onet-15377-evaluate-approve-proposals-sustainability-project": "onet-15377-evaluate-approve-proposals-sustainability-project",
  "onet-15667-perform-evaluate-research-detailed-company": "onet-15667-perform-evaluate-research-detailed-company"
}
REQ_FIELDS = {
  "onet-1151-maintain-review-computerized-manual-records": [
    "orders",
    "on_time",
    "spend",
    "defect_cnt"
  ],
  "onet-1217-maintain-records-event-aspects-financial": [
    "ticket_rev",
    "spon_rev",
    "venue_cost",
    "ops_cost"
  ],
  "onet-1250-analyze-credit-data-financial-statements": [
    "ebitda",
    "int_exp",
    "tot_debt"
  ],
  "onet-1251-prepare-reports-include-degree-risk": [
    "exposure",
    "pd_bps",
    "lgd_bps"
  ],
  "onet-1252-evaluate-customer-records-recommend-payment": [
    "balance",
    "months",
    "fee_cents"
  ],
  "onet-1254-complete-loan-applications-credit-analyses": [
    "req_amt",
    "down_pay",
    "ann_inc"
  ],
  "onet-1255-generate-financial-ratios-computer-programs": [
    "cur_ast",
    "cur_liab",
    "tot_eq",
    "net_inc"
  ],
  "onet-1257-compare-liquidity-profitability-credit-histories": [
    "cash",
    "ar",
    "ap",
    "ebit",
    "rev"
  ],
  "onet-1259-analyze-financial-data-income-growth": [
    "rev_prev",
    "rev_curr",
    "ni_prev",
    "ni_curr"
  ],
  "onet-12871-manage-business-financial-affairs-clients": [
    "inflows",
    "outflows",
    "fee_bps"
  ],
  "onet-12890-prepare-correspondence-reports-inspections-invest": [
    "items_chk",
    "findings",
    "critical"
  ],
  "onet-12891-examine-records-reports-documents-establish": [
    "ledger_val",
    "stmt_val",
    "tol_cents"
  ],
  "onet-12904-analyze-financial-obtained-clients-strategies": [
    "assets",
    "liabs",
    "sav_mo",
    "goal_nw"
  ],
  "onet-12909-implement-financial-planning-recommendations-refe": [
    "port_val",
    "tgt_eq_bps",
    "cur_eq"
  ],
  "onet-12913-prepare-interpret-clients-investment-performance": [
    "beg_val",
    "end_val",
    "net_flow",
    "bench_bps"
  ],
  "onet-12919-conduct-seminars-workshops-financial-planning": [
    "attendees",
    "reg_fee",
    "mat_cost",
    "room_cost"
  ],
  "onet-15370-create-maintain-sustainability-program-documents": [
    "grant_bud",
    "spent",
    "milestones",
    "done_ms"
  ],
  "onet-15373-write-distribute-financial-environmental-impact": [
    "base_co2",
    "curr_co2",
    "cost_saved"
  ],
  "onet-15377-evaluate-approve-proposals-sustainability-project": [
    "capex",
    "ann_sav",
    "max_pay_yr"
  ],
  "onet-15667-perform-evaluate-research-detailed-company": [
    "mkt_cap",
    "tot_debt",
    "cash",
    "ebitda"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-1151-maintain-review-computerized-manual-records": [
    "defect_cnt",
    "on_time",
    "orders",
    "spend"
  ],
  "onet-1217-maintain-records-event-aspects-financial": [
    "ops_cost",
    "spon_rev",
    "ticket_rev",
    "venue_cost"
  ],
  "onet-1250-analyze-credit-data-financial-statements": [
    "ebitda",
    "int_exp",
    "tot_debt"
  ],
  "onet-1251-prepare-reports-include-degree-risk": [
    "exposure",
    "lgd_bps",
    "pd_bps"
  ],
  "onet-1252-evaluate-customer-records-recommend-payment": [
    "balance",
    "fee_cents",
    "months"
  ],
  "onet-1254-complete-loan-applications-credit-analyses": [
    "ann_inc",
    "down_pay",
    "req_amt"
  ],
  "onet-1255-generate-financial-ratios-computer-programs": [
    "cur_ast",
    "cur_liab",
    "net_inc",
    "tot_eq"
  ],
  "onet-1257-compare-liquidity-profitability-credit-histories": [
    "ap",
    "ar",
    "cash",
    "ebit",
    "rev"
  ],
  "onet-1259-analyze-financial-data-income-growth": [
    "ni_curr",
    "ni_prev",
    "rev_curr",
    "rev_prev"
  ],
  "onet-12871-manage-business-financial-affairs-clients": [
    "fee_bps",
    "inflows",
    "outflows"
  ],
  "onet-12890-prepare-correspondence-reports-inspections-invest": [
    "critical",
    "findings",
    "items_chk"
  ],
  "onet-12891-examine-records-reports-documents-establish": [
    "ledger_val",
    "stmt_val",
    "tol_cents"
  ],
  "onet-12904-analyze-financial-obtained-clients-strategies": [
    "assets",
    "goal_nw",
    "liabs",
    "sav_mo"
  ],
  "onet-12909-implement-financial-planning-recommendations-refe": [
    "cur_eq",
    "port_val",
    "tgt_eq_bps"
  ],
  "onet-12913-prepare-interpret-clients-investment-performance": [
    "beg_val",
    "bench_bps",
    "end_val",
    "net_flow"
  ],
  "onet-12919-conduct-seminars-workshops-financial-planning": [
    "attendees",
    "mat_cost",
    "reg_fee",
    "room_cost"
  ],
  "onet-15370-create-maintain-sustainability-program-documents": [
    "done_ms",
    "grant_bud",
    "milestones",
    "spent"
  ],
  "onet-15373-write-distribute-financial-environmental-impact": [
    "base_co2",
    "cost_saved",
    "curr_co2"
  ],
  "onet-15377-evaluate-approve-proposals-sustainability-project": [
    "ann_sav",
    "capex",
    "max_pay_yr"
  ],
  "onet-15667-perform-evaluate-research-detailed-company": [
    "cash",
    "ebitda",
    "mkt_cap",
    "tot_debt"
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

    def fn_check_pur_rec(tid, d, u):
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
        n = u.int_in(d["orders"], 1, 10**6)
        t = u.int_in(d["on_time"], 0, 10**6)
        s = u.int_in(d["spend"], 1, 10**12)
        f = u.int_in(d["defect_cnt"], 0, 10**6)
        if any(x is None for x in (n, t, s, f)) or t > n:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * t, n)
        unit = rhe(s, n)
        ok = not (rate < 9500 or f > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "otd_bps": rate,
            "avg_order": unit,
            "vendor_ok": ok,
        }

    def fn_check_evt_fin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["ticket_rev"], 0, 10**11)
        b = u.int_in(d["spon_rev"], 0, 10**11)
        c = u.int_in(d["venue_cost"], 0, 10**11)
        e = u.int_in(d["ops_cost"], 0, 10**11)
        if any(v is None for v in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        inc = b + a
        out = e + c
        res = inc - out
        return {
            "task_id": tid,
            "status": "valid",
            "total_rev": inc,
            "total_cost": out,
            "net_evt": res,
            "profitable": inc >= out,
        }

    def fn_check_crd_rsk(tid, d, u):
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
        e = u.int_in(d["ebitda"], 1, 10**12)
        i = u.int_in(d["int_exp"], 1, 10**11)
        b = u.int_in(d["tot_debt"], 0, 10**12)
        if any(x is None for x in (e, i, b)):
            return u.inv(tid, "bad_input")
        cov = he(100 * e, i)
        mult = he(100 * b, e)
        ig = not (cov < 300 or mult > 350)
        return {
            "task_id": tid,
            "status": "valid",
            "icr_x100": cov,
            "lev_x100": mult,
            "inv_grade": ig,
        }

    def fn_check_rsk_rpt(tid, d, u):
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
        e = u.int_in(d["exposure"], 1, 10**12)
        p = u.int_in(d["pd_bps"], 0, 10000)
        l = u.int_in(d["lgd_bps"], 0, 10000)
        if any(v is None for v in (e, p, l)):
            return u.inv(tid, "bad_input")
        bps = rhe(l * p, 10000)
        loss = rhe(e * l * p, 100000000)
        return {
            "task_id": tid,
            "status": "valid",
            "el_bps": bps,
            "el_cents": loss,
            "high_risk": not (bps < 200),
        }

    def fn_check_pay_pln(tid, d, u):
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
        b = u.int_in(d["balance"], 1, 10**11)
        m = u.int_in(d["months"], 1, 120)
        f = u.int_in(d["fee_cents"], 0, 10**9)
        if any(x is None for x in (b, m, f)):
            return u.inv(tid, "bad_input")
        due = f + b
        inst = he(due, m)
        diff = due - m * inst
        return {
            "task_id": tid,
            "status": "valid",
            "total_due": due,
            "mo_pay": inst,
            "rem_cents": diff,
        }

    CHECK_FNS = {
        "onet-1151-maintain-review-computerized-manual-records": fn_check_pur_rec,
        "onet-1217-maintain-records-event-aspects-financial": fn_check_evt_fin,
        "onet-1250-analyze-credit-data-financial-statements": fn_check_crd_rsk,
        "onet-1251-prepare-reports-include-degree-risk": fn_check_rsk_rpt,
        "onet-1252-evaluate-customer-records-recommend-payment": fn_check_pay_pln,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_ln_app(tid, d, u):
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
        r = u.int_in(d["req_amt"], 1, 10**11)
        p = u.int_in(d["down_pay"], 0, 10**11)
        i = u.int_in(d["ann_inc"], 1, 10**11)
        if any(x is None for x in (r, p, i)) or p > r:
            return u.inv(tid, "bad_input")
        loan = r - p
        dp_r = rhe(10000 * p, r)
        inc_r = rhe(100 * loan, i)
        return {
            "task_id": tid,
            "status": "valid",
            "net_loan": loan,
            "down_bps": dp_r,
            "lti_x100": inc_r,
        }

    def fn_check_fin_rat(tid, d, u):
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
        a = u.int_in(d["cur_ast"], 0, 10**12)
        l = u.int_in(d["cur_liab"], 1, 10**12)
        e = u.int_in(d["tot_eq"], 1, 10**12)
        n = u.int_in(d["net_inc"], -10**11, 10**12)
        if any(v is None for v in (a, l, e, n)):
            return u.inv(tid, "bad_input")
        rat = rhe(100 * a, l)
        ret = rhe(10000 * n, e)
        return {
            "task_id": tid,
            "status": "valid",
            "cur_x100": rat,
            "roe_bps": ret,
            "liquid": not (rat < 150),
        }

    def fn_check_liq_cmp(tid, d, u):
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
        c = u.int_in(d["cash"], 0, 10**12)
        r = u.int_in(d["ar"], 0, 10**12)
        p = u.int_in(d["ap"], 1, 10**12)
        e = u.int_in(d["ebit"], -10**11, 10**12)
        s = u.int_in(d["rev"], 1, 10**12)
        if any(x is None for x in (c, r, p, e, s)):
            return u.inv(tid, "bad_input")
        liq = rhe(100 * (r + c), p)
        mgn = rhe(10000 * e, s)
        ok = not (liq < 100 or mgn < 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "quick_x100": liq,
            "op_bps": mgn,
            "strong": ok,
        }

    def fn_check_inc_grw(tid, d, u):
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
        a = u.int_in(d["rev_prev"], 1, 10**12)
        b = u.int_in(d["rev_curr"], 1, 10**12)
        c = u.int_in(d["ni_prev"], 1, 10**12)
        e = u.int_in(d["ni_curr"], -10**11, 10**12)
        if any(v is None for v in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        dr = b - a
        dn = e - c
        gr = rhe(10000 * dr, a)
        gn = rhe(10000 * dn, c)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_grw_bps": gr,
            "ni_grw_bps": gn,
            "expanding": dr > 0 and dn > 0,
        }

    def fn_check_cli_fin(tid, d, u):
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
        i = u.int_in(d["inflows"], 0, 10**12)
        o = u.int_in(d["outflows"], 0, 10**12)
        f = u.int_in(d["fee_bps"], 0, 2000)
        if any(x is None for x in (i, o, f)):
            return u.inv(tid, "bad_input")
        cf = i - o
        mf = he(f * i, 10000)
        rem = i - o - mf
        return {
            "task_id": tid,
            "status": "valid",
            "net_cf": cf,
            "mgmt_fee": mf,
            "after_fee": rem,
        }

    CHECK_FNS = {
        "onet-1254-complete-loan-applications-credit-analyses": fn_check_ln_app,
        "onet-1255-generate-financial-ratios-computer-programs": fn_check_fin_rat,
        "onet-1257-compare-liquidity-profitability-credit-histories": fn_check_liq_cmp,
        "onet-1259-analyze-financial-data-income-growth": fn_check_inc_grw,
        "onet-12871-manage-business-financial-affairs-clients": fn_check_cli_fin,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_ins_rpt(tid, d, u):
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
        n = u.int_in(d["items_chk"], 1, 10**6)
        f = u.int_in(d["findings"], 0, 10**6)
        c = u.int_in(d["critical"], 0, 10**6)
        if any(x is None for x in (n, f, c)) or f > n or c > f:
            return u.inv(tid, "bad_input")
        ok = n - f
        rate = rhe(10000 * ok, n)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_cnt": ok,
            "pass_bps": rate,
            "escalate": c != 0,
        }

    def fn_check_doc_exm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["ledger_val"], -10**12, 10**12)
        s = u.int_in(d["stmt_val"], -10**12, 10**12)
        t = u.int_in(d["tol_cents"], 0, 10**9)
        if any(v is None for v in (l, s, t)):
            return u.inv(tid, "bad_input")
        gap = l - s
        mag = gap if gap >= 0 else -gap
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": gap,
            "abs_disc": mag,
            "reconciled": not (mag > t),
        }

    def fn_check_cli_str(tid, d, u):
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
        a = u.int_in(d["assets"], 0, 10**12)
        l = u.int_in(d["liabs"], 0, 10**12)
        s = u.int_in(d["sav_mo"], 1, 10**10)
        g = u.int_in(d["goal_nw"], 1, 10**12)
        if any(x is None for x in (a, l, s, g)):
            return u.inv(tid, "bad_input")
        worth = a - l
        short = g - worth if g > worth else 0
        m_est = he(short, s)
        return {
            "task_id": tid,
            "status": "valid",
            "net_worth": worth,
            "goal_gap": short,
            "mos_goal": m_est,
        }

    def fn_check_pln_imp(tid, d, u):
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
        p = u.int_in(d["port_val"], 1, 10**12)
        t = u.int_in(d["tgt_eq_bps"], 0, 10000)
        c = u.int_in(d["cur_eq"], 0, 10**12)
        if any(v is None for v in (p, t, c)) or c > p:
            return u.inv(tid, "bad_input")
        want = rhe(t * p, 10000)
        delta = want - c
        return {
            "task_id": tid,
            "status": "valid",
            "tgt_eq": want,
            "trade_eq": delta,
            "rebal_needed": not (delta == 0),
        }

    def fn_check_inv_prf(tid, d, u):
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
        b = u.int_in(d["beg_val"], 1, 10**12)
        e = u.int_in(d["end_val"], 0, 10**12)
        f = u.int_in(d["net_flow"], -10**11, 10**11)
        m = u.int_in(d["bench_bps"], -5000, 20000)
        if any(x is None for x in (b, e, f, m)):
            return u.inv(tid, "bad_input")
        pnl = e - (b + f)
        r_bps = rhe(10000 * pnl, b)
        return {
            "task_id": tid,
            "status": "valid",
            "gain_cents": pnl,
            "ret_bps": r_bps,
            "alpha_bps": r_bps - m,
        }

    CHECK_FNS = {
        "onet-12890-prepare-correspondence-reports-inspections-invest": fn_check_ins_rpt,
        "onet-12891-examine-records-reports-documents-establish": fn_check_doc_exm,
        "onet-12904-analyze-financial-obtained-clients-strategies": fn_check_cli_str,
        "onet-12909-implement-financial-planning-recommendations-refe": fn_check_pln_imp,
        "onet-12913-prepare-interpret-clients-investment-performance": fn_check_inv_prf,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_fin_sem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["attendees"], 1, 10000)
        f = u.int_in(d["reg_fee"], 0, 10**8)
        m = u.int_in(d["mat_cost"], 0, 10**7)
        r = u.int_in(d["room_cost"], 0, 10**9)
        if any(x is None for x in (n, f, m, r)):
            return u.inv(tid, "bad_input")
        inc = f * n
        exp = r + m * n
        return {
            "task_id": tid,
            "status": "valid",
            "gross_rev": inc,
            "total_cost": exp,
            "net_sem": inc - exp,
        }

    def fn_check_sus_doc(tid, d, u):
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
        g = u.int_in(d["grant_bud"], 1, 10**11)
        s = u.int_in(d["spent"], 0, 10**11)
        m = u.int_in(d["milestones"], 1, 1000)
        k = u.int_in(d["done_ms"], 0, 1000)
        if any(v is None for v in (g, s, m, k)) or k > m:
            return u.inv(tid, "bad_input")
        left = g - s
        pct = rhe(10000 * k, m)
        ok = not (left < 0 or pct < 5000)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_bud": left,
            "ms_bps": pct,
            "on_track": ok,
        }

    def fn_check_env_imp(tid, d, u):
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
        b = u.int_in(d["base_co2"], 1, 10**9)
        c = u.int_in(d["curr_co2"], 0, 10**9)
        s = u.int_in(d["cost_saved"], -10**10, 10**11)
        if any(x is None for x in (b, c, s)):
            return u.inv(tid, "bad_input")
        cut = b - c
        pct = rhe(10000 * cut, b)
        return {
            "task_id": tid,
            "status": "valid",
            "red_co2": cut,
            "red_bps": pct,
            "improved": (b > c) and (s > 0),
        }

    def fn_check_sus_prp(tid, d, u):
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
        s = u.int_in(d["ann_sav"], 1, 10**11)
        y = u.int_in(d["max_pay_yr"], 1, 50)
        if any(v is None for v in (c, s, y)):
            return u.inv(tid, "bad_input")
        yrs = he(100 * c, s)
        ret = he(10000 * s, c)
        return {
            "task_id": tid,
            "status": "valid",
            "pay_x100": yrs,
            "roi_bps": ret,
            "approve": not (yrs > 100 * y),
        }

    def fn_check_cmp_res(tid, d, u):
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
        m = u.int_in(d["mkt_cap"], 1, 10**13)
        b = u.int_in(d["tot_debt"], 0, 10**13)
        c = u.int_in(d["cash"], 0, 10**13)
        e = u.int_in(d["ebitda"], 1, 10**12)
        if any(x is None for x in (m, b, c, e)):
            return u.inv(tid, "bad_input")
        debt_n = b - c
        ent_v = m + b - c
        if ent_v < 1:
            return u.inv(tid, "bad_input")
        rat = rhe(10 * ent_v, e)
        return {
            "task_id": tid,
            "status": "valid",
            "net_debt": debt_n,
            "ev": ent_v,
            "ev_ebitda_x10": rat,
        }

    CHECK_FNS = {
        "onet-12919-conduct-seminars-workshops-financial-planning": fn_check_fin_sem,
        "onet-15370-create-maintain-sustainability-program-documents": fn_check_sus_doc,
        "onet-15373-write-distribute-financial-environmental-impact": fn_check_env_imp,
        "onet-15377-evaluate-approve-proposals-sustainability-project": fn_check_sus_prp,
        "onet-15667-perform-evaluate-research-detailed-company": fn_check_cmp_res,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maintain and review computerized or manual records of purchased items, costs, deliveries, product performance": "onet-1151-maintain-review-computerized-manual-records",
  "Maintain records of event aspects, including financial details": "onet-1217-maintain-records-event-aspects-financial",
  "Analyze credit data and financial statements to determine the degree of risk involved": "onet-1250-analyze-credit-data-financial-statements",
  "Prepare reports that include the degree of risk involved in extending credit or lending money": "onet-1251-prepare-reports-include-degree-risk",
  "Evaluate customer records and recommend payment plans": "onet-1252-evaluate-customer-records-recommend-payment",
  "Complete loan applications": "onet-1254-complete-loan-applications-credit-analyses",
  "Generate financial ratios, using computer programs, to evaluate customers' financial status": "onet-1255-generate-financial-ratios-computer-programs",
  "Compare liquidity, profitability": "onet-1257-compare-liquidity-profitability-credit-histories",
  "Analyze financial data, such as income growth, quality of management": "onet-1259-analyze-financial-data-income-growth",
  "Manage business and financial affairs for clients": "onet-12871-manage-business-financial-affairs-clients",
  "Prepare correspondence, reports of inspections or investigations, or recommendations for action": "onet-12890-prepare-correspondence-reports-inspections-invest",
  "Examine records, reports, or other documents to establish facts or detect discrepancies": "onet-12891-examine-records-reports-documents-establish",
  "Analyze financial information obtained from clients to determine strategies": "onet-12904-analyze-financial-obtained-clients-strategies",
  "Implement financial planning recommendations": "onet-12909-implement-financial-planning-recommendations-refe",
  "Prepare or interpret for clients information": "onet-12913-prepare-interpret-clients-investment-performance",
  "Conduct seminars or workshops on financial planning topics": "onet-12919-conduct-seminars-workshops-financial-planning",
  "Create and maintain sustainability program documents, such as schedules and budgets": "onet-15370-create-maintain-sustainability-program-documents",
  "Write and distribute financial or environmental impact reports": "onet-15373-write-distribute-financial-environmental-impact",
  "Evaluate and approve proposals for sustainability projects, considering factors such as cost effectiveness": "onet-15377-evaluate-approve-proposals-sustainability-project",
  "Perform or evaluate research": "onet-15667-perform-evaluate-research-detailed-company"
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
