#!/usr/bin/env python3
"""Clean-room independent verifier for onet-15669-monitor-financial-operational-performance-individ."""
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
  "onet-15669-monitor-financial-operational-performance-individ": "onet-15669-monitor-financial-operational-performance-individ",
  "onet-15701-design-implement-supply-chains-support": "onet-15701-design-implement-supply-chains-support",
  "onet-15828-update-schedules-estimates-forecasts-budgets": "onet-15828-update-schedules-estimates-forecasts-budgets",
  "onet-15838-create-wind-energy-project-plans": "onet-15838-create-wind-energy-project-plans",
  "onet-15850-estimate-costs-environmental-cleanup-remediation": "onet-15850-estimate-costs-environmental-cleanup-remediation",
  "onet-15872-develop-maintain-cost-estimates-forecasts": "onet-15872-develop-maintain-cost-estimates-forecasts",
  "onet-15873-feasibility-designing-new-facilities-modifying": "onet-15873-feasibility-designing-new-facilities-modifying",
  "onet-15892-review-distribution-inventory-management-maximum": "onet-15892-review-distribution-inventory-management-maximum",
  "onet-15900-develop-maintain-models-logistics-uses": "onet-15900-develop-maintain-models-logistics-uses",
  "onet-15905-analyze-logistics-data-methods-data": "onet-15905-analyze-logistics-data-methods-data",
  "onet-15953-create-business-continuity-disaster-recovery": "onet-15953-create-business-continuity-disaster-recovery",
  "onet-15959-prepare-reports-summarizing-operational-results": "onet-15959-prepare-reports-summarizing-operational-results",
  "onet-15966-conduct-oversee-collection-corporate-intelligence": "onet-15966-conduct-oversee-collection-corporate-intelligence",
  "onet-15979-assess-propose-sustainability-initiatives-conside": "onet-15979-assess-propose-sustainability-initiatives-conside",
  "onet-15982-prepare-requirements-documentation-use-software": "onet-15982-prepare-requirements-documentation-use-software",
  "onet-15984-identify-track-maintain-metrics-trading": "onet-15984-identify-track-maintain-metrics-trading",
  "onet-15986-research-new-financial-products-analytics": "onet-15986-research-new-financial-products-analytics",
  "onet-15987-maintain-modify-financial-analytic-models": "onet-15987-maintain-modify-financial-analytic-models",
  "onet-15988-produce-written-summary-reports-financial": "onet-15988-produce-written-summary-reports-financial",
  "onet-15989-interpret-results-financial-analysis": "onet-15989-interpret-results-financial-analysis"
}
REQ_FIELDS = {
  "onet-15669-monitor-financial-operational-performance-individ": [
    "port_val",
    "pos_val",
    "var_bps",
    "max_var"
  ],
  "onet-15701-design-implement-supply-chains-support": [
    "units",
    "mfg_cents",
    "ship_cents",
    "hold_cents"
  ],
  "onet-15828-update-schedules-estimates-forecasts-budgets": [
    "orig_bud",
    "rev_est",
    "spent",
    "pct_done"
  ],
  "onet-15838-create-wind-energy-project-plans": [
    "turbines",
    "mw_each",
    "cap_bps",
    "capex_mw"
  ],
  "onet-15850-estimate-costs-environmental-cleanup-remediation": [
    "acres",
    "soil_acre",
    "water_fee",
    "cont_bps"
  ],
  "onet-15872-develop-maintain-cost-estimates-forecasts": [
    "fixed_c",
    "var_unit",
    "units",
    "esc_bps"
  ],
  "onet-15873-feasibility-designing-new-facilities-modifying": [
    "new_cost",
    "mod_cost",
    "new_op",
    "mod_op",
    "years"
  ],
  "onet-15892-review-distribution-inventory-management-maximum": [
    "cogs",
    "avg_inv",
    "tgt_turn"
  ],
  "onet-15900-develop-maintain-models-logistics-uses": [
    "dem_units",
    "ord_cost",
    "hold_unit",
    "lot_sz"
  ],
  "onet-15905-analyze-logistics-data-methods-data": [
    "lane_cost",
    "new_cost",
    "impl_fee",
    "months"
  ],
  "onet-15953-create-business-continuity-disaster-recovery": [
    "dr_site",
    "backup_mo",
    "drill_cost",
    "cap_bud"
  ],
  "onet-15959-prepare-reports-summarizing-operational-results": [
    "rev",
    "cogs",
    "opex"
  ],
  "onet-15966-conduct-oversee-collection-corporate-intelligence": [
    "alerts",
    "true_pos",
    "false_pos",
    "loss_prev"
  ],
  "onet-15979-assess-propose-sustainability-initiatives-conside": [
    "cost_c",
    "rebate_c",
    "ann_sav",
    "life_yr"
  ],
  "onet-15982-prepare-requirements-documentation-use-software": [
    "reqs",
    "signed_off",
    "ambig_cnt"
  ],
  "onet-15984-identify-track-maintain-metrics-trading": [
    "orders",
    "fills",
    "rejects",
    "lat_us"
  ],
  "onet-15986-research-new-financial-products-analytics": [
    "aum",
    "fee_bps",
    "dev_cost",
    "ops_yr"
  ],
  "onet-15987-maintain-modify-financial-analytic-models": [
    "models",
    "validated",
    "breaches"
  ],
  "onet-15988-produce-written-summary-reports-financial": [
    "covered",
    "buy_cnt",
    "hold_cnt",
    "sell_cnt"
  ],
  "onet-15989-interpret-results-financial-analysis": [
    "act_eps",
    "est_eps",
    "price_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-15669-monitor-financial-operational-performance-individ": [
    "max_var",
    "port_val",
    "pos_val",
    "var_bps"
  ],
  "onet-15701-design-implement-supply-chains-support": [
    "hold_cents",
    "mfg_cents",
    "ship_cents",
    "units"
  ],
  "onet-15828-update-schedules-estimates-forecasts-budgets": [
    "orig_bud",
    "pct_done",
    "rev_est",
    "spent"
  ],
  "onet-15838-create-wind-energy-project-plans": [
    "cap_bps",
    "capex_mw",
    "mw_each",
    "turbines"
  ],
  "onet-15850-estimate-costs-environmental-cleanup-remediation": [
    "acres",
    "cont_bps",
    "soil_acre",
    "water_fee"
  ],
  "onet-15872-develop-maintain-cost-estimates-forecasts": [
    "esc_bps",
    "fixed_c",
    "units",
    "var_unit"
  ],
  "onet-15873-feasibility-designing-new-facilities-modifying": [
    "mod_cost",
    "mod_op",
    "new_cost",
    "new_op",
    "years"
  ],
  "onet-15892-review-distribution-inventory-management-maximum": [
    "avg_inv",
    "cogs",
    "tgt_turn"
  ],
  "onet-15900-develop-maintain-models-logistics-uses": [
    "dem_units",
    "hold_unit",
    "lot_sz",
    "ord_cost"
  ],
  "onet-15905-analyze-logistics-data-methods-data": [
    "impl_fee",
    "lane_cost",
    "months",
    "new_cost"
  ],
  "onet-15953-create-business-continuity-disaster-recovery": [
    "backup_mo",
    "cap_bud",
    "dr_site",
    "drill_cost"
  ],
  "onet-15959-prepare-reports-summarizing-operational-results": [
    "cogs",
    "opex",
    "rev"
  ],
  "onet-15966-conduct-oversee-collection-corporate-intelligence": [
    "alerts",
    "false_pos",
    "loss_prev",
    "true_pos"
  ],
  "onet-15979-assess-propose-sustainability-initiatives-conside": [
    "ann_sav",
    "cost_c",
    "life_yr",
    "rebate_c"
  ],
  "onet-15982-prepare-requirements-documentation-use-software": [
    "ambig_cnt",
    "reqs",
    "signed_off"
  ],
  "onet-15984-identify-track-maintain-metrics-trading": [
    "fills",
    "lat_us",
    "orders",
    "rejects"
  ],
  "onet-15986-research-new-financial-products-analytics": [
    "aum",
    "dev_cost",
    "fee_bps",
    "ops_yr"
  ],
  "onet-15987-maintain-modify-financial-analytic-models": [
    "breaches",
    "models",
    "validated"
  ],
  "onet-15988-produce-written-summary-reports-financial": [
    "buy_cnt",
    "covered",
    "hold_cnt",
    "sell_cnt"
  ],
  "onet-15989-interpret-results-financial-analysis": [
    "act_eps",
    "est_eps",
    "price_c"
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

    def fn_check_inv_mon(tid, d, u):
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
        p = u.int_in(d["port_val"], 1, 10**13)
        s = u.int_in(d["pos_val"], 1, 10**13)
        v = u.int_in(d["var_bps"], 0, 10000)
        m = u.int_in(d["max_var"], 0, 10000)
        if any(x is None for x in (p, s, v, m)) or s > p:
            return u.inv(tid, "bad_input")
        w = rhe(10000 * s, p)
        risk = rhe(v * s, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "wt_bps": w,
            "var_cents": risk,
            "in_risk_lim": not (v > m),
        }

    def fn_check_sup_chn(tid, d, u):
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
        n = u.int_in(d["units"], 1, 10**7)
        m = u.int_in(d["mfg_cents"], 1, 10**8)
        s = u.int_in(d["ship_cents"], 0, 10**8)
        h = u.int_in(d["hold_cents"], 0, 10**8)
        if any(v is None for v in (n, m, s, h)):
            return u.inv(tid, "bad_input")
        per_u = h + s + m
        tot = per_u * n
        sh = he(10000 * s, per_u)
        return {
            "task_id": tid,
            "status": "valid",
            "unit_landed": per_u,
            "total_cost": tot,
            "ship_bps": sh,
        }

    def fn_check_wnd_bud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["orig_bud"], 1, 10**12)
        r = u.int_in(d["rev_est"], 1, 10**12)
        s = u.int_in(d["spent"], 0, 10**12)
        p = u.int_in(d["pct_done"], 0, 100)
        if any(x is None for x in (o, r, s, p)):
            return u.inv(tid, "bad_input")
        diff = r - o
        left = r - s if r > s else 0
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": diff,
            "rem_cost": left,
            "over_run": diff > 0,
        }

    def fn_check_wnd_pln(tid, d, u):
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
        t = u.int_in(d["turbines"], 1, 5000)
        m = u.int_in(d["mw_each"], 1, 50)
        f = u.int_in(d["cap_bps"], 100, 10000)
        c = u.int_in(d["capex_mw"], 1, 10**10)
        if any(v is None for v in (t, m, f, c)):
            return u.inv(tid, "bad_input")
        cap = m * t
        net_m = rhe(f * cap, 10000)
        cost = c * cap
        return {
            "task_id": tid,
            "status": "valid",
            "total_mw": cap,
            "eff_mw": net_m,
            "total_capex": cost,
        }

    def fn_check_rem_est(tid, d, u):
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
        a = u.int_in(d["acres"], 1, 10**5)
        s = u.int_in(d["soil_acre"], 1, 10**9)
        w = u.int_in(d["water_fee"], 0, 10**10)
        b = u.int_in(d["cont_bps"], 0, 5000)
        if any(x is None for x in (a, s, w, b)):
            return u.inv(tid, "bad_input")
        sub = w + s * a
        res = he(b * sub, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_cost": sub,
            "cont_cost": res,
            "total_est": res + sub,
        }

    CHECK_FNS = {
        "onet-15669-monitor-financial-operational-performance-individ": fn_check_inv_mon,
        "onet-15701-design-implement-supply-chains-support": fn_check_sup_chn,
        "onet-15828-update-schedules-estimates-forecasts-budgets": fn_check_wnd_bud,
        "onet-15838-create-wind-energy-project-plans": fn_check_wnd_pln,
        "onet-15850-estimate-costs-environmental-cleanup-remediation": fn_check_rem_est,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_cst_mod(tid, d, u):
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
        f = u.int_in(d["fixed_c"], 0, 10**11)
        v = u.int_in(d["var_unit"], 0, 10**8)
        n = u.int_in(d["units"], 1, 10**7)
        e = u.int_in(d["esc_bps"], 0, 5000)
        if any(x is None for x in (f, v, n, e)):
            return u.inv(tid, "bad_input")
        sub = n * v + f
        add = rhe(e * sub, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_cost": sub,
            "esc_cost": add,
            "forecast": add + sub,
        }

    def fn_check_fac_fsb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["new_cost"], 1, 10**12)
        b = u.int_in(d["mod_cost"], 1, 10**12)
        c = u.int_in(d["new_op"], 0, 10**11)
        e = u.int_in(d["mod_op"], 0, 10**11)
        y = u.int_in(d["years"], 1, 50)
        if any(v is None for v in (a, b, c, e, y)):
            return u.inv(tid, "bad_input")
        t1 = y * c + a
        t2 = y * e + b
        diff = t1 - t2 if t1 >= t2 else t2 - t1
        return {
            "task_id": tid,
            "status": "valid",
            "new_tco": t1,
            "mod_tco": t2,
            "prefer_mod": not (t2 > t1),
            "savings": diff,
        }

    def fn_check_inv_eff(tid, d, u):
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
        c = u.int_in(d["cogs"], 1, 10**12)
        i = u.int_in(d["avg_inv"], 1, 10**12)
        t = u.int_in(d["tgt_turn"], 1, 100)
        if any(x is None for x in (c, i, t)):
            return u.inv(tid, "bad_input")
        vel = he(100 * c, i)
        days = he(365 * i, c)
        return {
            "task_id": tid,
            "status": "valid",
            "turn_x100": vel,
            "dio_days": days,
            "meets_tgt": not (vel < 100 * t),
        }

    def fn_check_log_mod(tid, d, u):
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
        m = u.int_in(d["dem_units"], 1, 10**8)
        o = u.int_in(d["ord_cost"], 1, 10**8)
        h = u.int_in(d["hold_unit"], 1, 10**7)
        q = u.int_in(d["lot_sz"], 1, 10**7)
        if any(v is None for v in (m, o, h, q)):
            return u.inv(tid, "bad_input")
        cnt = rhe(m, q)
        carry = rhe(h * q, 2)
        tot = carry + o * cnt
        return {
            "task_id": tid,
            "status": "valid",
            "ord_cnt": cnt,
            "hold_cost": carry,
            "total_log": tot,
        }

    def fn_check_log_cba(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["lane_cost"], 1, 10**10)
        n = u.int_in(d["new_cost"], 1, 10**10)
        f = u.int_in(d["impl_fee"], 0, 10**11)
        t = u.int_in(d["months"], 1, 120)
        if any(x is None for x in (o, n, f, t)):
            return u.inv(tid, "bad_input")
        delta = o - n
        ben = t * delta - f
        return {
            "task_id": tid,
            "status": "valid",
            "mo_sav": delta,
            "net_ben": ben,
            "viable": ben >= 1,
        }

    CHECK_FNS = {
        "onet-15872-develop-maintain-cost-estimates-forecasts": fn_check_cst_mod,
        "onet-15873-feasibility-designing-new-facilities-modifying": fn_check_fac_fsb,
        "onet-15892-review-distribution-inventory-management-maximum": fn_check_inv_eff,
        "onet-15900-develop-maintain-models-logistics-uses": fn_check_log_mod,
        "onet-15905-analyze-logistics-data-methods-data": fn_check_log_cba,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_bcdr_bd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["dr_site"], 0, 10**11)
        b = u.int_in(d["backup_mo"], 0, 10**10)
        r = u.int_in(d["drill_cost"], 0, 10**10)
        c = u.int_in(d["cap_bud"], 1, 10**11)
        if any(x is None for x in (s, b, r, c)):
            return u.inv(tid, "bad_input")
        tot = r + 12 * b + s
        gap = tot - c
        return {
            "task_id": tid,
            "status": "valid",
            "ann_tot": tot,
            "var_bud": gap,
            "within_bud": not (tot > c),
        }

    def fn_check_ops_res(tid, d, u):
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
        r = u.int_in(d["rev"], 1, 10**12)
        c = u.int_in(d["cogs"], 0, 10**12)
        o = u.int_in(d["opex"], 0, 10**12)
        if any(v is None for v in (r, c, o)):
            return u.inv(tid, "bad_input")
        g = r - c
        e = r - (c + o)
        g_m = rhe(10000 * g, r)
        o_m = rhe(10000 * e, r)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_prof": g,
            "ebit": e,
            "gm_bps": g_m,
            "op_bps": o_m,
        }

    def fn_check_cor_int(tid, d, u):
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
        a = u.int_in(d["alerts"], 1, 10**6)
        t = u.int_in(d["true_pos"], 1, 10**6)
        f = u.int_in(d["false_pos"], 0, 10**6)
        l = u.int_in(d["loss_prev"], 0, 10**12)
        if any(x is None for x in (a, t, f, l)) or a - t != f:
            return u.inv(tid, "bad_input")
        bps = he(10000 * t, a)
        per = he(l, t)
        return {
            "task_id": tid,
            "status": "valid",
            "prec_bps": bps,
            "avg_prev": per,
            "high_prec": not (bps < 5000),
        }

    def fn_check_sus_ini(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cost_c"], 1, 10**11)
        r = u.int_in(d["rebate_c"], 0, 10**11)
        s = u.int_in(d["ann_sav"], 1, 10**10)
        y = u.int_in(d["life_yr"], 1, 40)
        if any(v is None for v in (c, r, s, y)):
            return u.inv(tid, "bad_input")
        out = c - r if c > r else 0
        gain = y * s
        val = gain - out
        return {
            "task_id": tid,
            "status": "valid",
            "net_cost": out,
            "life_sav": gain,
            "net_val": val,
            "approve": gain > out,
        }

    def fn_check_req_doc(tid, d, u):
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
        r = u.int_in(d["reqs"], 1, 10**5)
        s = u.int_in(d["signed_off"], 0, 10**5)
        a = u.int_in(d["ambig_cnt"], 0, 10**5)
        if any(x is None for x in (r, s, a)) or s > r:
            return u.inv(tid, "bad_input")
        pend = r - s
        rate = rhe(10000 * s, r)
        return {
            "task_id": tid,
            "status": "valid",
            "unapproved": pend,
            "sign_bps": rate,
            "ready_dev": (pend + a) == 0,
        }

    CHECK_FNS = {
        "onet-15953-create-business-continuity-disaster-recovery": fn_check_bcdr_bd,
        "onet-15959-prepare-reports-summarizing-operational-results": fn_check_ops_res,
        "onet-15966-conduct-oversee-collection-corporate-intelligence": fn_check_cor_int,
        "onet-15979-assess-propose-sustainability-initiatives-conside": fn_check_sus_ini,
        "onet-15982-prepare-requirements-documentation-use-software": fn_check_req_doc,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_trd_met(tid, d, u):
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
        n = u.int_in(d["orders"], 1, 10**8)
        f = u.int_in(d["fills"], 0, 10**8)
        r = u.int_in(d["rejects"], 0, 10**8)
        l = u.int_in(d["lat_us"], 1, 10**7)
        if any(x is None for x in (n, f, r, l)) or r + f > n:
            return u.inv(tid, "bad_input")
        rf = rhe(10000 * f, n)
        rr = rhe(10000 * r, n)
        ok = not (rr > 50 or l > 500)
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": rf,
            "rej_bps": rr,
            "sla_ok": ok,
        }

    def fn_check_fin_prd(tid, d, u):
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
        a = u.int_in(d["aum"], 1, 10**13)
        f = u.int_in(d["fee_bps"], 1, 1000)
        c = u.int_in(d["dev_cost"], 0, 10**11)
        o = u.int_in(d["ops_yr"], 0, 10**11)
        if any(v is None for v in (a, f, c, o)):
            return u.inv(tid, "bad_input")
        rev = he(f * a, 10000)
        yr1 = rev - (c + o)
        return {
            "task_id": tid,
            "status": "valid",
            "ann_rev": rev,
            "net_yr1": yr1,
            "viable": rev - o > 0,
        }

    def fn_check_mod_mnt(tid, d, u):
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
        m = u.int_in(d["models"], 1, 10**5)
        v = u.int_in(d["validated"], 0, 10**5)
        b = u.int_in(d["breaches"], 0, 10**5)
        if any(x is None for x in (m, v, b)) or v > m:
            return u.inv(tid, "bad_input")
        rem = m - v
        rate = rhe(10000 * v, m)
        return {
            "task_id": tid,
            "status": "valid",
            "pending": rem,
            "val_bps": rate,
            "compliant": (rem + b) == 0,
        }

    def fn_check_res_sum(tid, d, u):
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
        c = u.int_in(d["covered"], 1, 10**5)
        b = u.int_in(d["buy_cnt"], 0, 10**5)
        h = u.int_in(d["hold_cnt"], 0, 10**5)
        s = u.int_in(d["sell_cnt"], 0, 10**5)
        if any(v is None for v in (c, b, h, s)) or c - b - h != s:
            return u.inv(tid, "bad_input")
        pct = he(10000 * b, c)
        net = b - s
        return {
            "task_id": tid,
            "status": "valid",
            "buy_bps": pct,
            "bull_net": net,
            "bullish": b > s,
        }

    def fn_check_fin_int(tid, d, u):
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
        a = u.int_in(d["act_eps"], 1, 10**7)
        e = u.int_in(d["est_eps"], 1, 10**7)
        p = u.int_in(d["price_c"], 1, 10**9)
        if any(x is None for x in (a, e, p)):
            return u.inv(tid, "bad_input")
        diff = a - e
        bps = rhe(10000 * diff, e)
        mult = rhe(10 * p, a)
        return {
            "task_id": tid,
            "status": "valid",
            "surp_bps": bps,
            "pe_x10": mult,
            "beat": a > e,
        }

    CHECK_FNS = {
        "onet-15984-identify-track-maintain-metrics-trading": fn_check_trd_met,
        "onet-15986-research-new-financial-products-analytics": fn_check_fin_prd,
        "onet-15987-maintain-modify-financial-analytic-models": fn_check_mod_mnt,
        "onet-15988-produce-written-summary-reports-financial": fn_check_res_sum,
        "onet-15989-interpret-results-financial-analysis": fn_check_fin_int,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Monitor financial or operational performance of individual investments to ensure portfolios meet risk goals": "onet-15669-monitor-financial-operational-performance-individ",
  "Design or implement supply chains that support business strategies adapted to changing market conditions": "onet-15701-design-implement-supply-chains-support",
  "Update schedules, estimates, forecasts, or budgets for wind projects": "onet-15828-update-schedules-estimates-forecasts-budgets",
  "Create wind energy project plans": "onet-15838-create-wind-energy-project-plans",
  "Estimate costs for environmental cleanup and remediation of land redevelopment projects": "onet-15850-estimate-costs-environmental-cleanup-remediation",
  "Develop or maintain cost estimates, forecasts, or cost models": "onet-15872-develop-maintain-cost-estimates-forecasts",
  "Determine feasibility of designing new facilities or modifying existing facilities": "onet-15873-feasibility-designing-new-facilities-modifying",
  "Review procedures, such as distribution or inventory management, to ensure maximum efficiency or minimum cost": "onet-15892-review-distribution-inventory-management-maximum",
  "Develop or maintain models for logistics uses, such as cost estimating or demand forecasting": "onet-15900-develop-maintain-models-logistics-uses",
  "Analyze logistics data, using methods such as data mining, data modeling, or cost or benefit analysis": "onet-15905-analyze-logistics-data-methods-data",
  "Create business continuity and disaster recovery budgets": "onet-15953-create-business-continuity-disaster-recovery",
  "Prepare reports summarizing operational results, financial performance": "onet-15959-prepare-reports-summarizing-operational-results",
  "Conduct or oversee collection of corporate intelligence to avoid fraud, financial crime, cyber attack, terrorism": "onet-15966-conduct-oversee-collection-corporate-intelligence",
  "Assess or propose sustainability initiatives, considering factors such as cost effectiveness": "onet-15979-assess-propose-sustainability-initiatives-conside",
  "Prepare requirements documentation for use by software developers": "onet-15982-prepare-requirements-documentation-use-software",
  "Identify, track, or maintain metrics for trading system operations": "onet-15984-identify-track-maintain-metrics-trading",
  "Research new financial products or analytics to determine their usefulness": "onet-15986-research-new-financial-products-analytics",
  "Maintain or modify all financial analytic models in use": "onet-15987-maintain-modify-financial-analytic-models",
  "Produce written summary reports of financial research results": "onet-15988-produce-written-summary-reports-financial",
  "Interpret results of financial analysis procedures": "onet-15989-interpret-results-financial-analysis"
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
