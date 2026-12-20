#!/usr/bin/env python3
"""Deterministic renderer for onet-15669-monitor-financial-operational-performance-individ."""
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

    def fn_render_inv_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pv = u.int_in(d["port_val"], 1, 10**13)
        ps = u.int_in(d["pos_val"], 1, 10**13)
        vb = u.int_in(d["var_bps"], 0, 10000)
        mv = u.int_in(d["max_var"], 0, 10000)
        if None in (pv, ps, vb, mv) or ps > pv:
            return u.inv(tid, "bad_input")
        wt = u.div_he(ps * 10000, pv)
        vc = u.div_he(ps * vb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "wt_bps": wt,
            "var_cents": vc,
            "in_risk_lim": vb <= mv,
        }

    def fn_render_sup_chn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 10**7)
        mc = u.int_in(d["mfg_cents"], 1, 10**8)
        sc = u.int_in(d["ship_cents"], 0, 10**8)
        hc = u.int_in(d["hold_cents"], 0, 10**8)
        if None in (un, mc, sc, hc):
            return u.inv(tid, "bad_input")
        ul = mc + sc + hc
        sbps = u.div_he(sc * 10000, ul)
        return {
            "task_id": tid,
            "status": "valid",
            "unit_landed": ul,
            "total_cost": un * ul,
            "ship_bps": sbps,
        }

    def fn_render_wnd_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ob = u.int_in(d["orig_bud"], 1, 10**12)
        re_ = u.int_in(d["rev_est"], 1, 10**12)
        sp = u.int_in(d["spent"], 0, 10**12)
        pd = u.int_in(d["pct_done"], 0, 100)
        if None in (ob, re_, sp, pd):
            return u.inv(tid, "bad_input")
        var = re_ - ob
        rem = max(0, re_ - sp)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cents": var,
            "rem_cost": rem,
            "over_run": re_ > ob,
        }

    def fn_render_wnd_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["turbines"], 1, 5000)
        mw = u.int_in(d["mw_each"], 1, 50)
        cb = u.int_in(d["cap_bps"], 100, 10000)
        cx = u.int_in(d["capex_mw"], 1, 10**10)
        if None in (tb, mw, cb, cx):
            return u.inv(tid, "bad_input")
        tmw = tb * mw
        emw = u.div_he(tmw * cb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_mw": tmw,
            "eff_mw": emw,
            "total_capex": tmw * cx,
        }

    def fn_render_rem_est(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["acres"], 1, 10**5)
        sa = u.int_in(d["soil_acre"], 1, 10**9)
        wf = u.int_in(d["water_fee"], 0, 10**10)
        cb = u.int_in(d["cont_bps"], 0, 5000)
        if None in (ac, sa, wf, cb):
            return u.inv(tid, "bad_input")
        base = ac * sa + wf
        cont = u.div_he(base * cb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_cost": base,
            "cont_cost": cont,
            "total_est": base + cont,
        }

    RENDER_FNS = {
        "onet-15669-monitor-financial-operational-performance-individ": fn_render_inv_mon,
        "onet-15701-design-implement-supply-chains-support": fn_render_sup_chn,
        "onet-15828-update-schedules-estimates-forecasts-budgets": fn_render_wnd_bud,
        "onet-15838-create-wind-energy-project-plans": fn_render_wnd_pln,
        "onet-15850-estimate-costs-environmental-cleanup-remediation": fn_render_rem_est,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_cst_mod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fixed_c"], 0, 10**11)
        vu = u.int_in(d["var_unit"], 0, 10**8)
        un = u.int_in(d["units"], 1, 10**7)
        eb = u.int_in(d["esc_bps"], 0, 5000)
        if None in (fc, vu, un, eb):
            return u.inv(tid, "bad_input")
        base = fc + vu * un
        esc = u.div_he(base * eb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_cost": base,
            "esc_cost": esc,
            "forecast": base + esc,
        }

    def fn_render_fac_fsb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nc = u.int_in(d["new_cost"], 1, 10**12)
        mc = u.int_in(d["mod_cost"], 1, 10**12)
        no = u.int_in(d["new_op"], 0, 10**11)
        mo = u.int_in(d["mod_op"], 0, 10**11)
        yr = u.int_in(d["years"], 1, 50)
        if None in (nc, mc, no, mo, yr):
            return u.inv(tid, "bad_input")
        nt = nc + no * yr
        mt = mc + mo * yr
        return {
            "task_id": tid,
            "status": "valid",
            "new_tco": nt,
            "mod_tco": mt,
            "prefer_mod": mt <= nt,
            "savings": abs(nt - mt),
        }

    def fn_render_inv_eff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cg = u.int_in(d["cogs"], 1, 10**12)
        ai = u.int_in(d["avg_inv"], 1, 10**12)
        tt = u.int_in(d["tgt_turn"], 1, 100)
        if None in (cg, ai, tt):
            return u.inv(tid, "bad_input")
        trn = u.div_he(cg * 100, ai)
        dio = u.div_he(ai * 365, cg)
        return {
            "task_id": tid,
            "status": "valid",
            "turn_x100": trn,
            "dio_days": dio,
            "meets_tgt": trn >= tt * 100,
        }

    def fn_render_log_mod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = u.int_in(d["dem_units"], 1, 10**8)
        oc = u.int_in(d["ord_cost"], 1, 10**8)
        hu = u.int_in(d["hold_unit"], 1, 10**7)
        ls = u.int_in(d["lot_sz"], 1, 10**7)
        if None in (dm, oc, hu, ls):
            return u.inv(tid, "bad_input")
        ords = u.div_he(dm, ls)
        to = ords * oc
        th = u.div_he(ls * hu, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "ord_cnt": ords,
            "hold_cost": th,
            "total_log": to + th,
        }

    def fn_render_log_cba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["lane_cost"], 1, 10**10)
        nc = u.int_in(d["new_cost"], 1, 10**10)
        im = u.int_in(d["impl_fee"], 0, 10**11)
        mo = u.int_in(d["months"], 1, 120)
        if None in (lc, nc, im, mo):
            return u.inv(tid, "bad_input")
        ms = lc - nc
        ts = ms * mo
        nb = ts - im
        return {
            "task_id": tid,
            "status": "valid",
            "mo_sav": ms,
            "net_ben": nb,
            "viable": nb > 0,
        }

    RENDER_FNS = {
        "onet-15872-develop-maintain-cost-estimates-forecasts": fn_render_cst_mod,
        "onet-15873-feasibility-designing-new-facilities-modifying": fn_render_fac_fsb,
        "onet-15892-review-distribution-inventory-management-maximum": fn_render_inv_eff,
        "onet-15900-develop-maintain-models-logistics-uses": fn_render_log_mod,
        "onet-15905-analyze-logistics-data-methods-data": fn_render_log_cba,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_bcdr_bd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["dr_site"], 0, 10**11)
        bm = u.int_in(d["backup_mo"], 0, 10**10)
        dc = u.int_in(d["drill_cost"], 0, 10**10)
        cb = u.int_in(d["cap_bud"], 1, 10**11)
        if None in (ds, bm, dc, cb):
            return u.inv(tid, "bad_input")
        ann = ds + bm * 12 + dc
        return {
            "task_id": tid,
            "status": "valid",
            "ann_tot": ann,
            "var_bud": ann - cb,
            "within_bud": ann <= cb,
        }

    def fn_render_ops_res(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rv = u.int_in(d["rev"], 1, 10**12)
        cg = u.int_in(d["cogs"], 0, 10**12)
        ox = u.int_in(d["opex"], 0, 10**12)
        if None in (rv, cg, ox):
            return u.inv(tid, "bad_input")
        gp = rv - cg
        eb = gp - ox
        gm = u.div_he(gp * 10000, rv)
        op = u.div_he(eb * 10000, rv)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_prof": gp,
            "ebit": eb,
            "gm_bps": gm,
            "op_bps": op,
        }

    def fn_render_cor_int(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        al = u.int_in(d["alerts"], 1, 10**6)
        tp = u.int_in(d["true_pos"], 1, 10**6)
        fp = u.int_in(d["false_pos"], 0, 10**6)
        lp = u.int_in(d["loss_prev"], 0, 10**12)
        if None in (al, tp, fp, lp) or tp + fp != al:
            return u.inv(tid, "bad_input")
        pr = u.div_he(tp * 10000, al)
        av = u.div_he(lp, tp)
        return {
            "task_id": tid,
            "status": "valid",
            "prec_bps": pr,
            "avg_prev": av,
            "high_prec": pr >= 5000,
        }

    def fn_render_sus_ini(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cost_c"], 1, 10**11)
        rc = u.int_in(d["rebate_c"], 0, 10**11)
        sv = u.int_in(d["ann_sav"], 1, 10**10)
        ly = u.int_in(d["life_yr"], 1, 40)
        if None in (cc, rc, sv, ly):
            return u.inv(tid, "bad_input")
        nc = max(0, cc - rc)
        ls = sv * ly
        nv = ls - nc
        return {
            "task_id": tid,
            "status": "valid",
            "net_cost": nc,
            "life_sav": ls,
            "net_val": nv,
            "approve": nv > 0,
        }

    def fn_render_req_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 10**5)
        so = u.int_in(d["signed_off"], 0, 10**5)
        am = u.int_in(d["ambig_cnt"], 0, 10**5)
        if None in (rq, so, am) or so > rq:
            return u.inv(tid, "bad_input")
        un = rq - so
        sb = u.div_he(so * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "unapproved": un,
            "sign_bps": sb,
            "ready_dev": un == 0 and am == 0,
        }

    RENDER_FNS = {
        "onet-15953-create-business-continuity-disaster-recovery": fn_render_bcdr_bd,
        "onet-15959-prepare-reports-summarizing-operational-results": fn_render_ops_res,
        "onet-15966-conduct-oversee-collection-corporate-intelligence": fn_render_cor_int,
        "onet-15979-assess-propose-sustainability-initiatives-conside": fn_render_sus_ini,
        "onet-15982-prepare-requirements-documentation-use-software": fn_render_req_doc,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_trd_met(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 10**8)
        fl = u.int_in(d["fills"], 0, 10**8)
        rj = u.int_in(d["rejects"], 0, 10**8)
        lt = u.int_in(d["lat_us"], 1, 10**7)
        if None in (od, fl, rj, lt) or fl + rj > od:
            return u.inv(tid, "bad_input")
        fb = u.div_he(fl * 10000, od)
        rb = u.div_he(rj * 10000, od)
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": fb,
            "rej_bps": rb,
            "sla_ok": rb <= 50 and lt <= 500,
        }

    def fn_render_fin_prd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        am = u.int_in(d["aum"], 1, 10**13)
        fb = u.int_in(d["fee_bps"], 1, 1000)
        dc = u.int_in(d["dev_cost"], 0, 10**11)
        oy = u.int_in(d["ops_yr"], 0, 10**11)
        if None in (am, fb, dc, oy):
            return u.inv(tid, "bad_input")
        ar = u.div_he(am * fb, 10000)
        n1 = ar - dc - oy
        return {
            "task_id": tid,
            "status": "valid",
            "ann_rev": ar,
            "net_yr1": n1,
            "viable": ar > oy,
        }

    def fn_render_mod_mnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["models"], 1, 10**5)
        vl = u.int_in(d["validated"], 0, 10**5)
        br = u.int_in(d["breaches"], 0, 10**5)
        if None in (md, vl, br) or vl > md:
            return u.inv(tid, "bad_input")
        pn = md - vl
        vb = u.div_he(vl * 10000, md)
        return {
            "task_id": tid,
            "status": "valid",
            "pending": pn,
            "val_bps": vb,
            "compliant": pn == 0 and br == 0,
        }

    def fn_render_res_sum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cv = u.int_in(d["covered"], 1, 10**5)
        by = u.int_in(d["buy_cnt"], 0, 10**5)
        hd = u.int_in(d["hold_cnt"], 0, 10**5)
        sl = u.int_in(d["sell_cnt"], 0, 10**5)
        if None in (cv, by, hd, sl) or by + hd + sl != cv:
            return u.inv(tid, "bad_input")
        bb = u.div_he(by * 10000, cv)
        bn = by - sl
        return {
            "task_id": tid,
            "status": "valid",
            "buy_bps": bb,
            "bull_net": bn,
            "bullish": bn > 0,
        }

    def fn_render_fin_int(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ae = u.int_in(d["act_eps"], 1, 10**7)
        ee = u.int_in(d["est_eps"], 1, 10**7)
        pc = u.int_in(d["price_c"], 1, 10**9)
        if None in (ae, ee, pc):
            return u.inv(tid, "bad_input")
        sp = ae - ee
        sb = u.div_he(sp * 10000, ee)
        pe = u.div_he(pc * 10, ae)
        return {
            "task_id": tid,
            "status": "valid",
            "surp_bps": sb,
            "pe_x10": pe,
            "beat": sp > 0,
        }

    RENDER_FNS = {
        "onet-15984-identify-track-maintain-metrics-trading": fn_render_trd_met,
        "onet-15986-research-new-financial-products-analytics": fn_render_fin_prd,
        "onet-15987-maintain-modify-financial-analytic-models": fn_render_mod_mnt,
        "onet-15988-produce-written-summary-reports-financial": fn_render_res_sum,
        "onet-15989-interpret-results-financial-analysis": fn_render_fin_int,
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
