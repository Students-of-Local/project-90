#!/usr/bin/env python3
"""Deterministic renderer for mfg-fence-guardrail-post-takeoff."""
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
  "mfg-fence-guardrail-post-takeoff": "mfg-fence-guardrail-post-takeoff",
  "mfg-fiber-cement-siding-takeoff": "mfg-fiber-cement-siding-takeoff",
  "mfg-firestop-ul-penetration-log": "mfg-firestop-ul-penetration-log",
  "mfg-fog-grease-interceptor-size": "mfg-fog-grease-interceptor-size",
  "mfg-g703-stored-materials-tie": "mfg-g703-stored-materials-tie",
  "mfg-gen-conditions-burn-tieout": "mfg-gen-conditions-burn-tieout",
  "mfg-geothermal-bore-glycol-calc": "mfg-geothermal-bore-glycol-calc",
  "mfg-guardrail-handrail-ibc-ada": "mfg-guardrail-handrail-ibc-ada",
  "mfg-helical-pile-torque-log-qa": "mfg-helical-pile-torque-log-qa",
  "mfg-huebscher-rect-round-duct": "mfg-huebscher-rect-round-duct",
  "mfg-ifgc-gas-pipe-longest-len": "mfg-ifgc-gas-pipe-longest-len",
  "mfg-intumescent-ifrm-steel-mils": "mfg-intumescent-ifrm-steel-mils",
  "mfg-ipc-dwv-dfu-slope-sizing": "mfg-ipc-dwv-dfu-slope-sizing",
  "mfg-labor-burden-composite-crew": "mfg-labor-burden-composite-crew",
  "mfg-landscape-sod-topsoil-mulch": "mfg-landscape-sod-topsoil-mulch",
  "mfg-leed-waste-diversion-log": "mfg-leed-waste-diversion-log",
  "mfg-lien-waiver-draw-reconcile": "mfg-lien-waiver-draw-reconcile",
  "mfg-light-gauge-cfs-stud-qty": "mfg-light-gauge-cfs-stud-qty",
  "mfg-liquidated-damages-weather": "mfg-liquidated-damages-weather",
  "mfg-manual-d-duct-friction-size": "mfg-manual-d-duct-friction-size"
}
REQ_FIELDS = {
  "mfg-fence-guardrail-post-takeoff": [
    "perimeter_ft",
    "height_ft",
    "spacing_in",
    "frost_depth_in",
    "hole_diam_in",
    "bag_yield_cf",
    "fence_type",
    "picket_spacing_in"
  ],
  "mfg-fiber-cement-siding-takeoff": [
    "wall_area_sqft",
    "base_lf",
    "wall_height_ft",
    "exposure_in",
    "board_length_ft",
    "waste_pct",
    "inside_corners",
    "outside_corners"
  ],
  "mfg-firestop-ul-penetration-log": [
    "material",
    "system_material",
    "pipe_diam_in",
    "opening_diam_in",
    "min_annular_in",
    "max_annular_in",
    "system_f_rating",
    "system_t_rating",
    "required_f_rating",
    "required_t_rating",
    "penetrations"
  ],
  "mfg-fog-grease-interceptor-size": [
    "sink_compartments",
    "sink_gpm_per_comp",
    "dishwasher_count",
    "dishwasher_gpm",
    "retention_min",
    "min_capacity_gal"
  ],
  "mfg-g703-stored-materials-tie": [
    "scheduled_value",
    "installed_value",
    "stored_value",
    "bill_of_sale",
    "coi_valid"
  ],
  "mfg-gen-conditions-burn-tieout": [
    "months",
    "staff_weekly_cents",
    "equip_monthly_cents",
    "gmp_cap_cents"
  ],
  "mfg-geothermal-bore-glycol-calc": [
    "capacity_tons",
    "soil_k_hundredths",
    "min_temp_c",
    "circuits"
  ],
  "mfg-guardrail-handrail-ibc-ada": [
    "guard_height_tenths",
    "gap_tenths",
    "handrail_dia_tenths",
    "extension_in"
  ],
  "mfg-helical-pile-torque-log-qa": [
    "kt",
    "required_lb",
    "sf_tenths",
    "min_embed_ft",
    "torque_csv"
  ],
  "mfg-huebscher-rect-round-duct": [
    "width_in",
    "height_in",
    "airflow_cfm"
  ],
  "mfg-ifgc-gas-pipe-longest-len": [
    "segments"
  ],
  "mfg-intumescent-ifrm-steel-mils": [
    "members",
    "fire_rating",
    "area_sqft",
    "volume_solids_pct",
    "spray_loss_pct"
  ],
  "mfg-ipc-dwv-dfu-slope-sizing": [
    "fixtures",
    "slope"
  ],
  "mfg-labor-burden-composite-crew": [
    "crew",
    "wc_bp",
    "fica_bp",
    "fica_cap",
    "futa_bp",
    "futa_cap",
    "suta_bp",
    "suta_cap"
  ],
  "mfg-landscape-sod-topsoil-mulch": [
    "beds",
    "sod_sqft",
    "sod_pallet_sqft",
    "hydroseed_sqft",
    "tank_sqft"
  ],
  "mfg-leed-waste-diversion-log": [
    "tickets"
  ],
  "mfg-lien-waiver-draw-reconcile": [
    "prior_c",
    "curr_c",
    "draw_date",
    "waivers"
  ],
  "mfg-light-gauge-cfs-stud-qty": [
    "len_ft",
    "ht_ft",
    "spacing_in",
    "gauge",
    "wall_type"
  ],
  "mfg-liquidated-damages-weather": [
    "contract_end",
    "completion_date",
    "co_days",
    "rain_days",
    "ld_cents_day"
  ],
  "mfg-manual-d-duct-friction-size": [
    "total_cfm",
    "room_cfm",
    "trunk_ft",
    "runout_ft",
    "fit_ft",
    "static_miwc"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-fence-guardrail-post-takeoff": [
    "bag_yield_cf",
    "fence_type",
    "frost_depth_in",
    "height_ft",
    "hole_diam_in",
    "perimeter_ft",
    "picket_spacing_in",
    "spacing_in"
  ],
  "mfg-fiber-cement-siding-takeoff": [
    "base_lf",
    "board_length_ft",
    "exposure_in",
    "inside_corners",
    "outside_corners",
    "wall_area_sqft",
    "wall_height_ft",
    "waste_pct"
  ],
  "mfg-firestop-ul-penetration-log": [
    "material",
    "max_annular_in",
    "min_annular_in",
    "opening_diam_in",
    "penetrations",
    "pipe_diam_in",
    "required_f_rating",
    "required_t_rating",
    "system_f_rating",
    "system_material",
    "system_t_rating"
  ],
  "mfg-fog-grease-interceptor-size": [
    "dishwasher_count",
    "dishwasher_gpm",
    "min_capacity_gal",
    "retention_min",
    "sink_compartments",
    "sink_gpm_per_comp"
  ],
  "mfg-g703-stored-materials-tie": [
    "bill_of_sale",
    "coi_valid",
    "installed_value",
    "scheduled_value",
    "stored_value"
  ],
  "mfg-gen-conditions-burn-tieout": [
    "equip_monthly_cents",
    "gmp_cap_cents",
    "months",
    "staff_weekly_cents"
  ],
  "mfg-geothermal-bore-glycol-calc": [
    "capacity_tons",
    "circuits",
    "min_temp_c",
    "soil_k_hundredths"
  ],
  "mfg-guardrail-handrail-ibc-ada": [
    "extension_in",
    "gap_tenths",
    "guard_height_tenths",
    "handrail_dia_tenths"
  ],
  "mfg-helical-pile-torque-log-qa": [
    "kt",
    "log_csv",
    "min_embed_ft",
    "required_lb",
    "sf_tenths",
    "torque_csv"
  ],
  "mfg-huebscher-rect-round-duct": [
    "airflow_cfm",
    "height_in",
    "width_in"
  ],
  "mfg-ifgc-gas-pipe-longest-len": [
    "segments"
  ],
  "mfg-intumescent-ifrm-steel-mils": [
    "area_sqft",
    "fire_rating",
    "members",
    "spray_loss_pct",
    "volume_solids_pct"
  ],
  "mfg-ipc-dwv-dfu-slope-sizing": [
    "fixtures",
    "slope"
  ],
  "mfg-labor-burden-composite-crew": [
    "crew",
    "fica_bp",
    "fica_cap",
    "futa_bp",
    "futa_cap",
    "suta_bp",
    "suta_cap",
    "wc_bp"
  ],
  "mfg-landscape-sod-topsoil-mulch": [
    "beds",
    "hydroseed_sqft",
    "sod_pallet_sqft",
    "sod_sqft",
    "tank_sqft"
  ],
  "mfg-leed-waste-diversion-log": [
    "tickets",
    "tickets_csv"
  ],
  "mfg-lien-waiver-draw-reconcile": [
    "curr_c",
    "draw_date",
    "prior_c",
    "waivers"
  ],
  "mfg-light-gauge-cfs-stud-qty": [
    "gauge",
    "ht_ft",
    "len_ft",
    "spacing_in",
    "wall_type"
  ],
  "mfg-liquidated-damages-weather": [
    "co_days",
    "completion_date",
    "contract_end",
    "ld_cents_day",
    "rain_days"
  ],
  "mfg-manual-d-duct-friction-size": [
    "fit_ft",
    "room_cfm",
    "runout_ft",
    "static_miwc",
    "total_cfm",
    "trunk_ft"
  ]
}.items()}
CSV_MODES = {
  "mfg-helical-pile-torque-log-qa": [
    "torque_csv",
    "log_csv"
  ],
  "mfg-leed-waste-diversion-log": [
    "tickets",
    "tickets_csv"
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
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_fence(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("perimeter_ft", "height_ft", "spacing_in", "frost_depth_in",
               "hole_diam_in", "bag_yield_cf", "fence_type", "picket_spacing_in")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unexpected_field")
        perimeter_ft = u.int_in(d["perimeter_ft"], 1, 100000)
        if perimeter_ft is None: return u.inv(tid, "bad_perimeter_ft")
        height_ft = u.int_in(d["height_ft"], 1, 100)
        if height_ft is None: return u.inv(tid, "bad_height_ft")
        spacing_in = u.int_in(d["spacing_in"], 12, 144)
        if spacing_in is None: return u.inv(tid, "bad_spacing_in")
        frost_depth_in = u.int_in(d["frost_depth_in"], 0, 240)
        if frost_depth_in is None: return u.inv(tid, "bad_frost_depth_in")
        hole_diam_in = u.int_in(d["hole_diam_in"], 6, 48)
        if hole_diam_in is None: return u.inv(tid, "bad_hole_diam_in")
        bag_yield_cf = u.int_in(d["bag_yield_cf"], 1, 50)
        if bag_yield_cf is None: return u.inv(tid, "bad_bag_yield_cf")
        fence_type = d["fence_type"]
        if not isinstance(fence_type, str) or fence_type not in ("chain_link", "wood", "ornamental"):
            return u.inv(tid, "bad_fence_type")
        picket_spacing_in = u.int_in(d["picket_spacing_in"], 3, 24)
        if picket_spacing_in is None: return u.inv(tid, "bad_picket_spacing_in")
        posts = (perimeter_ft * 12 + spacing_in - 1) // spacing_in + 1
        depth_in = frost_depth_in + 12
        num = posts * 355 * hole_diam_in * hole_diam_in * depth_in
        den = 113 * 4 * 1728 * bag_yield_cf
        bags = (num + den - 1) // den
        rails_lf = perimeter_ft if fence_type == "chain_link" else perimeter_ft * 2
        mesh_sqft = perimeter_ft * height_ft if fence_type == "chain_link" else 0
        pickets = 0 if fence_type == "chain_link" else (perimeter_ft * 12 + picket_spacing_in - 1) // picket_spacing_in
        return {"task_id": tid, "status": "valid", "posts": posts, "hole_depth_in": depth_in,
                "bags": bags, "rails_lf": rails_lf, "mesh_sqft": mesh_sqft, "pickets": pickets}

    def fn_render_siding(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("wall_area_sqft", "base_lf", "wall_height_ft", "exposure_in",
               "board_length_ft", "waste_pct", "inside_corners", "outside_corners")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unexpected_field")
        wall_area_sqft = u.int_in(d["wall_area_sqft"], 1, 100000)
        if wall_area_sqft is None: return u.inv(tid, "bad_wall_area_sqft")
        base_lf = u.int_in(d["base_lf"], 1, 10000)
        if base_lf is None: return u.inv(tid, "bad_base_lf")
        wall_height_ft = u.int_in(d["wall_height_ft"], 1, 100)
        if wall_height_ft is None: return u.inv(tid, "bad_wall_height_ft")
        exposure_in = u.int_in(d["exposure_in"], 1, 24)
        if exposure_in is None or exposure_in not in (5, 7):
            return u.inv(tid, "bad_exposure_in")
        board_length_ft = u.int_in(d["board_length_ft"], 1, 24)
        if board_length_ft is None: return u.inv(tid, "bad_board_length_ft")
        waste_pct = u.int_in(d["waste_pct"], 0, 50)
        if waste_pct is None: return u.inv(tid, "bad_waste_pct")
        inside_corners = u.int_in(d["inside_corners"], 0, 200)
        if inside_corners is None: return u.inv(tid, "bad_inside_corners")
        outside_corners = u.int_in(d["outside_corners"], 0, 200)
        if outside_corners is None: return u.inv(tid, "bad_outside_corners")
        board_in2 = board_length_ft * 12 * exposure_in
        wall_in2 = wall_area_sqft * 144
        boards = (wall_in2 * (100 + waste_pct) + board_in2 * 100 - 1) // (board_in2 * 100)
        starter_boards = (base_lf + board_length_ft - 1) // board_length_ft
        corners = inside_corners + outside_corners
        trim_lf = corners * wall_height_ft
        return {"task_id": tid, "status": "valid", "boards": boards,
                "starter_boards": starter_boards, "corners": corners, "corner_trim_lf": trim_lf}

    def fn_render_firestop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("material", "system_material", "pipe_diam_in", "opening_diam_in",
               "min_annular_in", "max_annular_in", "system_f_rating",
               "system_t_rating", "required_f_rating", "required_t_rating", "penetrations")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unexpected_field")
        material = d["material"]
        if not isinstance(material, str) or material not in ("steel", "copper", "pvc", "cpvc", "cable"):
            return u.inv(tid, "bad_material")
        system_material = d["system_material"]
        if not isinstance(system_material, str) or system_material not in ("steel", "copper", "pvc", "cpvc", "cable"):
            return u.inv(tid, "bad_system_material")
        pipe_diam_in = u.int_in(d["pipe_diam_in"], 1, 48)
        if pipe_diam_in is None: return u.inv(tid, "bad_pipe_diam_in")
        opening_diam_in = u.int_in(d["opening_diam_in"], 2, 60)
        if opening_diam_in is None: return u.inv(tid, "bad_opening_diam_in")
        min_annular_in = u.int_in(d["min_annular_in"], 0, 12)
        if min_annular_in is None: return u.inv(tid, "bad_min_annular_in")
        max_annular_in = u.int_in(d["max_annular_in"], 0, 12)
        if max_annular_in is None: return u.inv(tid, "bad_max_annular_in")
        if max_annular_in < min_annular_in:
            return u.inv(tid, "bad_annular_range")
        system_f_rating = u.int_in(d["system_f_rating"], 0, 240)
        if system_f_rating is None: return u.inv(tid, "bad_system_f_rating")
        system_t_rating = u.int_in(d["system_t_rating"], 0, 240)
        if system_t_rating is None: return u.inv(tid, "bad_system_t_rating")
        required_f_rating = u.int_in(d["required_f_rating"], 0, 240)
        if required_f_rating is None: return u.inv(tid, "bad_required_f_rating")
        required_t_rating = u.int_in(d["required_t_rating"], 0, 240)
        if required_t_rating is None: return u.inv(tid, "bad_required_t_rating")
        penetrations = u.int_in(d["penetrations"], 1, 500)
        if penetrations is None: return u.inv(tid, "bad_penetrations")
        annular_twice = opening_diam_in - pipe_diam_in
        if annular_twice <= 0:
            return u.inv(tid, "invalid_opening")
        if annular_twice < 2 * min_annular_in or annular_twice > 2 * max_annular_in:
            return u.inv(tid, "annular_out_of_bounds")
        if material != system_material:
            return u.inv(tid, "material_mismatch")
        if system_f_rating < required_f_rating or system_t_rating < required_t_rating:
            return u.inv(tid, "rating_insufficient")
        tubes = (penetrations * pipe_diam_in + 1) // 2
        return {"task_id": tid, "status": "valid", "annular_twice_in": annular_twice,
                "compliant": True, "tubes": tubes}

    def fn_render_fog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("sink_compartments", "sink_gpm_per_comp", "dishwasher_count",
               "dishwasher_gpm", "retention_min", "min_capacity_gal")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unexpected_field")
        sink_compartments = u.int_in(d["sink_compartments"], 1, 30)
        if sink_compartments is None: return u.inv(tid, "bad_sink_compartments")
        sink_gpm_per_comp = u.int_in(d["sink_gpm_per_comp"], 1, 50)
        if sink_gpm_per_comp is None: return u.inv(tid, "bad_sink_gpm_per_comp")
        dishwasher_count = u.int_in(d["dishwasher_count"], 0, 30)
        if dishwasher_count is None: return u.inv(tid, "bad_dishwasher_count")
        dishwasher_gpm = u.int_in(d["dishwasher_gpm"], 0, 50)
        if dishwasher_gpm is None: return u.inv(tid, "bad_dishwasher_gpm")
        retention_min = u.int_in(d["retention_min"], 1, 240)
        if retention_min is None: return u.inv(tid, "bad_retention_min")
        min_capacity_gal = u.int_in(d["min_capacity_gal"], 0, 100000)
        if min_capacity_gal is None: return u.inv(tid, "bad_min_capacity_gal")
        total_gpm = sink_compartments * sink_gpm_per_comp + dishwasher_count * dishwasher_gpm
        raw_capacity = total_gpm * retention_min
        capacity_gal = raw_capacity if raw_capacity >= min_capacity_gal else min_capacity_gal
        return {"task_id": tid, "status": "valid", "total_gpm": total_gpm, "capacity_gal": capacity_gal}

    def fn_render_g703(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("scheduled_value", "installed_value", "stored_value", "bill_of_sale", "coi_valid")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unexpected_field")
        scheduled_value = u.int_in(d["scheduled_value"], 1, 1000000000)
        if scheduled_value is None: return u.inv(tid, "bad_scheduled_value")
        installed_value = u.int_in(d["installed_value"], 0, 1000000000)
        if installed_value is None: return u.inv(tid, "bad_installed_value")
        stored_value = u.int_in(d["stored_value"], 0, 1000000000)
        if stored_value is None: return u.inv(tid, "bad_stored_value")
        bill_of_sale = d["bill_of_sale"]
        if not isinstance(bill_of_sale, bool):
            return u.inv(tid, "bad_bill_of_sale")
        coi_valid = d["coi_valid"]
        if not isinstance(coi_valid, bool):
            return u.inv(tid, "bad_coi_valid")
        if not bill_of_sale:
            return u.inv(tid, "missing_bill_of_sale")
        if not coi_valid:
            return u.inv(tid, "coi_invalid")
        total_billed = installed_value + stored_value
        if total_billed > scheduled_value:
            return u.inv(tid, "exceeds_scheduled")
        remaining_value = scheduled_value - total_billed
        return {"task_id": tid, "status": "valid", "total_billed": total_billed,
                "approved_stored": stored_value, "remaining_value": remaining_value}

    RENDER_FNS = {
        "mfg-fence-guardrail-post-takeoff": fn_render_fence,
        "mfg-fiber-cement-siding-takeoff": fn_render_siding,
        "mfg-firestop-ul-penetration-log": fn_render_firestop,
        "mfg-fog-grease-interceptor-size": fn_render_fog,
        "mfg-g703-stored-materials-tie": fn_render_g703,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_gc(tid, d, u):
        m = u.int_in(d.get("months"), 1, 120)
        s = u.int_in(d.get("staff_weekly_cents"), 0, 100000000)
        e = u.int_in(d.get("equip_monthly_cents"), 0, 100000000)
        c = u.int_in(d.get("gmp_cap_cents"), 0, 1000000000000)
        if m is None or s is None or e is None or c is None:
            return u.inv(tid, "bad_int")
        ms = u.div_he(s * 52, 12)
        mt = ms + e
        burn = mt * m
        over = burn - c if burn > c else 0
        return {
            "task_id": tid, "status": "valid", "monthly_staff_cents": ms,
            "monthly_total_cents": mt, "burn_cents": burn,
            "over_cap_cents": over, "within_cap": burn <= c,
        }

    def fn_render_geo(tid, d, u):
        tons = u.int_in(d.get("capacity_tons"), 1, 500)
        k = u.int_in(d.get("soil_k_hundredths"), 50, 500)
        t = u.int_in(d.get("min_temp_c"), -60, -1)
        circ = u.int_in(d.get("circuits"), 1, 64)
        if tons is None or k is None or t is None or circ is None:
            return u.inv(tid, "bad_int")
        bore = u.div_he(tons * 60000, k)
        per_ton = u.div_he(bore, tons)
        if t >= -10:
            pct = 20
        elif t >= -25:
            pct = 30
        elif t >= -40:
            pct = 40
        else:
            pct = 50
        head = u.div_he(tons * 3000, circ)
        return {
            "task_id": tid, "status": "valid", "bore_lf": bore,
            "lf_per_ton": per_ton, "glycol_pct": pct, "head_loss_ft": head,
        }

    def fn_render_rail(tid, d, u):
        h = u.int_in(d.get("guard_height_tenths"), 300, 800)
        g = u.int_in(d.get("gap_tenths"), 10, 200)
        dia = u.int_in(d.get("handrail_dia_tenths"), 10, 30)
        ext = u.int_in(d.get("extension_in"), 0, 30)
        if h is None or g is None or dia is None or ext is None:
            return u.inv(tid, "bad_int")
        height_ok = h >= 420
        gap_ok = g < 40
        grip_ok = 12 <= dia <= 20
        ext_ok = ext >= 12
        return {
            "task_id": tid, "status": "valid", "height_ok": height_ok,
            "gap_ok": gap_ok, "grip_ok": grip_ok, "extension_ok": ext_ok,
            "passes": height_ok and gap_ok and grip_ok and ext_ok,
        }

    def fn_render_helical(tid, d, u):
        kt = u.int_in(d.get("kt"), 1, 100)
        req = u.int_in(d.get("required_lb"), 1, 500000)
        sf = u.int_in(d.get("sf_tenths"), 10, 30)
        min_depth = u.int_in(d.get("min_embed_ft"), 1, 100)
        if kt is None or req is None or sf is None or min_depth is None:
            return u.inv(tid, "bad_int")
        raw = d["torque_csv"] if "torque_csv" in d else d.get("log_csv")
        rows = u.parse_csv(raw, ("depth_ft", "torque_ftlb"), max_rows=50)
        if rows is None:
            return u.inv(tid, "bad_csv")
        if len(rows) < 3:
            return u.inv(tid, "short_log")
        depths = []
        torques = []
        for row in rows:
            dep = u.csv_int(row[0], 1, 200)
            tq = u.csv_int(row[1], 0, 1000000)
            if dep is None or tq is None:
                return u.inv(tid, "bad_csv")
            depths.append(dep)
            torques.append(tq)
        for i in range(1, len(depths)):
            if depths[i] <= depths[i - 1]:
                return u.inv(tid, "bad_depth")
        avg3 = u.div_he(torques[-1] + torques[-2] + torques[-3], 3)
        capacity = avg3 * kt
        factored = u.div_he(req * sf, 10)
        cap_ok = capacity >= factored
        depth_ok = depths[-1] >= min_depth
        refusal_ok = torques[-1] >= torques[-2]
        return {
            "task_id": tid, "status": "valid", "avg_last3_torque": avg3,
            "capacity_lb": capacity, "required_factored_lb": factored,
            "capacity_ok": cap_ok, "final_depth_ft": depths[-1],
            "embed_ok": depth_ok, "refusal_audit_ok": refusal_ok,
            "passes": cap_ok and depth_ok and refusal_ok,
        }

    def fn_render_duct(tid, d, u):
        w = u.int_in(d.get("width_in"), 1, 200)
        h = u.int_in(d.get("height_in"), 1, 200)
        cfm = u.int_in(d.get("airflow_cfm"), 1, 10000000)
        if w is None or h is None or cfm is None:
            return u.inv(tid, "bad_int")
        big, small = (w, h) if w >= h else (h, w)
        aspect_flag = big > 4 * small
        velocity = u.div_he(cfm * 144, w * h)
        num = (1300 ** 8) * ((w * h) ** 5)
        den = (w + h) ** 2
        lo = 0
        hi = 1
        while (hi ** 8) * den <= num:
            hi *= 2
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if (mid ** 8) * den <= num:
                lo = mid
            else:
                hi = mid
        k = lo
        if ((2 * k + 1) ** 8) * den <= 256 * num:
            k += 1
        return {
            "task_id": tid, "status": "valid", "equivalent_diameter_mils": k,
            "velocity_fpm": velocity, "aspect_ratio_ok": not aspect_flag,
            "aspect_exceeds_4": aspect_flag,
        }

    RENDER_FNS = {
        "mfg-gen-conditions-burn-tieout": fn_render_gc,
        "mfg-geothermal-bore-glycol-calc": fn_render_geo,
        "mfg-guardrail-handrail-ibc-ada": fn_render_rail,
        "mfg-helical-pile-torque-log-qa": fn_render_helical,
        "mfg-huebscher-rect-round-duct": fn_render_duct,
    }
    return RENDER_FNS


def _init_b2():
    def fn_ifgc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in {"segments"}:
                return u.inv(tid, "unknown_field")
        if "segments" not in d:
            return u.need(tid, ["segments"])
        rows = d["segments"]
        if not isinstance(rows, (list, tuple)) or len(rows) < 1 or len(rows) > 200:
            return u.inv(tid, "bad_value")
        info = {}
        ids = []
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_value")
            sid = u.int_in(row[0], 1, 100000)
            pid = u.int_in(row[1], 0, 100000)
            ln = u.int_in(row[2], 1, 100000)
            cfh = u.int_in(row[3], 0, 1000000)
            if sid is None or pid is None or ln is None or cfh is None or sid in info:
                return u.inv(tid, "bad_value")
            info[sid] = (pid, ln, cfh)
            ids.append(sid)
        for sid in ids:
            pid = info[sid][0]
            if pid != 0 and (pid not in info or pid == sid):
                return u.inv(tid, "bad_topology")
        for sid in ids:
            cur = sid
            hops = 0
            while cur != 0:
                if cur not in info or hops > len(ids):
                    return u.inv(tid, "bad_topology")
                cur = info[cur][0]
                hops += 1
        depth = {}
        for sid in ids:
            cur = sid
            n = 0
            while cur != 0:
                cur = info[cur][0]
                n += 1
            depth[sid] = n
        down = {sid: info[sid][2] for sid in ids}
        for sid in sorted(ids, key=lambda z: depth[z], reverse=True):
            pid = info[sid][0]
            if pid != 0:
                down[pid] += down[sid]
        dist = {}
        for sid in sorted(ids, key=lambda z: depth[z]):
            pid, ln, cfh = info[sid]
            dist[sid] = ln if pid == 0 else dist[pid] + ln
        longest = max(dist[sid] for sid in ids)
        max_down = max(down[sid] for sid in ids)
        total_cfh = sum(info[sid][2] for sid in ids)
        bases = {4: 60, 6: 130, 8: 240, 10: 500, 12: 760, 16: 1400, 20: 2200, 24: 3500}
        chosen = 24
        for s in (4, 6, 8, 10, 12, 16, 20, 24):
            if bases[s] * 100 // longest >= max_down:
                chosen = s
                break
        return {"task_id": tid, "status": "valid", "longest_len_ft": longest,
                "max_downstream_cfh": max_down, "total_cfh": total_cfh, "pipe_size_eighths": chosen}

    def fn_ifrm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"members", "fire_rating", "area_sqft", "volume_solids_pct", "spray_loss_pct"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("members", "fire_rating", "area_sqft", "volume_solids_pct", "spray_loss_pct")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        members = d["members"]
        if not isinstance(members, (list, tuple)) or len(members) < 1 or len(members) > 50:
            return u.inv(tid, "bad_value")
        pairs = []
        for row in members:
            if not isinstance(row, (list, tuple)) or len(row) != 2:
                return u.inv(tid, "bad_value")
            hp = u.int_in(row[0], 1, 10000000)
            ar = u.int_in(row[1], 1, 10000000)
            if hp is None or ar is None:
                return u.inv(tid, "bad_value")
            pairs.append((hp, ar))
        rating = u.int_in(d["fire_rating"], 1, 3)
        area = u.int_in(d["area_sqft"], 1, 100000000)
        vs = u.int_in(d["volume_solids_pct"], 1, 100)
        loss = u.int_in(d["spray_loss_pct"], 0, 95)
        if rating is None or area is None or vs is None or loss is None:
            return u.inv(tid, "bad_value")
        if rating == 1:
            fnum = 10
        elif rating == 2:
            fnum = 16
        else:
            fnum = 22
        max_dft = 0
        for hp, ar in pairs:
            wd = hp * 1000 // ar
            if wd <= 500:
                base = 18
            elif wd <= 1000:
                base = 22
            elif wd <= 1500:
                base = 27
            elif wd <= 2000:
                base = 33
            else:
                base = 40
            dft = u.div_he(base * fnum, 10)
            if dft > max_dft:
                max_dft = dft
        num = area * max_dft * 10000
        den = 1604 * vs * (100 - loss)
        gallons = (num + den - 1) // den
        return {"task_id": tid, "status": "valid", "max_dft_mils": max_dft,
                "total_gallons": gallons, "member_count": len(pairs)}

    def fn_ipc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in {"fixtures", "slope"}:
                return u.inv(tid, "unknown_field")
        miss = [k for k in ("fixtures", "slope") if k not in d]
        if miss:
            return u.need(tid, miss)
        rows = d["fixtures"]
        slope = u.int_in(d["slope"], 1, 10)
        if slope not in (4, 8):
            return u.inv(tid, "bad_value")
        if not isinstance(rows, (list, tuple)) or len(rows) < 1 or len(rows) > 200:
            return u.inv(tid, "bad_value")
        info = {}
        ids = []
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_value")
            nid = u.int_in(row[0], 1, 100000)
            pid = u.int_in(row[1], 0, 100000)
            dfu = u.int_in(row[2], 0, 1000000)
            if nid is None or pid is None or dfu is None or nid in info:
                return u.inv(tid, "bad_value")
            info[nid] = (pid, dfu)
            ids.append(nid)
        for nid in ids:
            pid = info[nid][0]
            if pid != 0 and (pid not in info or pid == nid):
                return u.inv(tid, "bad_topology")
        for nid in ids:
            cur = nid
            hops = 0
            while cur != 0:
                if cur not in info or hops > len(ids):
                    return u.inv(tid, "bad_topology")
                cur = info[cur][0]
                hops += 1
        depth = {}
        for nid in ids:
            cur = nid
            n = 0
            while cur != 0:
                cur = info[cur][0]
                n += 1
            depth[nid] = n
        down = {nid: info[nid][1] for nid in ids}
        for nid in sorted(ids, key=lambda z: depth[z], reverse=True):
            pid = info[nid][0]
            if pid != 0:
                down[pid] += down[nid]
        max_down = max(down[nid] for nid in ids)
        total_dfu = sum(info[nid][1] for nid in ids)
        bases = {12: 8, 16: 20, 20: 36, 24: 60, 32: 120, 40: 240, 48: 400}
        factor = 100 if slope == 4 else 70
        chosen = 48
        for s in (12, 16, 20, 24, 32, 40, 48):
            if bases[s] * factor // 100 >= max_down:
                chosen = s
                break
        return {"task_id": tid, "status": "valid", "total_dfu": total_dfu,
                "max_downstream_dfu": max_down, "pipe_size_eighths": chosen}

    def fn_labor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"crew", "wc_bp", "fica_bp", "fica_cap", "futa_bp", "futa_cap", "suta_bp", "suta_cap"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("crew", "wc_bp", "fica_bp", "fica_cap", "futa_bp", "futa_cap", "suta_bp", "suta_cap")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        crew = d["crew"]
        if not isinstance(crew, (list, tuple)) or len(crew) < 1 or len(crew) > 100:
            return u.inv(tid, "bad_value")
        rows = []
        for row in crew:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_value")
            wage = u.int_in(row[0], 1, 10000000)
            fringe = u.int_in(row[1], 0, 10000000)
            hours = u.int_in(row[2], 1, 8760)
            count = u.int_in(row[3], 1, 10000)
            if wage is None or fringe is None or hours is None or count is None:
                return u.inv(tid, "bad_value")
            rows.append((wage, fringe, hours, count))
        wc_bp = u.int_in(d["wc_bp"], 0, 10000)
        fica_bp = u.int_in(d["fica_bp"], 0, 10000)
        fica_cap = u.int_in(d["fica_cap"], 0, 1000000000000)
        futa_bp = u.int_in(d["futa_bp"], 0, 10000)
        futa_cap = u.int_in(d["futa_cap"], 0, 1000000000000)
        suta_bp = u.int_in(d["suta_bp"], 0, 10000)
        suta_cap = u.int_in(d["suta_cap"], 0, 1000000000000)
        if wc_bp is None or fica_bp is None or fica_cap is None or futa_bp is None or futa_cap is None or suta_bp is None or suta_cap is None:
            return u.inv(tid, "bad_value")
        wsum = 0
        wsum_loaded = 0
        wsum_burden = 0
        total_hours = 0
        crew_size = 0
        for wage, fringe, hours, count in rows:
            taxable = wage * hours
            c1 = u.div_he(min(taxable, fica_cap) * fica_bp, 10000)
            c2 = u.div_he(min(taxable, futa_cap) * futa_bp, 10000)
            c3 = u.div_he(min(taxable, suta_cap) * suta_bp, 10000)
            c4 = u.div_he(taxable * wc_bp, 10000)
            hourly_burden = u.div_he(c1 + c2 + c3 + c4, hours)
            loaded = wage + fringe + hourly_burden
            weight = hours * count
            wsum += weight
            wsum_loaded += loaded * weight
            wsum_burden += hourly_burden * weight
            total_hours += weight
            crew_size += count
        return {"task_id": tid, "status": "valid",
                "composite_rate_cents": u.div_he(wsum_loaded, wsum),
                "blended_burden_cents": u.div_he(wsum_burden, wsum),
                "total_hours": total_hours, "crew_size": crew_size}

    def fn_land(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"beds", "sod_sqft", "sod_pallet_sqft", "hydroseed_sqft", "tank_sqft"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("beds", "sod_sqft", "sod_pallet_sqft", "hydroseed_sqft", "tank_sqft")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        beds = d["beds"]
        if not isinstance(beds, (list, tuple)) or len(beds) < 1 or len(beds) > 200:
            return u.inv(tid, "bad_value")
        top = 0
        mul = 0
        for row in beds:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_value")
            area = u.int_in(row[0], 1, 10000000)
            td = u.int_in(row[1], 0, 120)
            md = u.int_in(row[2], 0, 120)
            if area is None or td is None or md is None:
                return u.inv(tid, "bad_value")
            top += area * td
            mul += area * md
        sod_sqft = u.int_in(d["sod_sqft"], 0, 100000000)
        pallet = u.int_in(d["sod_pallet_sqft"], 1, 10000)
        hydro = u.int_in(d["hydroseed_sqft"], 0, 1000000000)
        tank = u.int_in(d["tank_sqft"], 1, 1000000000)
        if sod_sqft is None or pallet not in (450, 500) or hydro is None or tank is None:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid",
                "topsoil_cy": (top + 323) // 324,
                "mulch_cy": (mul + 323) // 324,
                "sod_pallets": (sod_sqft + pallet - 1) // pallet,
                "hydroseed_acres_milli": u.div_he(hydro * 1000, 43560),
                "hydroseed_batches": (hydro + tank - 1) // tank}

    RENDER_FNS = {
        "mfg-ifgc-gas-pipe-longest-len": fn_ifgc,
        "mfg-intumescent-ifrm-steel-mils": fn_ifrm,
        "mfg-ipc-dwv-dfu-slope-sizing": fn_ipc,
        "mfg-labor-burden-composite-crew": fn_labor,
        "mfg-landscape-sod-topsoil-mulch": fn_land,
    }
    return RENDER_FNS


def _init_b3():
    def render_leed(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("tickets_csv") is not None:
            raw = d.get("tickets_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("mat", "disp", "lbs"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 3:
                    return u.inv(tid, "bad_input")
                a, b, c = r
                if not isinstance(a, str) or not isinstance(b, str):
                    return u.inv(tid, "bad_input")
                m = a.strip().lower()
                p = b.strip().lower()
                if m == "mat" and p == "disp":
                    continue
                w = u.csv_int(c, 0, 100000000)
                if m not in ("concrete", "metal", "wood", "cardboard") or p not in ("recycled", "landfill") or w is None:
                    return u.inv(tid, "bad_input")
                rows.append((p, w))
            if not rows:
                return u.inv(tid, "bad_input")
        else:
            vals = d.get("tickets")
            if vals is None:
                return u.need(tid, ["tickets"])
            if not isinstance(vals, list) or len(vals) == 0 or len(vals) > 50:
                return u.inv(tid, "bad_input")
            for r in vals:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                m = r.get("mat")
                p = r.get("disp")
                w = r.get("lbs")
                if not isinstance(m, str) or not isinstance(p, str):
                    return u.inv(tid, "bad_input")
                m = m.strip().lower()
                p = p.strip().lower()
                if m not in ("concrete", "metal", "wood", "cardboard") or p not in ("recycled", "landfill"):
                    return u.inv(tid, "bad_input")
                if not isinstance(w, int) or isinstance(w, bool) or w < 0 or w > 100000000:
                    return u.inv(tid, "bad_input")
                rows.append((p, w))
        rec = 0
        land = 0
        for p, w in rows:
            if p == "recycled":
                rec += w
            else:
                land += w
        total = rec + land
        if total <= 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "recycled_lbs": rec, "landfill_lbs": land,
                "total_lbs": total, "diversion_pct": u.div_he(rec * 100, total),
                "meets_50": rec * 100 >= total * 50, "meets_75": rec * 100 >= total * 75}

    def render_lien(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("prior_c", "curr_c", "draw_date", "waivers")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        prior = d.get("prior_c")
        curr = d.get("curr_c")
        if not isinstance(prior, int) or isinstance(prior, bool) or prior < 0 or prior > 10 ** 15:
            return u.inv(tid, "bad_input")
        if not isinstance(curr, int) or isinstance(curr, bool) or curr < 0 or curr > 10 ** 15:
            return u.inv(tid, "bad_input")
        dd = u.parse_date(d.get("draw_date"))
        if dd is None:
            return u.inv(tid, "bad_input")
        ws = d.get("waivers")
        if not isinstance(ws, list) or len(ws) == 0 or len(ws) > 100:
            return u.inv(tid, "bad_input")
        total = prior + curr
        wsum = 0
        cc = 0
        uc = 0
        for w in ws:
            if not isinstance(w, dict):
                return u.inv(tid, "bad_input")
            kind = w.get("kind")
            cents = w.get("cents")
            td = u.parse_date(w.get("through"))
            if not isinstance(kind, str):
                return u.inv(tid, "bad_input")
            kind = kind.strip().lower()
            if kind not in ("conditional", "unconditional"):
                return u.inv(tid, "bad_input")
            if not isinstance(cents, int) or isinstance(cents, bool) or cents < 0 or cents > 10 ** 15:
                return u.inv(tid, "bad_input")
            if td is None or td != dd:
                return u.inv(tid, "bad_input")
            wsum += cents
            if kind == "conditional":
                cc += 1
            else:
                uc += 1
        if wsum != total:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_cents": total, "waiver_total_cents": wsum,
                "waiver_count": len(ws), "conditional_count": cc, "unconditional_count": uc, "matched": True}

    def render_stud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("len_ft", "ht_ft", "spacing_in", "gauge", "wall_type")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        L = d.get("len_ft")
        H = d.get("ht_ft")
        s = d.get("spacing_in")
        g = d.get("gauge")
        wt = d.get("wall_type")
        for x in (L, H, s, g):
            if not isinstance(x, int) or isinstance(x, bool):
                return u.inv(tid, "bad_input")
        if L < 1 or L > 1000 or H < 1 or H > 200 or s not in (16, 24) or g not in (20, 18, 16):
            return u.inv(tid, "bad_input")
        if not isinstance(wt, str):
            return u.inv(tid, "bad_input")
        wt = wt.strip().lower()
        if wt not in ("interior", "exterior"):
            return u.inv(tid, "bad_input")
        studs = (L * 12) // s + 1
        track = 2 * L
        stud_lf = studs * H
        crc_rows = (H + 3) // 4
        crc_lf = crc_rows * L
        screws = studs * H * 4 + track * 2
        boxes = (screws + 49) // 50
        return {"task_id": tid, "status": "valid", "stud_count": studs, "stud_lf": stud_lf,
                "track_lf": track, "crc_lf": crc_lf, "total_lf": stud_lf + track + crc_lf,
                "screws": screws, "screw_boxes": boxes, "exterior": wt == "exterior"}

    def render_ld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("contract_end", "completion_date", "co_days", "rain_days", "ld_cents_day")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        a = u.parse_date(d.get("contract_end"))
        b = u.parse_date(d.get("completion_date"))
        if a is None or b is None:
            return u.inv(tid, "bad_input")
        co = d.get("co_days")
        rain = d.get("rain_days")
        rate = d.get("ld_cents_day")
        for x in (co, rain, rate):
            if not isinstance(x, int) or isinstance(x, bool) or x < 0 or x > 10 ** 12:
                return u.inv(tid, "bad_input")
        over = (b - a).days
        if over < 0:
            over = 0
        exc = co + rain
        net = over - exc
        if net < 0:
            net = 0
        return {"task_id": tid, "status": "valid", "calendar_overrun_days": over,
                "excusable_days": exc, "net_overrun_days": net, "ld_cents": net * rate}

    def render_duct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("total_cfm", "room_cfm", "trunk_ft", "runout_ft", "fit_ft", "static_miwc")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        vals = [d.get(k) for k in req]
        if any(not isinstance(x, int) or isinstance(x, bool) for x in vals):
            return u.inv(tid, "bad_input")
        total, room, trunk, runout, fit, static = vals
        if total < 1 or total > 10000 or room < 1 or room > total:
            return u.inv(tid, "bad_input")
        if trunk < 1 or trunk > 10000 or runout < 1 or runout > 10000 or fit < 0 or fit > 100000:
            return u.inv(tid, "bad_input")
        if static < 1 or static > 1000000:
            return u.inv(tid, "bad_input")
        tel = trunk + runout + fit
        if tel <= 0:
            return u.inv(tid, "bad_input")
        sizes = (4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 40, 42, 44, 48)
        td = None
        rd = None
        for ds in sizes:
            if td is None and total * 65088 <= 900 * 355 * ds * ds:
                td = ds
            if rd is None and room * 65088 <= 600 * 355 * ds * ds:
                rd = ds
        if td is None or rd is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "tel_ft": tel,
                "friction_rate_miwc_per_100ft": u.div_he(static * 100, tel),
                "trunk_diameter_in": td, "runout_diameter_in": rd,
                "trunk_velocity_ok": True, "runout_velocity_ok": True}

    RENDER_FNS = {
        "mfg-leed-waste-diversion-log": render_leed,
        "mfg-lien-waiver-draw-reconcile": render_lien,
        "mfg-light-gauge-cfs-stud-qty": render_stud,
        "mfg-liquidated-damages-weather": render_ld,
        "mfg-manual-d-duct-friction-size": render_duct,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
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
