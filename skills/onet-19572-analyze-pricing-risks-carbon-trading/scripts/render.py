#!/usr/bin/env python3
"""Deterministic renderer for onet-19572-analyze-pricing-risks-carbon-trading."""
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

    def fn_render_crb_trd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tons"], 1, 10**7)
        sp = u.int_in(d["spot_c"], 1, 10**7)
        fw = u.int_in(d["fwd_c"], 1, 10**7)
        vb = u.int_in(d["var_bps"], 0, 5000)
        if None in (tn, sp, fw, vb):
            return u.inv(tid, "bad_input")
        nt = tn * sp
        bs = fw - sp
        rk = u.div_he(nt * vb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "notional": nt,
            "basis_c": bs,
            "var_cents": rk,
        }

    def fn_render_grn_tch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cx = u.int_in(d["capex"], 1, 10**12)
        gc = u.int_in(d["grant_c"], 0, 10**12)
        ct = u.int_in(d["co2_t"], 1, 10**8)
        ys = u.int_in(d["yr_sav"], 1, 10**11)
        if None in (cx, gc, ct, ys):
            return u.inv(tid, "bad_input")
        nc = max(0, cx - gc)
        cp = u.div_he(nc, ct)
        py = u.div_he(nc * 10, ys)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cap": nc,
            "cost_ton": cp,
            "pay_x10": py,
        }

    def fn_render_log_opt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ou = u.int_in(d["old_unit"], 1, 10**8)
        nu = u.int_in(d["new_unit"], 1, 10**8)
        vy = u.int_in(d["vol_yr"], 1, 10**7)
        sc = u.int_in(d["setup_c"], 0, 10**11)
        if None in (ou, nu, vy, sc):
            return u.inv(tid, "bad_input")
        ys = (ou - nu) * vy
        n1 = ys - sc
        return {
            "task_id": tid,
            "status": "valid",
            "yr_sav": ys,
            "net_yr1": n1,
            "worth_it": n1 > 0,
        }

    def fn_render_eco_chn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mi = u.int_in(d["miles"], 1, 10**6)
        gm = u.int_in(d["g_per_mi"], 1, 10**5)
        rm = u.int_in(d["rate_mi"], 1, 10**6)
        ld = u.int_in(d["loads"], 1, 10**5)
        if None in (mi, gm, rm, ld):
            return u.inv(tid, "bad_input")
        tm = mi * ld
        kg = u.div_he(tm * gm, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_mi": tm,
            "co2_kg": kg,
            "total_cost": tm * rm,
        }

    def fn_render_ln_prc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ra = u.int_in(d["req_amt"], 1, 10**11)
        dr = u.int_in(d["docs_req"], 1, 100)
        dg = u.int_in(d["docs_got"], 0, 100)
        fc = u.int_in(d["fico"], 300, 850)
        if None in (ra, dr, dg, fc) or dg > dr:
            return u.inv(tid, "bad_input")
        md = dr - dg
        db = u.div_he(dg * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_docs": md,
            "doc_bps": db,
            "ready_uw": md == 0 and fc >= 640,
        }

    RENDER_FNS = {
        "onet-19572-analyze-pricing-risks-carbon-trading": fn_render_crb_trd,
        "onet-19576-develop-tools-assess-green-technologies": fn_render_grn_tch,
        "onet-19997-identify-cost-reduction-process-improvement": fn_render_log_opt,
        "onet-20000-design-comprehensive-supply-chains-minimize": fn_render_eco_chn,
        "onet-20141-process-loan-applications": fn_render_ln_prc,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_cf_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["beg_cash"], 0, 10**12)
        rc = u.int_in(d["receipts"], 0, 10**12)
        ds = u.int_in(d["disb"], 0, 10**12)
        mc = u.int_in(d["min_cash"], 0, 10**12)
        if None in (bc, rc, ds, mc):
            return u.inv(tid, "bad_input")
        ec = bc + rc - ds
        return {
            "task_id": tid,
            "status": "valid",
            "end_cash": ec,
            "buf_cents": ec - mc,
            "healthy": ec >= mc,
        }

    def fn_render_bid_prp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["mat_c"], 0, 10**11)
        lc = u.int_in(d["lab_c"], 0, 10**11)
        ob = u.int_in(d["oh_bps"], 0, 5000)
        mb = u.int_in(d["mgn_bps"], 0, 5000)
        if None in (mc, lc, ob, mb):
            return u.inv(tid, "bad_input")
        dr = mc + lc
        oh = u.div_he(dr * ob, 10000)
        cs = dr + oh
        bd = cs + u.div_he(cs * mb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "direct_cost": dr,
            "total_cost": cs,
            "bid_price": bd,
        }

    def fn_render_cnt_app(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["est_c"], 1, 10**12)
        bc = u.int_in(d["bid_c"], 1, 10**12)
        al = u.int_in(d["auth_lim"], 1, 10**12)
        if None in (ec, bc, al):
            return u.inv(tid, "bad_input")
        vc = bc - ec
        wa = bc <= al
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": vc,
            "within_auth": wa,
            "approve": wa and bc <= ec,
        }

    def fn_render_mkt_trn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        i0 = u.int_in(d["idx_prev"], 1, 10**8)
        i1 = u.int_in(d["idx_curr"], 1, 10**8)
        bt = u.int_in(d["beta_x100"], 0, 500)
        pv = u.int_in(d["port_v"], 1, 10**12)
        if None in (i0, i1, bt, pv):
            return u.inv(tid, "bad_input")
        ib = u.div_he((i1 - i0) * 10000, i0)
        eb = u.div_he(ib * bt, 100)
        pnl = u.div_he(pv * eb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "idx_bps": ib,
            "exp_bps": eb,
            "est_pnl": pnl,
        }

    def fn_render_cst_mth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sf = u.int_in(d["sqft"], 1, 10**7)
        s1 = u.int_in(d["m1_sqft"], 1, 10**7)
        s2 = u.int_in(d["m2_sqft"], 1, 10**7)
        d1 = u.int_in(d["m1_days"], 1, 5000)
        d2 = u.int_in(d["m2_days"], 1, 5000)
        if None in (sf, s1, s2, d1, d2):
            return u.inv(tid, "bad_input")
        c1 = sf * s1
        c2 = sf * s2
        return {
            "task_id": tid,
            "status": "valid",
            "m1_cost": c1,
            "m2_cost": c2,
            "m2_sav": c1 - c2,
            "m2_better": c2 <= c1 and d2 <= d1,
        }

    RENDER_FNS = {
        "onet-20168-monitor-financial-details-cash-flow": fn_render_cf_mon,
        "onet-20172-prepare-budgets-bids-contracts": fn_render_bid_prp,
        "onet-20175-review-recommend-approve-contracts-cost": fn_render_cnt_app,
        "onet-20188-monitor-financial-market-trends-client": fn_render_mkt_trn,
        "onet-20338-evaluate-construction-methods-cost-effectiveness": fn_render_cst_mth,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_trn_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["budget"], 1, 10**11)
        sp = u.int_in(d["spent"], 0, 10**11)
        st = u.int_in(d["staff"], 1, 10**6)
        tr = u.int_in(d["trained"], 1, 10**6)
        if None in (bg, sp, st, tr) or tr > st:
            return u.inv(tid, "bad_input")
        cp = u.div_he(sp, tr)
        cb = u.div_he(tr * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_bud": bg - sp,
            "cost_per": cp,
            "cov_bps": cb,
        }

    def fn_render_sls_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gs = u.int_in(d["gross_s"], 1, 10**12)
        rt = u.int_in(d["returns"], 0, 10**12)
        dc = u.int_in(d["disc_c"], 0, 10**12)
        qt = u.int_in(d["quota"], 1, 10**12)
        if None in (gs, rt, dc, qt) or rt + dc > gs:
            return u.inv(tid, "bad_input")
        ns = gs - rt - dc
        ab = u.div_he(ns * 10000, qt)
        return {
            "task_id": tid,
            "status": "valid",
            "net_sales": ns,
            "att_bps": ab,
            "hit_quota": ns >= qt,
        }

    def fn_render_eeo_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["claims"], 1, 10**5)
        cd = u.int_in(d["closed"], 0, 10**5)
        sb = u.int_in(d["subst"], 0, 10**5)
        ad = u.int_in(d["avg_days"], 1, 1000)
        if None in (cl, cd, sb, ad) or cd > cl or sb > cd:
            return u.inv(tid, "bad_input")
        op = cl - cd
        cb = u.div_he(cd * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": op,
            "close_bps": cb,
            "sla_ok": ad <= 45,
        }

    def fn_render_hst_cst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        y1 = u.int_in(d["y1_c"], 1, 10**11)
        y2 = u.int_in(d["y2_c"], 1, 10**11)
        y3 = u.int_in(d["y3_c"], 1, 10**11)
        ib = u.int_in(d["inf_bps"], 0, 5000)
        if None in (y1, y2, y3, ib):
            return u.inv(tid, "bad_input")
        av = u.div_he(y1 + y2 + y3, 3)
        en = av + u.div_he(av * ib, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_cost": av,
            "est_next": en,
            "rising": y3 > y1,
        }

    def fn_render_mat_std(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qu = u.int_in(d["qty_u"], 1, 10**7)
        sp = u.int_in(d["std_p"], 1, 10**8)
        ap = u.int_in(d["act_p"], 1, 10**8)
        if None in (qu, sp, ap):
            return u.inv(tid, "bad_input")
        st = qu * sp
        at = qu * ap
        return {
            "task_id": tid,
            "status": "valid",
            "std_tot": st,
            "price_var": at - st,
            "unfavorable": ap > sp,
        }

    RENDER_FNS = {
        "onet-20476-monitor-training-costs-prepare-budget": fn_render_trn_bud,
        "onet-20699-review-financial-statements-sales-activity": fn_render_sls_rev,
        "onet-20719-prepare-reports-investigations-equal-opportunity": fn_render_eeo_rpt,
        "onet-20846-collect-historical-cost-data-estimate": fn_render_hst_cst,
        "onet-20948-forecast-material-costs-develop-standard": fn_render_mat_std,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_cst_red(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        be = u.int_in(d["base_exp"], 1, 10**12)
        tb = u.int_in(d["tgt_bps"], 1, 5000)
        ac = u.int_in(d["ach_sav"], 0, 10**12)
        if None in (be, tb, ac):
            return u.inv(tid, "bad_input")
        ts = u.div_he(be * tb, 10000)
        gap = max(0, ts - ac)
        return {
            "task_id": tid,
            "status": "valid",
            "tgt_sav": ts,
            "sav_gap": gap,
            "met_tgt": ac >= ts,
        }

    def fn_render_fnd_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dn = u.int_in(d["donors"], 1, 10**6)
        ag = u.int_in(d["avg_gift"], 1, 10**9)
        ec = u.int_in(d["evt_cost"], 1, 10**11)
        if None in (dn, ag, ec):
            return u.inv(tid, "bad_input")
        gr = dn * ag
        nt = gr - ec
        roi = u.div_he(nt * 100, ec)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_rev": gr,
            "net_rev": nt,
            "roi_x100": roi,
        }

    def fn_render_sec_fin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sb = u.int_in(d["sec_bud"], 1, 10**11)
        sa = u.int_in(d["sec_act"], 0, 10**11)
        ic = u.int_in(d["inc_cnt"], 1, 10**5)
        sm = u.int_in(d["sla_met"], 0, 10**5)
        if None in (sb, sa, ic, sm) or sm > ic:
            return u.inv(tid, "bad_input")
        vc = sa - sb
        sl = u.div_he(sm * 10000, ic)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": vc,
            "sla_bps": sl,
            "pass_ops": sa <= sb and sl >= 9000,
        }

    def fn_render_opr_rsk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ev = u.int_in(d["events"], 1, 10**5)
        gl = u.int_in(d["gross_l"], 1, 10**12)
        ir = u.int_in(d["ins_rec"], 0, 10**12)
        cr = u.int_in(d["cap_res"], 0, 10**12)
        if None in (ev, gl, ir, cr) or ir >= gl:
            return u.inv(tid, "bad_input")
        nl = gl - ir
        cb = u.div_he(cr * 10000, nl)
        return {
            "task_id": tid,
            "status": "valid",
            "net_loss": nl,
            "cov_bps": cb,
            "covered": cr >= nl,
        }

    def fn_render_cst_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dept_cnt"], 1, 1000)
        ac = u.int_in(d["avg_cost"], 1, 10**10)
        gb = u.int_in(d["grw_bps"], 0, 5000)
        cb = u.int_in(d["cap_bud"], 1, 10**12)
        if None in (dc, ac, gb, cb):
            return u.inv(tid, "bad_input")
        bs = dc * ac
        pl = bs + u.div_he(bs * gb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_tot": bs,
            "plan_tot": pl,
            "within_cap": pl <= cb,
        }

    RENDER_FNS = {
        "onet-21039-develop-cost-reduction-strategies-savings": fn_render_cst_red,
        "onet-21251-develop-fundraising-activity-plans-maximize": fn_render_fnd_pln,
        "onet-21306-review-financial-reports-efficiency-quality": fn_render_sec_fin,
        "onet-21314-prepare-operational-risk-reports-management": fn_render_opr_rsk,
        "onet-21315-evaluate-data-pertaining-costs-plan": fn_render_cst_pln,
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
