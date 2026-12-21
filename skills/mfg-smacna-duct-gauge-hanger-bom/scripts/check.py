#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-smacna-duct-gauge-hanger-bom."""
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


def _c_mfg_smacna_duct_gauge_hanger_bom(tid, d, u):
    w = u.int_in(d["width_in"], 1, 240)
    h = u.int_in(d["height_in"], 1, 240)
    p = u.int_in(d["pressure_class_inwg"], 1, 10)
    lf = u.int_in(d["duct_lf"], 1, 10000)
    if w is None or h is None or p is None or lf is None:
        return u.inv(tid, "bad_value")
    md = max(w, h)
    if p <= 2:
        g = 26 if md <= 12 else 24 if md <= 24 else 22 if md <= 36 else 20 if md <= 48 else 18 if md <= 60 else 16
    elif p <= 4:
        g = 24 if md <= 12 else 22 if md <= 24 else 20 if md <= 36 else 18 if md <= 48 else 16
    else:
        g = 22 if md <= 12 else 20 if md <= 24 else 18 if md <= 36 else 16
    wt = {26: 906, 24: 1156, 22: 1356, 20: 1656, 18: 2156, 16: 2656}[g]
    steel = u.div_he(2 * (w + h) * lf * wt, 12000)
    sp = 8 if md <= 30 else 6 if md <= 54 else 4
    hc = (lf + sp - 1) // sp + 1
    return {"task_id": tid, "status": "valid", "sheet_gauge": g, "steel_lbs": steel, "hanger_spacing_ft": sp, "hanger_count": hc}

def _c_mfg_solar_carport_row_pitch_bom(tid, d, u):
    ml = u.int_in(d["module_len_in"], 10, 120)
    mw = u.int_in(d["module_width_in"], 10, 120)
    tilt = u.int_in(d["tilt_deg"], 0, 60)
    lat = u.int_in(d["latitude_deg"], 0, 70)
    rows = u.int_in(d["rows"], 1, 200)
    mpr = u.int_in(d["modules_per_row"], 1, 500)
    if ml is None or mw is None or tilt is None or lat is None or rows is None or mpr is None:
        return u.inv(tid, "bad_value")
    ctab = (1000, 996, 985, 966, 940, 906, 866, 819, 766, 707, 643, 574, 500)
    stab = (0, 87, 174, 259, 342, 423, 500, 574, 643, 707, 766, 819, 866)
    ttab = (0, 87, 176, 268, 364, 466, 577, 700, 839, 1000, 1192, 1428, 1732, 2145, 2747, 3732, 5671)
    idx = tilt // 5
    footprint = u.div_he(ml * ctab[idx], 1000)
    rise = u.div_he(ml * stab[idx], 1000)
    e = 59 - lat
    e = 10 if e < 10 else (80 if e > 80 else e)
    tv = ttab[e // 5]
    tv = 1 if tv < 1 else tv
    shadow = u.div_he(rise * 1000, tv)
    pitch = footprint + shadow
    total_m = rows * mpr
    rail_lf = u.div_he(rows * mpr * mw * 2, 12)
    return {"task_id": tid, "status": "valid", "pitch_in": pitch, "modules_total": total_m,
            "rail_lf": rail_lf, "clamps": total_m * 4, "ballast_blocks": total_m * 2}

def _c_mfg_sprayfoam_boardfoot_barrier(tid, d, u):
    area = u.int_in(d["area_sf"], 1, 200000)
    depth = u.int_in(d["depth_in"], 1, 24)
    ft = u.str_id(d["foam_type"], 12)
    rt = u.int_in(d["r_target"], 1, 80)
    if area is None or depth is None or rt is None:
        return u.inv(tid, "bad_value")
    if ft != "open" and ft != "closed":
        return u.inv(tid, "bad_value")
    bf = area * depth
    ordered = (bf * 110 + 99) // 100
    r10 = depth * 37 if ft == "open" else depth * 65
    barrier = "ignition" if ft == "open" else "thermal_15min"
    return {"task_id": tid, "status": "valid", "board_ft": bf, "board_ft_ordered": ordered,
            "yield_loss_pct": 10, "r_value_x10": r10, "meets_r_target": r10 >= rt * 10,
            "ibc_barrier": barrier}

def _c_mfg_standing_seam_metal_roof(tid, d, u):
    eave = u.int_in(d["eave_to_ridge_ft"], 1, 300)
    rlen = u.int_in(d["roof_length_ft"], 1, 2000)
    pw = u.int_in(d["panel_width_in"], 1, 100)
    sc = u.int_in(d["slope_count"], 1, 4)
    if eave is None or rlen is None or pw is None or sc is None:
        return u.inv(tid, "bad_value")
    if pw not in (16, 18):
        return u.inv(tid, "bad_value")
    cut = eave * 12
    pps = (rlen * 12 + pw - 1) // pw
    total_p = pps * sc
    clip_rows = cut // 24 + 1
    total_c = clip_rows * pps * sc
    ridge = rlen if sc >= 2 else 0
    zc = sc * rlen + 2 * sc * eave
    return {"task_id": tid, "status": "valid", "cut_length_in": cut, "panels_per_slope": pps,
            "total_panels": total_p, "total_clips": total_c, "ridge_cap_lf": ridge, "z_closure_lf": zc}

def _c_mfg_steam_condensate_drip_trap(tid, d, u):
    p_g = u.int_in(d["pressure_psig"], 1, 400)
    d_in = u.int_in(d["pipe_diameter_in"], 1, 36)
    l_ft = u.int_in(d["pipe_length_ft"], 1, 5000)
    w_hr = u.int_in(d["warmup_lb_hr"], 1, 200000)
    if None in (p_g, d_in, l_ft, w_hr):
        return u.inv(tid, "bad_value")

    def _rhe(num, den):
        q, r = divmod(num, den)
        return q + 1 if 2 * r > den or (2 * r == den and (q & 1)) else q

    rad_loss = _rhe(l_ft * d_in * (p_g + 15), 1000)
    tot_load = w_hr + rad_loss
    req_cap = 2 * tot_load
    n_pockets = (l_ft - 1) // 150 + 2
    flash_pct = _rhe(p_g * 14, 100)
    rem_500 = req_cap % 500
    size_sel = req_cap if rem_500 == 0 else req_cap + (500 - rem_500)
    return {
        "task_id": tid,
        "status": "valid",
        "radiation_lb_hr": rad_loss,
        "total_condensate_lb_hr": tot_load,
        "trap_capacity_lb_hr": req_cap,
        "trap_size_lb_hr": size_sel,
        "drip_pockets": n_pockets,
        "drip_spacing_max_ft": 150,
        "flash_steam_pct": flash_pct,
    }

def _c_mfg_steel_joist_metal_deck_qty(tid, d, u):
    bay = u.int_in(d["bay_length_ft"], 1, 500)
    if bay is None: return u.inv(tid, "bad_bay_length_ft")
    span = u.int_in(d["clear_span_ft"], 1, 200)
    if span is None: return u.inv(tid, "bad_clear_span_ft")
    oc = u.int_in(d["joist_spacing_in"], 6, 96)
    if oc is None: return u.inv(tid, "bad_joist_spacing_in")
    series = d["joist_series"]
    if type(series) is not str: return u.inv(tid, "bad_joist_series")
    series = u.str_id(series, 8)
    if series not in ("K", "LH"): return u.inv(tid, "bad_joist_series")
    sheet_sf = u.int_in(d["deck_sheet_sqft"], 8, 200)
    if sheet_sf is None: return u.inv(tid, "bad_deck_sheet_sqft")
    count = -(-(bay * 12) // oc) + 1
    hr, dr = (1, 0) if span <= 20 else (2, 0) if span <= 30 else (3, 1) if span <= 40 else (4, 1)
    if series == "LH":
        hr, dr = (2, 0) if span <= 30 else (3, 0) if span <= 45 else (4, 1) if span <= 60 else (5, 1)
    sheets = -(-(bay * span) // sheet_sf)
    return {"task_id": tid, "status": "valid", "joist_count": count, "horizontal_bridging_rows": hr, "diagonal_bridging_rows": dr, "total_bridging_rows": hr + dr, "deck_sheets": sheets}

def _c_mfg_steel_piece_erection_biject(tid, d, u):
    parsed = {}
    for name, err in (("shop_marks", "bad_shop_marks"), ("paint_marks", "bad_paint_marks"), ("load_marks", "bad_load_marks"), ("crane_marks", "bad_crane_marks")):
        cell = d[name]
        if type(cell) is not str: return u.inv(tid, err)
        vals = []
        for frag in cell.split(","):
            frag = frag.strip()
            if len(frag) == 0: return u.inv(tid, err)
            mark = u.str_id(frag, 40)
            if mark is None: return u.inv(tid, err)
            vals.append(mark)
        parsed[name] = vals
    shop, paint, load, crane = parsed["shop_marks"], parsed["paint_marks"], parsed["load_marks"], parsed["crane_marks"]
    s1, s2, s3, s4 = set(shop), set(paint), set(load), set(crane)
    unique_seq = len(s4) == len(crane)
    same = (len(s1) == len(shop) and len(s2) == len(paint) and len(s3) == len(load) and unique_seq and s1 == s2 and s2 == s3 and s3 == s4)
    return {"task_id": tid, "status": "valid", "piece_count": len(s1), "shop_count": len(shop), "paint_count": len(paint), "load_count": len(load), "crane_count": len(crane), "bijection_ok": same, "sequence_unique": unique_seq, "all_ok": same and unique_seq}

def _c_mfg_structural_steel_wshape_bom(tid, d, u):
    raw = d["shape"]
    if type(raw) is not str: return u.inv(tid, "bad_shape")
    clean = u.str_id(raw, 20)
    if clean is None: return u.inv(tid, "bad_shape")
    up = clean.upper()
    if up.startswith("W") is False or up.count("X") != 1 or len(up) < 4: return u.inv(tid, "bad_shape")
    left, right = up[1:].split("X")
    if not u.digits(left) or not u.digits(right): return u.inv(tid, "bad_shape")
    if len(left) < 1 or len(left) > 2 or len(right) < 1 or len(right) > 4: return u.inv(tid, "bad_shape")
    depth, lbft = int(left), int(right)
    if not (4 <= depth <= 60 and 4 <= lbft <= 400): return u.inv(tid, "bad_shape")
    length = u.int_in(d["length_ft"], 1, 200)
    if length is None: return u.inv(tid, "bad_length_ft")
    qty = u.int_in(d["quantity"], 1, 1000)
    if qty is None: return u.inv(tid, "bad_quantity")
    studs = u.int_in(d["shear_studs_per_piece"], 0, 200)
    if studs is None: return u.inv(tid, "bad_shear_studs_per_piece")
    a325 = u.int_in(d["a325_bolts_per_piece"], 0, 500)
    if a325 is None: return u.inv(tid, "bad_a325_bolts_per_piece")
    a490 = u.int_in(d["a490_bolts_per_piece"], 0, 500)
    if a490 is None: return u.inv(tid, "bad_a490_bolts_per_piece")
    pounds = lbft * length * qty
    return {"task_id": tid, "status": "valid", "lb_per_ft": lbft, "total_lb": pounds, "gross_tons": u.div_he(pounds, 2000), "total_shear_studs": studs * qty, "total_a325_bolts": a325 * qty, "total_a490_bolts": a490 * qty}

def _c_mfg_stucco_eifs_3coat_takeoff(tid, d, u):
    sqft = u.int_in(d["net_wall_sqft"], 1, 1000000)
    if sqft is None: return u.inv(tid, "bad_net_wall_sqft")
    kind = d["lath_type"]
    if type(kind) is not str: return u.inv(tid, "bad_lath_type")
    kind = u.str_id(kind, 20)
    if kind == "lath_2_5": tenth = 25
    elif kind == "lath_3_4": tenth = 34
    else: return u.inv(tid, "bad_lath_type")
    sheet_count = -(-(sqft * 144) // 2350)
    bags = -(-sqft // 27)
    return {"task_id": tid, "status": "valid", "lath_sheets": sheet_count, "lath_total_lb": u.div_he(sheet_count * tenth, 10), "scratch_bags": bags, "brown_bags": bags, "total_base_bags": bags * 2, "finish_pails": -(-sqft // 100)}

def _c_mfg_submittal_leadtime_nos_audit(tid, d, u):
    need_date = u.parse_date(d["nos_date"])
    if need_date is None: return u.inv(tid, "bad_nos_date")
    sent_date = u.parse_date(d["submitted_date"])
    if sent_date is None: return u.inv(tid, "bad_submitted_date")
    review = u.int_in(d["review_sla_days"], 0, 365)
    if review is None: return u.inv(tid, "bad_review_sla_days")
    fab = u.int_in(d["fab_weeks"], 0, 104)
    if fab is None: return u.inv(tid, "bad_fab_weeks")
    ship = u.int_in(d["ship_weeks"], 0, 52)
    if ship is None: return u.inv(tid, "bad_ship_weeks")
    import datetime
    cutoff = need_date - datetime.timedelta(days=review + 7 * (fab + ship))
    late = sent_date > cutoff
    return {"task_id": tid, "status": "valid", "latest_release_date": cutoff.isoformat(), "slack_days": (cutoff - sent_date).days, "overdue": late, "overdue_days": (sent_date - cutoff).days if late else 0}

def _c_mfg_swppp_rain_event_log_audit(tid, d, u):
    project = u.str_id(d.get("project_id"))
    if project is None:
        return u.inv(tid, "bad_id")
    rains = d.get("rain_events")
    if type(rains) is not list or len(rains) > 100:
        return u.inv(tid, "bad_vals")
    events = []
    for row in rains:
        if type(row) is not dict:
            return u.inv(tid, "bad_vals")
        day = u.parse_date(row.get("date"))
        amt = u.int_in(row.get("hundredths"), 0, 10000)
        if day is None or amt is None:
            return u.inv(tid, "bad_vals")
        events.append([day, amt])
    inspections = []
    if "inspections_csv" in d:
        text = d.get("inspections_csv")
        parsed = u.parse_csv(text, ("date", "kind", "open_items"), 100)
        if parsed is None:
            return u.inv(tid, "bad_csv")
        for cells in parsed:
            day = u.parse_date(cells[0])
            kind = u.str_id(cells[1])
            opens = u.csv_int(cells[2], 0, 999)
            if day is None or kind not in ("weekly", "biweekly", "post_storm", "corrective") or opens is None:
                return u.inv(tid, "bad_csv")
            inspections.append([day, kind, opens])
    else:
        table = d.get("inspections")
        if type(table) is not list or len(table) > 100:
            return u.inv(tid, "bad_vals")
        for row in table:
            if type(row) is not dict:
                return u.inv(tid, "bad_vals")
            day = u.parse_date(row.get("date"))
            kind = u.str_id(row.get("kind"))
            opens = u.int_in(row.get("open_items"), 0, 999)
            if day is None or kind not in ("weekly", "biweekly", "post_storm", "corrective") or opens is None:
                return u.inv(tid, "bad_vals")
            inspections.append([day, kind, opens])
    storm_days = [e[0] for e in events if e[1] >= 50]
    missing_post = 0
    for sd in storm_days:
        found = False
        for rec in inspections:
            if rec[1] == "post_storm":
                gap = (rec[0] - sd).days
                if gap == 0 or gap == 1:
                    found = True
                    break
        if not found:
            missing_post += 1
    late = 0
    for kind, span in (("weekly", 7), ("biweekly", 14)):
        dates = sorted(rec[0] for rec in inspections if rec[1] == kind)
        prev = None
        for day in dates:
            if prev is not None and (day - prev).days > span:
                late += 1
            prev = day
    unclosed = 0
    for rec in inspections:
        if rec[1] != "corrective" and rec[2] > 0:
            found = False
            for other in inspections:
                if other[1] == "corrective" and other[2] == 0:
                    gap = (other[0] - rec[0]).days
                    if gap >= 0 and gap <= 7:
                        found = True
                        break
            if not found:
                unclosed += 1
    return {"task_id": tid, "status": "valid", "project_id": project, "storms": len(storm_days),
            "post_missing": missing_post, "overdue": late, "open_corrective": unclosed,
            "compliant": missing_post == 0 and late == 0 and unclosed == 0}

def _c_mfg_tapered_polyiso_cricket_qty(tid, d, u):
    roof = u.str_id(d.get("roof_id"))
    if roof is None:
        return u.inv(tid, "bad_id")
    slope_run = u.int_in(d.get("run_ft"), 1, 96)
    width = u.int_in(d.get("width_ft"), 1, 96)
    base_t = u.int_in(d.get("base_e"), 0, 64)
    r_in = u.int_in(d.get("r_per_in"), 1, 20)
    need_r = u.int_in(d.get("min_r"), 0, 200)
    if slope_run is None or width is None or base_t is None or r_in is None or need_r is None:
        return u.inv(tid, "bad_vals")
    rows = (slope_run + 3) // 4
    across = (width + 3) // 4
    by_code = {}
    weighted = 0
    last_w = slope_run - 4 * (rows - 1)
    for idx in range(rows):
        thickness = base_t + 8 * idx
        by_code[chr(65 + idx)] = across
        weighted += thickness * (last_w if idx == rows - 1 else 4)
    avg_thick = u.div_he(weighted, slope_run)
    avg_r = u.div_he(avg_thick * r_in, 8)
    low_r = u.div_he(base_t * r_in, 8)
    return {"task_id": tid, "status": "valid", "roof_id": roof, "courses": rows, "panels": by_code,
            "total_panels": rows * across, "top_e": base_t + 8 * (rows - 1),
            "avg_r": avg_r, "min_r": low_r, "r_ok": low_r >= need_r and avg_r >= need_r}

def _c_mfg_terrazzo_divider_epoxy_qty(tid, d, u):
    room = u.str_id(d.get("room_id"))
    if room is None:
        return u.inv(tid, "bad_id")
    zones = d.get("zones")
    if type(zones) is not list or len(zones) > 50:
        return u.inv(tid, "bad_vals")
    strip_map = {}
    lf_sum = 0
    sqft = 0
    for row in zones:
        if type(row) is not dict:
            return u.inv(tid, "bad_vals")
        name = u.str_id(row.get("zone"))
        length = u.int_in(row.get("len_ft"), 1, 2000)
        width = u.int_in(row.get("wid_ft"), 1, 2000)
        metal = u.str_id(row.get("metal"))
        gauge = u.int_in(row.get("gauge"), 1, 100)
        chip = u.str_id(row.get("chip"))
        spacing = u.int_in(row.get("space_ft"), 1, 20)
        if name is None or length is None or width is None or metal not in ("zinc", "brass") or gauge is None or chip not in ("marble", "glass") or spacing is None:
            return u.inv(tid, "bad_vals")
        strip_lf = (length // spacing + 1) * width + (width // spacing + 1) * length
        label = metal + ":" + str(gauge)
        strip_map[label] = strip_map.get(label, 0) + strip_lf
        lf_sum += strip_lf
        sqft += length * width
    return {"task_id": tid, "status": "valid", "room_id": room, "strip_lf": strip_map, "total_lf": lf_sum,
            "area_sqft": sqft, "epoxy_gal": u.div_he(sqft * 54, 231),
            "chips_lb": {"marble": u.div_he(sqft * 3, 4), "glass": u.div_he(sqft, 2)}}

def _c_mfg_tile_thinset_grout_schluter(tid, d, u):
    job = u.str_id(d.get("job_id"))
    if job is None:
        return u.inv(tid, "bad_id")
    area = u.int_in(d.get("area_sqft"), 1, 1000000)
    length = u.int_in(d.get("len_thou"), 1000, 100000)
    width = u.int_in(d.get("wid_thou"), 1000, 100000)
    thick = u.int_in(d.get("thk_thou"), 100, 50000)
    joint = u.int_in(d.get("joint_thou"), 10, 5000)
    notch = u.int_in(d.get("notch_thou"), 100, 2000)
    roll = u.int_in(d.get("roll_sqft"), 1, 10000)
    if area is None or length is None or width is None or thick is None or joint is None or notch is None or roll is None:
        return u.inv(tid, "bad_vals")
    num = area * (length + width) * joint * thick * 54
    den = 5000 * length * width
    grout_lbs = u.div_he(num, den)
    per_bag = u.div_he(7500, notch)
    if per_bag < 1:
        per_bag = 1
    return {"task_id": tid, "status": "valid", "job_id": job, "grout_lbs": grout_lbs,
            "grout_bags": (grout_lbs + 24) // 25, "thinset_sqft_bag": per_bag,
            "thinset_bags": (area + per_bag - 1) // per_bag, "wproof_rolls": (area + roll - 1) // roll}

def _c_mfg_tiltup_panel_rigging_brace(tid, d, u):
    panel = u.str_id(d.get("panel_id"))
    if panel is None:
        return u.inv(tid, "bad_id")
    length = u.int_in(d.get("len_ft"), 1, 200)
    height = u.int_in(d.get("hgt_ft"), 1, 200)
    thick = u.int_in(d.get("thk_in"), 1, 36)
    density = u.int_in(d.get("pcf"), 50, 250)
    angle = u.int_in(d.get("angle"), 1, 90)
    capacity = u.int_in(d.get("cap_lb"), 100, 1000000)
    openings = d.get("openings")
    if length is None or height is None or thick is None or density is None or angle is None or capacity is None:
        return u.inv(tid, "bad_vals")
    if type(openings) is not list or len(openings) > 50:
        return u.inv(tid, "bad_vals")
    holes = 0
    for item in openings:
        if type(item) is not dict:
            return u.inv(tid, "bad_vals")
        kind = u.str_id(item.get("kind"))
        w = u.int_in(item.get("wid_ft"), 1, 200)
        h = u.int_in(item.get("hgt_ft"), 1, 200)
        if kind not in ("window", "door") or w is None or h is None or w > length or h > height:
            return u.inv(tid, "bad_vals")
        holes += w * h
    gross = length * height
    if holes > gross:
        return u.inv(tid, "bad_vals")
    table = ((30, 500), (45, 707), (60, 866), (90, 1000))
    sine = None
    for deg, val in table:
        if angle == deg:
            sine = val
            break
    if sine is None:
        return u.inv(tid, "bad_vals")
    net = gross - holes
    weight = u.div_he(net * thick * density, 12)
    tension = u.div_he(weight * 1000, 2 * sine)
    braces = ((length + 9) // 10) * 2
    if braces < 2:
        braces = 2
    return {"task_id": tid, "status": "valid", "panel_id": panel, "net_sqft": net, "weight_lb": weight,
            "tons_centi": u.div_he(weight, 20), "tension_lb": tension,
            "sling_ok": tension <= capacity, "braces": braces}

def _c_mfg_tm_force_account_markup_qa(tid, d, u):
    fields = ("ticket_hours", "timecard_hours", "rate_cents", "equipment_cents", "material_cents", "ohp_bps", "ohp_cap_bps")
    bounds = ((1, 100000), (0, 100000), (0, 10000000), (0, 10**9), (0, 10**9), (0, 10000), (0, 10000))
    vals = [u.int_in(d[k], lo, hi) for k, (lo, hi) in zip(fields, bounds)]
    if any(v is None for v in vals):
        return u.inv(tid, "BAD_FIELD")
    tkt_h, tc_h, rate_c, eq_c, mat_c, req_bps, cap_bps = vals
    if tkt_h != tc_h:
        return u.inv(tid, "BAD_FIELD")
    direct_cost = tkt_h * rate_c + eq_c + mat_c
    capped = req_bps > cap_bps
    applied_bps = min(req_bps, cap_bps)
    markup_c = u.div_he(direct_cost * applied_bps, 10000)
    return {
        "task_id": tid,
        "status": "valid",
        "base_cents": direct_cost,
        "ohp_bps_effective": applied_bps,
        "ohp_cents": markup_c,
        "total_cents": direct_cost + markup_c,
        "cap_applied": capped,
    }

def _c_mfg_tpo_epdm_roof_membrane_qty(tid, d, u):
    area = u.int_in(d["roof_area_sqft"], 1, 1000000)
    perim = u.int_in(d["perimeter_lf"], 0, 100000)
    roll_code = u.str_id(d["roll_code"], 8)
    lap = u.int_in(d["lap_in"], 0, 12)
    corners = u.int_in(d["corner_ct"], 0, 10000)
    f_per_sq = u.int_in(d["field_per_sq"], 0, 1000)
    p_per_lf = u.int_in(d["perim_per_lf"], 0, 100)
    widths = {"10": 120, "12": 144}
    if None in (area, perim, roll_code, lap, corners, f_per_sq, p_per_lf) or roll_code not in widths:
        return u.inv(tid, "BAD_FIELD")
    net_roll_sqin = (widths[roll_code] - lap) * 1200
    rolls = -(-(area * 144) // net_roll_sqin)
    squares = -(-area // 100)
    field_fast = squares * f_per_sq
    perim_fast = perim * p_per_lf
    corner_fast = 2 * corners * p_per_lf
    return {
        "task_id": tid,
        "status": "valid",
        "rolls": rolls,
        "boards": -(-area // 32),
        "field_fasteners": field_fast,
        "perimeter_fasteners": perim_fast,
        "corner_fasteners": corner_fast,
        "total_fasteners": field_fast + perim_fast + corner_fast,
        "glue_tubes": squares,
    }

def _c_mfg_trench_bedding_backfill_tons(tid, d, u):
    t_lf = u.int_in(d["trench_lf"], 1, 100000)
    p_od = u.int_in(d["pipe_od_in"], 1, 240)
    d_ft = u.int_in(d["depth_ft"], 1, 100)
    b_in = u.int_in(d["bottom_width_in"], 12, 600)
    soil = u.str_id(d["soil_type"], 4)
    bed_in = u.int_in(d["bedding_depth_in"], 0, 60)
    density = u.int_in(d["stone_lb_per_cy"], 1000, 6000)
    slopes = {"A": (3, 4), "B": (1, 1), "C": (3, 2)}
    if None in (t_lf, p_od, d_ft, b_in, soil, bed_in, density) or soil not in slopes:
        return u.inv(tid, "BAD_FIELD")
    s_num, s_den = slopes[soil]
    len_in, dep_in = t_lf * 12, d_ft * 12
    # Trapezoidal cross-section: (b_in + (s_num/s_den)*dep_in) * dep_in * len_in
    excav_num = len_in * dep_in * (b_in * s_den + dep_in * s_num)
    pipe_num = len_in * 355 * p_od * p_od
    if excav_num * 452 < pipe_num * s_den:
        return u.inv(tid, "BAD_FIELD")
    cu_in_per_cy = 36 * 36 * 36
    excav_cy = u.div_he(excav_num, s_den * cu_in_per_cy)
    pipe_cy = u.div_he(pipe_num, 452 * cu_in_per_cy)
    net_backfill = excav_cy - pipe_cy
    if net_backfill < 0:
        return u.inv(tid, "BAD_FIELD")
    bed_cuin = len_in * b_in * bed_in
    return {
        "task_id": tid,
        "status": "valid",
        "excavation_cy": excav_cy,
        "pipe_deduct_cy": pipe_cy,
        "backfill_cy": net_backfill,
        "bedding_cy": u.div_he(bed_cuin, cu_in_per_cy),
        "bedding_tons": u.div_he(bed_cuin * density, cu_in_per_cy * 2000),
    }

def _c_mfg_uniformat_assembly_gsf_calc(tid, d, u):
    divisions = ("a10_cents", "b20_cents", "c10_cents", "d10_cents", "e10_cents", "f10_cents", "g40_cents")
    gsf = u.int_in(d["gsf"], 1, 10000000)
    div_vals = [u.int_in(d[k], 0, 1000000) for k in divisions]
    budget = u.int_in(d["budget_cents"], 0, 10**18)
    if gsf is None or budget is None or any(v is None for v in div_vals):
        return u.inv(tid, "BAD_FIELD")
    unit_total = sum(div_vals)
    expected_budget = unit_total * gsf
    if expected_budget != budget:
        return u.inv(tid, "BAD_FIELD")
    return {
        "task_id": tid,
        "status": "valid",
        "level2_sum_cents_per_gsf": unit_total,
        "computed_budget_cents": expected_budget,
        "budget_cents": budget,
        "reconciles": True,
    }

def _c_mfg_unit_price_overrun_15pct(tid, d, u):
    item = u.str_id(d["item_id"], 80)
    bid_q = u.int_in(d["bid_qty"], 1, 10**9)
    fin_q = u.int_in(d["final_qty"], 0, 2 * 10**9)
    unit_c = u.int_in(d["unit_price_cents"], 1, 10**9)
    fixed_oh = u.int_in(d["fixed_overhead_cents"], 0, 10**15)
    if None in (item, bid_q, fin_q, unit_c, fixed_oh):
        return u.inv(tid, "BAD_FIELD")
    diff = fin_q - bid_q
    mag = abs(diff)
    var_bps = u.div_he(mag * 10000, bid_q)
    gt15 = mag * 20 > bid_q * 3
    gt25 = mag * 4 > bid_q
    chg_val = mag * unit_c
    return {
        "task_id": tid,
        "status": "valid",
        "delta_qty": diff,
        "variance_bps": var_bps,
        "over_15pct": gt15,
        "over_25pct": gt25,
        "extended_bid_cents": bid_q * unit_c,
        "extended_final_cents": fin_q * unit_c,
        "change_value_cents": chg_val,
        "adjustment_base_cents": chg_val if gt15 else 0,
        "overhead_isolated_cents": fixed_oh if gt25 else 0,
    }

VERIFIERS = {
    "mfg-smacna-duct-gauge-hanger-bom": _c_mfg_smacna_duct_gauge_hanger_bom,
    "mfg-solar-carport-row-pitch-bom": _c_mfg_solar_carport_row_pitch_bom,
    "mfg-sprayfoam-boardfoot-barrier": _c_mfg_sprayfoam_boardfoot_barrier,
    "mfg-standing-seam-metal-roof": _c_mfg_standing_seam_metal_roof,
    "mfg-steam-condensate-drip-trap": _c_mfg_steam_condensate_drip_trap,
    "mfg-steel-joist-metal-deck-qty": _c_mfg_steel_joist_metal_deck_qty,
    "mfg-steel-piece-erection-biject": _c_mfg_steel_piece_erection_biject,
    "mfg-structural-steel-wshape-bom": _c_mfg_structural_steel_wshape_bom,
    "mfg-stucco-eifs-3coat-takeoff": _c_mfg_stucco_eifs_3coat_takeoff,
    "mfg-submittal-leadtime-nos-audit": _c_mfg_submittal_leadtime_nos_audit,
    "mfg-swppp-rain-event-log-audit": _c_mfg_swppp_rain_event_log_audit,
    "mfg-tapered-polyiso-cricket-qty": _c_mfg_tapered_polyiso_cricket_qty,
    "mfg-terrazzo-divider-epoxy-qty": _c_mfg_terrazzo_divider_epoxy_qty,
    "mfg-tile-thinset-grout-schluter": _c_mfg_tile_thinset_grout_schluter,
    "mfg-tiltup-panel-rigging-brace": _c_mfg_tiltup_panel_rigging_brace,
    "mfg-tm-force-account-markup-qa": _c_mfg_tm_force_account_markup_qa,
    "mfg-tpo-epdm-roof-membrane-qty": _c_mfg_tpo_epdm_roof_membrane_qty,
    "mfg-trench-bedding-backfill-tons": _c_mfg_trench_bedding_backfill_tons,
    "mfg-uniformat-assembly-gsf-calc": _c_mfg_uniformat_assembly_gsf_calc,
    "mfg-unit-price-overrun-15pct": _c_mfg_unit_price_overrun_15pct,
}


TITLE_TO_TASK: dict[str, str] = {
  "Ductwork takeoff schedule + pressure class to SMACNA metal gauge & hanger BOM": "mfg-smacna-duct-gauge-hanger-bom",
  "Solar ground/carport array layout + winter solstice sun angle to pitch & piles": "mfg-solar-carport-row-pitch-bom",
  "Framing cavity area x target inches to open/closed-cell spray-foam board-ft": "mfg-sprayfoam-boardfoot-barrier",
  "Roof slope lengths + panel width (16/18 in) to standing-seam panels & clips": "mfg-standing-seam-metal-roof",
  "Steam main pressure, warm-up load & pipe run LF to drip-leg & trap sizing": "mfg-steam-condensate-drip-trap",
  "Roof/floor bay spans + K/LH-series joist schedule to joists, bridging & deck": "mfg-steel-joist-metal-deck-qty",
  "Steel shop-drawing piece marks vs erection sequence & delivery manifests": "mfg-steel-piece-erection-biject",
  "Steel framing piece list (W-shapes, shear studs, bolts) to mill weight tons": "mfg-structural-steel-wshape-bom",
  "Exterior stucco/EIFS net wall sqft to lath sheets, scratch/brown bags & finish": "mfg-stucco-eifs-3coat-takeoff",
  "Submittal register + fab lead weeks + schedule NOS date to late-release alerts": "mfg-submittal-leadtime-nos-audit",
  "Site rain-gauge log + SWPPP BMP inspection CSV to >0.5-in 24hr audit": "mfg-swppp-rain-event-log-audit",
  "Roof drain layout + 1/4-in/ft tapered slope to polyiso cricket & avg R-value": "mfg-tapered-polyiso-cricket-qty",
  "Terrazzo floor zones, pattern LF & chip sizes to divider strips & resin kits": "mfg-terrazzo-divider-epoxy-qty",
  "Wet-area tile specs (size, joint width, trowel notch) to thinset & grout bags": "mfg-tile-thinset-grout-schluter",
  "Tilt-up/precast wall panel geometry & openings to panel tons, slings & braces": "mfg-tiltup-panel-rigging-brace",
  "Daily Time-and-Materials tickets vs contract OH&P caps to force-account audit": "mfg-tm-force-account-markup-qa",
  "Low-slope commercial roof polygons + perimeter zones to TPO rolls & fasteners": "mfg-tpo-epdm-roof-membrane-qty",
  "Utility trench LF, pipe OD, depth & OSHA soil-type slope to bedding & backfill": "mfg-trench-bedding-backfill-tons",
  "Schematic scope takeoff to ASTM UniFormat II elemental assembly $/GSF table": "mfg-uniformat-assembly-gsf-calc",
  "DOT/civil bid schedule vs final field quantities to >15%/25% overrun audit": "mfg-unit-price-overrun-15pct"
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
