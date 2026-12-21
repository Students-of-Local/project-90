#!/usr/bin/env python3
"""Clean-room independent verifier for onet-14863-examine-weigh-measure-commodities-poultry."""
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

    def fn_check_poultry_wt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt_b = u.int_in(d["birds"], 1, 500000)
        wt_g = u.int_in(d["tot_g"], 100, 2000000000)
        rej_n = u.int_in(d["rejects"], 0, 500000)
        if any(v is None for v in (cnt_b, wt_g, rej_n)) or rej_n > cnt_b:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        mean_g = rhe(wt_g, cnt_b)
        ok_b = cnt_b - rej_n
        pbps = rhe(ok_b * 10000, cnt_b)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_grams": mean_g,
            "passed_birds": ok_b,
            "pass_bps": pbps,
            "grade_a_lot": pbps >= 9500,
        }

    def fn_check_fish_tally(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rer_n = u.int_in(d["reared"], 1, 10000000)
        har_n = u.int_in(d["harvested"], 0, 10000000)
        rel_n = u.int_in(d["released"], 0, 10000000)
        shp_n = u.int_in(d["shipped"], 0, 10000000)
        if any(v is None for v in (rer_n, har_n, rel_n, shp_n)) or (har_n + rel_n) > rer_n or shp_n > har_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        rem = rer_n - (har_n + rel_n)
        left = har_n - shp_n
        sbps = rhe((har_n + rel_n) * 10000, rer_n)
        return {
            "task_id": tid,
            "status": "valid",
            "stock_remaining": rem,
            "unshipped": left,
            "harvest_rel_bps": sbps,
        }

    def fn_check_crew_sched(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sit_n = u.int_in(d["sites"], 1, 500)
        crw_n = u.int_in(d["crews"], 1, 500)
        trk_n = u.int_in(d["trucks"], 1, 500)
        hrs = u.int_in(d["shift_h"], 4, 16)
        if any(v is None for v in (sit_n, crw_n, trk_n, hrs)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        teams = crw_n if crw_n <= trk_n else trk_n
        tot_h = teams * hrs
        cov_s = sit_n if teams > sit_n else teams
        cbps = rhe(cov_s * 10000, sit_n)
        return {
            "task_id": tid,
            "status": "valid",
            "dispatchable_teams": teams,
            "team_hours": tot_h,
            "site_cov_bps": cbps,
            "all_sites_covered": teams >= sit_n,
        }

    def fn_check_inv_orders(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        stk_n = u.int_in(d["on_hand"], 0, 1000000)
        ord_n = u.int_in(d["ordered"], 1, 1000000)
        inb_n = u.int_in(d["inbound"], 0, 1000000)
        if any(v is None for v in (stk_n, ord_n, inb_n)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        sup = stk_n + inb_n
        bo = ord_n - sup if ord_n > sup else 0
        sat = ord_n if sup >= ord_n else sup
        fbps = rhe(sat * 10000, ord_n)
        return {
            "task_id": tid,
            "status": "valid",
            "total_supply": sup,
            "backorder_qty": bo,
            "fill_bps": fbps,
            "can_fulfill": bo == 0,
        }

    def fn_check_ag_payroll(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        r_hr = u.int_in(d["reg_h"], 0, 80)
        o_hr = u.int_in(d["ot_h"], 0, 60)
        rt_c = u.int_in(d["rate_c"], 500, 20000)
        if any(v is None for v in (r_hr, o_hr, rt_c)) or (r_hr + o_hr) < 1:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        rp = r_hr * rt_c
        op = rhe(o_hr * rt_c * 3, 2)
        tot = rp + op
        hrs = r_hr + o_hr
        return {
            "task_id": tid,
            "status": "valid",
            "reg_cents": rp,
            "ot_cents": op,
            "gross_cents": tot,
            "total_hours": hrs,
        }

    CHECK_FNS = {
        "onet-14863-examine-weigh-measure-commodities-poultry": fn_check_poultry_wt,
        "onet-23341-record-numbers-types-fish-shellfish": fn_check_fish_tally,
        "onet-23354-schedule-crews-equipment-transportation-several": fn_check_crew_sched,
        "onet-23359-read-inventory-records-customer-orders": fn_check_inv_orders,
        "onet-23362-prepare-maintain-time-payroll-reports": fn_check_ag_payroll,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "maint_budg": "onet-23366-calculate-monitor-budgets-maintenance-development",
        "ops_safety": "onet-23368-monitor-operations-identify-solve-problems",
        "log_grade": "onet-9811-evaluate-log-characteristics-grades-established",
        "tree_tally": "onet-9812-record-data-about-individual-trees",
        "pulp_scale": "onet-9814-measure-felled-logs-loads-pulpwood",
    }

    def fn_check_maint_budg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bud_u = u.int_in(d["budget_usd"], 100, 100000000)
        spn_u = u.int_in(d["spent_usd"], 0, 100000000)
        cmt_u = u.int_in(d["commit_usd"], 0, 100000000)
        if any(v is None for v in (bud_u, spn_u, cmt_u)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        tot = spn_u + cmt_u
        left = bud_u - tot
        bbps = rhe(tot * 10000, bud_u)
        return {
            "task_id": tid,
            "status": "valid",
            "encumbered_usd": tot,
            "remaining_usd": left,
            "burn_bps": bbps,
            "within_budget": left >= 0,
        }

    def fn_check_ops_safety(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        chk_n = u.int_in(d["checks"], 1, 50000)
        haz_n = u.int_in(d["hazards"], 0, 50000)
        res_n = u.int_in(d["resolved"], 0, 50000)
        if any(v is None for v in (chk_n, haz_n, res_n)) or haz_n > chk_n or res_n > haz_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        rem = haz_n - res_n
        cbps = rhe(res_n * 10000, haz_n) if haz_n > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "open_hazards": rem,
            "closure_bps": cbps,
            "safety_clear": rem == 0,
        }

    def fn_check_log_grade(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        dia_c = u.int_in(d["diam_cm"], 10, 200)
        knt_n = u.int_in(d["knots"], 0, 50)
        rot_b = u.int_in(d["rot_bps"], 0, 10000)
        if any(v is None for v in (dia_c, knt_n, rot_b)):
            return u.inv(tid, "bad_input")
        snd = 10000 - rot_b
        ven = (dia_c >= 40) and (knt_n <= 2) and (rot_b <= 500)
        saw = (dia_c >= 25) and (rot_b <= 2000)
        return {
            "task_id": tid,
            "status": "valid",
            "sound_bps": snd,
            "is_veneer": ven,
            "is_sawlog": saw,
        }

    def fn_check_tree_tally(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tre_n = u.int_in(d["trees"], 1, 100000)
        grs_b = u.int_in(d["gross_bf"], 10, 50000000)
        cul_b = u.int_in(d["cull_bf"], 0, 50000000)
        if any(v is None for v in (tre_n, grs_b, cul_b)) or cul_b > grs_b:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        net = grs_b - cul_b
        avg = rhe(net, tre_n)
        nbps = rhe(net * 10000, grs_b)
        return {
            "task_id": tid,
            "status": "valid",
            "net_bf": net,
            "avg_bf_tree": avg,
            "net_bps": nbps,
        }

    def fn_check_pulp_scale(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        grs_k = u.int_in(d["gross_kg"], 1000, 100000)
        tar_k = u.int_in(d["tare_kg"], 500, 40000)
        px_t = u.int_in(d["usd_ton"], 10, 500)
        if any(v is None for v in (grs_k, tar_k, px_t)) or tar_k >= grs_k:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        wood = grs_k - tar_k
        pay = rhe(wood * px_t, 1000)
        crd = rhe(wood * 10, 2200)
        return {
            "task_id": tid,
            "status": "valid",
            "net_kg": wood,
            "load_value_usd": pay,
            "cords_x10": crd,
        }

    CHECK_FNS = {
        "onet-23366-calculate-monitor-budgets-maintenance-development": fn_check_maint_budg,
        "onet-23368-monitor-operations-identify-solve-problems": fn_check_ops_safety,
        "onet-9811-evaluate-log-characteristics-grades-established": fn_check_log_grade,
        "onet-9812-record-data-about-individual-trees": fn_check_tree_tally,
        "onet-9814-measure-felled-logs-loads-pulpwood": fn_check_pulp_scale,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "bole_buck": "onet-9815-measure-log-lengths-mark-boles",
        "log_reject": "onet-9816-identify-logs-substandard-special-grade",
        "bar_pour": "bar-pour-cost-variance",
        "cater_prep": "catering-prep-scale-sheet",
        "fda_allerg": "fda-allergen-matrix",
    }

    def fn_check_bole_buck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot_c = u.int_in(d["bole_cm"], 200, 5000)
        log_c = u.int_in(d["cut_cm"], 100, 1000)
        trm_c = u.int_in(d["trim_cm"], 0, 50)
        if any(v is None for v in (tot_c, log_c, trm_c)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        unit = log_c + trm_c
        n_log, rem = divmod(tot_c, unit)
        ybps = rhe(n_log * log_c * 10000, tot_c)
        return {
            "task_id": tid,
            "status": "valid",
            "log_count": n_log,
            "waste_cm": rem,
            "yield_bps": ybps,
        }

    def fn_check_log_reject(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        log_n = u.int_in(d["logs"], 1, 50000)
        sub_n = u.int_in(d["sub_std"], 0, 50000)
        spc_n = u.int_in(d["special"], 0, 50000)
        if any(v is None for v in (log_n, sub_n, spc_n)) or (sub_n + spc_n) > log_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        norm = log_n - (sub_n + spc_n)
        sbps = rhe(sub_n * 10000, log_n)
        pbps = rhe(spc_n * 10000, log_n)
        return {
            "task_id": tid,
            "status": "valid",
            "standard_logs": norm,
            "substandard_bps": sbps,
            "special_bps": pbps,
            "return_lot": sbps > 1500,
        }

    def fn_check_bar_pour(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sld_o = u.int_in(d["pos_oz"], 1, 100000)
        act_o = u.int_in(d["used_oz"], 1, 100000)
        cst_c = u.int_in(d["cost_c"], 100, 10000000)
        rev_c = u.int_in(d["sales_c"], 100, 50000000)
        if any(v is None for v in (sld_o, act_o, cst_c, rev_c)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        loss = act_o - sld_o
        sbps = rhe(loss * 10000, act_o)
        pbps = rhe(cst_c * 10000, rev_c)
        flag = (pbps > 2200) or (sbps > 500)
        return {
            "task_id": tid,
            "status": "valid",
            "shrink_oz": loss,
            "shrink_bps": sbps,
            "pour_cost_bps": pbps,
            "pour_alert": flag,
        }

    def fn_check_cater_prep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        gst_n = u.int_in(d["guests"], 10, 5000)
        veg_n = u.int_in(d["vegan"], 0, 5000)
        gf_n = u.int_in(d["gf_cnt"], 0, 5000)
        prt_g = u.int_in(d["base_g"], 50, 1000)
        if any(v is None for v in (gst_n, veg_n, gf_n, prt_g)) or (veg_n + gf_n) > gst_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        reg = gst_n - (veg_n + gf_n)
        net = gst_n * prt_g
        prep = rhe(net * 11, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "std_guests": reg,
            "net_grams": net,
            "prep_grams_10pct": prep,
        }

    def fn_check_fda_allerg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        dsh_n = u.int_in(d["dishes"], 1, 2000)
        alg_n = u.int_in(d["big9_hits"], 0, 2000)
        xct_n = u.int_in(d["cross_risk"], 0, 2000)
        if any(v is None for v in (dsh_n, alg_n, xct_n)) or alg_n > dsh_n or xct_n > dsh_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        safe = dsh_n - alg_n
        fbps = rhe(safe * 10000, dsh_n)
        ok_x = xct_n == 0
        return {
            "task_id": tid,
            "status": "valid",
            "allergen_free_dishes": safe,
            "free_bps": fbps,
            "zero_cross_contact": ok_x,
        }

    CHECK_FNS = {
        "onet-9815-measure-log-lengths-mark-boles": fn_check_bole_buck,
        "onet-9816-identify-logs-substandard-special-grade": fn_check_log_reject,
        "bar-pour-cost-variance": fn_check_bar_pour,
        "catering-prep-scale-sheet": fn_check_cater_prep,
        "fda-allergen-matrix": fn_check_fda_allerg,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "frost_ics": "frost-date-planting-ics",
        "irrig_gpm": "irrigation-zone-gpm-check",
        "feed_ration": "livestock-feed-ration-sum",
        "menu_cost": "menu-food-cost-matrix",
        "bakers_pct": "recipe-bakers-pct-scale",
    }

    def fn_check_frost_ics(tid, d, u):
        from datetime import timedelta
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        frost = u.parse_date(d["last_frost"])
        txt = d["crops_spec"]
        if frost is None or frost.month < 2 or frost.month > 6:
            return u.inv(tid, "bad_input")
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        chunks = body.split("|")
        if len(chunks) > 100:
            return u.inv(tid, "bad_input")
        names = set()
        items = []
        s_dts = []
        t_dts = []
        for chunk in chunks:
            c = chunk.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                eq = t.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:eq].strip(), t[eq + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 3 or not all(k in mp for k in ("name", "indoor_wk", "trans_off")):
                return u.inv(tid, "bad_input")
            cn = mp["name"]
            if len(cn) > 32 or " " in cn or cn in names:
                return u.inv(tid, "bad_input")
            wk = u.csv_int(mp["indoor_wk"], 0, 16)
            off = u.csv_int(mp["trans_off"], -28, 42)
            if wk is None or off is None:
                return u.inv(tid, "bad_input")
            names.add(cn)
            tdt = frost + timedelta(days=off)
            sdt = tdt - timedelta(days=7 * wk)
            s_dts.append(sdt)
            t_dts.append(tdt)
            items.append((f"{sdt.year:04d}{sdt.month:02d}{sdt.day:02d}", "seed-" + cn))
            items.append((f"{tdt.year:04d}{tdt.month:02d}{tdt.day:02d}", "transplant-" + cn))
        items.sort()
        lines = ["DTSTART=" + a + ";SUMMARY=" + b for a, b in items]
        ok_yr = all(x.year == frost.year for x in s_dts) and all(y.year == frost.year for y in t_dts)
        return {
            "task_id": tid,
            "status": "valid",
            "crop_count": len(names),
            "event_count": len(lines),
            "earliest_seed": min(s_dts).isoformat(),
            "latest_transplant": max(t_dts).isoformat(),
            "ics_events": lines,
            "same_year_all": ok_yr,
        }

    def fn_check_irrig_gpm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        hd_n = u.int_in(d["heads"], 1, 500)
        gpm_x = u.int_in(d["head_x10"], 5, 200)
        sup_x = u.int_in(d["supply_x10"], 20, 2000)
        if any(v is None for v in (hd_n, gpm_x, sup_x)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        dem = hd_n * gpm_x
        cap = rhe(sup_x * 8, 10)
        q, r = divmod(dem, cap)
        z_n = q + (1 if r > 0 else 0)
        one_ok = dem <= cap
        return {
            "task_id": tid,
            "status": "valid",
            "total_gpm_x10": dem,
            "safe_zone_x10": cap,
            "min_zones": z_n,
            "single_zone_ok": one_ok,
        }

    def fn_check_feed_ration(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt_h = u.int_in(d["head_cnt"], 1, 50000)
        wt_k = u.int_in(d["avg_kg"], 20, 1200)
        dm_b = u.int_in(d["dm_bps"], 100, 600)
        day_n = u.int_in(d["days"], 1, 365)
        if any(v is None for v in (cnt_h, wt_k, dm_b, day_n)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        d_kg = rhe(cnt_h * wt_k * dm_b, 10000)
        sum_k = d_kg * day_n
        h_k = rhe(sum_k * 7, 10)
        g_k = sum_k - h_k
        return {
            "task_id": tid,
            "status": "valid",
            "daily_dm_kg": d_kg,
            "total_dm_kg": sum_k,
            "hay_kg": h_k,
            "grain_kg": g_k,
        }

    def fn_check_menu_cost(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bat_c = u.int_in(d["batch_c"], 100, 10000000)
        prt_n = u.int_in(d["portions"], 1, 10000)
        px_c = u.int_in(d["price_c"], 100, 100000)
        if any(v is None for v in (bat_c, prt_n, px_c)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        unit = rhe(bat_c, prt_n)
        fbps = rhe(unit * 10000, px_c)
        mgn = px_c - unit
        return {
            "task_id": tid,
            "status": "valid",
            "plate_cost_cents": unit,
            "food_cost_bps": fbps,
            "plate_margin_cents": mgn,
            "target_met": fbps <= 3000,
        }

    def fn_check_bakers_pct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        flr_g = u.int_in(d["flour_g"], 100, 500000)
        wat_b = u.int_in(d["water_bps"], 4000, 12000)
        slt_b = u.int_in(d["salt_bps"], 50, 500)
        yst_b = u.int_in(d["yeast_bps"], 10, 500)
        if any(v is None for v in (flr_g, wat_b, slt_b, yst_b)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        wg = rhe(flr_g * wat_b, 10000)
        sg = rhe(flr_g * slt_b, 10000)
        yg = rhe(flr_g * yst_b, 10000)
        tot = flr_g + wg + sg + yg
        return {
            "task_id": tid,
            "status": "valid",
            "water_g": wg,
            "salt_g": sg,
            "yeast_g": yg,
            "total_dough_g": tot,
        }

    CHECK_FNS = {
        "frost-date-planting-ics": fn_check_frost_ics,
        "irrigation-zone-gpm-check": fn_check_irrig_gpm,
        "livestock-feed-ration-sum": fn_check_feed_ration,
        "menu-food-cost-matrix": fn_check_menu_cost,
        "recipe-bakers-pct-scale": fn_check_bakers_pct,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "POS drink sales + bottle inventory counts to oz-shrinkage & pour-cost %": "bar-pour-cost-variance",
  "Guest count + dietary splits + base recipes to consolidated prep list": "catering-prep-scale-sheet",
  "Menu ingredient lists to Big-9 FDA allergen & cross-contact matrix": "fda-allergen-matrix",
  "USDA zone frost dates + crop list to seed-start & transplant .ics": "frost-date-planting-ics",
  "Sprinkler head GPM list + main supply GPM to balanced zone split JSON": "irrigation-zone-gpm-check",
  "Herd headcount + dry-matter %/day to weekly/monthly hay & grain order": "livestock-feed-ration-sum",
  "Ingredient unit prices + recipe yields to plate cost & food-cost % table": "menu-food-cost-matrix",
  "Examine, weigh, and measure commodities": "onet-14863-examine-weigh-measure-commodities-poultry",
  "Record the numbers and types of fish or shellfish reared, harvested, released, sold, and shipped": "onet-23341-record-numbers-types-fish-shellfish",
  "Schedule work crews, equipment, or transportation for several different work locations": "onet-23354-schedule-crews-equipment-transportation-several",
  "Read inventory records, customer orders, or shipping schedules to determine required activities": "onet-23359-read-inventory-records-customer-orders",
  "Prepare and maintain time or payroll reports, as well as details of personnel actions": "onet-23362-prepare-maintain-time-payroll-reports",
  "Calculate or monitor budgets for maintenance or development of collections, grounds, or infrastructure": "onet-23366-calculate-monitor-budgets-maintenance-development",
  "Monitor operations to identify and solve problems, improve work methods, and ensure compliance with safety": "onet-23368-monitor-operations-identify-solve-problems",
  "Evaluate log characteristics and determine grades, using established criteria": "onet-9811-evaluate-log-characteristics-grades-established",
  "Record data about individual trees or load volumes into tally books or hand-held collection terminals": "onet-9812-record-data-about-individual-trees",
  "Measure felled logs or loads of pulpwood to calculate volume, weight, dimensions, and marketable value": "onet-9814-measure-felled-logs-loads-pulpwood",
  "Measure log lengths and mark boles for bucking into logs, according to specifications": "onet-9815-measure-log-lengths-mark-boles",
  "Identify logs of substandard or special grade so that they can be returned to shippers, regraded, recut": "onet-9816-identify-logs-substandard-special-grade",
  "Base recipe + target yield/flour weight to exact gram & baker's % table": "recipe-bakers-pct-scale"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
