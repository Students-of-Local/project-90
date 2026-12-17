#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-water-heater-gph-booster-btu."""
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


def _c_mfg_water_heater_gph_booster_btu(tid, d, u):
    pk = u.int_in(d.get("peak_gph"), 1, 5000)
    tk = u.int_in(d.get("tank_gal"), 10, 5000)
    inl = u.int_in(d.get("inlet_f"), 32, 100)
    sto = u.int_in(d.get("storage_f"), 100, 180)
    ht = u.int_in(d.get("heater_btu"), 1000, 2000000)
    bs = u.int_in(d.get("booster_gph"), 1, 500)
    if pk is None or tk is None or inl is None or sto is None or ht is None or bs is None:
        return u.inv(tid, "bad_input")
    if sto <= inl or sto >= 180:
        return u.inv(tid, "bad_temp")
    use = u.div_he(tk * 70, 100)
    diff = sto - inl
    rec = u.div_he(ht * 100, 833 * diff)
    fhr = use + rec
    bdiff = 180 - sto
    btu = u.div_he(bs * 833 * bdiff, 100)
    kwv = u.div_he(btu, 3412)
    return {
        "task_id": tid,
        "status": "valid",
        "usable_storage_gal": use,
        "recovery_gph": rec,
        "first_hour_gph": fhr,
        "meets_peak": fhr >= pk,
        "booster_btu_hr": btu,
        "booster_kw": kwv,
    }

def _c_mfg_weather_delay_noaa_window(tid, d, u):
    import calendar
    day = u.parse_date(d.get("month_start"))
    if day is None:
        return u.inv(tid, "bad_date")
    p = u.int_in(d.get("precip_days"), 0, 31)
    f = u.int_in(d.get("freeze_days"), 0, 31)
    b = u.int_in(d.get("both_days"), 0, 31)
    n = u.int_in(d.get("normal_days"), 0, 31)
    if p is None or f is None or b is None or n is None:
        return u.inv(tid, "bad_count")
    dm = calendar.monthrange(day.year, day.month)[1]
    if p > dm or f > dm or n > dm or b > dm:
        return u.inv(tid, "bad_count")
    if b > p or b > f:
        return u.inv(tid, "bad_overlap")
    adv = p + f - b
    nd = adv - n
    cl = nd if nd > 0 else 0
    return {
        "task_id": tid,
        "status": "valid",
        "days_in_month": dm,
        "actual_adverse_days": adv,
        "net_delay_days": nd,
        "claimable_days": cl,
        "baseline_days": n,
    }

def _c_mfg_wip_over_under_billing_tie(tid, d, u):
    con = u.int_in(d.get("contract_cents"), 1, 1000000000000)
    cost = u.int_in(d.get("ctd_cents"), 0, 1000000000000)
    est = u.int_in(d.get("eac_cents"), 1, 1000000000000)
    bill = u.int_in(d.get("billed_cents"), 0, 1000000000000)
    if con is None or cost is None or est is None or bill is None:
        return u.inv(tid, "bad_input")
    if cost > est:
        return u.inv(tid, "bad_cost")
    bp = u.div_he(cost * 10000, est)
    rev = u.div_he(con * cost, est)
    ov = bill - rev if bill > rev else 0
    un = rev - bill if rev > bill else 0
    return {
        "task_id": tid,
        "status": "valid",
        "pct_complete_bps": bp,
        "earned_revenue_cents": rev,
        "over_billing_cents": ov,
        "under_billing_cents": un,
        "wip_asset_cents": un,
        "wip_liability_cents": ov,
    }

def _c_mfg_wood_floor_moisture_acclim(tid, d, u):
    header = ("room", "plank_tenths", "subfloor_tenths", "rh_pct", "acclimated")
    parsed = []
    if "samples_csv" in d:
        rows = u.parse_csv(d.get("samples_csv"), header, 50)
        if rows is None:
            return u.inv(tid, "bad_csv")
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

def _c_mfg_wood_slat_baffle_spacing_bom(tid, d, u):
    run = u.int_in(d.get("run_sixteenths"), 16, 20000)
    height = u.int_in(d.get("wall_height_in"), 12, 240)
    slat = u.int_in(d.get("slat_sixteenths"), 4, 400)
    gap = u.int_in(d.get("gap_sixteenths"), 1, 200)
    roll = u.int_in(d.get("felt_roll_sqft"), 1, 500)
    if run is None or height is None or slat is None or gap is None or roll is None:
        return u.inv(tid, "bad_input")
    pitch = slat + gap
    cnt = (run + gap + pitch - 1) // pitch
    if cnt < 1:
        return u.inv(tid, "bad_fit")
    res = cnt * pitch - gap - run
    if res < 0 or res > 1:
        return u.inv(tid, "bad_fit")
    top = run * height
    bot = 2304 * roll
    rls = (top + bot - 1) // bot
    if rls < 1:
        rls = 1
    zc = cnt * 2
    return {
        "task_id": tid,
        "status": "valid",
        "module_pitch_sixteenths": pitch,
        "slat_count": cnt,
        "edge_residual_sixteenths": res,
        "felt_rolls": rls,
        "z_clips": zc,
    }

def _c_mfg_wrb_sheathing_flashing_qty(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    miss = [k for k in ("wall_area_sqft", "opening_area_sqft", "window_perimeter_lf") if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    wall = u.int_in(d.get("wall_area_sqft"), 100, 200000)
    opening = u.int_in(d.get("opening_area_sqft"), 0, 200000)
    perim = u.int_in(d.get("window_perimeter_lf"), 0, 50000)
    if wall is None or opening is None or perim is None:
        return u.inv(tid, "bad_int")
    if wall <= opening:
        return u.inv(tid, "bad_area")
    area = wall - opening
    sheets = -(-area // 32)
    wrb = -(-area // 250)
    ci = -(-area // 32)
    return {
        "task_id": tid, "status": "valid", "net_area_sqft": area,
        "sheathing_sheets": sheets, "wrb_rolls": wrb,
        "flashing_tape_lf": perim, "ci_boards": ci,
    }

def _c_mfg_wsfu_domestic_water_vel_qa(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    req = ("fixture_wsfu", "pipe_id_in_8ths", "static_psi", "elevation_rise_ft", "min_required_psi")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    w = u.int_in(d.get("fixture_wsfu"), 1, 1000)
    dia = u.int_in(d.get("pipe_id_in_8ths"), 4, 32)
    psi = u.int_in(d.get("static_psi"), 20, 200)
    rise = u.int_in(d.get("elevation_rise_ft"), 0, 500)
    req_psi = u.int_in(d.get("min_required_psi"), 10, 100)
    if w is None or dia is None or psi is None or rise is None or req_psi is None:
        return u.inv(tid, "bad_int")
    pts = ((1, 3), (2, 5), (3, 7), (4, 8), (5, 10), (6, 11), (8, 13), (10, 15),
           (12, 16), (16, 20), (20, 22), (25, 25), (30, 28), (40, 32), (50, 37),
           (75, 46), (100, 54), (150, 68), (200, 80), (300, 100), (400, 117),
           (500, 133), (750, 170), (1000, 208))
    gpm = None
    for j in range(1, len(pts)):
        xa, ya = pts[j - 1]
        xb, yb = pts[j]
        if xa <= w <= xb:
            if w == xb:
                gpm = yb
            elif w == xa:
                gpm = ya
            else:
                gpm = ya + u.div_he((yb - ya) * (w - xa), xb - xa)
            break
    if gpm is None:
        return u.inv(tid, "bad_int")
    vel_milli = u.div_he(26144 * gpm, dia * dia)
    elev_loss = u.div_he(433 * rise, 10)
    avail = psi * 100 - elev_loss
    vel_ok = not (vel_milli > 8000)
    psi_ok = avail >= req_psi * 100
    return {
        "task_id": tid, "status": "valid", "peak_gpm": gpm,
        "velocity_milli_fps": vel_milli, "elevation_loss_centi_psi": elev_loss,
        "available_psi_centi": avail, "velocity_ok": vel_ok,
        "pressure_ok": psi_ok, "approved": vel_ok and psi_ok,
    }

def _c_prevailing_wage_wh347(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    if "crew_json" in d and "crew_csv" in d:
        return u.inv(tid, "bad_shape")
    miss = []
    if "crew_csv" in d:
        if d["crew_csv"] is None:
            miss.append("crew_csv")
    elif d.get("crew_json") is None:
        miss.append("crew_json")
    if d.get("tax_pct") is None:
        miss.append("tax_pct")
    if miss:
        return u.need(tid, miss)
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
        if parsed is None or not (1 <= len(parsed) <= 50):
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
        if type(jr) is not list or not (1 <= len(jr) <= 50):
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
    tr = to = tb = totpay = tf = tg = 0
    bad = worst = 0
    for worker, trade, base, fringe, stat, reg, ot in rows:
        if base + fringe < stat:
            bad += 1
            gap = stat - base - fringe
            if gap > worst:
                worst = gap
        s = base * reg
        opay = u.div_he(base * ot * 3, 2)
        fpay = fringe * (reg + ot)
        g = s + opay + fpay
        tr += reg
        to += ot
        tb += s
        totpay += opay
        tf += fpay
        tg += g
    tax_cents = u.div_he(tg * tax, 100)
    return {
        "task_id": tid, "status": "valid", "crew_count": len(rows),
        "total_reg_hours": tr, "total_ot_hours": to,
        "total_base_cents": tb, "total_ot_cents": totpay,
        "total_fringe_cents": tf, "total_gross_cents": tg,
        "tax_cents": tax_cents, "net_cents": tg - tax_cents,
        "rate_violations": bad, "worst_shortfall_cents": worst,
    }

def _c_punch_list_trade_route(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    if "snags_json" in d and "snags_csv" in d:
        return u.inv(tid, "bad_shape")
    miss = []
    if "snags_csv" in d:
        if d["snags_csv"] is None:
            miss.append("snags_csv")
    elif d.get("snags_json") is None:
        miss.append("snags_json")
    if miss:
        return u.need(tid, miss)
    trades = ("carp", "elec", "plumb", "hvac", "paint")
    pris = ("p1", "p2", "p3")
    rows = []
    if "snags_csv" in d:
        raw = d.get("snags_csv")
        if type(raw) is not str:
            return u.inv(tid, "bad_csv")
        parsed = u.parse_csv(raw, ("id", "room", "trade", "priority", "done"), 50)
        if parsed is None or not (1 <= len(parsed) <= 50):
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
        if type(jr) is not list or not (1 <= len(jr) <= 50):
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
    ids = []
    for row in rows:
        if row[0] in ids:
            return u.inv(tid, "dup_id")
        ids.append(row[0])
    counts = []
    for t in trades:
        c = 0
        for row in rows:
            if row[2] == t:
                c += 1
        if c:
            counts.append([t, c])
    open_count = sum(1 for row in rows if row[4] is False)
    ordered = sorted(rows, key=lambda x: (x[2], x[0]))
    items = []
    def _esc(cell):
        if "," in cell or '"' in cell or "\r" in cell or "\n" in cell:
            return '"' + cell.replace('"', '""') + '"'
        return cell
    lines = ["id,room,trade,priority,done"]
    for x in ordered:
        items.append([x[0], x[1], x[2], x[3], x[4]])
        lines.append(",".join([_esc(x[0]), _esc(x[1]), _esc(x[2]), _esc(x[3]), "true" if x[4] else "false"]))
    return {
        "task_id": tid, "status": "valid", "item_count": len(rows),
        "open_count": open_count, "trade_counts": counts,
        "items": items, "closeout_csv": "\n".join(lines),
    }

def _c_roofing_squares_takeoff(tid, d, u):
    import math
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    miss = [k for k in ("footprint_sqft", "pitch_rise", "waste_pct") if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    fp = u.int_in(d.get("footprint_sqft"), 100, 200000)
    rise = u.int_in(d.get("pitch_rise"), 0, 24)
    waste = u.int_in(d.get("waste_pct"), 0, 30)
    if fp is None or rise is None or waste is None:
        return u.inv(tid, "bad_int")
    sc = 1000000000
    rt = math.isqrt((144 + rise * rise) * sc * sc)
    adj = u.div_he(fp * rt, 12 * sc)
    mul = u.div_he(rt * 10000, 12 * sc)
    wa = u.div_he(adj * waste, 100)
    tot = adj + wa
    sq = -(-tot // 100)
    bun = -(-(tot * 3) // 100)
    rol = -(-tot // 400)
    return {
        "task_id": tid, "status": "valid", "pitch_multiplier_x10000": mul,
        "adjusted_area_sqft": adj, "waste_area_sqft": wa,
        "total_area_sqft": tot, "squares": sq,
        "bundles": bun, "underlayment_rolls": rol,
    }

def _c_stair_riser_tread_code(tid, d, u):
    import math

    if type(d) is not dict:
        return u.inv(tid, "bad_field")
    miss = []
    if d.get("rise_in") is None:
        miss.append("rise_in")
    if d.get("tread_in") is None:
        miss.append("tread_in")
    if miss:
        return u.need(tid, miss)
    rise = u.int_in(d.get("rise_in"), 1, 1000)
    tread = u.int_in(d.get("tread_in"), 10, 24)
    if rise is None or tread is None:
        return u.inv(tid, "bad_field")
    n = 0
    while n * 31 < 4 * rise:
        n += 1
    if n < 1 or n * 31 < 4 * rise:
        return u.inv(tid, "bad_field")
    run = (n - 1) * tread
    x = (rise * rise + run * run) * 10000
    root = math.isqrt(x)
    if 4 * x > (2 * root + 1) * (2 * root + 1):
        root = root + 1
    return {
        "task_id": tid,
        "status": "valid",
        "riser_count": n,
        "riser_height_hundredths": u.div_he(rise * 100, n),
        "tread_depth_in": tread,
        "total_run_in": run,
        "stringer_hundredths": root,
    }

def _c_subcontractor_compliance(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_field")
    if d.get("audit_date") is None:
        return u.need(tid, ["audit_date"])
    ad = d.get("audit_date")
    if type(ad) is not str:
        return u.inv(tid, "bad_field")
    audit = u.parse_date(ad)
    if audit is None:
        return u.inv(tid, "bad_field")
    records = []
    header = ("sub_id", "gl_exp", "wc_exp", "w9_on_file", "lien_waiver_prior")
    csv_raw = d.get("subs_csv")
    if csv_raw is not None:
        if type(csv_raw) is not str:
            return u.inv(tid, "bad_field")
        table = u.parse_csv(csv_raw, header, 50)
        if table is None:
            return u.inv(tid, "bad_field")
        for cells in table:
            if not isinstance(cells, (list, tuple)) or len(cells) != 5:
                return u.inv(tid, "bad_field")
            sid = u.str_id(cells[0])
            if sid is None:
                return u.inv(tid, "bad_field")
            if type(cells[1]) is not str or type(cells[2]) is not str:
                return u.inv(tid, "bad_field")
            gl = u.parse_date(cells[1])
            wc = u.parse_date(cells[2])
            if gl is None or wc is None:
                return u.inv(tid, "bad_field")
            w9 = u.csv_bool(cells[3])
            lien = u.csv_bool(cells[4])
            if w9 is None or lien is None:
                return u.inv(tid, "bad_field")
            records.append((sid, gl, wc, w9, lien))
    else:
        arr = d.get("subs")
        if arr is None:
            return u.need(tid, ["subs"])
        if not isinstance(arr, list) or len(arr) > 50:
            return u.inv(tid, "bad_field")
        for row in arr:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_field")
            sid = u.str_id(row.get("sub_id"))
            if sid is None:
                return u.inv(tid, "bad_field")
            gl_raw = row.get("gl_exp")
            wc_raw = row.get("wc_exp")
            if type(gl_raw) is not str or type(wc_raw) is not str:
                return u.inv(tid, "bad_field")
            gl = u.parse_date(gl_raw)
            wc = u.parse_date(wc_raw)
            if gl is None or wc is None:
                return u.inv(tid, "bad_field")
            w9 = row.get("w9_on_file")
            lien = row.get("lien_waiver_prior")
            if type(w9) is not bool or type(lien) is not bool:
                return u.inv(tid, "bad_field")
            records.append((sid, gl, wc, w9, lien))
    ids = [r[0] for r in records]
    if len(set(ids)) != len(ids):
        return u.inv(tid, "bad_field")
    holds = []
    held = []
    free = []
    for sid, gl, wc, w9, lien in records:
        why = []
        if gl < audit:
            why.append("gl_expired")
        if wc < audit:
            why.append("wc_expired")
        if not w9:
            why.append("w9_missing")
        if not lien:
            why.append("lien_waiver_missing")
        if why:
            why.sort()
            holds.append({"sub_id": sid, "reasons": why})
            held.append(sid)
        else:
            free.append(sid)
    holds.sort(key=lambda x: x["sub_id"])
    held.sort()
    free.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "audit_date": audit.isoformat(),
        "hold_count": len(held),
        "hold_subs": held,
        "release_subs": free,
        "holds": holds,
    }

VERIFIERS = {
    "mfg-water-heater-gph-booster-btu": _c_mfg_water_heater_gph_booster_btu,
    "mfg-weather-delay-noaa-window": _c_mfg_weather_delay_noaa_window,
    "mfg-wip-over-under-billing-tie": _c_mfg_wip_over_under_billing_tie,
    "mfg-wood-floor-moisture-acclim": _c_mfg_wood_floor_moisture_acclim,
    "mfg-wood-slat-baffle-spacing-bom": _c_mfg_wood_slat_baffle_spacing_bom,
    "mfg-wrb-sheathing-flashing-qty": _c_mfg_wrb_sheathing_flashing_qty,
    "mfg-wsfu-domestic-water-vel-qa": _c_mfg_wsfu_domestic_water_vel_qa,
    "prevailing-wage-wh347": _c_prevailing_wage_wh347,
    "punch-list-trade-route": _c_punch_list_trade_route,
    "roofing-squares-takeoff": _c_roofing_squares_takeoff,
    "stair-riser-tread-code": _c_stair_riser_tread_code,
    "subcontractor-compliance": _c_subcontractor_compliance,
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
