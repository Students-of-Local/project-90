#!/usr/bin/env python3
"""Deterministic renderer for onet-1151-maintain-review-computerized-manual-records."""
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

    def fn_render_pur_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 10**6)
        ot = u.int_in(d["on_time"], 0, 10**6)
        sp = u.int_in(d["spend"], 1, 10**12)
        df = u.int_in(d["defect_cnt"], 0, 10**6)
        if None in (od, ot, sp, df) or ot > od:
            return u.inv(tid, "bad_input")
        otd = u.div_he(ot * 10000, od)
        avg = u.div_he(sp, od)
        return {
            "task_id": tid,
            "status": "valid",
            "otd_bps": otd,
            "avg_order": avg,
            "vendor_ok": otd >= 9500 and df == 0,
        }

    def fn_render_evt_fin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["ticket_rev"], 0, 10**11)
        sr = u.int_in(d["spon_rev"], 0, 10**11)
        vc = u.int_in(d["venue_cost"], 0, 10**11)
        oc = u.int_in(d["ops_cost"], 0, 10**11)
        if None in (tr, sr, vc, oc):
            return u.inv(tid, "bad_input")
        rev = tr + sr
        cst = vc + oc
        net = rev - cst
        return {
            "task_id": tid,
            "status": "valid",
            "total_rev": rev,
            "total_cost": cst,
            "net_evt": net,
            "profitable": net >= 0,
        }

    def fn_render_crd_rsk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eb = u.int_in(d["ebitda"], 1, 10**12)
        ie = u.int_in(d["int_exp"], 1, 10**11)
        td = u.int_in(d["tot_debt"], 0, 10**12)
        if None in (eb, ie, td):
            return u.inv(tid, "bad_input")
        icr = u.div_he(eb * 100, ie)
        lev = u.div_he(td * 100, eb)
        return {
            "task_id": tid,
            "status": "valid",
            "icr_x100": icr,
            "lev_x100": lev,
            "inv_grade": icr >= 300 and lev <= 350,
        }

    def fn_render_rsk_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exposure"], 1, 10**12)
        pd = u.int_in(d["pd_bps"], 0, 10000)
        lg = u.int_in(d["lgd_bps"], 0, 10000)
        if None in (ex, pd, lg):
            return u.inv(tid, "bad_input")
        el_b = u.div_he(pd * lg, 10000)
        el_c = u.div_he(ex * pd * lg, 100000000)
        return {
            "task_id": tid,
            "status": "valid",
            "el_bps": el_b,
            "el_cents": el_c,
            "high_risk": el_b >= 200,
        }

    def fn_render_pay_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["balance"], 1, 10**11)
        mo = u.int_in(d["months"], 1, 120)
        fc = u.int_in(d["fee_cents"], 0, 10**9)
        if None in (bl, mo, fc):
            return u.inv(tid, "bad_input")
        tot = bl + fc
        mp = u.div_he(tot, mo)
        rem = tot - mp * mo
        return {
            "task_id": tid,
            "status": "valid",
            "total_due": tot,
            "mo_pay": mp,
            "rem_cents": rem,
        }

    RENDER_FNS = {
        "onet-1151-maintain-review-computerized-manual-records": fn_render_pur_rec,
        "onet-1217-maintain-records-event-aspects-financial": fn_render_evt_fin,
        "onet-1250-analyze-credit-data-financial-statements": fn_render_crd_rsk,
        "onet-1251-prepare-reports-include-degree-risk": fn_render_rsk_rpt,
        "onet-1252-evaluate-customer-records-recommend-payment": fn_render_pay_pln,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_ln_app(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ra = u.int_in(d["req_amt"], 1, 10**11)
        dp = u.int_in(d["down_pay"], 0, 10**11)
        ai = u.int_in(d["ann_inc"], 1, 10**11)
        if None in (ra, dp, ai) or dp > ra:
            return u.inv(tid, "bad_input")
        nl = ra - dp
        dbps = u.div_he(dp * 10000, ra)
        lti = u.div_he(nl * 100, ai)
        return {
            "task_id": tid,
            "status": "valid",
            "net_loan": nl,
            "down_bps": dbps,
            "lti_x100": lti,
        }

    def fn_render_fin_rat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ca = u.int_in(d["cur_ast"], 0, 10**12)
        cl = u.int_in(d["cur_liab"], 1, 10**12)
        eq = u.int_in(d["tot_eq"], 1, 10**12)
        ni = u.int_in(d["net_inc"], -10**11, 10**12)
        if None in (ca, cl, eq, ni):
            return u.inv(tid, "bad_input")
        cr = u.div_he(ca * 100, cl)
        roe = u.div_he(ni * 10000, eq)
        return {
            "task_id": tid,
            "status": "valid",
            "cur_x100": cr,
            "roe_bps": roe,
            "liquid": cr >= 150,
        }

    def fn_render_liq_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cash"], 0, 10**12)
        ar = u.int_in(d["ar"], 0, 10**12)
        ap = u.int_in(d["ap"], 1, 10**12)
        eb = u.int_in(d["ebit"], -10**11, 10**12)
        rv = u.int_in(d["rev"], 1, 10**12)
        if None in (cs, ar, ap, eb, rv):
            return u.inv(tid, "bad_input")
        qk = u.div_he((cs + ar) * 100, ap)
        op = u.div_he(eb * 10000, rv)
        return {
            "task_id": tid,
            "status": "valid",
            "quick_x100": qk,
            "op_bps": op,
            "strong": qk >= 100 and op >= 1000,
        }

    def fn_render_inc_grw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        r0 = u.int_in(d["rev_prev"], 1, 10**12)
        r1 = u.int_in(d["rev_curr"], 1, 10**12)
        n0 = u.int_in(d["ni_prev"], 1, 10**12)
        n1 = u.int_in(d["ni_curr"], -10**11, 10**12)
        if None in (r0, r1, n0, n1):
            return u.inv(tid, "bad_input")
        rg = u.div_he((r1 - r0) * 10000, r0)
        ng = u.div_he((n1 - n0) * 10000, n0)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_grw_bps": rg,
            "ni_grw_bps": ng,
            "expanding": r1 > r0 and n1 > n0,
        }

    def fn_render_cli_fin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        inf = u.int_in(d["inflows"], 0, 10**12)
        out = u.int_in(d["outflows"], 0, 10**12)
        fb = u.int_in(d["fee_bps"], 0, 2000)
        if None in (inf, out, fb):
            return u.inv(tid, "bad_input")
        ncf = inf - out
        fee = u.div_he(inf * fb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cf": ncf,
            "mgmt_fee": fee,
            "after_fee": ncf - fee,
        }

    RENDER_FNS = {
        "onet-1254-complete-loan-applications-credit-analyses": fn_render_ln_app,
        "onet-1255-generate-financial-ratios-computer-programs": fn_render_fin_rat,
        "onet-1257-compare-liquidity-profitability-credit-histories": fn_render_liq_cmp,
        "onet-1259-analyze-financial-data-income-growth": fn_render_inc_grw,
        "onet-12871-manage-business-financial-affairs-clients": fn_render_cli_fin,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_ins_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["items_chk"], 1, 10**6)
        fd = u.int_in(d["findings"], 0, 10**6)
        cr = u.int_in(d["critical"], 0, 10**6)
        if None in (ic, fd, cr) or fd > ic or cr > fd:
            return u.inv(tid, "bad_input")
        ps = ic - fd
        pbps = u.div_he(ps * 10000, ic)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_cnt": ps,
            "pass_bps": pbps,
            "escalate": cr > 0,
        }

    def fn_render_doc_exm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lv = u.int_in(d["ledger_val"], -10**12, 10**12)
        sv = u.int_in(d["stmt_val"], -10**12, 10**12)
        tl = u.int_in(d["tol_cents"], 0, 10**9)
        if None in (lv, sv, tl):
            return u.inv(tid, "bad_input")
        df = lv - sv
        ad = abs(df)
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": df,
            "abs_disc": ad,
            "reconciled": ad <= tl,
        }

    def fn_render_cli_str(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        as_ = u.int_in(d["assets"], 0, 10**12)
        lb = u.int_in(d["liabs"], 0, 10**12)
        sm = u.int_in(d["sav_mo"], 1, 10**10)
        gn = u.int_in(d["goal_nw"], 1, 10**12)
        if None in (as_, lb, sm, gn):
            return u.inv(tid, "bad_input")
        nw = as_ - lb
        gap = max(0, gn - nw)
        mos = u.div_he(gap, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "net_worth": nw,
            "goal_gap": gap,
            "mos_goal": mos,
        }

    def fn_render_pln_imp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pv = u.int_in(d["port_val"], 1, 10**12)
        tb = u.int_in(d["tgt_eq_bps"], 0, 10000)
        ce = u.int_in(d["cur_eq"], 0, 10**12)
        if None in (pv, tb, ce) or ce > pv:
            return u.inv(tid, "bad_input")
        te = u.div_he(pv * tb, 10000)
        tr = te - ce
        return {
            "task_id": tid,
            "status": "valid",
            "tgt_eq": te,
            "trade_eq": tr,
            "rebal_needed": tr != 0,
        }

    def fn_render_inv_prf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bv = u.int_in(d["beg_val"], 1, 10**12)
        ev = u.int_in(d["end_val"], 0, 10**12)
        nf = u.int_in(d["net_flow"], -10**11, 10**11)
        bb = u.int_in(d["bench_bps"], -5000, 20000)
        if None in (bv, ev, nf, bb):
            return u.inv(tid, "bad_input")
        gn = ev - bv - nf
        rb = u.div_he(gn * 10000, bv)
        return {
            "task_id": tid,
            "status": "valid",
            "gain_cents": gn,
            "ret_bps": rb,
            "alpha_bps": rb - bb,
        }

    RENDER_FNS = {
        "onet-12890-prepare-correspondence-reports-inspections-invest": fn_render_ins_rpt,
        "onet-12891-examine-records-reports-documents-establish": fn_render_doc_exm,
        "onet-12904-analyze-financial-obtained-clients-strategies": fn_render_cli_str,
        "onet-12909-implement-financial-planning-recommendations-refe": fn_render_pln_imp,
        "onet-12913-prepare-interpret-clients-investment-performance": fn_render_inv_prf,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_fin_sem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["attendees"], 1, 10000)
        rf = u.int_in(d["reg_fee"], 0, 10**8)
        mc = u.int_in(d["mat_cost"], 0, 10**7)
        rc = u.int_in(d["room_cost"], 0, 10**9)
        if None in (at, rf, mc, rc):
            return u.inv(tid, "bad_input")
        rev = at * rf
        cst = at * mc + rc
        return {
            "task_id": tid,
            "status": "valid",
            "gross_rev": rev,
            "total_cost": cst,
            "net_sem": rev - cst,
        }

    def fn_render_sus_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gb = u.int_in(d["grant_bud"], 1, 10**11)
        sp = u.int_in(d["spent"], 0, 10**11)
        ms = u.int_in(d["milestones"], 1, 1000)
        dm = u.int_in(d["done_ms"], 0, 1000)
        if None in (gb, sp, ms, dm) or dm > ms:
            return u.inv(tid, "bad_input")
        rem = gb - sp
        mbps = u.div_he(dm * 10000, ms)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_bud": rem,
            "ms_bps": mbps,
            "on_track": sp <= gb and mbps >= 5000,
        }

    def fn_render_env_imp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["base_co2"], 1, 10**9)
        cc = u.int_in(d["curr_co2"], 0, 10**9)
        cs = u.int_in(d["cost_saved"], -10**10, 10**11)
        if None in (bc, cc, cs):
            return u.inv(tid, "bad_input")
        red = bc - cc
        rbps = u.div_he(red * 10000, bc)
        return {
            "task_id": tid,
            "status": "valid",
            "red_co2": red,
            "red_bps": rbps,
            "improved": red > 0 and cs > 0,
        }

    def fn_render_sus_prp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cx = u.int_in(d["capex"], 1, 10**12)
        sv = u.int_in(d["ann_sav"], 1, 10**11)
        my = u.int_in(d["max_pay_yr"], 1, 50)
        if None in (cx, sv, my):
            return u.inv(tid, "bad_input")
        pay = u.div_he(cx * 100, sv)
        roi = u.div_he(sv * 10000, cx)
        return {
            "task_id": tid,
            "status": "valid",
            "pay_x100": pay,
            "roi_bps": roi,
            "approve": pay <= my * 100,
        }

    def fn_render_cmp_res(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["mkt_cap"], 1, 10**13)
        td = u.int_in(d["tot_debt"], 0, 10**13)
        cs = u.int_in(d["cash"], 0, 10**13)
        eb = u.int_in(d["ebitda"], 1, 10**12)
        if None in (mc, td, cs, eb):
            return u.inv(tid, "bad_input")
        nd = td - cs
        ev = mc + nd
        if ev <= 0:
            return u.inv(tid, "bad_input")
        mult = u.div_he(ev * 10, eb)
        return {
            "task_id": tid,
            "status": "valid",
            "net_debt": nd,
            "ev": ev,
            "ev_ebitda_x10": mult,
        }

    RENDER_FNS = {
        "onet-12919-conduct-seminars-workshops-financial-planning": fn_render_fin_sem,
        "onet-15370-create-maintain-sustainability-program-documents": fn_render_sus_doc,
        "onet-15373-write-distribute-financial-environmental-impact": fn_render_env_imp,
        "onet-15377-evaluate-approve-proposals-sustainability-project": fn_render_sus_prp,
        "onet-15667-perform-evaluate-research-detailed-company": fn_render_cmp_res,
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
