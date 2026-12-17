#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-activated-sludge-fm-srt-svi."""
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
  "mfg-activated-sludge-fm-srt-svi": "mfg-activated-sludge-fm-srt-svi",
  "mfg-agroforestry-ler-alley-shade": "mfg-agroforestry-ler-alley-shade",
  "mfg-anaerobic-digester-biogas-kw": "mfg-anaerobic-digester-biogas-kw",
  "mfg-ap42-ch7-tank-voc-loss": "mfg-ap42-ch7-tank-voc-loss",
  "mfg-aphis-840-rfid-herd-cvi-qa": "mfg-aphis-840-rfid-herd-cvi-qa",
  "mfg-apiary-varroa-mite-yard-log": "mfg-apiary-varroa-mite-yard-log",
  "mfg-aquaculture-do-sat-aerator-hp": "mfg-aquaculture-do-sat-aerator-hp",
  "mfg-biochar-pyrolysis-co2e-calc": "mfg-biochar-pyrolysis-co2e-calc",
  "mfg-biosolids-part503-class-ab": "mfg-biosolids-part503-class-ab",
  "mfg-calf-colostrum-brix-milk-mix": "mfg-calf-colostrum-brix-milk-mix",
  "mfg-cems-rata-24hr-drift-audit": "mfg-cems-rata-24hr-drift-audit",
  "mfg-center-pivot-depth-speed": "mfg-center-pivot-depth-speed",
  "mfg-chemigation-backflow-ppm-qa": "mfg-chemigation-backflow-ppm-qa",
  "mfg-chlorine-uv-ct-log-inactivate": "mfg-chlorine-uv-ct-log-inactivate",
  "mfg-christmas-tree-block-deplete": "mfg-christmas-tree-block-deplete",
  "mfg-cnmp-manure-npk-field-cap": "mfg-cnmp-manure-npk-field-cap",
  "mfg-compost-cn-moisture-recipe": "mfg-compost-cn-moisture-recipe",
  "mfg-compost-pfrp-131f-15day-qa": "mfg-compost-pfrp-131f-15day-qa",
  "mfg-cooling-tower-drift-pm10": "mfg-cooling-tower-drift-pm10",
  "mfg-cover-crop-cn-ratio-release": "mfg-cover-crop-cn-ratio-release"
}
REQ_FIELDS = {
  "mfg-activated-sludge-fm-srt-svi": [
    "basin_vol_m3",
    "mlss_mg_l",
    "was_flow_m3_d",
    "was_tss_mg_l",
    "sv30_ml_l",
    "bod_kg_d"
  ],
  "mfg-agroforestry-ler-alley-shade": [
    "y_tree_inter",
    "y_tree_sole",
    "y_crop_inter",
    "y_crop_sole",
    "tree_height_cm",
    "row_spacing_cm"
  ],
  "mfg-anaerobic-digester-biogas-kw": [
    "tank_vol_m3",
    "feed_flow_m3_d",
    "vs_pct",
    "cod_mg_l",
    "ch4_yield_l_per_kg_vs",
    "chp_kwh_per_m3_milli"
  ],
  "mfg-ap42-ch7-tank-voc-loss": [
    "tank_orientation",
    "tank_diameter_ft",
    "tank_dim_ft",
    "liquid_fill_pct",
    "rvp_psi",
    "temp_min_f",
    "temp_max_f",
    "turnovers_per_year",
    "vapor_mw"
  ],
  "mfg-aphis-840-rfid-herd-cvi-qa": [
    "scans",
    "permits"
  ],
  "mfg-apiary-varroa-mite-yard-log": [
    "bee_sample",
    "mite_count",
    "brood_frames",
    "colony_frames",
    "min_frames",
    "min_brood_frames"
  ],
  "mfg-aquaculture-do-sat-aerator-hp": [
    "temp_c",
    "salinity_ppt",
    "pond_m3",
    "fish_kg",
    "plankton_mg_l_h",
    "night_hours",
    "aerator_hp"
  ],
  "mfg-biochar-pyrolysis-co2e-calc": [
    "dry_kg",
    "yield_pct",
    "c_pct",
    "hcorg_milli",
    "ocorg_milli",
    "soil_temp_c"
  ],
  "mfg-biosolids-part503-class-ab": [
    "temp_c",
    "time_days",
    "vs_in_pct",
    "vs_out_pct",
    "metal_code",
    "metal_mg_kg",
    "dry_tons_per_ha"
  ],
  "mfg-calf-colostrum-brix-milk-mix": [
    "lot_id"
  ],
  "mfg-cems-rata-24hr-drift-audit": [
    "ref_ppm",
    "stack_ppm",
    "span_ppm",
    "zero_pre_ppm",
    "zero_post_ppm",
    "span_pre_ppm",
    "span_post_ppm",
    "part75"
  ],
  "mfg-center-pivot-depth-speed": [
    "gpm",
    "radius_ft",
    "timer_pct",
    "eff_pct",
    "corner_acres"
  ],
  "mfg-chemigation-backflow-ppm-qa": [
    "injector_gph",
    "pivot_gpm",
    "tank_ai_pct",
    "label_max_ppm",
    "last_check_date",
    "run_date",
    "max_age_days"
  ],
  "mfg-chlorine-uv-ct-log-inactivate": [
    "cl2_mg_l_x100",
    "t10_min_x10",
    "ph_x10",
    "temp_c_x10",
    "target_code"
  ],
  "mfg-christmas-tree-block-deplete": [
    "inv_5_6",
    "inv_6_7",
    "inv_7_8",
    "inv_8_9",
    "orders"
  ],
  "mfg-cnmp-manure-npk-field-cap": [
    "tons_per_acre",
    "n_lb_per_ton",
    "p2o5_lb_per_ton",
    "vol_pct",
    "avail_pct",
    "n_cap_lb",
    "p2o5_cap_lb"
  ],
  "mfg-compost-cn-moisture-recipe": [
    "green_n",
    "green_c",
    "green_h2o",
    "green_bd",
    "brown_n",
    "brown_c",
    "brown_h2o",
    "brown_bd",
    "green_share_pct"
  ],
  "mfg-compost-pfrp-131f-15day-qa": [
    "mode"
  ],
  "mfg-cooling-tower-drift-pm10": [
    "gpm",
    "tds_ppm",
    "drift_pct_bp",
    "hours_per_year"
  ],
  "mfg-cover-crop-cn-ratio-release": [
    "legume_lbs_ac",
    "legume_n_permille",
    "legume_cn",
    "grass_lbs_ac",
    "grass_n_permille",
    "grass_cn"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-activated-sludge-fm-srt-svi": [
    "basin_vol_m3",
    "bod_kg_d",
    "mlss_mg_l",
    "sv30_ml_l",
    "was_flow_m3_d",
    "was_tss_mg_l"
  ],
  "mfg-agroforestry-ler-alley-shade": [
    "row_spacing_cm",
    "tree_height_cm",
    "y_crop_inter",
    "y_crop_sole",
    "y_tree_inter",
    "y_tree_sole"
  ],
  "mfg-anaerobic-digester-biogas-kw": [
    "ch4_yield_l_per_kg_vs",
    "chp_kwh_per_m3_milli",
    "cod_mg_l",
    "feed_flow_m3_d",
    "tank_vol_m3",
    "vs_pct"
  ],
  "mfg-ap42-ch7-tank-voc-loss": [
    "liquid_fill_pct",
    "rvp_psi",
    "tank_diameter_ft",
    "tank_dim_ft",
    "tank_orientation",
    "temp_max_f",
    "temp_min_f",
    "turnovers_per_year",
    "vapor_mw"
  ],
  "mfg-aphis-840-rfid-herd-cvi-qa": [
    "permits",
    "scans",
    "scans_csv"
  ],
  "mfg-apiary-varroa-mite-yard-log": [
    "bee_sample",
    "brood_frames",
    "colony_frames",
    "min_brood_frames",
    "min_frames",
    "mite_count"
  ],
  "mfg-aquaculture-do-sat-aerator-hp": [
    "aerator_hp",
    "fish_kg",
    "night_hours",
    "plankton_mg_l_h",
    "pond_m3",
    "salinity_ppt",
    "temp_c"
  ],
  "mfg-biochar-pyrolysis-co2e-calc": [
    "c_pct",
    "dry_kg",
    "hcorg_milli",
    "ocorg_milli",
    "soil_temp_c",
    "yield_pct"
  ],
  "mfg-biosolids-part503-class-ab": [
    "dry_tons_per_ha",
    "metal_code",
    "metal_mg_kg",
    "temp_c",
    "time_days",
    "vs_in_pct",
    "vs_out_pct"
  ],
  "mfg-calf-colostrum-brix-milk-mix": [
    "batch_csv",
    "lot_id",
    "rows"
  ],
  "mfg-cems-rata-24hr-drift-audit": [
    "part75",
    "ref_ppm",
    "span_post_ppm",
    "span_ppm",
    "span_pre_ppm",
    "stack_ppm",
    "zero_post_ppm",
    "zero_pre_ppm"
  ],
  "mfg-center-pivot-depth-speed": [
    "corner_acres",
    "eff_pct",
    "gpm",
    "radius_ft",
    "timer_pct"
  ],
  "mfg-chemigation-backflow-ppm-qa": [
    "injector_gph",
    "label_max_ppm",
    "last_check_date",
    "max_age_days",
    "pivot_gpm",
    "run_date",
    "tank_ai_pct"
  ],
  "mfg-chlorine-uv-ct-log-inactivate": [
    "cl2_mg_l_x100",
    "ph_x10",
    "t10_min_x10",
    "target_code",
    "temp_c_x10"
  ],
  "mfg-christmas-tree-block-deplete": [
    "inv_5_6",
    "inv_6_7",
    "inv_7_8",
    "inv_8_9",
    "orders"
  ],
  "mfg-cnmp-manure-npk-field-cap": [
    "avail_pct",
    "n_cap_lb",
    "n_lb_per_ton",
    "p2o5_cap_lb",
    "p2o5_lb_per_ton",
    "tons_per_acre",
    "vol_pct"
  ],
  "mfg-compost-cn-moisture-recipe": [
    "brown_bd",
    "brown_c",
    "brown_h2o",
    "brown_n",
    "green_bd",
    "green_c",
    "green_h2o",
    "green_n",
    "green_share_pct"
  ],
  "mfg-compost-pfrp-131f-15day-qa": [
    "daily_log",
    "daily_log_csv",
    "mode"
  ],
  "mfg-cooling-tower-drift-pm10": [
    "drift_pct_bp",
    "gpm",
    "hours_per_year",
    "tds_ppm"
  ],
  "mfg-cover-crop-cn-ratio-release": [
    "grass_cn",
    "grass_lbs_ac",
    "grass_n_permille",
    "legume_cn",
    "legume_lbs_ac",
    "legume_n_permille"
  ]
}.items()}
CSV_MODES = {
  "mfg-aphis-840-rfid-herd-cvi-qa": [
    "scans",
    "scans_csv"
  ],
  "mfg-calf-colostrum-brix-milk-mix": [
    "rows",
    "batch_csv"
  ],
  "mfg-compost-pfrp-131f-15day-qa": [
    "daily_log",
    "daily_log_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_sludge(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("basin_vol_m3", "mlss_mg_l", "was_flow_m3_d", "was_tss_mg_l", "sv30_ml_l", "bod_kg_d")
        miss = [k for k in fields if k not in d or d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, miss)
        vals = []
        ranges = ((1, 1000000), (100, 20000), (1, 100000), (100, 50000), (1, 1000), (1, 1000000))
        for k, rg in zip(fields, ranges):
            vals.append(u.int_in(d.get(k), rg[0], rg[1]))
        if any(v is None for v in vals):
            return u.inv(tid, "bad_input")
        bv, ml, wf, wt, sv, bod = vals
        fm_out = u.div_he(1000000 * bod, bv * ml)
        srt_out = u.div_he(1000 * bv * ml, wf * wt)
        svi_out = u.div_he(1000 * sv, ml)
        return {"task_id": tid, "status": "valid", "fm_ratio_milli": fm_out, "srt_days_milli": srt_out, "svi_ml_g": svi_out, "bulking": bool(svi_out > 150)}

    def fn_check_agro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("y_tree_inter", "y_tree_sole", "y_crop_inter", "y_crop_sole", "tree_height_cm", "row_spacing_cm")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        ti = u.int_in(d.get("y_tree_inter"), 1, 1000000)
        ts = u.int_in(d.get("y_tree_sole"), 1, 1000000)
        ci = u.int_in(d.get("y_crop_inter"), 1, 1000000)
        cs = u.int_in(d.get("y_crop_sole"), 1, 1000000)
        th = u.int_in(d.get("tree_height_cm"), 1, 10000)
        rs = u.int_in(d.get("row_spacing_cm"), 1, 10000)
        if ti is None or ts is None or ci is None or cs is None or th is None or rs is None:
            return u.inv(tid, "bad_input")
        ler_out = u.div_he((ti * cs + ci * ts) * 1000, ts * cs)
        shade_out = u.div_he(th * 100, rs)
        if shade_out > 100:
            shade_out = 100
        return {"task_id": tid, "status": "valid", "ler_milli": ler_out, "ler_gt1": ler_out > 1000, "alley_shade_pct": shade_out}

    def fn_check_digester(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("tank_vol_m3", "feed_flow_m3_d", "vs_pct", "cod_mg_l", "ch4_yield_l_per_kg_vs", "chp_kwh_per_m3_milli")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        tank = u.int_in(d.get("tank_vol_m3"), 1, 1000000)
        flow = u.int_in(d.get("feed_flow_m3_d"), 1, 100000)
        vs = u.int_in(d.get("vs_pct"), 1, 100)
        cod_in = u.int_in(d.get("cod_mg_l"), 100, 100000)
        yld = u.int_in(d.get("ch4_yield_l_per_kg_vs"), 100, 1000)
        chp_in = u.int_in(d.get("chp_kwh_per_m3_milli"), 1000, 20000)
        if tank is None or flow is None or vs is None or cod_in is None or yld is None or chp_in is None:
            return u.inv(tid, "bad_input")
        vs_conc = vs * 10
        hrt_out = u.div_he(1000 * tank, flow)
        vs_day = flow * vs_conc
        olr_out = u.div_he(1000 * vs_day, tank)
        cod_out = u.div_he(flow * cod_in, 1000)
        ch4_out = vs_day * yld
        kwh_out = u.div_he(ch4_out * chp_in, 1000)
        return {"task_id": tid, "status": "valid", "hrt_days_milli": hrt_out, "olr_milli": olr_out, "olr_within_limit": olr_out <= 4000, "cod_load_kg_d": cod_out, "ch4_m3_d_milli": ch4_out, "kwh_d_milli": kwh_out}

    def fn_check_ap42(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("tank_orientation", "tank_diameter_ft", "tank_dim_ft", "liquid_fill_pct", "rvp_psi", "temp_min_f", "temp_max_f", "turnovers_per_year", "vapor_mw")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        orientation = d.get("tank_orientation")
        if not isinstance(orientation, str) or orientation not in ("vertical", "horizontal"):
            return u.inv(tid, "bad_input")
        vals = []
        specs = (("tank_diameter_ft", 1, 500), ("tank_dim_ft", 1, 500), ("liquid_fill_pct", 0, 95), ("rvp_psi", 1, 30), ("temp_min_f", -40, 180), ("temp_max_f", -40, 180), ("turnovers_per_year", 1, 10000), ("vapor_mw", 10, 200))
        for k, lo, hi in specs:
            vals.append(u.int_in(d.get(k), lo, hi))
        if any(v is None for v in vals):
            return u.inv(tid, "bad_input")
        dia, dim, fill, rvp, tmin, tmax, turn, mw = vals
        if tmax < tmin:
            return u.inv(tid, "bad_input")
        cyl_ft3 = u.div_he(11 * dia * dia * dim, 14)
        vapor_ft3 = u.div_he(cyl_ft3 * (100 - fill), 100)
        avg_t = u.div_he(tmin + tmax, 2)
        abs_r = avg_t + 460
        wv_micro = u.div_he(rvp * mw * 100000000, 1073 * abs_r)
        ke_milli = 1000 + (tmax - tmin) * 10
        stand_milli = u.div_he(365 * vapor_ft3 * wv_micro * ke_milli, 1000000)
        work_milli = u.div_he(turn * vapor_ft3 * wv_micro, 1000)
        tons_milli = u.div_he(stand_milli + work_milli, 2000)
        return {"task_id": tid, "status": "valid", "vapor_space_ft3": vapor_ft3, "standing_lb_y_milli": stand_milli, "working_lb_y_milli": work_milli, "voc_tons_y_milli": tons_milli}

    def fn_check_aphis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        csv_ok = "scans_csv" in d and d.get("scans_csv") not in (None, "")
        json_ok = "scans" in d and d.get("scans") is not None
        missing = []
        if not csv_ok and not json_ok:
            missing.append("scans")
        if "permits" not in d or d.get("permits") is None:
            missing.append("permits")
        if missing:
            return u.need(tid, missing)
        seen = set()
        duplicates = 0
        scan_count = 0
        if csv_ok:
            raw = d.get("scans_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("eid", "headcount"), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                eid_val = u.str_id(row[0], cap=40)
                hc_val = u.csv_int(row[1], 1, 999)
                if eid_val is None or hc_val is None:
                    return u.inv(tid, "bad_input")
                if len(eid_val) != 15 or not eid_val.startswith("840"):
                    return u.inv(tid, "bad_input")
                for ch in eid_val:
                    if ch not in "0123456789":
                        return u.inv(tid, "bad_input")
                scan_count += 1
                if eid_val in seen:
                    duplicates += 1
                else:
                    seen.add(eid_val)
        else:
            scans_val = d.get("scans")
            if not isinstance(scans_val, list) or len(scans_val) == 0 or len(scans_val) > 50:
                return u.inv(tid, "bad_input")
            for item in scans_val:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                eid_val = u.str_id(item.get("eid"), cap=40)
                hc_val = u.int_in(item.get("headcount"), 1, 999)
                if eid_val is None or hc_val is None:
                    return u.inv(tid, "bad_input")
                if len(eid_val) != 15 or not eid_val.startswith("840"):
                    return u.inv(tid, "bad_input")
                for ch in eid_val:
                    if ch not in "0123456789":
                        return u.inv(tid, "bad_input")
                scan_count += 1
                if eid_val in seen:
                    duplicates += 1
                else:
                    seen.add(eid_val)
        permits_val = d.get("permits")
        if not isinstance(permits_val, list) or len(permits_val) == 0 or len(permits_val) > 50:
            return u.inv(tid, "bad_input")
        permit_eids = set()
        min_days = None
        for item in permits_val:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            eid_val = u.str_id(item.get("eid"), cap=40)
            issue_val = u.parse_date(item.get("issue"))
            expiry_val = u.parse_date(item.get("expiry"))
            if eid_val is None or issue_val is None or expiry_val is None:
                return u.inv(tid, "bad_input")
            if len(eid_val) != 15 or not eid_val.startswith("840"):
                return u.inv(tid, "bad_input")
            for ch in eid_val:
                if ch not in "0123456789":
                    return u.inv(tid, "bad_input")
            if issue_val >= expiry_val:
                return u.inv(tid, "bad_input")
            permit_eids.add(eid_val)
            days_val = (expiry_val - issue_val).days
            if min_days is None or days_val < min_days:
                min_days = days_val
        orphans = 0
        for eid_val in permit_eids:
            if eid_val not in seen:
                orphans += 1
        return {"task_id": tid, "status": "valid", "scan_count": scan_count, "permit_count": len(permits_val), "duplicate_count": duplicates, "orphan_count": orphans, "min_cvi_valid_days": min_days, "trace_ok": duplicates == 0 and orphans == 0 and min_days is not None and min_days >= 1}

    CHECK_FNS = {
        "mfg-activated-sludge-fm-srt-svi": fn_check_sludge,
        "mfg-agroforestry-ler-alley-shade": fn_check_agro,
        "mfg-anaerobic-digester-biogas-kw": fn_check_digester,
        "mfg-ap42-ch7-tank-voc-loss": fn_check_ap42,
        "mfg-aphis-840-rfid-herd-cvi-qa": fn_check_aphis,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_varroa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("bee_sample", "mite_count", "brood_frames", "colony_frames", "min_frames", "min_brood_frames")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        bee = u.int_in(d.get("bee_sample"), 100, 1000)
        mites = u.int_in(d.get("mite_count"), 0, 1000)
        brood = u.int_in(d.get("brood_frames"), 0, 40)
        colony = u.int_in(d.get("colony_frames"), 0, 60)
        minf = u.int_in(d.get("min_frames"), 1, 60)
        minb = u.int_in(d.get("min_brood_frames"), 0, 40)
        if None in (bee, mites, brood, colony, minf, minb) or mites > bee:
            return u.inv(tid, "bad_input")
        rate = u.div_he(mites * 100, bee)
        brood_ok = brood >= minb
        return {"task_id": tid, "status": "valid", "mites_per_100": rate, "flag_2pct": mites * 100 >= 2 * bee, "flag_3pct": mites * 100 >= 3 * bee, "brood_ok": brood_ok, "pollination_ok": colony >= minf and brood_ok}

    def fn_check_aquaculture(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("temp_c", "salinity_ppt", "pond_m3", "fish_kg", "plankton_mg_l_h", "night_hours", "aerator_hp")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        temp = u.int_in(d.get("temp_c"), 0, 45)
        sal = u.int_in(d.get("salinity_ppt"), 0, 45)
        vol = u.int_in(d.get("pond_m3"), 1, 100000)
        fish = u.int_in(d.get("fish_kg"), 0, 1000000)
        plank = u.int_in(d.get("plankton_mg_l_h"), 0, 1000)
        hours = u.int_in(d.get("night_hours"), 1, 24)
        power = u.int_in(d.get("aerator_hp"), 1, 10000)
        if None in (temp, sal, vol, fish, plank, hours, power):
            return u.inv(tid, "bad_input")
        fw = 14652000 + temp * (-410220 + temp * (7991 - 78 * temp))
        do_milli = u.div_he(fw * (1000 - 9 * sal), 1000000)
        load = fish * 300 + vol * 1000 * plank
        demand_g = u.div_he(load * hours, 1000)
        req_hp = (load + 1491999) // 1492000
        return {"task_id": tid, "status": "valid", "do_sat_mg_l_milli": do_milli, "demand_g": demand_g, "required_hp": req_hp, "aerator_ok": power >= req_hp}

    def fn_check_biochar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dry_kg", "yield_pct", "c_pct", "hcorg_milli", "ocorg_milli", "soil_temp_c")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        dry = u.int_in(d.get("dry_kg"), 1, 100000000)
        yp = u.int_in(d.get("yield_pct"), 1, 100)
        cp = u.int_in(d.get("c_pct"), 1, 100)
        hc = u.int_in(d.get("hcorg_milli"), 0, 2000)
        oc = u.int_in(d.get("ocorg_milli"), 0, 2000)
        st = u.int_in(d.get("soil_temp_c"), 0, 45)
        if None in (dry, yp, cp, hc, oc, st):
            return u.inv(tid, "bad_input")
        permanence_ok = hc < 700
        pers = 1000 - u.div_he(oc * st, 10)
        pers = max(0, min(1000, pers))
        biochar_kg = u.div_he(dry * yp, 100)
        carbon_kg = u.div_he(biochar_kg * cp, 100)
        gross_kg = u.div_he(carbon_kg * 44, 12)
        net = 0 if not permanence_ok else u.div_he(gross_kg * pers, 1000)
        return {"task_id": tid, "status": "valid", "biochar_kg": biochar_kg, "permanence_ok": permanence_ok, "persistence_permille": pers, "net_co2e_kg": net}

    def fn_check_biosolids(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("temp_c", "time_days", "vs_in_pct", "vs_out_pct", "metal_code", "metal_mg_kg", "dry_tons_per_ha")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        temp = u.int_in(d.get("temp_c"), 0, 80)
        days = u.int_in(d.get("time_days"), 1, 365)
        vsi = u.int_in(d.get("vs_in_pct"), 1, 100)
        vso = u.int_in(d.get("vs_out_pct"), 0, 100)
        metal = d.get("metal_code")
        mgkg = u.int_in(d.get("metal_mg_kg"), 0, 100000)
        tons = u.int_in(d.get("dry_tons_per_ha"), 1, 1000)
        if not isinstance(metal, str) or metal not in ("lead", "zinc", "copper"):
            return u.inv(tid, "bad_input")
        if None in (temp, days, vsi, vso, mgkg, tons) or vso > vsi:
            return u.inv(tid, "bad_input")
        limits = {"lead": (840, 300000), "zinc": (7500, 2800000), "copper": (4300, 1500000)}
        ceil, cum = limits[metal]
        vsred = u.div_he((vsi - vso) * 100, vsi)
        val = 1000000
        for _ in range(temp):
            val = u.div_he(val * 1380384, 1000000)
        req_min_x1000 = u.div_he(131700000 * 1440 * 1000000 * 1000, val)
        tt_ok = days * 1440 * 1000 >= req_min_x1000
        vs_ok = vsred >= 38
        kgha_milli = tons * mgkg
        ceil_ok = mgkg <= ceil
        cum_ok = kgha_milli <= cum
        return {"task_id": tid, "status": "valid", "required_minutes_x1000": req_min_x1000, "time_temp_ok": tt_ok, "vs_reduction_pct": vsred, "vs_ok": vs_ok, "metal_kg_ha_milli": kgha_milli, "metal_ceiling_ok": ceil_ok, "metal_cumulative_ok": cum_ok, "overall_ok": tt_ok and vs_ok and ceil_ok and cum_ok}

    def fn_check_calf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("lot_id") is None:
            return u.need(tid, ["lot_id"])
        if u.str_id(d.get("lot_id")) is None:
            return u.inv(tid, "bad_input")
        rows = d.get("rows")
        csv_raw = d.get("batch_csv")
        parsed = []
        if rows is not None:
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                b = u.int_in(r.get("brix_x10"), 0, 600)
                p = u.int_in(r.get("powder_g"), 1, 100000)
                w = u.int_in(r.get("water_g"), 1, 1000000)
                if b is None or p is None or w is None:
                    return u.inv(tid, "bad_input")
                parsed.append((b, p, w))
        elif csv_raw is not None:
            if not isinstance(csv_raw, str):
                return u.inv(tid, "bad_input")
            pr = u.parse_csv(csv_raw, ("brix_x10", "powder_g", "water_g"), max_rows=50)
            if pr is None or not isinstance(pr, list) or len(pr) == 0:
                return u.inv(tid, "bad_input")
            for r in pr:
                if not isinstance(r, (list, tuple)) or len(r) != 3:
                    return u.inv(tid, "bad_input")
                b = u.csv_int(r[0], 0, 600)
                p = u.csv_int(r[1], 1, 100000)
                w = u.csv_int(r[2], 1, 1000000)
                if b is None or p is None or w is None:
                    return u.inv(tid, "bad_input")
                parsed.append((b, p, w))
        else:
            return u.need(tid, ["batch_csv", "rows"])
        low = 0
        bad = 0
        min_bp = None
        max_bp = None
        for b, p, w in parsed:
            if b < 220:
                low += 1
            bp = u.div_he(p * 10000, p + w)
            if bp < 1250 or bp > 1500:
                bad += 1
            if min_bp is None or bp < min_bp:
                min_bp = bp
            if max_bp is None or bp > max_bp:
                max_bp = bp
        return {"task_id": tid, "status": "valid", "row_count": len(parsed), "low_brix_count": low, "solids_bad_count": bad, "mixed_solids_bp_min": min_bp, "mixed_solids_bp_max": max_bp, "colostrum_ok": low == 0, "replacer_solids_ok": bad == 0, "all_ok": low == 0 and bad == 0}

    CHECK_FNS = {
        "mfg-apiary-varroa-mite-yard-log": fn_check_varroa,
        "mfg-aquaculture-do-sat-aerator-hp": fn_check_aquaculture,
        "mfg-biochar-pyrolysis-co2e-calc": fn_check_biochar,
        "mfg-biosolids-part503-class-ab": fn_check_biosolids,
        "mfg-calf-colostrum-brix-milk-mix": fn_check_calf,
    }
    return CHECK_FNS


def _init_b2():
    def chk_cems_rata(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("ref_ppm", "stack_ppm", "span_ppm", "zero_pre_ppm", "zero_post_ppm",
                  "span_pre_ppm", "span_post_ppm", "part75")
        miss = sorted(k for k in fields if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        r_raw = d.get("ref_ppm")
        s_raw = d.get("stack_ppm")
        if not isinstance(r_raw, (list, tuple)) or not isinstance(s_raw, (list, tuple)):
            return u.inv(tid, "bad_input")
        cnt = len(r_raw)
        if cnt < 3 or len(s_raw) != cnt:
            return u.inv(tid, "bad_input")
        r_vals = []
        s_vals = []
        for i in range(cnt):
            rv = u.int_in(r_raw[i], 0, 10000000)
            sv = u.int_in(s_raw[i], 0, 10000000)
            if rv is None or sv is None:
                return u.inv(tid, "bad_input")
            r_vals.append(rv)
            s_vals.append(sv)
        span = u.int_in(d.get("span_ppm"), 1, 10000000)
        zpre = u.int_in(d.get("zero_pre_ppm"), 0, 10000000)
        zpost = u.int_in(d.get("zero_post_ppm"), 0, 10000000)
        spre = u.int_in(d.get("span_pre_ppm"), 0, 10000000)
        spost = u.int_in(d.get("span_post_ppm"), 0, 10000000)
        p75 = u.int_in(d.get("part75"), 0, 1)
        if None in (span, zpre, zpost, spre, spost, p75):
            return u.inv(tid, "bad_input")
        r_total = sum(r_vals)
        if r_total <= 0:
            return u.inv(tid, "bad_input")
        delta = [s_vals[i] - r_vals[i] for i in range(cnt)]
        dsum = sum(delta)
        dsgn = -1 if dsum < 0 else 1
        mdiff = dsgn * u.div_he(abs(dsum), cnt)
        dsumsq = sum(z * z for z in delta)
        vnum = cnt * dsumsq - dsum * dsum
        if vnum < 0:
            vnum = 0
        sdv = math.isqrt((vnum * 1000000) // (cnt * (cnt - 1))) if vnum > 0 else 0
        degrees = cnt - 1
        ttab = {1: 12706, 2: 4303, 3: 3182, 4: 2776, 5: 2571,
                6: 2447, 7: 2365, 8: 2306, 9: 2262}
        tm = ttab.get(degrees, 2228)
        nroot = math.isqrt(cnt * 1000000)
        ccm = u.div_he(tm * sdv, nroot)
        cc = u.div_he(ccm, 1000)
        ra = u.div_he((abs(mdiff) + abs(cc)) * 10000 * cnt, r_total)
        lim = 1000 if p75 == 1 else 2000
        ra_ok = 1 if ra <= lim else 0
        zd = u.div_he(abs(zpost - zpre) * 10000, span)
        sd = u.div_he(abs(spost - spre) * 10000, span)
        dok = 1 if (zd <= 50 and sd <= 250) else 0
        ok = 1 if (ra_ok == 1 and dok == 1) else 0
        return {
            "task_id": tid, "status": "valid", "mean_diff_ppm": mdiff,
            "cc_ppm": cc, "ra_pct_x100": ra, "ra_limit_bp": lim,
            "ra_ok": ra_ok, "zero_drift_bp": zd, "span_drift_bp": sd,
            "drift_ok": dok, "overall_ok": ok,
        }

    def chk_pivot_depth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("gpm", "radius_ft", "timer_pct", "eff_pct", "corner_acres")
        miss = sorted(k for k in fields if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        flow = u.int_in(d.get("gpm"), 1, 10000000)
        rad = u.int_in(d.get("radius_ft"), 1, 100000)
        tmr = u.int_in(d.get("timer_pct"), 1, 100)
        ef = u.int_in(d.get("eff_pct"), 1, 100)
        cor = u.int_in(d.get("corner_acres"), 0, 1000000)
        if None in (flow, rad, tmr, ef, cor):
            return u.inv(tid, "bad_input")
        circ = u.div_he(rad * rad * 355 * 100, 113 * 43560)
        tot = circ + cor * 100
        if tot <= 0:
            return u.inv(tid, "bad_input")
        rev = u.div_he(2 * 355 * rad * 100 * 100, 113 * 6 * tmr * 60)
        gross = u.div_he(flow * 43560 * 100 * 100 * circ, 3 * 27154 * tmr * rad * tot)
        net = u.div_he(gross * ef, 100)
        return {
            "task_id": tid, "status": "valid", "rev_hours_x100": rev,
            "circle_acres_x100": circ, "total_acres_x100": tot,
            "gross_in_x100": gross, "net_in_x100": net,
        }

    def chk_chemigation(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("injector_gph", "pivot_gpm", "tank_ai_pct", "label_max_ppm",
                  "last_check_date", "run_date", "max_age_days")
        miss = sorted(k for k in fields if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        rate = u.int_in(d.get("injector_gph"), 1, 1000000)
        pflow = u.int_in(d.get("pivot_gpm"), 1, 100000000)
        ai = u.int_in(d.get("tank_ai_pct"), 1, 100)
        cap = u.int_in(d.get("label_max_ppm"), 1, 10000000)
        age_max = u.int_in(d.get("max_age_days"), 0, 10000)
        if None in (rate, pflow, ai, cap, age_max):
            return u.inv(tid, "bad_input")
        dt_last = u.parse_date(d.get("last_check_date"))
        dt_run = u.parse_date(d.get("run_date"))
        if dt_last is None or dt_run is None or dt_last > dt_run:
            return u.inv(tid, "bad_input")
        age = dt_run.toordinal() - dt_last.toordinal()
        ppm = u.div_he(rate * ai * 10000, pflow * 60)
        ppm_ok = 1 if ppm <= cap else 0
        insp = 1 if age <= age_max else 0
        ok = 1 if (ppm_ok == 1 and insp == 1) else 0
        return {
            "task_id": tid, "status": "valid", "solution_ppm": ppm,
            "inspection_age_days": age, "ppm_ok": ppm_ok,
            "inspection_ok": insp, "overall_ok": ok,
        }

    def chk_chlorine_ct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("cl2_mg_l_x100", "t10_min_x10", "ph_x10", "temp_c_x10", "target_code")
        miss = sorted(k for k in fields if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        c = u.int_in(d.get("cl2_mg_l_x100"), 1, 5000)
        t = u.int_in(d.get("t10_min_x10"), 0, 100000)
        ph = u.int_in(d.get("ph_x10"), 40, 100)
        temp = u.int_in(d.get("temp_c_x10"), 0, 500)
        tgt = u.int_in(d.get("target_code"), 0, 1)
        if None in (c, t, ph, temp, tgt):
            return u.inv(tid, "bad_input")
        ctv = c * t
        if tgt == 0:
            if temp <= 50:
                base = 20000
            elif temp <= 100:
                base = 14000
            elif temp <= 150:
                base = 10000
            elif temp <= 200:
                base = 7000
            else:
                base = 5000
            if ph <= 65:
                mult = 10
            elif ph <= 70:
                mult = 14
            elif ph <= 75:
                mult = 20
            elif ph <= 80:
                mult = 30
            else:
                mult = 40
            need = u.div_he(base * mult, 10)
        else:
            if temp <= 50:
                need = 12000
            elif temp <= 100:
                need = 9000
            elif temp <= 150:
                need = 6000
            elif temp <= 200:
                need = 4000
            else:
                need = 3000
        ok = 1 if ctv >= need else 0
        return {
            "task_id": tid, "status": "valid", "ct_calc_x1000": ctv,
            "ct_req_x1000": need, "ct_ok": ok,
        }

    def chk_tree_deplete(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("inv_5_6", "inv_6_7", "inv_7_8", "inv_8_9", "orders")
        miss = sorted(k for k in fields if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        i0 = u.int_in(d.get("inv_5_6"), 0, 10000000)
        i1 = u.int_in(d.get("inv_6_7"), 0, 10000000)
        i2 = u.int_in(d.get("inv_7_8"), 0, 10000000)
        i3 = u.int_in(d.get("inv_8_9"), 0, 10000000)
        if None in (i0, i1, i2, i3):
            return u.inv(tid, "bad_input")
        order_list = d.get("orders")
        if not isinstance(order_list, (list, tuple)):
            return u.inv(tid, "bad_input")
        stock = [i0, i1, i2, i3]
        deficits = [0, 0, 0, 0]
        total_def = 0
        fs = -1
        fg = -1
        for row in order_list:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            h = u.int_in(row.get("h"), 5, 8)
            q = u.int_in(row.get("q"), 1, 10000000)
            s = u.int_in(row.get("s"), 0, 1000)
            g = u.int_in(row.get("g"), 0, 1000)
            if None in (h, q, s, g):
                return u.inv(tid, "bad_input")
            k = h - 5
            used = stock[k] if stock[k] < q else q
            stock[k] -= used
            gap = q - used
            if gap > 0:
                deficits[k] += gap
                total_def += gap
                if fs == -1:
                    fs = s
                    fg = g
        return {
            "task_id": tid, "status": "valid", "rem_5_6": stock[0],
            "rem_6_7": stock[1], "rem_7_8": stock[2], "rem_8_9": stock[3],
            "short_total": total_def, "short_5_6": deficits[0],
            "short_6_7": deficits[1], "short_7_8": deficits[2],
            "short_8_9": deficits[3], "short_flag": 1 if total_def > 0 else 0,
            "first_short_species": fs, "first_short_grade": fg,
        }

    CHECK_FNS = {
        "mfg-cems-rata-24hr-drift-audit": chk_cems_rata,
        "mfg-center-pivot-depth-speed": chk_pivot_depth,
        "mfg-chemigation-backflow-ppm-qa": chk_chemigation,
        "mfg-chlorine-uv-ct-log-inactivate": chk_chlorine_ct,
        "mfg-christmas-tree-block-deplete": chk_tree_deplete,
    }
    return CHECK_FNS


def _init_b3():
    def ck_manure(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("tons_per_acre", "n_lb_per_ton", "p2o5_lb_per_ton", "vol_pct", "avail_pct", "n_cap_lb", "p2o5_cap_lb")
        missing = []
        for f in req:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        out = []
        spec = (("tons_per_acre", 1, 200), ("n_lb_per_ton", 1, 100), ("p2o5_lb_per_ton", 1, 100), ("vol_pct", 0, 80), ("avail_pct", 1, 100), ("n_cap_lb", 1, 500), ("p2o5_cap_lb", 1, 500))
        for f, lo, hi in spec:
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            out.append(v)
        tons, npt, ppt, vol, avail, ncap, pcap = out
        an = u.div_he(tons * npt * (100 - vol) * avail, 10000)
        ap = u.div_he(tons * ppt * avail, 100)
        if an > ncap or ap > pcap:
            return u.inv(tid, "cap_exceeded")
        return {"task_id": tid, "status": "valid", "avail_n_lb": an, "avail_p2o5_lb": ap, "headroom_n_lb": ncap - an, "headroom_p2o5_lb": pcap - ap}

    def ck_compost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        spec = (("green_n", 5, 80), ("green_c", 100, 700), ("green_h2o", 0, 900), ("green_bd", 200, 1500), ("brown_n", 2, 50), ("brown_c", 200, 900), ("brown_h2o", 0, 900), ("brown_bd", 100, 1200), ("green_share_pct", 1, 99))
        missing = []
        for f, lo, hi in spec:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        out = []
        for f, lo, hi in spec:
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            out.append(v)
        gn, gc, gh, gbd, bn, bc, bh, bbd, share = out
        dg = share * (1000 - gh)
        db = (100 - share) * (1000 - bh)
        cnum = dg * gc + db * bc
        nnum = dg * gn + db * bn
        mnum = share * gh + (100 - share) * bh
        if nnum <= 0 or cnum < 25 * nnum or cnum > 35 * nnum or mnum < 50000 or mnum > 60000:
            return u.inv(tid, "out_of_spec")
        return {"task_id": tid, "status": "valid", "cn_ratio": u.div_he(cnum, nnum), "moisture_permille": u.div_he(mnum, 100), "green_lb_per_yd3": u.div_he(share * gbd, 100), "brown_lb_per_yd3": u.div_he((100 - share) * bbd, 100)}

    def ck_pfrp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "mode" not in d or d["mode"] is None:
            return u.need(tid, ["mode"])
        mode = d["mode"]
        if type(mode) is not str:
            return u.inv(tid, "bad_input")
        if mode != "windrow" and mode != "asp":
            return u.inv(tid, "bad_input")
        has_c = "daily_log_csv" in d and d["daily_log_csv"] is not None
        has_j = "daily_log" in d and d["daily_log"] is not None
        if not has_c and not has_j:
            return u.need(tid, ["daily_log", "daily_log_csv"])
        series = []
        if has_c:
            raw = d["daily_log_csv"]
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("temp_f", "turned"), max_rows=50)
            if not isinstance(rows, list) or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                c0 = row[0]
                c1 = row[1]
                if type(c0) is not str or type(c1) is not str:
                    return u.inv(tid, "bad_input")
                t = u.csv_int(c0, -50, 500)
                tv = u.csv_bool(c1)
                if t is None or tv is None:
                    return u.inv(tid, "bad_input")
                series.append((t, tv))
        else:
            raw = d["daily_log"]
            if not isinstance(raw, list) or len(raw) > 50:
                return u.inv(tid, "bad_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                if "temp_f" not in item or "turned" not in item:
                    return u.inv(tid, "bad_input")
                t = u.int_in(item["temp_f"], -50, 500)
                tv = item["turned"]
                if t is None or type(tv) is not bool:
                    return u.inv(tid, "bad_input")
                series.append((t, tv))
        days = 15 if mode == "windrow" else 3
        min_turns = 5 if mode == "windrow" else 0
        if len(series) < days:
            return u.inv(tid, "not_compliant")
        start = 0
        while start + days <= len(series):
            good = True
            turns = 0
            for j in range(start, start + days):
                temp, turned = series[j]
                if temp < 131:
                    good = False
                    break
                if turned:
                    turns += 1
            if good and turns >= min_turns:
                return {"task_id": tid, "status": "valid", "qualifying_days": days, "turns_in_window": turns}
            start += 1
        return u.inv(tid, "not_compliant")

    def ck_tower(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        spec = (("gpm", 10, 100000), ("tds_ppm", 100, 50000), ("drift_pct_bp", 1, 1000), ("hours_per_year", 1, 8784))
        missing = []
        for f, lo, hi in spec:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        out = []
        for f, lo, hi in spec:
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            out.append(v)
        gpm, tds, dbp, hrs = out
        dgal = u.div_he(gpm * 60 * dbp, 10000)
        lbm = u.div_he(dgal * tds * 834, 100000)
        tpy = u.div_he(lbm * hrs, 2000)
        return {"task_id": tid, "status": "valid", "drift_gal_hr": dgal, "pm_lb_per_hr_x1000": lbm, "pm_tpy_x1000": tpy, "pm10_tpy_x1000": tpy, "pm25_tpy_x1000": tpy}

    def ck_cover(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        spec = (("legume_lbs_ac", 0, 10000), ("legume_n_permille", 10, 80), ("legume_cn", 8, 25), ("grass_lbs_ac", 0, 10000), ("grass_n_permille", 5, 40), ("grass_cn", 20, 120))
        missing = []
        for f, lo, hi in spec:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        out = []
        for f, lo, hi in spec:
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            out.append(v)
        ll, ln, lc, gl, gn, gc = out
        total = ll + gl
        if total <= 0 or total > 20000:
            return u.inv(tid, "bad_input")
        wcn = u.div_he(ll * lc + gl * gc, total)
        ntot = u.div_he(ll * ln + gl * gn, 1000)
        if wcn <= 20:
            credit = u.div_he(ntot * 5, 10)
        elif wcn <= 25:
            credit = u.div_he(ntot * 3, 10)
        elif wcn <= 30:
            credit = 0
        else:
            credit = -u.div_he(total * 15, 1000)
        return {"task_id": tid, "status": "valid", "weighted_cn": wcn, "n_total_lbs": ntot, "net_n_credit_lbs": credit}

    CHECK_FNS = {
        "mfg-cnmp-manure-npk-field-cap": ck_manure,
        "mfg-compost-cn-moisture-recipe": ck_compost,
        "mfg-compost-pfrp-131f-15day-qa": ck_pfrp,
        "mfg-cooling-tower-drift-pm10": ck_tower,
        "mfg-cover-crop-cn-ratio-release": ck_cover,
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
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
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
