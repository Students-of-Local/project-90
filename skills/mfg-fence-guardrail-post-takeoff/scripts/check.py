#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-fence-guardrail-post-takeoff."""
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
    def fn_check_fence(tid, d, u):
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
        p = u.int_in(d["perimeter_ft"], 1, 100000)
        if p is None: return u.inv(tid, "bad_perimeter_ft")
        h = u.int_in(d["height_ft"], 1, 100)
        if h is None: return u.inv(tid, "bad_height_ft")
        s = u.int_in(d["spacing_in"], 12, 144)
        if s is None: return u.inv(tid, "bad_spacing_in")
        f = u.int_in(d["frost_depth_in"], 0, 240)
        if f is None: return u.inv(tid, "bad_frost_depth_in")
        hd = u.int_in(d["hole_diam_in"], 6, 48)
        if hd is None: return u.inv(tid, "bad_hole_diam_in")
        by = u.int_in(d["bag_yield_cf"], 1, 50)
        if by is None: return u.inv(tid, "bad_bag_yield_cf")
        ft = d["fence_type"]
        if not isinstance(ft, str) or ft not in ("chain_link", "wood", "ornamental"):
            return u.inv(tid, "bad_fence_type")
        ps = u.int_in(d["picket_spacing_in"], 3, 24)
        if ps is None: return u.inv(tid, "bad_picket_spacing_in")
        posts = (p * 12 + s - 1) // s + 1
        depth = f + 12
        bag_vol = 355 * hd * hd * depth
        need_num = posts * bag_vol
        need_den = 113 * 1728 * 4 * by
        bags = (need_num + need_den - 1) // need_den
        rails = p if ft == "chain_link" else 2 * p
        mesh = p * h if ft == "chain_link" else 0
        pickets = 0 if ft == "chain_link" else (p * 12 + ps - 1) // ps
        return {"task_id": tid, "status": "valid", "posts": posts, "hole_depth_in": depth,
                "bags": bags, "rails_lf": rails, "mesh_sqft": mesh, "pickets": pickets}

    def fn_check_siding(tid, d, u):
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
        area = u.int_in(d["wall_area_sqft"], 1, 100000)
        if area is None: return u.inv(tid, "bad_wall_area_sqft")
        base = u.int_in(d["base_lf"], 1, 10000)
        if base is None: return u.inv(tid, "bad_base_lf")
        height = u.int_in(d["wall_height_ft"], 1, 100)
        if height is None: return u.inv(tid, "bad_wall_height_ft")
        exp = u.int_in(d["exposure_in"], 1, 24)
        if exp is None or exp not in (5, 7):
            return u.inv(tid, "bad_exposure_in")
        bl = u.int_in(d["board_length_ft"], 1, 24)
        if bl is None: return u.inv(tid, "bad_board_length_ft")
        waste = u.int_in(d["waste_pct"], 0, 50)
        if waste is None: return u.inv(tid, "bad_waste_pct")
        ic = u.int_in(d["inside_corners"], 0, 200)
        if ic is None: return u.inv(tid, "bad_inside_corners")
        oc = u.int_in(d["outside_corners"], 0, 200)
        if oc is None: return u.inv(tid, "bad_outside_corners")
        cov = bl * 12 * exp
        total = area * 144 * (100 + waste)
        boards = (total + cov * 100 - 1) // (cov * 100)
        starters = (base + bl - 1) // bl
        corners = ic + oc
        trim = corners * height
        return {"task_id": tid, "status": "valid", "boards": boards,
                "starter_boards": starters, "corners": corners, "corner_trim_lf": trim}

    def fn_check_firestop(tid, d, u):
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
        mat = d["material"]
        if not isinstance(mat, str) or mat not in ("steel", "copper", "pvc", "cpvc", "cable"):
            return u.inv(tid, "bad_material")
        smat = d["system_material"]
        if not isinstance(smat, str) or smat not in ("steel", "copper", "pvc", "cpvc", "cable"):
            return u.inv(tid, "bad_system_material")
        pipe = u.int_in(d["pipe_diam_in"], 1, 48)
        if pipe is None: return u.inv(tid, "bad_pipe_diam_in")
        opening = u.int_in(d["opening_diam_in"], 2, 60)
        if opening is None: return u.inv(tid, "bad_opening_diam_in")
        amin = u.int_in(d["min_annular_in"], 0, 12)
        if amin is None: return u.inv(tid, "bad_min_annular_in")
        amax = u.int_in(d["max_annular_in"], 0, 12)
        if amax is None: return u.inv(tid, "bad_max_annular_in")
        if amax < amin:
            return u.inv(tid, "bad_annular_range")
        sf = u.int_in(d["system_f_rating"], 0, 240)
        if sf is None: return u.inv(tid, "bad_system_f_rating")
        st = u.int_in(d["system_t_rating"], 0, 240)
        if st is None: return u.inv(tid, "bad_system_t_rating")
        rf = u.int_in(d["required_f_rating"], 0, 240)
        if rf is None: return u.inv(tid, "bad_required_f_rating")
        rt = u.int_in(d["required_t_rating"], 0, 240)
        if rt is None: return u.inv(tid, "bad_required_t_rating")
        pen = u.int_in(d["penetrations"], 1, 500)
        if pen is None: return u.inv(tid, "bad_penetrations")
        twice = opening - pipe
        if twice <= 0:
            return u.inv(tid, "invalid_opening")
        if twice < amin * 2 or twice > amax * 2:
            return u.inv(tid, "annular_out_of_bounds")
        if mat != smat:
            return u.inv(tid, "material_mismatch")
        if sf < rf or st < rt:
            return u.inv(tid, "rating_insufficient")
        tubes = (pen * pipe + 1) // 2
        return {"task_id": tid, "status": "valid", "annular_twice_in": twice,
                "compliant": True, "tubes": tubes}

    def fn_check_fog(tid, d, u):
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
        sc = u.int_in(d["sink_compartments"], 1, 30)
        if sc is None: return u.inv(tid, "bad_sink_compartments")
        sg = u.int_in(d["sink_gpm_per_comp"], 1, 50)
        if sg is None: return u.inv(tid, "bad_sink_gpm_per_comp")
        dc = u.int_in(d["dishwasher_count"], 0, 30)
        if dc is None: return u.inv(tid, "bad_dishwasher_count")
        dg = u.int_in(d["dishwasher_gpm"], 0, 50)
        if dg is None: return u.inv(tid, "bad_dishwasher_gpm")
        ret = u.int_in(d["retention_min"], 1, 240)
        if ret is None: return u.inv(tid, "bad_retention_min")
        mincap = u.int_in(d["min_capacity_gal"], 0, 100000)
        if mincap is None: return u.inv(tid, "bad_min_capacity_gal")
        gpm = sc * sg + dc * dg
        cap = gpm * ret
        if cap < mincap:
            cap = mincap
        return {"task_id": tid, "status": "valid", "total_gpm": gpm, "capacity_gal": cap}

    def fn_check_g703(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("scheduled_value", "installed_value", "stored_value", "bill_of_sale", "coi_valid")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unexpected_field")
        sched = u.int_in(d["scheduled_value"], 1, 1000000000)
        if sched is None: return u.inv(tid, "bad_scheduled_value")
        inst = u.int_in(d["installed_value"], 0, 1000000000)
        if inst is None: return u.inv(tid, "bad_installed_value")
        stored = u.int_in(d["stored_value"], 0, 1000000000)
        if stored is None: return u.inv(tid, "bad_stored_value")
        bos = d["bill_of_sale"]
        if not isinstance(bos, bool):
            return u.inv(tid, "bad_bill_of_sale")
        coi = d["coi_valid"]
        if not isinstance(coi, bool):
            return u.inv(tid, "bad_coi_valid")
        if not bos:
            return u.inv(tid, "missing_bill_of_sale")
        if not coi:
            return u.inv(tid, "coi_invalid")
        total = inst + stored
        if total > sched:
            return u.inv(tid, "exceeds_scheduled")
        return {"task_id": tid, "status": "valid", "total_billed": total,
                "approved_stored": stored, "remaining_value": sched - total}

    CHECK_FNS = {
        "mfg-fence-guardrail-post-takeoff": fn_check_fence,
        "mfg-fiber-cement-siding-takeoff": fn_check_siding,
        "mfg-firestop-ul-penetration-log": fn_check_firestop,
        "mfg-fog-grease-interceptor-size": fn_check_fog,
        "mfg-g703-stored-materials-tie": fn_check_g703,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_gc(tid, d, u):
        months = u.int_in(d.get("months"), 1, 120)
        weekly = u.int_in(d.get("staff_weekly_cents"), 0, 100000000)
        equip = u.int_in(d.get("equip_monthly_cents"), 0, 100000000)
        cap = u.int_in(d.get("gmp_cap_cents"), 0, 1000000000000)
        if months is None or weekly is None or equip is None or cap is None:
            return u.inv(tid, "bad_int")
        staff_month = u.div_he(weekly * 52, 12)
        total_month = staff_month + equip
        burn = total_month * months
        return {
            "task_id": tid, "status": "valid", "monthly_staff_cents": staff_month,
            "monthly_total_cents": total_month, "burn_cents": burn,
            "over_cap_cents": max(0, burn - cap), "within_cap": burn <= cap,
        }

    def fn_check_geo(tid, d, u):
        cap_tons = u.int_in(d.get("capacity_tons"), 1, 500)
        soil_k = u.int_in(d.get("soil_k_hundredths"), 50, 500)
        low_temp = u.int_in(d.get("min_temp_c"), -60, -1)
        n_circ = u.int_in(d.get("circuits"), 1, 64)
        if cap_tons is None or soil_k is None or low_temp is None or n_circ is None:
            return u.inv(tid, "bad_int")
        total_lf = u.div_he(cap_tons * 60000, soil_k)
        lf_per = u.div_he(total_lf, cap_tons)
        pct = 50
        if low_temp >= -40:
            pct = 40
        if low_temp >= -25:
            pct = 30
        if low_temp >= -10:
            pct = 20
        head = u.div_he(cap_tons * 3000, n_circ)
        return {
            "task_id": tid, "status": "valid", "bore_lf": total_lf,
            "lf_per_ton": lf_per, "glycol_pct": pct, "head_loss_ft": head,
        }

    def fn_check_rail(tid, d, u):
        guard = u.int_in(d.get("guard_height_tenths"), 300, 800)
        gap = u.int_in(d.get("gap_tenths"), 10, 200)
        dia = u.int_in(d.get("handrail_dia_tenths"), 10, 30)
        ext = u.int_in(d.get("extension_in"), 0, 30)
        if guard is None or gap is None or dia is None or ext is None:
            return u.inv(tid, "bad_int")
        ok_h = guard >= 420
        ok_g = gap < 40
        ok_d = dia >= 12 and dia <= 20
        ok_e = ext >= 12
        return {
            "task_id": tid, "status": "valid", "height_ok": ok_h,
            "gap_ok": ok_g, "grip_ok": ok_d, "extension_ok": ok_e,
            "passes": ok_h and ok_g and ok_d and ok_e,
        }

    def fn_check_helical(tid, d, u):
        kt = u.int_in(d.get("kt"), 1, 100)
        req = u.int_in(d.get("required_lb"), 1, 500000)
        sf = u.int_in(d.get("sf_tenths"), 10, 30)
        min_depth = u.int_in(d.get("min_embed_ft"), 1, 100)
        if kt is None or req is None or sf is None or min_depth is None:
            return u.inv(tid, "bad_int")
        raw = d.get("torque_csv") if "torque_csv" in d else d.get("log_csv")
        grid = u.parse_csv(raw, ("depth_ft", "torque_ftlb"), max_rows=50)
        if grid is None:
            return u.inv(tid, "bad_csv")
        if len(grid) < 3:
            return u.inv(tid, "short_log")
        ds = []
        ts = []
        for row in grid:
            dv = u.csv_int(row[0], 1, 200)
            tv = u.csv_int(row[1], 0, 1000000)
            if dv is None or tv is None:
                return u.inv(tid, "bad_csv")
            ds.append(dv)
            ts.append(tv)
        prev = ds[0]
        for cur in ds[1:]:
            if cur <= prev:
                return u.inv(tid, "bad_depth")
            prev = cur
        avg3 = u.div_he(ts[-1] + ts[-2] + ts[-3], 3)
        capacity = avg3 * kt
        factored = u.div_he(req * sf, 10)
        ok_cap = capacity >= factored
        ok_emb = ds[-1] >= min_depth
        ok_ref = ts[-1] >= ts[-2]
        return {
            "task_id": tid, "status": "valid", "avg_last3_torque": avg3,
            "capacity_lb": capacity, "required_factored_lb": factored,
            "capacity_ok": ok_cap, "final_depth_ft": ds[-1],
            "embed_ok": ok_emb, "refusal_audit_ok": ok_ref,
            "passes": ok_cap and ok_emb and ok_ref,
        }

    def fn_check_duct(tid, d, u):
        width = u.int_in(d.get("width_in"), 1, 200)
        height = u.int_in(d.get("height_in"), 1, 200)
        cfm = u.int_in(d.get("airflow_cfm"), 1, 10000000)
        if width is None or height is None or cfm is None:
            return u.inv(tid, "bad_int")
        lon = width if width > height else height
        short = height if width > height else width
        over4 = lon > short * 4
        fpm = u.div_he(cfm * 144, width * height)
        top = (1300 ** 8) * ((width * height) ** 5)
        bot = (width + height) ** 2
        low, high = 0, 1
        while high ** 8 * bot <= top:
            high = high * 2
        while high - low > 1:
            test = (low + high) // 2
            if test ** 8 * bot <= top:
                low = test
            else:
                high = test
        de_mils = low
        if ((2 * low + 1) ** 8) * bot <= 256 * top:
            de_mils = low + 1
        return {
            "task_id": tid, "status": "valid", "equivalent_diameter_mils": de_mils,
            "velocity_fpm": fpm, "aspect_ratio_ok": not over4,
            "aspect_exceeds_4": over4,
        }

    CHECK_FNS = {
        "mfg-gen-conditions-burn-tieout": fn_check_gc,
        "mfg-geothermal-bore-glycol-calc": fn_check_geo,
        "mfg-guardrail-handrail-ibc-ada": fn_check_rail,
        "mfg-helical-pile-torque-log-qa": fn_check_helical,
        "mfg-huebscher-rect-round-duct": fn_check_duct,
    }
    return CHECK_FNS


def _init_b2():
    def chk_ifgc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in {"segments"}:
                return u.inv(tid, "unknown_field")
        if "segments" not in d:
            return u.need(tid, ["segments"])
        seg = d["segments"]
        if not isinstance(seg, (list, tuple)) or len(seg) == 0 or len(seg) > 200:
            return u.inv(tid, "bad_value")
        parent = {}
        length = {}
        load = {}
        for row in seg:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_value")
            a = u.int_in(row[0], 1, 100000)
            b = u.int_in(row[1], 0, 100000)
            c = u.int_in(row[2], 1, 100000)
            e = u.int_in(row[3], 0, 1000000)
            if a is None or b is None or c is None or e is None or a in parent:
                return u.inv(tid, "bad_value")
            parent[a] = b
            length[a] = c
            load[a] = e
        ids = list(parent.keys())
        for a in ids:
            b = parent[a]
            if b != 0 and (b not in parent or b == a):
                return u.inv(tid, "bad_topology")
        for a in ids:
            seen = set()
            cur = a
            while cur != 0:
                if cur not in parent or cur in seen:
                    return u.inv(tid, "bad_topology")
                seen.add(cur)
                cur = parent[cur]
        kids = {a: [] for a in ids}
        roots = []
        for a in ids:
            b = parent[a]
            if b == 0:
                roots.append(a)
            else:
                kids[b].append(a)
        topo = []
        stack = list(roots)
        while stack:
            x = stack.pop()
            topo.append(x)
            for y in kids[x]:
                stack.append(y)
        if len(topo) != len(ids):
            return u.inv(tid, "bad_topology")
        dist = {}
        for x in topo:
            b = parent[x]
            dist[x] = length[x] if b == 0 else dist[b] + length[x]
        down = {}
        for x in reversed(topo):
            tot = load[x]
            for y in kids[x]:
                tot += down[y]
            down[x] = tot
        longest = max(dist[a] for a in ids)
        max_down = max(down[a] for a in ids)
        total_cfh = sum(load.values())
        bases = {4: 60, 6: 130, 8: 240, 10: 500, 12: 760, 16: 1400, 20: 2200, 24: 3500}
        chosen = 24
        for s in [4, 6, 8, 10, 12, 16, 20, 24]:
            if bases[s] * 100 // longest >= max_down:
                chosen = s
                break
        return {"task_id": tid, "status": "valid", "longest_len_ft": longest,
                "max_downstream_cfh": max_down, "total_cfh": total_cfh, "pipe_size_eighths": chosen}

    def chk_ifrm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"members", "fire_rating", "area_sqft", "volume_solids_pct", "spray_loss_pct"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        required = ("members", "fire_rating", "area_sqft", "volume_solids_pct", "spray_loss_pct")
        missing = []
        for k in required:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        m = d["members"]
        if not isinstance(m, (list, tuple)) or len(m) < 1 or len(m) > 50:
            return u.inv(tid, "bad_value")
        pairs = []
        for row in m:
            if not isinstance(row, (list, tuple)) or len(row) != 2:
                return u.inv(tid, "bad_value")
            a = u.int_in(row[0], 1, 10000000)
            b = u.int_in(row[1], 1, 10000000)
            if a is None or b is None:
                return u.inv(tid, "bad_value")
            pairs.append((a, b))
        fr = u.int_in(d["fire_rating"], 1, 3)
        area = u.int_in(d["area_sqft"], 1, 100000000)
        vs = u.int_in(d["volume_solids_pct"], 1, 100)
        loss = u.int_in(d["spray_loss_pct"], 0, 95)
        if fr is None or area is None or vs is None or loss is None:
            return u.inv(tid, "bad_value")
        fnum = (0, 10, 16, 22)[fr]
        dfts = []
        for hp, ar in pairs:
            wd = hp * 1000 // ar
            base = 40
            for lim, val in ((500, 18), (1000, 22), (1500, 27), (2000, 33)):
                if wd <= lim:
                    base = val
                    break
            dfts.append(u.div_he(base * fnum, 10))
        max_dft = max(dfts)
        num = area * max_dft * 10000
        den = 1604 * vs * (100 - loss)
        gallons = (num + den - 1) // den
        return {"task_id": tid, "status": "valid", "max_dft_mils": max_dft,
                "total_gallons": gallons, "member_count": len(pairs)}

    def chk_ipc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in {"fixtures", "slope"}:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in ("fixtures", "slope"):
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        rows = d["fixtures"]
        slope = u.int_in(d["slope"], 1, 10)
        if slope not in (4, 8):
            return u.inv(tid, "bad_value")
        if not isinstance(rows, (list, tuple)) or len(rows) < 1 or len(rows) > 200:
            return u.inv(tid, "bad_value")
        parent = {}
        dfu = {}
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_value")
            a = u.int_in(row[0], 1, 100000)
            b = u.int_in(row[1], 0, 100000)
            c = u.int_in(row[2], 0, 1000000)
            if a is None or b is None or c is None or a in parent:
                return u.inv(tid, "bad_value")
            parent[a] = b
            dfu[a] = c
        ids = list(parent.keys())
        for a in ids:
            b = parent[a]
            if b != 0 and (b not in parent or b == a):
                return u.inv(tid, "bad_topology")
        for a in ids:
            seen = set()
            cur = a
            while cur != 0:
                if cur not in parent or cur in seen:
                    return u.inv(tid, "bad_topology")
                seen.add(cur)
                cur = parent[cur]
        kids = {a: [] for a in ids}
        roots = []
        for a in ids:
            b = parent[a]
            if b == 0:
                roots.append(a)
            else:
                kids[b].append(a)
        topo = []
        stack = list(roots)
        while stack:
            x = stack.pop()
            topo.append(x)
            for y in kids[x]:
                stack.append(y)
        if len(topo) != len(ids):
            return u.inv(tid, "bad_topology")
        down = {}
        for x in reversed(topo):
            tot = dfu[x]
            for y in kids[x]:
                tot += down[y]
            down[x] = tot
        max_down = max(down[a] for a in ids)
        total_dfu = sum(dfu.values())
        bases = {12: 8, 16: 20, 20: 36, 24: 60, 32: 120, 40: 240, 48: 400}
        factor = 100 if slope == 4 else 70
        chosen = 48
        for s in [12, 16, 20, 24, 32, 40, 48]:
            if bases[s] * factor // 100 >= max_down:
                chosen = s
                break
        return {"task_id": tid, "status": "valid", "total_dfu": total_dfu,
                "max_downstream_dfu": max_down, "pipe_size_eighths": chosen}

    def chk_labor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"crew", "wc_bp", "fica_bp", "fica_cap", "futa_bp", "futa_cap", "suta_bp", "suta_cap"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        required = ("crew", "wc_bp", "fica_bp", "fica_cap", "futa_bp", "futa_cap", "suta_bp", "suta_cap")
        missing = []
        for k in required:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        crew = d["crew"]
        if not isinstance(crew, (list, tuple)) or len(crew) < 1 or len(crew) > 100:
            return u.inv(tid, "bad_value")
        parsed = []
        for row in crew:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_value")
            w = u.int_in(row[0], 1, 10000000)
            f = u.int_in(row[1], 0, 10000000)
            h = u.int_in(row[2], 1, 8760)
            c = u.int_in(row[3], 1, 10000)
            if w is None or f is None or h is None or c is None:
                return u.inv(tid, "bad_value")
            parsed.append((w, f, h, c))
        wc_bp = u.int_in(d["wc_bp"], 0, 10000)
        fica_bp = u.int_in(d["fica_bp"], 0, 10000)
        fica_cap = u.int_in(d["fica_cap"], 0, 1000000000000)
        futa_bp = u.int_in(d["futa_bp"], 0, 10000)
        futa_cap = u.int_in(d["futa_cap"], 0, 1000000000000)
        suta_bp = u.int_in(d["suta_bp"], 0, 10000)
        suta_cap = u.int_in(d["suta_cap"], 0, 1000000000000)
        if None in (wc_bp, fica_bp, fica_cap, futa_bp, futa_cap, suta_bp, suta_cap):
            return u.inv(tid, "bad_value")
        total_weight = 0
        loaded_acc = 0
        burden_acc = 0
        total_hours = 0
        crew_size = 0
        for w, f, h, c in parsed:
            taxable = w * h
            burden_year = (u.div_he(min(taxable, fica_cap) * fica_bp, 10000)
                           + u.div_he(min(taxable, futa_cap) * futa_bp, 10000)
                           + u.div_he(min(taxable, suta_cap) * suta_bp, 10000)
                           + u.div_he(taxable * wc_bp, 10000))
            hb = u.div_he(burden_year, h)
            loaded = w + f + hb
            weight = h * c
            total_weight += weight
            loaded_acc += loaded * weight
            burden_acc += hb * weight
            total_hours += weight
            crew_size += c
        return {"task_id": tid, "status": "valid",
                "composite_rate_cents": u.div_he(loaded_acc, total_weight),
                "blended_burden_cents": u.div_he(burden_acc, total_weight),
                "total_hours": total_hours, "crew_size": crew_size}

    def chk_land(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"beds", "sod_sqft", "sod_pallet_sqft", "hydroseed_sqft", "tank_sqft"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        required = ("beds", "sod_sqft", "sod_pallet_sqft", "hydroseed_sqft", "tank_sqft")
        missing = []
        for k in required:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        beds = d["beds"]
        if not isinstance(beds, (list, tuple)) or len(beds) < 1 or len(beds) > 200:
            return u.inv(tid, "bad_value")
        top = 0
        mul = 0
        for row in beds:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_value")
            a = u.int_in(row[0], 1, 10000000)
            t = u.int_in(row[1], 0, 120)
            m = u.int_in(row[2], 0, 120)
            if a is None or t is None or m is None:
                return u.inv(tid, "bad_value")
            top += a * t
            mul += a * m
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

    CHECK_FNS = {
        "mfg-ifgc-gas-pipe-longest-len": chk_ifgc,
        "mfg-intumescent-ifrm-steel-mils": chk_ifrm,
        "mfg-ipc-dwv-dfu-slope-sizing": chk_ipc,
        "mfg-labor-burden-composite-crew": chk_labor,
        "mfg-landscape-sod-topsoil-mulch": chk_land,
    }
    return CHECK_FNS


def _init_b3():
    def check_leed(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        rec = 0
        land = 0
        count = 0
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
                if p == "recycled":
                    rec += w
                else:
                    land += w
                count += 1
            if count == 0:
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
                if p == "recycled":
                    rec += w
                else:
                    land += w
                count += 1
        total = rec + land
        if total <= 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "recycled_lbs": rec, "landfill_lbs": land,
                "total_lbs": total, "diversion_pct": u.div_he(rec * 100, total),
                "meets_50": rec * 100 >= total * 50, "meets_75": rec * 100 >= total * 75}

    def check_lien(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("prior_c", "curr_c", "draw_date", "waivers")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        a = d.get("prior_c")
        b = d.get("curr_c")
        if not isinstance(a, int) or isinstance(a, bool) or a < 0 or a > 10 ** 15:
            return u.inv(tid, "bad_input")
        if not isinstance(b, int) or isinstance(b, bool) or b < 0 or b > 10 ** 15:
            return u.inv(tid, "bad_input")
        dd = u.parse_date(d.get("draw_date"))
        if dd is None:
            return u.inv(tid, "bad_input")
        ws = d.get("waivers")
        if not isinstance(ws, list) or len(ws) == 0 or len(ws) > 100:
            return u.inv(tid, "bad_input")
        wsum = 0
        cond = 0
        uncond = 0
        for w in ws:
            if not isinstance(w, dict):
                return u.inv(tid, "bad_input")
            k = w.get("kind")
            c = w.get("cents")
            t = u.parse_date(w.get("through"))
            if not isinstance(k, str) or not isinstance(c, int) or isinstance(c, bool) or c < 0 or c > 10 ** 15:
                return u.inv(tid, "bad_input")
            k = k.strip().lower()
            if k == "conditional":
                cond += 1
            elif k == "unconditional":
                uncond += 1
            else:
                return u.inv(tid, "bad_input")
            if t is None or t != dd:
                return u.inv(tid, "bad_input")
            wsum += c
        total = a + b
        if wsum != total:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_cents": total, "waiver_total_cents": wsum,
                "waiver_count": len(ws), "conditional_count": cond, "unconditional_count": uncond, "matched": True}

    def check_stud(tid, d, u):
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
        if not isinstance(L, int) or isinstance(L, bool) or L < 1 or L > 1000:
            return u.inv(tid, "bad_input")
        if not isinstance(H, int) or isinstance(H, bool) or H < 1 or H > 200:
            return u.inv(tid, "bad_input")
        if not isinstance(s, int) or isinstance(s, bool) or s not in (16, 24):
            return u.inv(tid, "bad_input")
        if not isinstance(g, int) or isinstance(g, bool) or g not in (20, 18, 16):
            return u.inv(tid, "bad_input")
        if not isinstance(wt, str):
            return u.inv(tid, "bad_input")
        wt = wt.strip().lower()
        if wt not in ("interior", "exterior"):
            return u.inv(tid, "bad_input")
        studs = (12 * L) // s + 1
        track = L * 2
        stud_lf = H * studs
        crc_lf = ((H + 3) // 4) * L
        screws = 4 * studs * H + 2 * track
        return {"task_id": tid, "status": "valid", "stud_count": studs, "stud_lf": stud_lf,
                "track_lf": track, "crc_lf": crc_lf, "total_lf": studs * H + track + crc_lf,
                "screws": screws, "screw_boxes": (screws + 49) // 50, "exterior": wt == "exterior"}

    def check_ld(tid, d, u):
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
        if not isinstance(co, int) or isinstance(co, bool) or co < 0 or co > 10 ** 12:
            return u.inv(tid, "bad_input")
        if not isinstance(rain, int) or isinstance(rain, bool) or rain < 0 or rain > 10 ** 12:
            return u.inv(tid, "bad_input")
        if not isinstance(rate, int) or isinstance(rate, bool) or rate < 0 or rate > 10 ** 12:
            return u.inv(tid, "bad_input")
        over = max(0, (b - a).days)
        exc = co + rain
        net = max(0, over - exc)
        return {"task_id": tid, "status": "valid", "calendar_overrun_days": over,
                "excusable_days": exc, "net_overrun_days": net, "ld_cents": net * rate}

    def check_duct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("total_cfm", "room_cfm", "trunk_ft", "runout_ft", "fit_ft", "static_miwc")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        out = []
        for k in req:
            v = d.get(k)
            if not isinstance(v, int) or isinstance(v, bool):
                return u.inv(tid, "bad_input")
            out.append(v)
        total, room, trunk, runout, fit, static = out
        if total < 1 or total > 10000 or room < 1 or room > total:
            return u.inv(tid, "bad_input")
        if not (1 <= trunk <= 10000) or not (1 <= runout <= 10000) or not (0 <= fit <= 100000):
            return u.inv(tid, "bad_input")
        if not (1 <= static <= 1000000):
            return u.inv(tid, "bad_input")
        tel = trunk + runout + fit
        if tel <= 0:
            return u.inv(tid, "bad_input")
        sizes = (4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 40, 42, 44, 48)
        td = next((ds for ds in sizes if total * 65088 <= 900 * 355 * ds * ds), None)
        rd = next((ds for ds in sizes if room * 65088 <= 600 * 355 * ds * ds), None)
        if td is None or rd is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "tel_ft": tel,
                "friction_rate_miwc_per_100ft": u.div_he(static * 100, tel),
                "trunk_diameter_in": td, "runout_diameter_in": rd,
                "trunk_velocity_ok": True, "runout_velocity_ok": True}

    CHECK_FNS = {
        "mfg-leed-waste-diversion-log": check_leed,
        "mfg-lien-waiver-draw-reconcile": check_lien,
        "mfg-light-gauge-cfs-stud-qty": check_stud,
        "mfg-liquidated-damages-weather": check_ld,
        "mfg-manual-d-duct-friction-size": check_duct,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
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
