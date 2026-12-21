#!/usr/bin/env python3
"""Deterministic renderer for mfg-smacna-duct-gauge-hanger-bom."""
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
  "mfg-smacna-duct-gauge-hanger-bom": "mfg-smacna-duct-gauge-hanger-bom",
  "mfg-solar-carport-row-pitch-bom": "mfg-solar-carport-row-pitch-bom",
  "mfg-sprayfoam-boardfoot-barrier": "mfg-sprayfoam-boardfoot-barrier",
  "mfg-standing-seam-metal-roof": "mfg-standing-seam-metal-roof",
  "mfg-steam-condensate-drip-trap": "mfg-steam-condensate-drip-trap",
  "mfg-steel-joist-metal-deck-qty": "mfg-steel-joist-metal-deck-qty",
  "mfg-steel-piece-erection-biject": "mfg-steel-piece-erection-biject",
  "mfg-structural-steel-wshape-bom": "mfg-structural-steel-wshape-bom",
  "mfg-stucco-eifs-3coat-takeoff": "mfg-stucco-eifs-3coat-takeoff",
  "mfg-submittal-leadtime-nos-audit": "mfg-submittal-leadtime-nos-audit",
  "mfg-swppp-rain-event-log-audit": "mfg-swppp-rain-event-log-audit",
  "mfg-tapered-polyiso-cricket-qty": "mfg-tapered-polyiso-cricket-qty",
  "mfg-terrazzo-divider-epoxy-qty": "mfg-terrazzo-divider-epoxy-qty",
  "mfg-tile-thinset-grout-schluter": "mfg-tile-thinset-grout-schluter",
  "mfg-tiltup-panel-rigging-brace": "mfg-tiltup-panel-rigging-brace",
  "mfg-tm-force-account-markup-qa": "mfg-tm-force-account-markup-qa",
  "mfg-tpo-epdm-roof-membrane-qty": "mfg-tpo-epdm-roof-membrane-qty",
  "mfg-trench-bedding-backfill-tons": "mfg-trench-bedding-backfill-tons",
  "mfg-uniformat-assembly-gsf-calc": "mfg-uniformat-assembly-gsf-calc",
  "mfg-unit-price-overrun-15pct": "mfg-unit-price-overrun-15pct"
}
REQ_FIELDS = {
  "mfg-smacna-duct-gauge-hanger-bom": [
    "width_in",
    "height_in",
    "pressure_class_inwg",
    "duct_lf"
  ],
  "mfg-solar-carport-row-pitch-bom": [
    "module_len_in",
    "module_width_in",
    "tilt_deg",
    "latitude_deg",
    "rows",
    "modules_per_row"
  ],
  "mfg-sprayfoam-boardfoot-barrier": [
    "area_sf",
    "depth_in",
    "foam_type",
    "r_target"
  ],
  "mfg-standing-seam-metal-roof": [
    "eave_to_ridge_ft",
    "roof_length_ft",
    "panel_width_in",
    "slope_count"
  ],
  "mfg-steam-condensate-drip-trap": [
    "pressure_psig",
    "pipe_diameter_in",
    "pipe_length_ft",
    "warmup_lb_hr"
  ],
  "mfg-steel-joist-metal-deck-qty": [
    "bay_length_ft",
    "clear_span_ft",
    "joist_spacing_in",
    "joist_series",
    "deck_sheet_sqft"
  ],
  "mfg-steel-piece-erection-biject": [
    "shop_marks",
    "paint_marks",
    "load_marks",
    "crane_marks"
  ],
  "mfg-structural-steel-wshape-bom": [
    "shape",
    "length_ft",
    "quantity",
    "shear_studs_per_piece",
    "a325_bolts_per_piece",
    "a490_bolts_per_piece"
  ],
  "mfg-stucco-eifs-3coat-takeoff": [
    "net_wall_sqft",
    "lath_type"
  ],
  "mfg-submittal-leadtime-nos-audit": [
    "nos_date",
    "review_sla_days",
    "fab_weeks",
    "ship_weeks",
    "submitted_date"
  ],
  "mfg-swppp-rain-event-log-audit": [
    "project_id",
    "rain_events",
    "inspections"
  ],
  "mfg-tapered-polyiso-cricket-qty": [
    "roof_id",
    "run_ft",
    "width_ft",
    "base_e",
    "r_per_in",
    "min_r"
  ],
  "mfg-terrazzo-divider-epoxy-qty": [
    "room_id",
    "zones"
  ],
  "mfg-tile-thinset-grout-schluter": [
    "job_id",
    "area_sqft",
    "len_thou",
    "wid_thou",
    "thk_thou",
    "joint_thou",
    "notch_thou",
    "roll_sqft"
  ],
  "mfg-tiltup-panel-rigging-brace": [
    "panel_id",
    "len_ft",
    "hgt_ft",
    "thk_in",
    "pcf",
    "openings",
    "angle",
    "cap_lb"
  ],
  "mfg-tm-force-account-markup-qa": [
    "ticket_hours",
    "timecard_hours",
    "rate_cents",
    "equipment_cents",
    "material_cents",
    "ohp_bps",
    "ohp_cap_bps"
  ],
  "mfg-tpo-epdm-roof-membrane-qty": [
    "roof_area_sqft",
    "perimeter_lf",
    "roll_code",
    "lap_in",
    "corner_ct",
    "field_per_sq",
    "perim_per_lf"
  ],
  "mfg-trench-bedding-backfill-tons": [
    "trench_lf",
    "pipe_od_in",
    "depth_ft",
    "bottom_width_in",
    "soil_type",
    "bedding_depth_in",
    "stone_lb_per_cy"
  ],
  "mfg-uniformat-assembly-gsf-calc": [
    "gsf",
    "a10_cents",
    "b20_cents",
    "c10_cents",
    "d10_cents",
    "e10_cents",
    "f10_cents",
    "g40_cents",
    "budget_cents"
  ],
  "mfg-unit-price-overrun-15pct": [
    "item_id",
    "bid_qty",
    "final_qty",
    "unit_price_cents",
    "fixed_overhead_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-smacna-duct-gauge-hanger-bom": [
    "duct_lf",
    "height_in",
    "pressure_class_inwg",
    "width_in"
  ],
  "mfg-solar-carport-row-pitch-bom": [
    "latitude_deg",
    "module_len_in",
    "module_width_in",
    "modules_per_row",
    "rows",
    "tilt_deg"
  ],
  "mfg-sprayfoam-boardfoot-barrier": [
    "area_sf",
    "depth_in",
    "foam_type",
    "r_target"
  ],
  "mfg-standing-seam-metal-roof": [
    "eave_to_ridge_ft",
    "panel_width_in",
    "roof_length_ft",
    "slope_count"
  ],
  "mfg-steam-condensate-drip-trap": [
    "pipe_diameter_in",
    "pipe_length_ft",
    "pressure_psig",
    "warmup_lb_hr"
  ],
  "mfg-steel-joist-metal-deck-qty": [
    "bay_length_ft",
    "clear_span_ft",
    "deck_sheet_sqft",
    "joist_series",
    "joist_spacing_in"
  ],
  "mfg-steel-piece-erection-biject": [
    "crane_marks",
    "load_marks",
    "paint_marks",
    "shop_marks"
  ],
  "mfg-structural-steel-wshape-bom": [
    "a325_bolts_per_piece",
    "a490_bolts_per_piece",
    "length_ft",
    "quantity",
    "shape",
    "shear_studs_per_piece"
  ],
  "mfg-stucco-eifs-3coat-takeoff": [
    "lath_type",
    "net_wall_sqft"
  ],
  "mfg-submittal-leadtime-nos-audit": [
    "fab_weeks",
    "nos_date",
    "review_sla_days",
    "ship_weeks",
    "submitted_date"
  ],
  "mfg-swppp-rain-event-log-audit": [
    "inspections",
    "inspections_csv",
    "project_id",
    "rain_events"
  ],
  "mfg-tapered-polyiso-cricket-qty": [
    "base_e",
    "min_r",
    "r_per_in",
    "roof_id",
    "run_ft",
    "width_ft"
  ],
  "mfg-terrazzo-divider-epoxy-qty": [
    "room_id",
    "zones"
  ],
  "mfg-tile-thinset-grout-schluter": [
    "area_sqft",
    "job_id",
    "joint_thou",
    "len_thou",
    "notch_thou",
    "roll_sqft",
    "thk_thou",
    "wid_thou"
  ],
  "mfg-tiltup-panel-rigging-brace": [
    "angle",
    "cap_lb",
    "hgt_ft",
    "len_ft",
    "openings",
    "panel_id",
    "pcf",
    "thk_in"
  ],
  "mfg-tm-force-account-markup-qa": [
    "equipment_cents",
    "material_cents",
    "ohp_bps",
    "ohp_cap_bps",
    "rate_cents",
    "ticket_hours",
    "timecard_hours"
  ],
  "mfg-tpo-epdm-roof-membrane-qty": [
    "corner_ct",
    "field_per_sq",
    "lap_in",
    "perim_per_lf",
    "perimeter_lf",
    "roll_code",
    "roof_area_sqft"
  ],
  "mfg-trench-bedding-backfill-tons": [
    "bedding_depth_in",
    "bottom_width_in",
    "depth_ft",
    "pipe_od_in",
    "soil_type",
    "stone_lb_per_cy",
    "trench_lf"
  ],
  "mfg-uniformat-assembly-gsf-calc": [
    "a10_cents",
    "b20_cents",
    "budget_cents",
    "c10_cents",
    "d10_cents",
    "e10_cents",
    "f10_cents",
    "g40_cents",
    "gsf"
  ],
  "mfg-unit-price-overrun-15pct": [
    "bid_qty",
    "final_qty",
    "fixed_overhead_cents",
    "item_id",
    "unit_price_cents"
  ]
}.items()}
CSV_MODES = {
  "mfg-swppp-rain-event-log-audit": [
    "inspections",
    "inspections_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _r_mfg_smacna_duct_gauge_hanger_bom(tid, d, u):
    w = u.int_in(d["width_in"], 1, 240)
    h = u.int_in(d["height_in"], 1, 240)
    p = u.int_in(d["pressure_class_inwg"], 1, 10)
    lf = u.int_in(d["duct_lf"], 1, 10000)
    if w is None or h is None or p is None or lf is None:
        return u.inv(tid, "bad_value")
    md = w if w >= h else h
    if p <= 2:
        if md <= 12: g = 26
        elif md <= 24: g = 24
        elif md <= 36: g = 22
        elif md <= 48: g = 20
        elif md <= 60: g = 18
        else: g = 16
    elif p <= 4:
        if md <= 12: g = 24
        elif md <= 24: g = 22
        elif md <= 36: g = 20
        elif md <= 48: g = 18
        else: g = 16
    else:
        if md <= 12: g = 22
        elif md <= 24: g = 20
        elif md <= 36: g = 18
        else: g = 16
    wt = {26: 906, 24: 1156, 22: 1356, 20: 1656, 18: 2156, 16: 2656}[g]
    steel = u.div_he(2 * (w + h) * lf * wt, 12000)
    if md <= 30: sp = 8
    elif md <= 54: sp = 6
    else: sp = 4
    hc = (lf + sp - 1) // sp + 1
    return {"task_id": tid, "status": "valid", "sheet_gauge": g, "steel_lbs": steel, "hanger_spacing_ft": sp, "hanger_count": hc}

def _r_mfg_solar_carport_row_pitch_bom(tid, d, u):
    ml = u.int_in(d["module_len_in"], 10, 120)
    mw = u.int_in(d["module_width_in"], 10, 120)
    tilt = u.int_in(d["tilt_deg"], 0, 60)
    lat = u.int_in(d["latitude_deg"], 0, 70)
    rows = u.int_in(d["rows"], 1, 200)
    mpr = u.int_in(d["modules_per_row"], 1, 500)
    if ml is None or mw is None or tilt is None or lat is None or rows is None or mpr is None:
        return u.inv(tid, "bad_value")
    cos_p = (1000, 996, 985, 966, 940, 906, 866, 819, 766, 707, 643, 574, 500)
    sin_p = (0, 87, 174, 259, 342, 423, 500, 574, 643, 707, 766, 819, 866)
    tan_p = (0, 87, 176, 268, 364, 466, 577, 700, 839, 1000, 1192, 1428, 1732, 2145, 2747, 3732, 5671)
    ti = tilt // 5
    footprint = u.div_he(ml * cos_p[ti], 1000)
    rise = u.div_he(ml * sin_p[ti], 1000)
    e = 59 - lat
    if e < 10: e = 10
    if e > 80: e = 80
    tv = tan_p[e // 5]
    if tv < 1: tv = 1
    shadow = u.div_he(rise * 1000, tv)
    pitch = footprint + shadow
    total_m = rows * mpr
    rail_lf = u.div_he(rows * mpr * mw * 2, 12)
    return {"task_id": tid, "status": "valid", "pitch_in": pitch, "modules_total": total_m,
            "rail_lf": rail_lf, "clamps": total_m * 4, "ballast_blocks": total_m * 2}

def _r_mfg_sprayfoam_boardfoot_barrier(tid, d, u):
    area = u.int_in(d["area_sf"], 1, 200000)
    depth = u.int_in(d["depth_in"], 1, 24)
    ft = u.str_id(d["foam_type"], 12)
    rt = u.int_in(d["r_target"], 1, 80)
    if area is None or depth is None or rt is None or ft not in ("open", "closed"):
        return u.inv(tid, "bad_value")
    bf = area * depth
    ordered = (bf * 110 + 99) // 100
    r10 = depth * (37 if ft == "open" else 65)
    barrier = "ignition" if ft == "open" else "thermal_15min"
    return {"task_id": tid, "status": "valid", "board_ft": bf, "board_ft_ordered": ordered,
            "yield_loss_pct": 10, "r_value_x10": r10, "meets_r_target": r10 >= rt * 10,
            "ibc_barrier": barrier}

def _r_mfg_standing_seam_metal_roof(tid, d, u):
    eave = u.int_in(d["eave_to_ridge_ft"], 1, 300)
    rlen = u.int_in(d["roof_length_ft"], 1, 2000)
    pw = u.int_in(d["panel_width_in"], 1, 100)
    sc = u.int_in(d["slope_count"], 1, 4)
    if eave is None or rlen is None or pw is None or sc is None:
        return u.inv(tid, "bad_value")
    if pw != 16 and pw != 18:
        return u.inv(tid, "bad_value")
    cut = eave * 12
    pps = (rlen * 12 + pw - 1) // pw
    total_p = pps * sc
    clip_rows = (cut // 24) + 1
    total_c = clip_rows * pps * sc
    ridge = rlen if sc >= 2 else 0
    zc = sc * rlen + 2 * sc * eave
    return {"task_id": tid, "status": "valid", "cut_length_in": cut, "panels_per_slope": pps,
            "total_panels": total_p, "total_clips": total_c, "ridge_cap_lf": ridge, "z_closure_lf": zc}

def _r_mfg_steam_condensate_drip_trap(tid, d, u):
    psig = u.int_in(d["pressure_psig"], 1, 400)
    dia = u.int_in(d["pipe_diameter_in"], 1, 36)
    lf = u.int_in(d["pipe_length_ft"], 1, 5000)
    warm = u.int_in(d["warmup_lb_hr"], 1, 200000)
    if psig is None or dia is None or lf is None or warm is None:
        return u.inv(tid, "bad_value")
    rad = u.div_he(lf * dia * (psig + 15), 1000)
    total = warm + rad
    cap = total * 2
    drip = (lf + 149) // 150 + 1
    flash = u.div_he(psig * 14, 100)
    tsize = ((cap + 499) // 500) * 500
    return {"task_id": tid, "status": "valid", "radiation_lb_hr": rad,
            "total_condensate_lb_hr": total, "trap_capacity_lb_hr": cap,
            "trap_size_lb_hr": tsize, "drip_pockets": drip,
            "drip_spacing_max_ft": 150, "flash_steam_pct": flash}

def _r_mfg_steel_joist_metal_deck_qty(tid, d, u):
    L = u.int_in(d["bay_length_ft"], 1, 500)
    if L is None: return u.inv(tid, "bad_bay_length_ft")
    S = u.int_in(d["clear_span_ft"], 1, 200)
    if S is None: return u.inv(tid, "bad_clear_span_ft")
    sp = u.int_in(d["joist_spacing_in"], 6, 96)
    if sp is None: return u.inv(tid, "bad_joist_spacing_in")
    sv = d["joist_series"]
    if not isinstance(sv, str): return u.inv(tid, "bad_joist_series")
    sv = u.str_id(sv, 8)
    if sv is None or sv not in ("K", "LH"): return u.inv(tid, "bad_joist_series")
    sh = u.int_in(d["deck_sheet_sqft"], 8, 200)
    if sh is None: return u.inv(tid, "bad_deck_sheet_sqft")
    joists = (L * 12 + sp - 1) // sp + 1
    if sv == "K":
        if S <= 20: h, dg = 1, 0
        elif S <= 30: h, dg = 2, 0
        elif S <= 40: h, dg = 3, 1
        else: h, dg = 4, 1
    else:
        if S <= 30: h, dg = 2, 0
        elif S <= 45: h, dg = 3, 0
        elif S <= 60: h, dg = 4, 1
        else: h, dg = 5, 1
    sheets = (L * S + sh - 1) // sh
    return {"task_id": tid, "status": "valid", "joist_count": joists, "horizontal_bridging_rows": h, "diagonal_bridging_rows": dg, "total_bridging_rows": h + dg, "deck_sheets": sheets}

def _r_mfg_steel_piece_erection_biject(tid, d, u):
    out = {}
    for key, ec in (("shop_marks", "bad_shop_marks"), ("paint_marks", "bad_paint_marks"), ("load_marks", "bad_load_marks"), ("crane_marks", "bad_crane_marks")):
        raw = d[key]
        if not isinstance(raw, str): return u.inv(tid, ec)
        items = []
        for part in raw.split(","):
            txt = part.strip()
            if not txt: return u.inv(tid, ec)
            tok = u.str_id(txt, 40)
            if tok is None: return u.inv(tid, ec)
            items.append(tok)
        out[key] = items
    a, b, c, e = out["shop_marks"], out["paint_marks"], out["load_marks"], out["crane_marks"]
    sa, sb, sc, se = set(a), set(b), set(c), set(e)
    seq_uniq = len(se) == len(e)
    biject = (len(sa) == len(a) and len(sb) == len(b) and len(sc) == len(c) and seq_uniq and sa == sb == sc == se)
    return {"task_id": tid, "status": "valid", "piece_count": len(sa), "shop_count": len(a), "paint_count": len(b), "load_count": len(c), "crane_count": len(e), "bijection_ok": biject, "sequence_unique": seq_uniq, "all_ok": biject and seq_uniq}

def _r_mfg_structural_steel_wshape_bom(tid, d, u):
    rv = d["shape"]
    if not isinstance(rv, str): return u.inv(tid, "bad_shape")
    sv = u.str_id(rv, 20)
    if sv is None: return u.inv(tid, "bad_shape")
    su = sv.upper()
    if len(su) < 4 or su[0] != "W" or su.count("X") != 1: return u.inv(tid, "bad_shape")
    a, b = su[1:].split("X")
    if not (1 <= len(a) <= 2 and 1 <= len(b) <= 4) or not u.digits(a) or not u.digits(b): return u.inv(tid, "bad_shape")
    dep, wt = int(a), int(b)
    if dep < 4 or dep > 60 or wt < 4 or wt > 400: return u.inv(tid, "bad_shape")
    lf = u.int_in(d["length_ft"], 1, 200)
    if lf is None: return u.inv(tid, "bad_length_ft")
    qty = u.int_in(d["quantity"], 1, 1000)
    if qty is None: return u.inv(tid, "bad_quantity")
    st = u.int_in(d["shear_studs_per_piece"], 0, 200)
    if st is None: return u.inv(tid, "bad_shear_studs_per_piece")
    b3 = u.int_in(d["a325_bolts_per_piece"], 0, 500)
    if b3 is None: return u.inv(tid, "bad_a325_bolts_per_piece")
    b4 = u.int_in(d["a490_bolts_per_piece"], 0, 500)
    if b4 is None: return u.inv(tid, "bad_a490_bolts_per_piece")
    total_lb = wt * lf * qty
    return {"task_id": tid, "status": "valid", "lb_per_ft": wt, "total_lb": total_lb, "gross_tons": u.div_he(total_lb, 2000), "total_shear_studs": st * qty, "total_a325_bolts": b3 * qty, "total_a490_bolts": b4 * qty}

def _r_mfg_stucco_eifs_3coat_takeoff(tid, d, u):
    area = u.int_in(d["net_wall_sqft"], 1, 1000000)
    if area is None: return u.inv(tid, "bad_net_wall_sqft")
    lv = d["lath_type"]
    if not isinstance(lv, str): return u.inv(tid, "bad_lath_type")
    lv = u.str_id(lv, 20)
    if lv == "lath_2_5": tenths = 25
    elif lv == "lath_3_4": tenths = 34
    else: return u.inv(tid, "bad_lath_type")
    sheets = (area * 144 + 2349) // 2350
    scratch = (area + 26) // 27
    return {"task_id": tid, "status": "valid", "lath_sheets": sheets, "lath_total_lb": u.div_he(sheets * tenths, 10), "scratch_bags": scratch, "brown_bags": scratch, "total_base_bags": scratch * 2, "finish_pails": (area + 99) // 100}

def _r_mfg_submittal_leadtime_nos_audit(tid, d, u):
    nd = u.parse_date(d["nos_date"])
    if nd is None: return u.inv(tid, "bad_nos_date")
    sd = u.parse_date(d["submitted_date"])
    if sd is None: return u.inv(tid, "bad_submitted_date")
    rv = u.int_in(d["review_sla_days"], 0, 365)
    if rv is None: return u.inv(tid, "bad_review_sla_days")
    fw = u.int_in(d["fab_weeks"], 0, 104)
    if fw is None: return u.inv(tid, "bad_fab_weeks")
    sw = u.int_in(d["ship_weeks"], 0, 52)
    if sw is None: return u.inv(tid, "bad_ship_weeks")
    import datetime
    latest = nd - datetime.timedelta(days=rv + (fw + sw) * 7)
    slack = (latest - sd).days
    overdue = sd > latest
    return {"task_id": tid, "status": "valid", "latest_release_date": latest.isoformat(), "slack_days": slack, "overdue": overdue, "overdue_days": (sd - latest).days if overdue else 0}

def _r_mfg_swppp_rain_event_log_audit(tid, d, u):
    pid = u.str_id(d.get("project_id"))
    if pid is None:
        return u.inv(tid, "bad_id")
    ev = d.get("rain_events")
    if type(ev) is not list or len(ev) > 100:
        return u.inv(tid, "bad_vals")
    storms = []
    for e in ev:
        if type(e) is not dict:
            return u.inv(tid, "bad_vals")
        dt = u.parse_date(e.get("date"))
        hh = u.int_in(e.get("hundredths"), 0, 10000)
        if dt is None or hh is None:
            return u.inv(tid, "bad_vals")
        storms.append((dt, hh))
    insp = []
    if "inspections_csv" in d:
        rows = u.parse_csv(d.get("inspections_csv"), ("date", "kind", "open_items"), 100)
        if rows is None:
            return u.inv(tid, "bad_csv")
        for r in rows:
            dt = u.parse_date(r[0])
            kd = u.str_id(r[1])
            oi = u.csv_int(r[2], 0, 999)
            if dt is None or kd not in ("weekly", "biweekly", "post_storm", "corrective") or oi is None:
                return u.inv(tid, "bad_csv")
            insp.append((dt, kd, oi))
    else:
        raw = d.get("inspections")
        if type(raw) is not list or len(raw) > 100:
            return u.inv(tid, "bad_vals")
        for r in raw:
            if type(r) is not dict:
                return u.inv(tid, "bad_vals")
            dt = u.parse_date(r.get("date"))
            kd = u.str_id(r.get("kind"))
            oi = u.int_in(r.get("open_items"), 0, 999)
            if dt is None or kd not in ("weekly", "biweekly", "post_storm", "corrective") or oi is None:
                return u.inv(tid, "bad_vals")
            insp.append((dt, kd, oi))
    storm_days = [x[0] for x in storms if x[1] >= 50]
    post_missing = 0
    for sd in storm_days:
        ok = False
        for rec in insp:
            if rec[1] == "post_storm" and 0 <= (rec[0] - sd).days <= 1:
                ok = True
                break
        if not ok:
            post_missing += 1
    overdue = 0
    for kind, lim in (("weekly", 7), ("biweekly", 14)):
        ds = sorted(rec[0] for rec in insp if rec[1] == kind)
        for i in range(1, len(ds)):
            if (ds[i] - ds[i - 1]).days > lim:
                overdue += 1
    open_corr = 0
    for rec in insp:
        if rec[1] != "corrective" and rec[2] > 0:
            closed = False
            for other in insp:
                if other[1] == "corrective" and other[2] == 0 and 0 <= (other[0] - rec[0]).days <= 7:
                    closed = True
                    break
            if not closed:
                open_corr += 1
    compliant = post_missing == 0 and overdue == 0 and open_corr == 0
    return {"task_id": tid, "status": "valid", "project_id": pid, "storms": len(storm_days),
            "post_missing": post_missing, "overdue": overdue, "open_corrective": open_corr, "compliant": compliant}

def _r_mfg_tapered_polyiso_cricket_qty(tid, d, u):
    rid = u.str_id(d.get("roof_id"))
    if rid is None:
        return u.inv(tid, "bad_id")
    run = u.int_in(d.get("run_ft"), 1, 96)
    wid = u.int_in(d.get("width_ft"), 1, 96)
    base = u.int_in(d.get("base_e"), 0, 64)
    rpi = u.int_in(d.get("r_per_in"), 1, 20)
    mn = u.int_in(d.get("min_r"), 0, 200)
    if run is None or wid is None or base is None or rpi is None or mn is None:
        return u.inv(tid, "bad_vals")
    courses = (run + 3) // 4
    cols = (wid + 3) // 4
    counts = {}
    total_e = 0
    rem = run - 4 * (courses - 1)
    for i in range(courses):
        code = chr(ord("A") + i)
        counts[code] = cols
        thick = base + i * 8
        wgt = rem if i == courses - 1 else 4
        total_e += wgt * thick
    avg_e = u.div_he(total_e, run)
    avg_r = u.div_he(avg_e * rpi, 8)
    min_r = u.div_he(base * rpi, 8)
    return {"task_id": tid, "status": "valid", "roof_id": rid, "courses": courses, "panels": counts,
            "total_panels": courses * cols, "top_e": base + (courses - 1) * 8,
            "avg_r": avg_r, "min_r": min_r, "r_ok": min_r >= mn and avg_r >= mn}

def _r_mfg_terrazzo_divider_epoxy_qty(tid, d, u):
    rm = u.str_id(d.get("room_id"))
    if rm is None:
        return u.inv(tid, "bad_id")
    zones = d.get("zones")
    if type(zones) is not list or len(zones) > 50:
        return u.inv(tid, "bad_vals")
    strips = {}
    total_lf = 0
    area = 0
    for z in zones:
        if type(z) is not dict:
            return u.inv(tid, "bad_vals")
        zn = u.str_id(z.get("zone"))
        ln = u.int_in(z.get("len_ft"), 1, 2000)
        wd = u.int_in(z.get("wid_ft"), 1, 2000)
        mt = u.str_id(z.get("metal"))
        gg = u.int_in(z.get("gauge"), 1, 100)
        ch = u.str_id(z.get("chip"))
        sp = u.int_in(z.get("space_ft"), 1, 20)
        if zn is None or ln is None or wd is None or mt not in ("zinc", "brass") or gg is None or ch not in ("marble", "glass") or sp is None:
            return u.inv(tid, "bad_vals")
        lf = (ln // sp + 1) * wd + (wd // sp + 1) * ln
        key = mt + ":" + str(gg)
        strips[key] = strips.get(key, 0) + lf
        total_lf += lf
        area += ln * wd
    chips = {"marble": u.div_he(area * 3, 4), "glass": u.div_he(area, 2)}
    return {"task_id": tid, "status": "valid", "room_id": rm, "strip_lf": strips, "total_lf": total_lf,
            "area_sqft": area, "epoxy_gal": u.div_he(area * 54, 231), "chips_lb": chips}

def _r_mfg_tile_thinset_grout_schluter(tid, d, u):
    jid = u.str_id(d.get("job_id"))
    if jid is None:
        return u.inv(tid, "bad_id")
    area = u.int_in(d.get("area_sqft"), 1, 1000000)
    ln = u.int_in(d.get("len_thou"), 1000, 100000)
    wd = u.int_in(d.get("wid_thou"), 1000, 100000)
    tk = u.int_in(d.get("thk_thou"), 100, 50000)
    jt = u.int_in(d.get("joint_thou"), 10, 5000)
    nt = u.int_in(d.get("notch_thou"), 100, 2000)
    rs = u.int_in(d.get("roll_sqft"), 1, 10000)
    if area is None or ln is None or wd is None or tk is None or jt is None or nt is None or rs is None:
        return u.inv(tid, "bad_vals")
    grout_lbs = u.div_he(area * (ln + wd) * jt * tk * 54, 5000 * ln * wd)
    cov = u.div_he(7500, nt)
    if cov < 1:
        cov = 1
    return {"task_id": tid, "status": "valid", "job_id": jid, "grout_lbs": grout_lbs,
            "grout_bags": (grout_lbs + 24) // 25, "thinset_sqft_bag": cov,
            "thinset_bags": (area + cov - 1) // cov, "wproof_rolls": (area + rs - 1) // rs}

def _r_mfg_tiltup_panel_rigging_brace(tid, d, u):
    pid = u.str_id(d.get("panel_id"))
    if pid is None:
        return u.inv(tid, "bad_id")
    ln = u.int_in(d.get("len_ft"), 1, 200)
    hg = u.int_in(d.get("hgt_ft"), 1, 200)
    tk = u.int_in(d.get("thk_in"), 1, 36)
    pcf = u.int_in(d.get("pcf"), 50, 250)
    ang = u.int_in(d.get("angle"), 1, 90)
    cap = u.int_in(d.get("cap_lb"), 100, 1000000)
    ops = d.get("openings")
    if ln is None or hg is None or tk is None or pcf is None or ang is None or cap is None:
        return u.inv(tid, "bad_vals")
    if type(ops) is not list or len(ops) > 50:
        return u.inv(tid, "bad_vals")
    open_sq = 0
    for o in ops:
        if type(o) is not dict:
            return u.inv(tid, "bad_vals")
        kd = u.str_id(o.get("kind"))
        w = u.int_in(o.get("wid_ft"), 1, 200)
        h = u.int_in(o.get("hgt_ft"), 1, 200)
        if kd not in ("window", "door") or w is None or h is None or w > ln or h > hg:
            return u.inv(tid, "bad_vals")
        open_sq += w * h
    gross = ln * hg
    if open_sq > gross:
        return u.inv(tid, "bad_vals")
    sin_milli = None
    for deg, val in ((30, 500), (45, 707), (60, 866), (90, 1000)):
        if ang == deg:
            sin_milli = val
            break
    if sin_milli is None:
        return u.inv(tid, "bad_vals")
    net = gross - open_sq
    weight = u.div_he(net * tk * pcf, 12)
    tension = u.div_he(weight * 1000, 2 * sin_milli)
    return {"task_id": tid, "status": "valid", "panel_id": pid, "net_sqft": net, "weight_lb": weight,
            "tons_centi": u.div_he(weight, 20), "tension_lb": tension,
            "sling_ok": tension <= cap, "braces": max(2, ((ln + 9) // 10) * 2)}

def _r_mfg_tm_force_account_markup_qa(tid, d, u):
    th = u.int_in(d["ticket_hours"], 1, 100000)
    ch = u.int_in(d["timecard_hours"], 0, 100000)
    rc = u.int_in(d["rate_cents"], 0, 10000000)
    ec = u.int_in(d["equipment_cents"], 0, 1000000000)
    mc = u.int_in(d["material_cents"], 0, 1000000000)
    ob = u.int_in(d["ohp_bps"], 0, 10000)
    cb = u.int_in(d["ohp_cap_bps"], 0, 10000)
    if None in (th, ch, rc, ec, mc, ob, cb): return u.inv(tid, "BAD_FIELD")
    if th != ch: return u.inv(tid, "BAD_FIELD")
    base = th * rc + ec + mc
    eff = ob if ob <= cb else cb
    ohp = u.div_he(base * eff, 10000)
    return {"task_id": tid, "status": "valid", "base_cents": base, "ohp_bps_effective": eff, "ohp_cents": ohp, "total_cents": base + ohp, "cap_applied": ob > cb}

def _r_mfg_tpo_epdm_roof_membrane_qty(tid, d, u):
    a = u.int_in(d["roof_area_sqft"], 1, 1000000)
    p = u.int_in(d["perimeter_lf"], 0, 100000)
    rc = u.str_id(d["roll_code"], 8)
    lap = u.int_in(d["lap_in"], 0, 12)
    cc = u.int_in(d["corner_ct"], 0, 10000)
    fs = u.int_in(d["field_per_sq"], 0, 1000)
    ps = u.int_in(d["perim_per_lf"], 0, 100)
    if None in (a, p, rc, lap, cc, fs, ps) or rc not in ("10", "12"): return u.inv(tid, "BAD_FIELD")
    w = 120 if rc == "10" else 144
    need = a * 144
    per = (w - lap) * 1200
    rolls = (need + per - 1) // per
    boards = (a + 31) // 32
    ff = ((a + 99) // 100) * fs
    pf = p * ps
    cf = cc * ps * 2
    return {"task_id": tid, "status": "valid", "rolls": rolls, "boards": boards, "field_fasteners": ff, "perimeter_fasteners": pf, "corner_fasteners": cf, "total_fasteners": ff + pf + cf, "glue_tubes": (a + 99) // 100}

def _r_mfg_trench_bedding_backfill_tons(tid, d, u):
    lf = u.int_in(d["trench_lf"], 1, 100000)
    od = u.int_in(d["pipe_od_in"], 1, 240)
    df = u.int_in(d["depth_ft"], 1, 100)
    bw = u.int_in(d["bottom_width_in"], 12, 600)
    st = u.str_id(d["soil_type"], 4)
    bd = u.int_in(d["bedding_depth_in"], 0, 60)
    sl = u.int_in(d["stone_lb_per_cy"], 1000, 6000)
    if None in (lf, od, df, bw, st, bd, sl) or st not in ("A", "B", "C"): return u.inv(tid, "BAD_FIELD")
    if st == "A": sn, sd = 3, 4
    elif st == "B": sn, sd = 1, 1
    else: sn, sd = 3, 2
    li = lf * 12
    di = df * 12
    enorm = li * di * (bw * sd + di * sn)
    pnum = li * 355 * od * od
    if enorm * 452 < pnum * sd: return u.inv(tid, "BAD_FIELD")
    ex = u.div_he(enorm, sd * 46656)
    pd = u.div_he(pnum, 452 * 46656)
    bf = ex - pd
    if bf < 0: return u.inv(tid, "BAD_FIELD")
    bcu = li * bw * bd
    return {"task_id": tid, "status": "valid", "excavation_cy": ex, "pipe_deduct_cy": pd, "backfill_cy": bf, "bedding_cy": u.div_he(bcu, 46656), "bedding_tons": u.div_he(bcu * sl, 46656 * 2000)}

def _r_mfg_uniformat_assembly_gsf_calc(tid, d, u):
    g = u.int_in(d["gsf"], 1, 10000000)
    a = u.int_in(d["a10_cents"], 0, 1000000)
    b = u.int_in(d["b20_cents"], 0, 1000000)
    c = u.int_in(d["c10_cents"], 0, 1000000)
    dd = u.int_in(d["d10_cents"], 0, 1000000)
    e = u.int_in(d["e10_cents"], 0, 1000000)
    f = u.int_in(d["f10_cents"], 0, 1000000)
    gg = u.int_in(d["g40_cents"], 0, 1000000)
    bud = u.int_in(d["budget_cents"], 0, 10 ** 18)
    if None in (g, a, b, c, dd, e, f, gg, bud): return u.inv(tid, "BAD_FIELD")
    s = a + b + c + dd + e + f + gg
    comp = s * g
    if comp != bud: return u.inv(tid, "BAD_FIELD")
    return {"task_id": tid, "status": "valid", "level2_sum_cents_per_gsf": s, "computed_budget_cents": comp, "budget_cents": bud, "reconciles": True}

def _r_mfg_unit_price_overrun_15pct(tid, d, u):
    iid = u.str_id(d["item_id"], 80)
    bq = u.int_in(d["bid_qty"], 1, 1000000000)
    fq = u.int_in(d["final_qty"], 0, 2000000000)
    up = u.int_in(d["unit_price_cents"], 1, 1000000000)
    fo = u.int_in(d["fixed_overhead_cents"], 0, 10 ** 15)
    if None in (iid, bq, fq, up, fo): return u.inv(tid, "BAD_FIELD")
    delta = fq - bq
    ad = delta if delta >= 0 else -delta
    o15 = ad * 10000 > bq * 1500
    o25 = ad * 10000 > bq * 2500
    cv = ad * up
    return {"task_id": tid, "status": "valid", "delta_qty": delta, "variance_bps": u.div_he(ad * 10000, bq), "over_15pct": o15, "over_25pct": o25, "extended_bid_cents": bq * up, "extended_final_cents": fq * up, "change_value_cents": cv, "adjustment_base_cents": cv if o15 else 0, "overhead_isolated_cents": fo if o25 else 0}

HANDLERS = {
    "mfg-smacna-duct-gauge-hanger-bom": _r_mfg_smacna_duct_gauge_hanger_bom,
    "mfg-solar-carport-row-pitch-bom": _r_mfg_solar_carport_row_pitch_bom,
    "mfg-sprayfoam-boardfoot-barrier": _r_mfg_sprayfoam_boardfoot_barrier,
    "mfg-standing-seam-metal-roof": _r_mfg_standing_seam_metal_roof,
    "mfg-steam-condensate-drip-trap": _r_mfg_steam_condensate_drip_trap,
    "mfg-steel-joist-metal-deck-qty": _r_mfg_steel_joist_metal_deck_qty,
    "mfg-steel-piece-erection-biject": _r_mfg_steel_piece_erection_biject,
    "mfg-structural-steel-wshape-bom": _r_mfg_structural_steel_wshape_bom,
    "mfg-stucco-eifs-3coat-takeoff": _r_mfg_stucco_eifs_3coat_takeoff,
    "mfg-submittal-leadtime-nos-audit": _r_mfg_submittal_leadtime_nos_audit,
    "mfg-swppp-rain-event-log-audit": _r_mfg_swppp_rain_event_log_audit,
    "mfg-tapered-polyiso-cricket-qty": _r_mfg_tapered_polyiso_cricket_qty,
    "mfg-terrazzo-divider-epoxy-qty": _r_mfg_terrazzo_divider_epoxy_qty,
    "mfg-tile-thinset-grout-schluter": _r_mfg_tile_thinset_grout_schluter,
    "mfg-tiltup-panel-rigging-brace": _r_mfg_tiltup_panel_rigging_brace,
    "mfg-tm-force-account-markup-qa": _r_mfg_tm_force_account_markup_qa,
    "mfg-tpo-epdm-roof-membrane-qty": _r_mfg_tpo_epdm_roof_membrane_qty,
    "mfg-trench-bedding-backfill-tons": _r_mfg_trench_bedding_backfill_tons,
    "mfg-uniformat-assembly-gsf-calc": _r_mfg_uniformat_assembly_gsf_calc,
    "mfg-unit-price-overrun-15pct": _r_mfg_unit_price_overrun_15pct,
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
