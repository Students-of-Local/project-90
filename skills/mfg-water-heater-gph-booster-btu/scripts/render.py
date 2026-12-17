#!/usr/bin/env python3
"""Deterministic renderer for mfg-water-heater-gph-booster-btu."""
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
  "mfg-water-heater-gph-booster-btu": "mfg-water-heater-gph-booster-btu",
  "mfg-weather-delay-noaa-window": "mfg-weather-delay-noaa-window",
  "mfg-wip-over-under-billing-tie": "mfg-wip-over-under-billing-tie",
  "mfg-wood-floor-moisture-acclim": "mfg-wood-floor-moisture-acclim",
  "mfg-wood-slat-baffle-spacing-bom": "mfg-wood-slat-baffle-spacing-bom",
  "mfg-wrb-sheathing-flashing-qty": "mfg-wrb-sheathing-flashing-qty",
  "mfg-wsfu-domestic-water-vel-qa": "mfg-wsfu-domestic-water-vel-qa",
  "prevailing-wage-wh347": "prevailing-wage-wh347",
  "punch-list-trade-route": "punch-list-trade-route",
  "roofing-squares-takeoff": "roofing-squares-takeoff",
  "stair-riser-tread-code": "stair-riser-tread-code",
  "subcontractor-compliance": "subcontractor-compliance"
}
REQ_FIELDS = {
  "mfg-water-heater-gph-booster-btu": [
    "peak_gph",
    "tank_gal",
    "inlet_f",
    "storage_f",
    "heater_btu",
    "booster_gph"
  ],
  "mfg-weather-delay-noaa-window": [
    "month_start",
    "precip_days",
    "freeze_days",
    "both_days",
    "normal_days"
  ],
  "mfg-wip-over-under-billing-tie": [
    "contract_cents",
    "ctd_cents",
    "eac_cents",
    "billed_cents"
  ],
  "mfg-wood-floor-moisture-acclim": [
    "samples"
  ],
  "mfg-wood-slat-baffle-spacing-bom": [
    "run_sixteenths",
    "wall_height_in",
    "slat_sixteenths",
    "gap_sixteenths",
    "felt_roll_sqft"
  ],
  "mfg-wrb-sheathing-flashing-qty": [
    "wall_area_sqft",
    "opening_area_sqft",
    "window_perimeter_lf"
  ],
  "mfg-wsfu-domestic-water-vel-qa": [
    "fixture_wsfu",
    "pipe_id_in_8ths",
    "static_psi",
    "elevation_rise_ft",
    "min_required_psi"
  ],
  "prevailing-wage-wh347": [
    "crew_json",
    "tax_pct"
  ],
  "punch-list-trade-route": [
    "snags_json"
  ],
  "roofing-squares-takeoff": [
    "footprint_sqft",
    "pitch_rise",
    "waste_pct"
  ],
  "stair-riser-tread-code": [
    "rise_in",
    "tread_in"
  ],
  "subcontractor-compliance": [
    "audit_date"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-water-heater-gph-booster-btu": [
    "booster_gph",
    "heater_btu",
    "inlet_f",
    "peak_gph",
    "storage_f",
    "tank_gal"
  ],
  "mfg-weather-delay-noaa-window": [
    "both_days",
    "freeze_days",
    "month_start",
    "normal_days",
    "precip_days"
  ],
  "mfg-wip-over-under-billing-tie": [
    "billed_cents",
    "contract_cents",
    "ctd_cents",
    "eac_cents"
  ],
  "mfg-wood-floor-moisture-acclim": [
    "samples",
    "samples_csv"
  ],
  "mfg-wood-slat-baffle-spacing-bom": [
    "felt_roll_sqft",
    "gap_sixteenths",
    "run_sixteenths",
    "slat_sixteenths",
    "wall_height_in"
  ],
  "mfg-wrb-sheathing-flashing-qty": [
    "opening_area_sqft",
    "wall_area_sqft",
    "window_perimeter_lf"
  ],
  "mfg-wsfu-domestic-water-vel-qa": [
    "elevation_rise_ft",
    "fixture_wsfu",
    "min_required_psi",
    "pipe_id_in_8ths",
    "static_psi"
  ],
  "prevailing-wage-wh347": [
    "crew_csv",
    "crew_json",
    "tax_pct"
  ],
  "punch-list-trade-route": [
    "snags_csv",
    "snags_json"
  ],
  "roofing-squares-takeoff": [
    "footprint_sqft",
    "pitch_rise",
    "waste_pct"
  ],
  "stair-riser-tread-code": [
    "rise_in",
    "tread_in"
  ],
  "subcontractor-compliance": [
    "audit_date",
    "subs",
    "subs_csv"
  ]
}.items()}
CSV_MODES = {
  "mfg-wood-floor-moisture-acclim": [
    "samples",
    "samples_csv"
  ],
  "prevailing-wage-wh347": [
    "crew_json",
    "crew_csv"
  ],
  "punch-list-trade-route": [
    "snags_json",
    "snags_csv"
  ],
  "subcontractor-compliance": [
    "subs",
    "subs_csv"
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
        miss = [k for k in req if k != jf and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _r_mfg_water_heater_gph_booster_btu(tid, d, u):
    peak = u.int_in(d.get("peak_gph"), 1, 5000)
    tank = u.int_in(d.get("tank_gal"), 10, 5000)
    inlet = u.int_in(d.get("inlet_f"), 32, 100)
    storage = u.int_in(d.get("storage_f"), 100, 180)
    heater = u.int_in(d.get("heater_btu"), 1000, 2000000)
    booster = u.int_in(d.get("booster_gph"), 1, 500)
    if peak is None or tank is None or inlet is None or storage is None or heater is None or booster is None:
        return u.inv(tid, "bad_input")
    if storage <= inlet or storage >= 180:
        return u.inv(tid, "bad_temp")
    usable = u.div_he(tank * 70, 100)
    delta = storage - inlet
    recovery = u.div_he(heater * 100, 833 * delta)
    first_hour = usable + recovery
    bdelta = 180 - storage
    btu_hr = u.div_he(booster * 833 * bdelta, 100)
    kw = u.div_he(btu_hr, 3412)
    return {
        "task_id": tid,
        "status": "valid",
        "usable_storage_gal": usable,
        "recovery_gph": recovery,
        "first_hour_gph": first_hour,
        "meets_peak": first_hour >= peak,
        "booster_btu_hr": btu_hr,
        "booster_kw": kw,
    }

def _r_mfg_weather_delay_noaa_window(tid, d, u):
    import calendar
    md = u.parse_date(d.get("month_start"))
    if md is None:
        return u.inv(tid, "bad_date")
    precip = u.int_in(d.get("precip_days"), 0, 31)
    freeze = u.int_in(d.get("freeze_days"), 0, 31)
    both = u.int_in(d.get("both_days"), 0, 31)
    normal = u.int_in(d.get("normal_days"), 0, 31)
    if precip is None or freeze is None or both is None or normal is None:
        return u.inv(tid, "bad_count")
    dim = calendar.monthrange(md.year, md.month)[1]
    if precip > dim or freeze > dim or normal > dim or both > dim:
        return u.inv(tid, "bad_count")
    if both > precip or both > freeze:
        return u.inv(tid, "bad_overlap")
    actual = precip + freeze - both
    net = actual - normal
    claim = net if net > 0 else 0
    return {
        "task_id": tid,
        "status": "valid",
        "days_in_month": dim,
        "actual_adverse_days": actual,
        "net_delay_days": net,
        "claimable_days": claim,
        "baseline_days": normal,
    }

def _r_mfg_wip_over_under_billing_tie(tid, d, u):
    contract = u.int_in(d.get("contract_cents"), 1, 1000000000000)
    ctd = u.int_in(d.get("ctd_cents"), 0, 1000000000000)
    eac = u.int_in(d.get("eac_cents"), 1, 1000000000000)
    billed = u.int_in(d.get("billed_cents"), 0, 1000000000000)
    if contract is None or ctd is None or eac is None or billed is None:
        return u.inv(tid, "bad_input")
    if ctd > eac:
        return u.inv(tid, "bad_cost")
    pct = u.div_he(ctd * 10000, eac)
    earned = u.div_he(contract * ctd, eac)
    over = billed - earned if billed > earned else 0
    under = earned - billed if earned > billed else 0
    return {
        "task_id": tid,
        "status": "valid",
        "pct_complete_bps": pct,
        "earned_revenue_cents": earned,
        "over_billing_cents": over,
        "under_billing_cents": under,
        "wip_asset_cents": under,
        "wip_liability_cents": over,
    }

def _r_mfg_wood_floor_moisture_acclim(tid, d, u):
    hdr = ("room", "plank_tenths", "subfloor_tenths", "rh_pct", "acclimated")
    if "samples_csv" in d:
        rows = u.parse_csv(d.get("samples_csv"), hdr, 50)
        if rows is None:
            return u.inv(tid, "bad_csv")
        parsed = []
        for row in rows:
            room = u.str_id(row[0], 40)
            plank = u.csv_int(row[1], 0, 3000)
            sub = u.csv_int(row[2], 0, 3000)
            rh = u.csv_int(row[3], 0, 100)
            acc = u.csv_bool(row[4])
            if room is None:
                return u.inv(tid, "bad_room")
            if plank is None or sub is None:
                return u.inv(tid, "bad_mc")
            if rh is None:
                return u.inv(tid, "bad_rh")
            if acc is None:
                return u.inv(tid, "bad_bool")
            parsed.append((room, plank, sub, rh, acc))
    else:
        raw = d.get("samples")
        if type(raw) is not list or not raw or len(raw) > 50:
            return u.inv(tid, "bad_rows")
        parsed = []
        for row in raw:
            if type(row) is not list or len(row) != 5:
                return u.inv(tid, "bad_rows")
            room = u.str_id(row[0], 40)
            plank = u.int_in(row[1], 0, 3000)
            sub = u.int_in(row[2], 0, 3000)
            rh = u.int_in(row[3], 0, 100)
            if room is None:
                return u.inv(tid, "bad_room")
            if plank is None or sub is None:
                return u.inv(tid, "bad_mc")
            if rh is None:
                return u.inv(tid, "bad_rh")
            if type(row[4]) is not bool:
                return u.inv(tid, "bad_bool")
            parsed.append((room, plank, sub, rh, row[4]))
    if not parsed:
        return u.inv(tid, "bad_rows")
    rooms = [x[0] for x in parsed]
    if len(set(rooms)) != len(rooms):
        return u.inv(tid, "dup_room")
    planks = [x[1] for x in parsed]
    subs = [x[2] for x in parsed]
    rhs = [x[3] for x in parsed]
    all_acc = all(x[4] for x in parsed)
    prange = max(planks) - min(planks)
    maxdelta = max(abs(planks[i] - subs[i]) for i in range(len(parsed)))
    lo_rh = min(rhs)
    hi_rh = max(rhs)
    passes = prange <= 40 and maxdelta <= 20 and lo_rh >= 30 and hi_rh <= 50 and all_acc
    return {
        "task_id": tid,
        "status": "valid",
        "sample_count": len(parsed),
        "plank_range_tenths": prange,
        "max_plank_subfloor_delta_tenths": maxdelta,
        "min_rh": lo_rh,
        "max_rh": hi_rh,
        "all_acclimated": all_acc,
        "passes": passes,
    }

def _r_mfg_wood_slat_baffle_spacing_bom(tid, d, u):
    run = u.int_in(d.get("run_sixteenths"), 16, 20000)
    height = u.int_in(d.get("wall_height_in"), 12, 240)
    slat = u.int_in(d.get("slat_sixteenths"), 4, 400)
    gap = u.int_in(d.get("gap_sixteenths"), 1, 200)
    roll = u.int_in(d.get("felt_roll_sqft"), 1, 500)
    if run is None or height is None or slat is None or gap is None or roll is None:
        return u.inv(tid, "bad_input")
    pitch = slat + gap
    n = (run + gap + pitch - 1) // pitch
    if n < 1:
        return u.inv(tid, "bad_fit")
    residual = n * pitch - gap - run
    if residual < 0 or residual > 1:
        return u.inv(tid, "bad_fit")
    num = run * height
    den = 2304 * roll
    rolls = (num + den - 1) // den
    if rolls < 1:
        rolls = 1
    clips = n * 2
    return {
        "task_id": tid,
        "status": "valid",
        "module_pitch_sixteenths": pitch,
        "slat_count": n,
        "edge_residual_sixteenths": residual,
        "felt_rolls": rolls,
        "z_clips": clips,
    }

def _r_mfg_wrb_sheathing_flashing_qty(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    need = [k for k in ("wall_area_sqft", "opening_area_sqft", "window_perimeter_lf") if k not in d or d[k] is None]
    if need:
        return u.need(tid, need)
    wall = u.int_in(d.get("wall_area_sqft"), 100, 200000)
    opening = u.int_in(d.get("opening_area_sqft"), 0, 200000)
    perim = u.int_in(d.get("window_perimeter_lf"), 0, 50000)
    if wall is None or opening is None or perim is None:
        return u.inv(tid, "bad_int")
    if opening >= wall:
        return u.inv(tid, "bad_area")
    net = wall - opening
    sheets = (net + 31) // 32
    wrb = (net + 249) // 250
    ci = (net + 31) // 32
    return {
        "task_id": tid, "status": "valid", "net_area_sqft": net,
        "sheathing_sheets": sheets, "wrb_rolls": wrb,
        "flashing_tape_lf": perim, "ci_boards": ci,
    }

def _r_mfg_wsfu_domestic_water_vel_qa(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    req = ("fixture_wsfu", "pipe_id_in_8ths", "static_psi", "elevation_rise_ft", "min_required_psi")
    need = [k for k in req if k not in d or d[k] is None]
    if need:
        return u.need(tid, need)
    w = u.int_in(d.get("fixture_wsfu"), 1, 1000)
    dia = u.int_in(d.get("pipe_id_in_8ths"), 4, 32)
    psi = u.int_in(d.get("static_psi"), 20, 200)
    rise = u.int_in(d.get("elevation_rise_ft"), 0, 500)
    req_psi = u.int_in(d.get("min_required_psi"), 10, 100)
    if w is None or dia is None or psi is None or rise is None or req_psi is None:
        return u.inv(tid, "bad_int")
    table = ((1, 3), (2, 5), (3, 7), (4, 8), (5, 10), (6, 11), (8, 13), (10, 15),
             (12, 16), (16, 20), (20, 22), (25, 25), (30, 28), (40, 32), (50, 37),
             (75, 46), (100, 54), (150, 68), (200, 80), (300, 100), (400, 117),
             (500, 133), (750, 170), (1000, 208))
    gpm = None
    for i in range(len(table) - 1):
        x0, y0 = table[i]
        x1, y1 = table[i + 1]
        if x0 <= w <= x1:
            if w == x0:
                gpm = y0
            elif w == x1:
                gpm = y1
            else:
                gpm = y0 + u.div_he((y1 - y0) * (w - x0), x1 - x0)
            break
    if gpm is None:
        return u.inv(tid, "bad_int")
    vel_milli = u.div_he(26144 * gpm, dia * dia)
    elev_loss = u.div_he(433 * rise, 10)
    avail = psi * 100 - elev_loss
    vel_ok = vel_milli <= 8000
    psi_ok = avail >= req_psi * 100
    return {
        "task_id": tid, "status": "valid", "peak_gpm": gpm,
        "velocity_milli_fps": vel_milli, "elevation_loss_centi_psi": elev_loss,
        "available_psi_centi": avail, "velocity_ok": vel_ok,
        "pressure_ok": psi_ok, "approved": vel_ok and psi_ok,
    }

def _r_prevailing_wage_wh347(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    if "crew_json" in d and "crew_csv" in d:
        return u.inv(tid, "bad_shape")
    need = []
    if "crew_csv" in d:
        if d["crew_csv"] is None:
            need.append("crew_csv")
    elif d.get("crew_json") is None:
        need.append("crew_json")
    if d.get("tax_pct") is None:
        need.append("tax_pct")
    if need:
        return u.need(tid, need)
    tax = u.int_in(d.get("tax_pct"), 0, 100)
    if tax is None:
        return u.inv(tid, "bad_int")
    trades = ("labor", "carp", "elec", "plumb", "iron")
    rows = []
    if "crew_csv" in d:
        raw = d.get("crew_csv")
        if type(raw) is not str:
            return u.inv(tid, "bad_csv")
        parsed = u.parse_csv(raw, ("worker", "trade", "base_cents", "fringe_cents", "stat_cents", "reg_hours", "ot_hours"), 50)
        if parsed is None or len(parsed) < 1 or len(parsed) > 50:
            return u.inv(tid, "bad_csv")
        for r in parsed:
            worker = u.str_id(r[0], 20)
            trade = r[1]
            base = u.csv_int(r[2], 0, 1000000)
            fringe = u.csv_int(r[3], 0, 1000000)
            stat = u.csv_int(r[4], 0, 1000000)
            reg = u.csv_int(r[5], 0, 744)
            ot = u.csv_int(r[6], 0, 744)
            if worker is None or trade not in trades or base is None or fringe is None or stat is None or reg is None or ot is None:
                return u.inv(tid, "bad_row")
            if reg + ot <= 0 or reg + ot > 744:
                return u.inv(tid, "bad_row")
            rows.append((worker, trade, base, fringe, stat, reg, ot))
    else:
        jr = d.get("crew_json")
        if type(jr) is not list or len(jr) < 1 or len(jr) > 50:
            return u.inv(tid, "bad_row")
        for r in jr:
            if type(r) not in (list, tuple) or len(r) != 7:
                return u.inv(tid, "bad_row")
            worker = u.str_id(r[0], 20)
            trade = r[1]
            base = u.int_in(r[2], 0, 1000000)
            fringe = u.int_in(r[3], 0, 1000000)
            stat = u.int_in(r[4], 0, 1000000)
            reg = u.int_in(r[5], 0, 744)
            ot = u.int_in(r[6], 0, 744)
            if worker is None or trade not in trades or base is None or fringe is None or stat is None or reg is None or ot is None:
                return u.inv(tid, "bad_row")
            if reg + ot <= 0 or reg + ot > 744:
                return u.inv(tid, "bad_row")
            rows.append((worker, trade, base, fringe, stat, reg, ot))
    tot_reg = tot_ot = tot_base = tot_otpay = tot_fringe = tot_gross = 0
    violations = worst = 0
    for worker, trade, base, fringe, stat, reg, ot in rows:
        if base + fringe < stat:
            violations += 1
            short = stat - (base + fringe)
            if short > worst:
                worst = short
        straight = base * reg
        ot_pay = u.div_he(base * ot * 3, 2)
        fringe_pay = fringe * (reg + ot)
        gross = straight + ot_pay + fringe_pay
        tot_reg += reg
        tot_ot += ot
        tot_base += straight
        tot_otpay += ot_pay
        tot_fringe += fringe_pay
        tot_gross += gross
    tax_cents = u.div_he(tot_gross * tax, 100)
    net = tot_gross - tax_cents
    return {
        "task_id": tid, "status": "valid", "crew_count": len(rows),
        "total_reg_hours": tot_reg, "total_ot_hours": tot_ot,
        "total_base_cents": tot_base, "total_ot_cents": tot_otpay,
        "total_fringe_cents": tot_fringe, "total_gross_cents": tot_gross,
        "tax_cents": tax_cents, "net_cents": net,
        "rate_violations": violations, "worst_shortfall_cents": worst,
    }

def _r_punch_list_trade_route(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    if "snags_json" in d and "snags_csv" in d:
        return u.inv(tid, "bad_shape")
    need = []
    if "snags_csv" in d:
        if d["snags_csv"] is None:
            need.append("snags_csv")
    elif d.get("snags_json") is None:
        need.append("snags_json")
    if need:
        return u.need(tid, need)
    trades = ("carp", "elec", "plumb", "hvac", "paint")
    pris = ("p1", "p2", "p3")
    rows = []
    if "snags_csv" in d:
        raw = d.get("snags_csv")
        if type(raw) is not str:
            return u.inv(tid, "bad_csv")
        parsed = u.parse_csv(raw, ("id", "room", "trade", "priority", "done"), 50)
        if parsed is None or len(parsed) < 1 or len(parsed) > 50:
            return u.inv(tid, "bad_csv")
        for r in parsed:
            sid = u.str_id(r[0], 20)
            room = u.str_id(r[1], 20)
            trade = r[2]
            pri = r[3]
            done = u.csv_bool(r[4])
            if sid is None or room is None or trade not in trades or pri not in pris or done is None:
                return u.inv(tid, "bad_row")
            rows.append((sid, room, trade, pri, done))
    else:
        jr = d.get("snags_json")
        if type(jr) is not list or len(jr) < 1 or len(jr) > 50:
            return u.inv(tid, "bad_row")
        for r in jr:
            if type(r) not in (list, tuple) or len(r) != 5:
                return u.inv(tid, "bad_row")
            sid = u.str_id(r[0], 20)
            room = u.str_id(r[1], 20)
            trade = r[2]
            pri = r[3]
            done = r[4]
            if sid is None or room is None or type(trade) is not str or trade not in trades or type(pri) is not str or pri not in pris or type(done) is not bool:
                return u.inv(tid, "bad_row")
            rows.append((sid, room, trade, pri, done))
    seen = []
    for row in rows:
        if row[0] in seen:
            return u.inv(tid, "dup_id")
        seen.append(row[0])
    counts = []
    for t in trades:
        c = 0
        for row in rows:
            if row[2] == t:
                c += 1
        if c:
            counts.append([t, c])
    open_count = 0
    for row in rows:
        if not row[4]:
            open_count += 1
    ordered = sorted(rows, key=lambda x: (x[2], x[0]))
    items = [[x[0], x[1], x[2], x[3], x[4]] for x in ordered]
    def _qcsv(val):
        if any(ch in val for ch in (",", '"', "\r", "\n")):
            return '"' + val.replace('"', '""') + '"'
        return val
    lines = ["id,room,trade,priority,done"]
    for x in ordered:
        lines.append(",".join([_qcsv(x[0]), _qcsv(x[1]), _qcsv(x[2]), _qcsv(x[3]), "true" if x[4] else "false"]))
    return {
        "task_id": tid, "status": "valid", "item_count": len(rows),
        "open_count": open_count, "trade_counts": counts,
        "items": items, "closeout_csv": "\n".join(lines),
    }

def _r_roofing_squares_takeoff(tid, d, u):
    import math
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    need = [k for k in ("footprint_sqft", "pitch_rise", "waste_pct") if k not in d or d[k] is None]
    if need:
        return u.need(tid, need)
    fp = u.int_in(d.get("footprint_sqft"), 100, 200000)
    rise = u.int_in(d.get("pitch_rise"), 0, 24)
    waste = u.int_in(d.get("waste_pct"), 0, 30)
    if fp is None or rise is None or waste is None:
        return u.inv(tid, "bad_int")
    scale = 1000000000
    root = math.isqrt((144 + rise * rise) * scale * scale)
    adjusted = u.div_he(fp * root, 12 * scale)
    mult_x10000 = u.div_he(root * 10000, 12 * scale)
    waste_area = u.div_he(adjusted * waste, 100)
    total = adjusted + waste_area
    squares = (total + 99) // 100
    bundles = (total * 3 + 99) // 100
    rolls = (total + 399) // 400
    return {
        "task_id": tid, "status": "valid", "pitch_multiplier_x10000": mult_x10000,
        "adjusted_area_sqft": adjusted, "waste_area_sqft": waste_area,
        "total_area_sqft": total, "squares": squares,
        "bundles": bundles, "underlayment_rolls": rolls,
    }

def _r_stair_riser_tread_code(tid, d, u):
    import math

    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    missing = []
    if "rise_in" not in d or d.get("rise_in") is None:
        missing.append("rise_in")
    if "tread_in" not in d or d.get("tread_in") is None:
        missing.append("tread_in")
    if missing:
        return u.need(tid, missing)
    rise = u.int_in(d.get("rise_in"), 1, 1000)
    tread = u.int_in(d.get("tread_in"), 10, 24)
    if rise is None or tread is None:
        return u.inv(tid, "bad_field")
    n = (4 * rise + 30) // 31
    if n < 1:
        n = 1
    if n * 31 < 4 * rise:
        return u.inv(tid, "bad_field")
    run = (n - 1) * tread
    riser_hundredths = u.div_he(rise * 100, n)
    x = (rise * rise + run * run) * 10000
    s = math.isqrt(x)
    if 4 * x > (2 * s + 1) ** 2:
        s += 1
    return {
        "task_id": tid,
        "status": "valid",
        "riser_count": n,
        "riser_height_hundredths": riser_hundredths,
        "tread_depth_in": tread,
        "total_run_in": run,
        "stringer_hundredths": s,
    }

def _r_subcontractor_compliance(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    if "audit_date" not in d or d.get("audit_date") is None:
        return u.need(tid, ["audit_date"])
    audit_raw = d.get("audit_date")
    if not isinstance(audit_raw, str):
        return u.inv(tid, "bad_field")
    audit = u.parse_date(audit_raw)
    if audit is None:
        return u.inv(tid, "bad_field")
    header = ("sub_id", "gl_exp", "wc_exp", "w9_on_file", "lien_waiver_prior")
    parsed = []
    if "subs_csv" in d and d.get("subs_csv") is not None:
        raw = d.get("subs_csv")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_field")
        rows = u.parse_csv(raw, header, 50)
        if rows is None:
            return u.inv(tid, "bad_field")
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_field")
            sid = u.str_id(row[0])
            if sid is None:
                return u.inv(tid, "bad_field")
            if not isinstance(row[1], str) or not isinstance(row[2], str):
                return u.inv(tid, "bad_field")
            gl = u.parse_date(row[1])
            wc = u.parse_date(row[2])
            if gl is None or wc is None:
                return u.inv(tid, "bad_field")
            w9 = u.csv_bool(row[3])
            lien = u.csv_bool(row[4])
            if w9 is None or lien is None:
                return u.inv(tid, "bad_field")
            parsed.append((sid, gl, wc, w9, lien))
    elif "subs" in d and d.get("subs") is not None:
        arr = d.get("subs")
        if not isinstance(arr, list) or len(arr) > 50:
            return u.inv(tid, "bad_field")
        for item in arr:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            sid = u.str_id(item.get("sub_id"))
            if sid is None:
                return u.inv(tid, "bad_field")
            gl_raw = item.get("gl_exp")
            wc_raw = item.get("wc_exp")
            if not isinstance(gl_raw, str) or not isinstance(wc_raw, str):
                return u.inv(tid, "bad_field")
            gl = u.parse_date(gl_raw)
            wc = u.parse_date(wc_raw)
            if gl is None or wc is None:
                return u.inv(tid, "bad_field")
            w9 = item.get("w9_on_file")
            lien = item.get("lien_waiver_prior")
            if type(w9) is not bool or type(lien) is not bool:
                return u.inv(tid, "bad_field")
            parsed.append((sid, gl, wc, w9, lien))
    else:
        return u.need(tid, ["subs"])
    seen = set()
    holds = []
    hold_subs = []
    release_subs = []
    for sid, gl, wc, w9, lien in parsed:
        if sid in seen:
            return u.inv(tid, "bad_field")
        seen.add(sid)
        reasons = []
        if gl < audit:
            reasons.append("gl_expired")
        if wc < audit:
            reasons.append("wc_expired")
        if not w9:
            reasons.append("w9_missing")
        if not lien:
            reasons.append("lien_waiver_missing")
        if reasons:
            reasons.sort()
            holds.append({"sub_id": sid, "reasons": reasons})
            hold_subs.append(sid)
        else:
            release_subs.append(sid)
    holds.sort(key=lambda x: x["sub_id"])
    hold_subs.sort()
    release_subs.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "audit_date": audit.isoformat(),
        "hold_count": len(hold_subs),
        "hold_subs": hold_subs,
        "release_subs": release_subs,
        "holds": holds,
    }

HANDLERS = {
    "mfg-water-heater-gph-booster-btu": _r_mfg_water_heater_gph_booster_btu,
    "mfg-weather-delay-noaa-window": _r_mfg_weather_delay_noaa_window,
    "mfg-wip-over-under-billing-tie": _r_mfg_wip_over_under_billing_tie,
    "mfg-wood-floor-moisture-acclim": _r_mfg_wood_floor_moisture_acclim,
    "mfg-wood-slat-baffle-spacing-bom": _r_mfg_wood_slat_baffle_spacing_bom,
    "mfg-wrb-sheathing-flashing-qty": _r_mfg_wrb_sheathing_flashing_qty,
    "mfg-wsfu-domestic-water-vel-qa": _r_mfg_wsfu_domestic_water_vel_qa,
    "prevailing-wage-wh347": _r_prevailing_wage_wh347,
    "punch-list-trade-route": _r_punch_list_trade_route,
    "roofing-squares-takeoff": _r_roofing_squares_takeoff,
    "stair-riser-tread-code": _r_stair_riser_tread_code,
    "subcontractor-compliance": _r_subcontractor_compliance,
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is dict and len(inp) == 1 and next(iter(inp)) in KEY_TO_TASK:
        rk = next(iter(inp))
        if KEY_TO_TASK.get(rk) != handler:
            raise ValueError("handler does not match input route key")
        payload = inp[rk]
    else:
        payload = inp
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
