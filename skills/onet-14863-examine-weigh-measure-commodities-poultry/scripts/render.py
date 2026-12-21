#!/usr/bin/env python3
"""Deterministic renderer for onet-14863-examine-weigh-measure-commodities-poultry."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "bar-pour-cost-variance": "bar-pour-cost-variance",
  "catering-prep-scale-sheet": "catering-prep-scale-sheet",
  "fda-allergen-matrix": "fda-allergen-matrix",
  "frost-date-planting-ics": "frost-date-planting-ics",
  "irrigation-zone-gpm-check": "irrigation-zone-gpm-check",
  "livestock-feed-ration-sum": "livestock-feed-ration-sum",
  "menu-food-cost-matrix": "menu-food-cost-matrix",
  "onet-14863-examine-weigh-measure-commodities-poultry": "onet-14863-examine-weigh-measure-commodities-poultry",
  "onet-23341-record-numbers-types-fish-shellfish": "onet-23341-record-numbers-types-fish-shellfish",
  "onet-23354-schedule-crews-equipment-transportation-several": "onet-23354-schedule-crews-equipment-transportation-several",
  "onet-23359-read-inventory-records-customer-orders": "onet-23359-read-inventory-records-customer-orders",
  "onet-23362-prepare-maintain-time-payroll-reports": "onet-23362-prepare-maintain-time-payroll-reports",
  "onet-23366-calculate-monitor-budgets-maintenance-development": "onet-23366-calculate-monitor-budgets-maintenance-development",
  "onet-23368-monitor-operations-identify-solve-problems": "onet-23368-monitor-operations-identify-solve-problems",
  "onet-9811-evaluate-log-characteristics-grades-established": "onet-9811-evaluate-log-characteristics-grades-established",
  "onet-9812-record-data-about-individual-trees": "onet-9812-record-data-about-individual-trees",
  "onet-9814-measure-felled-logs-loads-pulpwood": "onet-9814-measure-felled-logs-loads-pulpwood",
  "onet-9815-measure-log-lengths-mark-boles": "onet-9815-measure-log-lengths-mark-boles",
  "onet-9816-identify-logs-substandard-special-grade": "onet-9816-identify-logs-substandard-special-grade",
  "recipe-bakers-pct-scale": "recipe-bakers-pct-scale"
}
REQ_FIELDS = {
  "bar-pour-cost-variance": [
    "pos_oz",
    "used_oz",
    "cost_c",
    "sales_c"
  ],
  "catering-prep-scale-sheet": [
    "guests",
    "vegan",
    "gf_cnt",
    "base_g"
  ],
  "fda-allergen-matrix": [
    "dishes",
    "big9_hits",
    "cross_risk"
  ],
  "frost-date-planting-ics": [
    "last_frost",
    "crops_spec"
  ],
  "irrigation-zone-gpm-check": [
    "heads",
    "head_x10",
    "supply_x10"
  ],
  "livestock-feed-ration-sum": [
    "head_cnt",
    "avg_kg",
    "dm_bps",
    "days"
  ],
  "menu-food-cost-matrix": [
    "batch_c",
    "portions",
    "price_c"
  ],
  "onet-14863-examine-weigh-measure-commodities-poultry": [
    "birds",
    "tot_g",
    "rejects"
  ],
  "onet-23341-record-numbers-types-fish-shellfish": [
    "reared",
    "harvested",
    "released",
    "shipped"
  ],
  "onet-23354-schedule-crews-equipment-transportation-several": [
    "sites",
    "crews",
    "trucks",
    "shift_h"
  ],
  "onet-23359-read-inventory-records-customer-orders": [
    "on_hand",
    "ordered",
    "inbound"
  ],
  "onet-23362-prepare-maintain-time-payroll-reports": [
    "reg_h",
    "ot_h",
    "rate_c"
  ],
  "onet-23366-calculate-monitor-budgets-maintenance-development": [
    "budget_usd",
    "spent_usd",
    "commit_usd"
  ],
  "onet-23368-monitor-operations-identify-solve-problems": [
    "checks",
    "hazards",
    "resolved"
  ],
  "onet-9811-evaluate-log-characteristics-grades-established": [
    "diam_cm",
    "knots",
    "rot_bps"
  ],
  "onet-9812-record-data-about-individual-trees": [
    "trees",
    "gross_bf",
    "cull_bf"
  ],
  "onet-9814-measure-felled-logs-loads-pulpwood": [
    "gross_kg",
    "tare_kg",
    "usd_ton"
  ],
  "onet-9815-measure-log-lengths-mark-boles": [
    "bole_cm",
    "cut_cm",
    "trim_cm"
  ],
  "onet-9816-identify-logs-substandard-special-grade": [
    "logs",
    "sub_std",
    "special"
  ],
  "recipe-bakers-pct-scale": [
    "flour_g",
    "water_bps",
    "salt_bps",
    "yeast_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "bar-pour-cost-variance": [
    "cost_c",
    "pos_oz",
    "sales_c",
    "used_oz"
  ],
  "catering-prep-scale-sheet": [
    "base_g",
    "gf_cnt",
    "guests",
    "vegan"
  ],
  "fda-allergen-matrix": [
    "big9_hits",
    "cross_risk",
    "dishes"
  ],
  "frost-date-planting-ics": [
    "crops_spec",
    "last_frost"
  ],
  "irrigation-zone-gpm-check": [
    "head_x10",
    "heads",
    "supply_x10"
  ],
  "livestock-feed-ration-sum": [
    "avg_kg",
    "days",
    "dm_bps",
    "head_cnt"
  ],
  "menu-food-cost-matrix": [
    "batch_c",
    "portions",
    "price_c"
  ],
  "onet-14863-examine-weigh-measure-commodities-poultry": [
    "birds",
    "rejects",
    "tot_g"
  ],
  "onet-23341-record-numbers-types-fish-shellfish": [
    "harvested",
    "reared",
    "released",
    "shipped"
  ],
  "onet-23354-schedule-crews-equipment-transportation-several": [
    "crews",
    "shift_h",
    "sites",
    "trucks"
  ],
  "onet-23359-read-inventory-records-customer-orders": [
    "inbound",
    "on_hand",
    "ordered"
  ],
  "onet-23362-prepare-maintain-time-payroll-reports": [
    "ot_h",
    "rate_c",
    "reg_h"
  ],
  "onet-23366-calculate-monitor-budgets-maintenance-development": [
    "budget_usd",
    "commit_usd",
    "spent_usd"
  ],
  "onet-23368-monitor-operations-identify-solve-problems": [
    "checks",
    "hazards",
    "resolved"
  ],
  "onet-9811-evaluate-log-characteristics-grades-established": [
    "diam_cm",
    "knots",
    "rot_bps"
  ],
  "onet-9812-record-data-about-individual-trees": [
    "cull_bf",
    "gross_bf",
    "trees"
  ],
  "onet-9814-measure-felled-logs-loads-pulpwood": [
    "gross_kg",
    "tare_kg",
    "usd_ton"
  ],
  "onet-9815-measure-log-lengths-mark-boles": [
    "bole_cm",
    "cut_cm",
    "trim_cm"
  ],
  "onet-9816-identify-logs-substandard-special-grade": [
    "logs",
    "special",
    "sub_std"
  ],
  "recipe-bakers-pct-scale": [
    "flour_g",
    "salt_bps",
    "water_bps",
    "yeast_bps"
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
    ROUTES = {
        "poultry_wt": "onet-14863-examine-weigh-measure-commodities-poultry",
        "fish_tally": "onet-23341-record-numbers-types-fish-shellfish",
        "crew_sched": "onet-23354-schedule-crews-equipment-transportation-several",
        "inv_orders": "onet-23359-read-inventory-records-customer-orders",
        "ag_payroll": "onet-23362-prepare-maintain-time-payroll-reports",
    }

    def fn_render_poultry_wt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bd = u.int_in(d["birds"], 1, 500000)
        tg = u.int_in(d["tot_g"], 100, 2000000000)
        rj = u.int_in(d["rejects"], 0, 500000)
        if None in (bd, tg, rj) or rj > bd:
            return u.inv(tid, "bad_input")
        avg_g = u.div_he(tg, bd)
        pass_n = bd - rj
        pass_bps = u.div_he(pass_n * 10000, bd)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_grams": avg_g,
            "passed_birds": pass_n,
            "pass_bps": pass_bps,
            "grade_a_lot": pass_bps >= 9500,
        }

    def fn_render_fish_tally(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rr = u.int_in(d["reared"], 1, 10000000)
        hv = u.int_in(d["harvested"], 0, 10000000)
        rl = u.int_in(d["released"], 0, 10000000)
        sh = u.int_in(d["shipped"], 0, 10000000)
        if None in (rr, hv, rl, sh) or hv + rl > rr or sh > hv:
            return u.inv(tid, "bad_input")
        on_hand = rr - hv - rl
        unsold = hv - sh
        surv_bps = u.div_he((hv + rl) * 10000, rr)
        return {
            "task_id": tid,
            "status": "valid",
            "stock_remaining": on_hand,
            "unshipped": unsold,
            "harvest_rel_bps": surv_bps,
        }

    def fn_render_crew_sched(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["sites"], 1, 500)
        cr = u.int_in(d["crews"], 1, 500)
        tr = u.int_in(d["trucks"], 1, 500)
        sh = u.int_in(d["shift_h"], 4, 16)
        if None in (st, cr, tr, sh):
            return u.inv(tid, "bad_input")
        active_teams = min(cr, tr)
        man_hours = active_teams * sh
        covered_bps = u.div_he(min(active_teams, st) * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "dispatchable_teams": active_teams,
            "team_hours": man_hours,
            "site_cov_bps": covered_bps,
            "all_sites_covered": active_teams >= st,
        }

    def fn_render_inv_orders(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        oh = u.int_in(d["on_hand"], 0, 1000000)
        od = u.int_in(d["ordered"], 1, 1000000)
        ib = u.int_in(d["inbound"], 0, 1000000)
        if None in (oh, od, ib):
            return u.inv(tid, "bad_input")
        avail = oh + ib
        short = max(0, od - avail)
        fill_bps = u.div_he(min(avail, od) * 10000, od)
        return {
            "task_id": tid,
            "status": "valid",
            "total_supply": avail,
            "backorder_qty": short,
            "fill_bps": fill_bps,
            "can_fulfill": short == 0,
        }

    def fn_render_ag_payroll(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rh = u.int_in(d["reg_h"], 0, 80)
        oh = u.int_in(d["ot_h"], 0, 60)
        rc = u.int_in(d["rate_c"], 500, 20000)
        if None in (rh, oh, rc) or rh + oh == 0:
            return u.inv(tid, "bad_input")
        reg_pay = rh * rc
        ot_pay = u.div_he(oh * rc * 3, 2)
        gross = reg_pay + ot_pay
        return {
            "task_id": tid,
            "status": "valid",
            "reg_cents": reg_pay,
            "ot_cents": ot_pay,
            "gross_cents": gross,
            "total_hours": rh + oh,
        }

    RENDER_FNS = {
        "onet-14863-examine-weigh-measure-commodities-poultry": fn_render_poultry_wt,
        "onet-23341-record-numbers-types-fish-shellfish": fn_render_fish_tally,
        "onet-23354-schedule-crews-equipment-transportation-several": fn_render_crew_sched,
        "onet-23359-read-inventory-records-customer-orders": fn_render_inv_orders,
        "onet-23362-prepare-maintain-time-payroll-reports": fn_render_ag_payroll,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "maint_budg": "onet-23366-calculate-monitor-budgets-maintenance-development",
        "ops_safety": "onet-23368-monitor-operations-identify-solve-problems",
        "log_grade": "onet-9811-evaluate-log-characteristics-grades-established",
        "tree_tally": "onet-9812-record-data-about-individual-trees",
        "pulp_scale": "onet-9814-measure-felled-logs-loads-pulpwood",
    }

    def fn_render_maint_budg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bg = u.int_in(d["budget_usd"], 100, 100000000)
        sp = u.int_in(d["spent_usd"], 0, 100000000)
        cm = u.int_in(d["commit_usd"], 0, 100000000)
        if None in (bg, sp, cm):
            return u.inv(tid, "bad_input")
        encumb = sp + cm
        rem = bg - encumb
        burn_bps = u.div_he(encumb * 10000, bg)
        return {
            "task_id": tid,
            "status": "valid",
            "encumbered_usd": encumb,
            "remaining_usd": rem,
            "burn_bps": burn_bps,
            "within_budget": rem >= 0,
        }

    def fn_render_ops_safety(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ck = u.int_in(d["checks"], 1, 50000)
        hz = u.int_in(d["hazards"], 0, 50000)
        rs = u.int_in(d["resolved"], 0, 50000)
        if None in (ck, hz, rs) or hz > ck or rs > hz:
            return u.inv(tid, "bad_input")
        open_hz = hz - rs
        close_bps = u.div_he(rs * 10000, hz) if hz > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "open_hazards": open_hz,
            "closure_bps": close_bps,
            "safety_clear": open_hz == 0,
        }

    def fn_render_log_grade(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dm = u.int_in(d["diam_cm"], 10, 200)
        kn = u.int_in(d["knots"], 0, 50)
        rb = u.int_in(d["rot_bps"], 0, 10000)
        if None in (dm, kn, rb):
            return u.inv(tid, "bad_input")
        sound_bps = 10000 - rb
        veneer = dm >= 40 and kn <= 2 and rb <= 500
        sawlog = dm >= 25 and rb <= 2000
        return {
            "task_id": tid,
            "status": "valid",
            "sound_bps": sound_bps,
            "is_veneer": veneer,
            "is_sawlog": sawlog,
        }

    def fn_render_tree_tally(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tr = u.int_in(d["trees"], 1, 100000)
        gb = u.int_in(d["gross_bf"], 10, 50000000)
        cb = u.int_in(d["cull_bf"], 0, 50000000)
        if None in (tr, gb, cb) or cb > gb:
            return u.inv(tid, "bad_input")
        net_bf = gb - cb
        avg_bf = u.div_he(net_bf, tr)
        net_bps = u.div_he(net_bf * 10000, gb)
        return {
            "task_id": tid,
            "status": "valid",
            "net_bf": net_bf,
            "avg_bf_tree": avg_bf,
            "net_bps": net_bps,
        }

    def fn_render_pulp_scale(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gk = u.int_in(d["gross_kg"], 1000, 100000)
        tk = u.int_in(d["tare_kg"], 500, 40000)
        ut = u.int_in(d["usd_ton"], 10, 500)
        if None in (gk, tk, ut) or tk >= gk:
            return u.inv(tid, "bad_input")
        net_kg = gk - tk
        val_usd = u.div_he(net_kg * ut, 1000)
        cords_x10 = u.div_he(net_kg * 10, 2200)
        return {
            "task_id": tid,
            "status": "valid",
            "net_kg": net_kg,
            "load_value_usd": val_usd,
            "cords_x10": cords_x10,
        }

    RENDER_FNS = {
        "onet-23366-calculate-monitor-budgets-maintenance-development": fn_render_maint_budg,
        "onet-23368-monitor-operations-identify-solve-problems": fn_render_ops_safety,
        "onet-9811-evaluate-log-characteristics-grades-established": fn_render_log_grade,
        "onet-9812-record-data-about-individual-trees": fn_render_tree_tally,
        "onet-9814-measure-felled-logs-loads-pulpwood": fn_render_pulp_scale,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "bole_buck": "onet-9815-measure-log-lengths-mark-boles",
        "log_reject": "onet-9816-identify-logs-substandard-special-grade",
        "bar_pour": "bar-pour-cost-variance",
        "cater_prep": "catering-prep-scale-sheet",
        "fda_allerg": "fda-allergen-matrix",
    }

    def fn_render_bole_buck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bc = u.int_in(d["bole_cm"], 200, 5000)
        cc = u.int_in(d["cut_cm"], 100, 1000)
        tc = u.int_in(d["trim_cm"], 0, 50)
        if None in (bc, cc, tc):
            return u.inv(tid, "bad_input")
        step = cc + tc
        logs = bc // step
        waste = bc - logs * step
        yield_bps = u.div_he((logs * cc) * 10000, bc)
        return {
            "task_id": tid,
            "status": "valid",
            "log_count": logs,
            "waste_cm": waste,
            "yield_bps": yield_bps,
        }

    def fn_render_log_reject(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lg = u.int_in(d["logs"], 1, 50000)
        ss = u.int_in(d["sub_std"], 0, 50000)
        sp = u.int_in(d["special"], 0, 50000)
        if None in (lg, ss, sp) or ss + sp > lg:
            return u.inv(tid, "bad_input")
        std_n = lg - ss - sp
        sub_bps = u.div_he(ss * 10000, lg)
        spec_bps = u.div_he(sp * 10000, lg)
        return {
            "task_id": tid,
            "status": "valid",
            "standard_logs": std_n,
            "substandard_bps": sub_bps,
            "special_bps": spec_bps,
            "return_lot": sub_bps > 1500,
        }

    def fn_render_bar_pour(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        po = u.int_in(d["pos_oz"], 1, 100000)
        uo = u.int_in(d["used_oz"], 1, 100000)
        cc = u.int_in(d["cost_c"], 100, 10000000)
        sc = u.int_in(d["sales_c"], 100, 50000000)
        if None in (po, uo, cc, sc):
            return u.inv(tid, "bad_input")
        shrink_oz = uo - po
        shrink_bps = u.div_he(shrink_oz * 10000, uo)
        pour_bps = u.div_he(cc * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "shrink_oz": shrink_oz,
            "shrink_bps": shrink_bps,
            "pour_cost_bps": pour_bps,
            "pour_alert": pour_bps > 2200 or shrink_bps > 500,
        }

    def fn_render_cater_prep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gs = u.int_in(d["guests"], 10, 5000)
        vg = u.int_in(d["vegan"], 0, 5000)
        gf = u.int_in(d["gf_cnt"], 0, 5000)
        bg = u.int_in(d["base_g"], 50, 1000)
        if None in (gs, vg, gf, bg) or vg + gf > gs:
            return u.inv(tid, "bad_input")
        std_g = gs - vg - gf
        tot_g = gs * bg
        buf_g = u.div_he(tot_g * 110, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "std_guests": std_g,
            "net_grams": tot_g,
            "prep_grams_10pct": buf_g,
        }

    def fn_render_fda_allerg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ds = u.int_in(d["dishes"], 1, 2000)
        b9 = u.int_in(d["big9_hits"], 0, 2000)
        cr = u.int_in(d["cross_risk"], 0, 2000)
        if None in (ds, b9, cr) or b9 > ds or cr > ds:
            return u.inv(tid, "bad_input")
        free_n = ds - b9
        free_bps = u.div_he(free_n * 10000, ds)
        clean_line = cr == 0
        return {
            "task_id": tid,
            "status": "valid",
            "allergen_free_dishes": free_n,
            "free_bps": free_bps,
            "zero_cross_contact": clean_line,
        }

    RENDER_FNS = {
        "onet-9815-measure-log-lengths-mark-boles": fn_render_bole_buck,
        "onet-9816-identify-logs-substandard-special-grade": fn_render_log_reject,
        "bar-pour-cost-variance": fn_render_bar_pour,
        "catering-prep-scale-sheet": fn_render_cater_prep,
        "fda-allergen-matrix": fn_render_fda_allerg,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "frost_ics": "frost-date-planting-ics",
        "irrig_gpm": "irrigation-zone-gpm-check",
        "feed_ration": "livestock-feed-ration-sum",
        "menu_cost": "menu-food-cost-matrix",
        "bakers_pct": "recipe-bakers-pct-scale",
    }

    def fn_render_frost_ics(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        lf = u.parse_date(d["last_frost"])
        raw = d["crops_spec"]
        if lf is None or not (2 <= lf.month <= 6):
            return u.inv(tid, "bad_input")
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
            return u.inv(tid, "bad_input")
        recs = [p.strip() for p in raw.strip().split("|")]
        if not recs or len(recs) > 100 or any(not p for p in recs):
            return u.inv(tid, "bad_input")
        seen = set()
        ev_pairs = []
        seed_dates = []
        trans_dates = []
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"name", "indoor_wk", "trans_off"}:
                return u.inv(tid, "bad_input")
            nm = kv["name"]
            if len(nm) > 32 or " " in nm or nm in seen:
                return u.inv(tid, "bad_input")
            iw = u.csv_int(kv["indoor_wk"], 0, 16)
            to = u.csv_int(kv["trans_off"], -28, 42)
            if iw is None or to is None:
                return u.inv(tid, "bad_input")
            seen.add(nm)
            tr_dt = lf + timedelta(days=to)
            sd_dt = tr_dt - timedelta(days=iw * 7)
            seed_dates.append(sd_dt)
            trans_dates.append(tr_dt)
            ev_pairs.append((sd_dt.strftime("%Y%m%d"), f"seed-{nm}"))
            ev_pairs.append((tr_dt.strftime("%Y%m%d"), f"transplant-{nm}"))
        ev_pairs.sort()
        ics_events = [f"DTSTART={dt};SUMMARY={sm}" for dt, sm in ev_pairs]
        same_yr = all(dt.year == lf.year for dt in seed_dates + trans_dates)
        return {
            "task_id": tid,
            "status": "valid",
            "crop_count": len(seen),
            "event_count": len(ics_events),
            "earliest_seed": min(seed_dates).isoformat(),
            "latest_transplant": max(trans_dates).isoformat(),
            "ics_events": ics_events,
            "same_year_all": same_yr,
        }

    def fn_render_irrig_gpm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hd = u.int_in(d["heads"], 1, 500)
        hx = u.int_in(d["head_x10"], 5, 200)
        sx = u.int_in(d["supply_x10"], 20, 2000)
        if None in (hd, hx, sx):
            return u.inv(tid, "bad_input")
        tot_x10 = hd * hx
        max_zone = u.div_he(sx * 8, 10)
        zones = (tot_x10 + max_zone - 1) // max_zone if max_zone > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_gpm_x10": tot_x10,
            "safe_zone_x10": max_zone,
            "min_zones": zones,
            "single_zone_ok": tot_x10 <= max_zone,
        }

    def fn_render_feed_ration(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hc = u.int_in(d["head_cnt"], 1, 50000)
        ak = u.int_in(d["avg_kg"], 20, 1200)
        db = u.int_in(d["dm_bps"], 100, 600)
        dy = u.int_in(d["days"], 1, 365)
        if None in (hc, ak, db, dy):
            return u.inv(tid, "bad_input")
        daily_kg = u.div_he(hc * ak * db, 10000)
        tot_kg = daily_kg * dy
        hay_kg = u.div_he(tot_kg * 70, 100)
        grain_kg = tot_kg - hay_kg
        return {
            "task_id": tid,
            "status": "valid",
            "daily_dm_kg": daily_kg,
            "total_dm_kg": tot_kg,
            "hay_kg": hay_kg,
            "grain_kg": grain_kg,
        }

    def fn_render_menu_cost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bc = u.int_in(d["batch_c"], 100, 10000000)
        pr = u.int_in(d["portions"], 1, 10000)
        pc = u.int_in(d["price_c"], 100, 100000)
        if None in (bc, pr, pc):
            return u.inv(tid, "bad_input")
        plate_c = u.div_he(bc, pr)
        fc_bps = u.div_he(plate_c * 10000, pc)
        margin_c = pc - plate_c
        return {
            "task_id": tid,
            "status": "valid",
            "plate_cost_cents": plate_c,
            "food_cost_bps": fc_bps,
            "plate_margin_cents": margin_c,
            "target_met": fc_bps <= 3000,
        }

    def fn_render_bakers_pct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fl = u.int_in(d["flour_g"], 100, 500000)
        wb = u.int_in(d["water_bps"], 4000, 12000)
        sb = u.int_in(d["salt_bps"], 50, 500)
        yb = u.int_in(d["yeast_bps"], 10, 500)
        if None in (fl, wb, sb, yb):
            return u.inv(tid, "bad_input")
        water_g = u.div_he(fl * wb, 10000)
        salt_g = u.div_he(fl * sb, 10000)
        yeast_g = u.div_he(fl * yb, 10000)
        dough_g = fl + water_g + salt_g + yeast_g
        return {
            "task_id": tid,
            "status": "valid",
            "water_g": water_g,
            "salt_g": salt_g,
            "yeast_g": yeast_g,
            "total_dough_g": dough_g,
        }

    RENDER_FNS = {
        "frost-date-planting-ics": fn_render_frost_ics,
        "irrigation-zone-gpm-check": fn_render_irrig_gpm,
        "livestock-feed-ration-sum": fn_render_feed_ration,
        "menu-food-cost-matrix": fn_render_menu_cost,
        "recipe-bakers-pct-scale": fn_render_bakers_pct,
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
