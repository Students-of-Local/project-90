#!/usr/bin/env python3
"""Deterministic renderer for mfg-activated-sludge-fm-srt-svi."""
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
    def fn_render_sludge(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("basin_vol_m3", "mlss_mg_l", "was_flow_m3_d", "was_tss_mg_l", "sv30_ml_l", "bod_kg_d")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        bv = u.int_in(d.get("basin_vol_m3"), 1, 1000000)
        ml = u.int_in(d.get("mlss_mg_l"), 100, 20000)
        wf = u.int_in(d.get("was_flow_m3_d"), 1, 100000)
        wt = u.int_in(d.get("was_tss_mg_l"), 100, 50000)
        sv = u.int_in(d.get("sv30_ml_l"), 1, 1000)
        bod = u.int_in(d.get("bod_kg_d"), 1, 1000000)
        if bv is None or ml is None or wf is None or wt is None or sv is None or bod is None:
            return u.inv(tid, "bad_input")
        fm = u.div_he(bod * 1000000, bv * ml)
        srt = u.div_he(bv * ml * 1000, wf * wt)
        svi = u.div_he(sv * 1000, ml)
        return {"task_id": tid, "status": "valid", "fm_ratio_milli": fm, "srt_days_milli": srt, "svi_ml_g": svi, "bulking": svi > 150}

    def fn_render_agro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("y_tree_inter", "y_tree_sole", "y_crop_inter", "y_crop_sole", "tree_height_cm", "row_spacing_cm")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        a = u.int_in(d.get("y_tree_inter"), 1, 1000000)
        b = u.int_in(d.get("y_tree_sole"), 1, 1000000)
        c = u.int_in(d.get("y_crop_inter"), 1, 1000000)
        e = u.int_in(d.get("y_crop_sole"), 1, 1000000)
        h = u.int_in(d.get("tree_height_cm"), 1, 10000)
        s = u.int_in(d.get("row_spacing_cm"), 1, 10000)
        if a is None or b is None or c is None or e is None or h is None or s is None:
            return u.inv(tid, "bad_input")
        ler = u.div_he((a * e + c * b) * 1000, b * e)
        shade = u.div_he(h * 100, s)
        if shade > 100:
            shade = 100
        return {"task_id": tid, "status": "valid", "ler_milli": ler, "ler_gt1": ler > 1000, "alley_shade_pct": shade}

    def fn_render_digester(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("tank_vol_m3", "feed_flow_m3_d", "vs_pct", "cod_mg_l", "ch4_yield_l_per_kg_vs", "chp_kwh_per_m3_milli")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        tv = u.int_in(d.get("tank_vol_m3"), 1, 1000000)
        ff = u.int_in(d.get("feed_flow_m3_d"), 1, 100000)
        vp = u.int_in(d.get("vs_pct"), 1, 100)
        cod = u.int_in(d.get("cod_mg_l"), 100, 100000)
        yl = u.int_in(d.get("ch4_yield_l_per_kg_vs"), 100, 1000)
        chp = u.int_in(d.get("chp_kwh_per_m3_milli"), 1000, 20000)
        if tv is None or ff is None or vp is None or cod is None or yl is None or chp is None:
            return u.inv(tid, "bad_input")
        vs_kg_m3 = vp * 10
        hrt = u.div_he(tv * 1000, ff)
        load = ff * vs_kg_m3
        olr = u.div_he(load * 1000, tv)
        cod_load = u.div_he(ff * cod, 1000)
        ch4 = load * yl
        kwh = u.div_he(ch4 * chp, 1000)
        return {"task_id": tid, "status": "valid", "hrt_days_milli": hrt, "olr_milli": olr, "olr_within_limit": olr <= 4000, "cod_load_kg_d": cod_load, "ch4_m3_d_milli": ch4, "kwh_d_milli": kwh}

    def fn_render_ap42(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("tank_orientation", "tank_diameter_ft", "tank_dim_ft", "liquid_fill_pct", "rvp_psi", "temp_min_f", "temp_max_f", "turnovers_per_year", "vapor_mw")
        missing = []
        for k in req:
            if k not in d or d.get(k) is None or d.get(k) == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        ori = d.get("tank_orientation")
        if not isinstance(ori, str) or ori not in ("vertical", "horizontal"):
            return u.inv(tid, "bad_input")
        dia = u.int_in(d.get("tank_diameter_ft"), 1, 500)
        dim = u.int_in(d.get("tank_dim_ft"), 1, 500)
        fill = u.int_in(d.get("liquid_fill_pct"), 0, 95)
        rvp = u.int_in(d.get("rvp_psi"), 1, 30)
        tmin = u.int_in(d.get("temp_min_f"), -40, 180)
        tmax = u.int_in(d.get("temp_max_f"), -40, 180)
        turn = u.int_in(d.get("turnovers_per_year"), 1, 10000)
        mw = u.int_in(d.get("vapor_mw"), 10, 200)
        if dia is None or dim is None or fill is None or rvp is None or tmin is None or tmax is None or turn is None or mw is None:
            return u.inv(tid, "bad_input")
        if tmax < tmin:
            return u.inv(tid, "bad_input")
        cyl = u.div_he(11 * dia * dia * dim, 14)
        vap = u.div_he(cyl * (100 - fill), 100)
        tavg = u.div_he(tmin + tmax, 2)
        tabs = tavg + 460
        wv = u.div_he(rvp * mw * 100000000, 1073 * tabs)
        ke = 1000 + (tmax - tmin) * 10
        standing = u.div_he(365 * vap * wv * ke, 1000000)
        working = u.div_he(turn * vap * wv, 1000)
        tons = u.div_he(standing + working, 2000)
        return {"task_id": tid, "status": "valid", "vapor_space_ft3": vap, "standing_lb_y_milli": standing, "working_lb_y_milli": working, "voc_tons_y_milli": tons}

    def fn_render_aphis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        has_csv = "scans_csv" in d and d.get("scans_csv") not in (None, "")
        has_json = "scans" in d and d.get("scans") is not None
        missing = []
        if not has_csv and not has_json:
            missing.append("scans")
        if "permits" not in d or d.get("permits") is None:
            missing.append("permits")
        if missing:
            return u.need(tid, missing)
        seen = set()
        duplicates = 0
        scan_count = 0
        if has_csv:
            raw = d.get("scans_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("eid", "headcount"), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                eid = u.str_id(row[0], cap=40)
                hc = u.csv_int(row[1], 1, 999)
                if eid is None or hc is None:
                    return u.inv(tid, "bad_input")
                if len(eid) != 15 or not eid.startswith("840") or any(ch not in "0123456789" for ch in eid):
                    return u.inv(tid, "bad_input")
                scan_count += 1
                if eid in seen:
                    duplicates += 1
                else:
                    seen.add(eid)
        else:
            scans = d.get("scans")
            if not isinstance(scans, list) or len(scans) == 0 or len(scans) > 50:
                return u.inv(tid, "bad_input")
            for item in scans:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                eid = u.str_id(item.get("eid"), cap=40)
                hc = u.int_in(item.get("headcount"), 1, 999)
                if eid is None or hc is None:
                    return u.inv(tid, "bad_input")
                if len(eid) != 15 or not eid.startswith("840") or any(ch not in "0123456789" for ch in eid):
                    return u.inv(tid, "bad_input")
                scan_count += 1
                if eid in seen:
                    duplicates += 1
                else:
                    seen.add(eid)
        permits = d.get("permits")
        if not isinstance(permits, list) or len(permits) == 0 or len(permits) > 50:
            return u.inv(tid, "bad_input")
        permit_eids = set()
        min_days = None
        for item in permits:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            eid = u.str_id(item.get("eid"), cap=40)
            issue = u.parse_date(item.get("issue"))
            expiry = u.parse_date(item.get("expiry"))
            if eid is None or issue is None or expiry is None:
                return u.inv(tid, "bad_input")
            if len(eid) != 15 or not eid.startswith("840") or any(ch not in "0123456789" for ch in eid):
                return u.inv(tid, "bad_input")
            if issue >= expiry:
                return u.inv(tid, "bad_input")
            permit_eids.add(eid)
            days = (expiry - issue).days
            if min_days is None or days < min_days:
                min_days = days
        orphans = 0
        for eid in permit_eids:
            if eid not in seen:
                orphans += 1
        return {"task_id": tid, "status": "valid", "scan_count": scan_count, "permit_count": len(permits), "duplicate_count": duplicates, "orphan_count": orphans, "min_cvi_valid_days": min_days, "trace_ok": duplicates == 0 and orphans == 0 and min_days is not None and min_days >= 1}

    RENDER_FNS = {
        "mfg-activated-sludge-fm-srt-svi": fn_render_sludge,
        "mfg-agroforestry-ler-alley-shade": fn_render_agro,
        "mfg-anaerobic-digester-biogas-kw": fn_render_digester,
        "mfg-ap42-ch7-tank-voc-loss": fn_render_ap42,
        "mfg-aphis-840-rfid-herd-cvi-qa": fn_render_aphis,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_varroa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("bee_sample", "mite_count", "brood_frames", "colony_frames", "min_frames", "min_brood_frames")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        bs = u.int_in(d.get("bee_sample"), 100, 1000)
        mc = u.int_in(d.get("mite_count"), 0, 1000)
        bf = u.int_in(d.get("brood_frames"), 0, 40)
        cf = u.int_in(d.get("colony_frames"), 0, 60)
        mf = u.int_in(d.get("min_frames"), 1, 60)
        mb = u.int_in(d.get("min_brood_frames"), 0, 40)
        if bs is None or mc is None or bf is None or cf is None or mf is None or mb is None or mc > bs:
            return u.inv(tid, "bad_input")
        per100 = u.div_he(mc * 100, bs)
        return {"task_id": tid, "status": "valid", "mites_per_100": per100, "flag_2pct": mc * 100 >= 2 * bs, "flag_3pct": mc * 100 >= 3 * bs, "brood_ok": bf >= mb, "pollination_ok": cf >= mf and bf >= mb}

    def fn_render_aquaculture(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("temp_c", "salinity_ppt", "pond_m3", "fish_kg", "plankton_mg_l_h", "night_hours", "aerator_hp")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        t = u.int_in(d.get("temp_c"), 0, 45)
        s = u.int_in(d.get("salinity_ppt"), 0, 45)
        v = u.int_in(d.get("pond_m3"), 1, 100000)
        fk = u.int_in(d.get("fish_kg"), 0, 1000000)
        pl = u.int_in(d.get("plankton_mg_l_h"), 0, 1000)
        nh = u.int_in(d.get("night_hours"), 1, 24)
        hp = u.int_in(d.get("aerator_hp"), 1, 10000)
        if None in (t, s, v, fk, pl, nh, hp):
            return u.inv(tid, "bad_input")
        fw = 14652000 - 410220 * t + 7991 * t * t - 78 * t * t * t
        do_milli = u.div_he(fw * (1000 - 9 * s), 1000000)
        total_mg_h = fk * 300 + v * 1000 * pl
        demand_g = u.div_he(total_mg_h * nh, 1000)
        req_hp = (total_mg_h + 1491999) // 1492000
        return {"task_id": tid, "status": "valid", "do_sat_mg_l_milli": do_milli, "demand_g": demand_g, "required_hp": req_hp, "aerator_ok": hp >= req_hp}

    def fn_render_biochar(tid, d, u):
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
        ok = hc < 700
        pers = 1000 - u.div_he(oc * st, 10)
        if pers < 0:
            pers = 0
        if pers > 1000:
            pers = 1000
        bio = u.div_he(dry * yp, 100)
        carbon = u.div_he(bio * cp, 100)
        gross = u.div_he(carbon * 44, 12)
        net = u.div_he(gross * pers, 1000) if ok else 0
        return {"task_id": tid, "status": "valid", "biochar_kg": bio, "permanence_ok": ok, "persistence_permille": pers, "net_co2e_kg": net}

    def fn_render_biosolids(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("temp_c", "time_days", "vs_in_pct", "vs_out_pct", "metal_code", "metal_mg_kg", "dry_tons_per_ha")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        t = u.int_in(d.get("temp_c"), 0, 80)
        td = u.int_in(d.get("time_days"), 1, 365)
        vi = u.int_in(d.get("vs_in_pct"), 1, 100)
        vo = u.int_in(d.get("vs_out_pct"), 0, 100)
        mc = d.get("metal_code")
        mm = u.int_in(d.get("metal_mg_kg"), 0, 100000)
        dt = u.int_in(d.get("dry_tons_per_ha"), 1, 1000)
        if not isinstance(mc, str) or mc not in ("lead", "zinc", "copper"):
            return u.inv(tid, "bad_input")
        if None in (t, td, vi, vo, mm, dt) or vo > vi:
            return u.inv(tid, "bad_input")
        if mc == "lead":
            ceil = 840
            cum = 300000
        elif mc == "zinc":
            ceil = 7500
            cum = 2800000
        else:
            ceil = 4300
            cum = 1500000
        vsred = u.div_he((vi - vo) * 100, vi)
        val = 1000000
        i = 0
        while i < t:
            val = u.div_he(val * 1380384, 1000000)
            i += 1
        req_min_x1000 = u.div_he(131700000 * 1440 * 1000000 * 1000, val)
        tt_ok = td * 1440 * 1000 >= req_min_x1000
        vs_ok = vsred >= 38
        kgha_milli = dt * mm
        ceil_ok = mm <= ceil
        cum_ok = kgha_milli <= cum
        return {"task_id": tid, "status": "valid", "required_minutes_x1000": req_min_x1000, "time_temp_ok": tt_ok, "vs_reduction_pct": vsred, "vs_ok": vs_ok, "metal_kg_ha_milli": kgha_milli, "metal_ceiling_ok": ceil_ok, "metal_cumulative_ok": cum_ok, "overall_ok": tt_ok and vs_ok and ceil_ok and cum_ok}

    def fn_render_calf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("lot_id") is None:
            return u.need(tid, ["lot_id"])
        if u.str_id(d.get("lot_id")) is None:
            return u.inv(tid, "bad_input")
        rows = d.get("rows")
        csv_raw = d.get("batch_csv")
        if rows is not None:
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "bad_input")
            parsed = []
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
            parsed = []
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

    RENDER_FNS = {
        "mfg-apiary-varroa-mite-yard-log": fn_render_varroa,
        "mfg-aquaculture-do-sat-aerator-hp": fn_render_aquaculture,
        "mfg-biochar-pyrolysis-co2e-calc": fn_render_biochar,
        "mfg-biosolids-part503-class-ab": fn_render_biosolids,
        "mfg-calf-colostrum-brix-milk-mix": fn_render_calf,
    }
    return RENDER_FNS


def _init_b2():
    def fn_cems_rata(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("ref_ppm", "stack_ppm", "span_ppm", "zero_pre_ppm", "zero_post_ppm",
               "span_pre_ppm", "span_post_ppm", "part75")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        ref = d.get("ref_ppm")
        stk = d.get("stack_ppm")
        if not isinstance(ref, (list, tuple)) or not isinstance(stk, (list, tuple)):
            return u.inv(tid, "bad_input")
        n = len(ref)
        if n < 3 or len(stk) != n:
            return u.inv(tid, "bad_input")
        refs = []
        for x in ref:
            v = u.int_in(x, 0, 10000000)
            if v is None:
                return u.inv(tid, "bad_input")
            refs.append(v)
        stks = []
        for x in stk:
            v = u.int_in(x, 0, 10000000)
            if v is None:
                return u.inv(tid, "bad_input")
            stks.append(v)
        span = u.int_in(d.get("span_ppm"), 1, 10000000)
        zp = u.int_in(d.get("zero_pre_ppm"), 0, 10000000)
        zq = u.int_in(d.get("zero_post_ppm"), 0, 10000000)
        sp = u.int_in(d.get("span_pre_ppm"), 0, 10000000)
        sq = u.int_in(d.get("span_post_ppm"), 0, 10000000)
        p75 = u.int_in(d.get("part75"), 0, 1)
        if span is None or zp is None or zq is None or sp is None or sq is None or p75 is None:
            return u.inv(tid, "bad_input")
        ref_sum = sum(refs)
        if ref_sum <= 0:
            return u.inv(tid, "bad_input")
        diffs = [stks[i] - refs[i] for i in range(n)]
        sum_d = sum(diffs)
        sign = -1 if sum_d < 0 else 1
        mean_diff = sign * u.div_he(abs(sum_d), n)
        sum_sq = sum(x * x for x in diffs)
        var_num = n * sum_sq - sum_d * sum_d
        if var_num < 0:
            var_num = 0
        sd_scaled = math.isqrt((var_num * 1000000) // (n * (n - 1))) if var_num > 0 else 0
        df = n - 1
        if df == 1:
            t_milli = 12706
        elif df == 2:
            t_milli = 4303
        elif df == 3:
            t_milli = 3182
        elif df == 4:
            t_milli = 2776
        elif df == 5:
            t_milli = 2571
        elif df == 6:
            t_milli = 2447
        elif df == 7:
            t_milli = 2365
        elif df == 8:
            t_milli = 2306
        elif df == 9:
            t_milli = 2262
        else:
            t_milli = 2228
        sqrt_n_scaled = math.isqrt(n * 1000000)
        cc_milli = u.div_he(t_milli * sd_scaled, sqrt_n_scaled)
        cc_ppm = u.div_he(cc_milli, 1000)
        ra_pct_x100 = u.div_he((abs(mean_diff) + abs(cc_ppm)) * 10000 * n, ref_sum)
        ra_limit_bp = 1000 if p75 == 1 else 2000
        ra_ok = 1 if ra_pct_x100 <= ra_limit_bp else 0
        zero_drift_bp = u.div_he(abs(zq - zp) * 10000, span)
        span_drift_bp = u.div_he(abs(sq - sp) * 10000, span)
        drift_ok = 1 if (zero_drift_bp <= 50 and span_drift_bp <= 250) else 0
        overall_ok = 1 if (ra_ok == 1 and drift_ok == 1) else 0
        return {
            "task_id": tid, "status": "valid", "mean_diff_ppm": mean_diff,
            "cc_ppm": cc_ppm, "ra_pct_x100": ra_pct_x100, "ra_limit_bp": ra_limit_bp,
            "ra_ok": ra_ok, "zero_drift_bp": zero_drift_bp,
            "span_drift_bp": span_drift_bp, "drift_ok": drift_ok,
            "overall_ok": overall_ok,
        }

    def fn_pivot_depth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("gpm", "radius_ft", "timer_pct", "eff_pct", "corner_acres")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        gpm = u.int_in(d.get("gpm"), 1, 10000000)
        radius = u.int_in(d.get("radius_ft"), 1, 100000)
        timer = u.int_in(d.get("timer_pct"), 1, 100)
        eff = u.int_in(d.get("eff_pct"), 1, 100)
        corner = u.int_in(d.get("corner_acres"), 0, 1000000)
        if gpm is None or radius is None or timer is None or eff is None or corner is None:
            return u.inv(tid, "bad_input")
        circle = u.div_he(radius * radius * 355 * 100, 113 * 43560)
        total = circle + corner * 100
        if total <= 0:
            return u.inv(tid, "bad_input")
        rev = u.div_he(2 * 355 * radius * 100 * 100, 113 * 6 * timer * 60)
        gross = u.div_he(gpm * 43560 * 100 * 100 * circle, 3 * 27154 * timer * radius * total)
        net = u.div_he(gross * eff, 100)
        return {
            "task_id": tid, "status": "valid", "rev_hours_x100": rev,
            "circle_acres_x100": circle, "total_acres_x100": total,
            "gross_in_x100": gross, "net_in_x100": net,
        }

    def fn_chemigation(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("injector_gph", "pivot_gpm", "tank_ai_pct", "label_max_ppm",
               "last_check_date", "run_date", "max_age_days")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        gph = u.int_in(d.get("injector_gph"), 1, 1000000)
        pgpm = u.int_in(d.get("pivot_gpm"), 1, 100000000)
        ai = u.int_in(d.get("tank_ai_pct"), 1, 100)
        label = u.int_in(d.get("label_max_ppm"), 1, 10000000)
        max_age = u.int_in(d.get("max_age_days"), 0, 10000)
        if gph is None or pgpm is None or ai is None or label is None or max_age is None:
            return u.inv(tid, "bad_input")
        last = u.parse_date(d.get("last_check_date"))
        run = u.parse_date(d.get("run_date"))
        if last is None or run is None or last > run:
            return u.inv(tid, "bad_input")
        age = run.toordinal() - last.toordinal()
        ppm = u.div_he(gph * ai * 10000, pgpm * 60)
        ppm_ok = 1 if ppm <= label else 0
        insp_ok = 1 if age <= max_age else 0
        overall = 1 if (ppm_ok == 1 and insp_ok == 1) else 0
        return {
            "task_id": tid, "status": "valid", "solution_ppm": ppm,
            "inspection_age_days": age, "ppm_ok": ppm_ok,
            "inspection_ok": insp_ok, "overall_ok": overall,
        }

    def fn_chlorine_ct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cl2_mg_l_x100", "t10_min_x10", "ph_x10", "temp_c_x10", "target_code")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        cl2 = u.int_in(d.get("cl2_mg_l_x100"), 1, 5000)
        t10 = u.int_in(d.get("t10_min_x10"), 0, 100000)
        ph = u.int_in(d.get("ph_x10"), 40, 100)
        temp = u.int_in(d.get("temp_c_x10"), 0, 500)
        target = u.int_in(d.get("target_code"), 0, 1)
        if cl2 is None or t10 is None or ph is None or temp is None or target is None:
            return u.inv(tid, "bad_input")
        calc = cl2 * t10
        if target == 0:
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
                ph_num = 10
            elif ph <= 70:
                ph_num = 14
            elif ph <= 75:
                ph_num = 20
            elif ph <= 80:
                ph_num = 30
            else:
                ph_num = 40
            need_ct = u.div_he(base * ph_num, 10)
        else:
            if temp <= 50:
                need_ct = 12000
            elif temp <= 100:
                need_ct = 9000
            elif temp <= 150:
                need_ct = 6000
            elif temp <= 200:
                need_ct = 4000
            else:
                need_ct = 3000
        ok = 1 if calc >= need_ct else 0
        return {
            "task_id": tid, "status": "valid", "ct_calc_x1000": calc,
            "ct_req_x1000": need_ct, "ct_ok": ok,
        }

    def fn_tree_deplete(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("inv_5_6", "inv_6_7", "inv_7_8", "inv_8_9", "orders")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        a = u.int_in(d.get("inv_5_6"), 0, 10000000)
        b = u.int_in(d.get("inv_6_7"), 0, 10000000)
        c = u.int_in(d.get("inv_7_8"), 0, 10000000)
        e = u.int_in(d.get("inv_8_9"), 0, 10000000)
        if a is None or b is None or c is None or e is None:
            return u.inv(tid, "bad_input")
        orders = d.get("orders")
        if not isinstance(orders, (list, tuple)):
            return u.inv(tid, "bad_input")
        inv = [a, b, c, e]
        short = [0, 0, 0, 0]
        total_short = 0
        first_s = -1
        first_g = -1
        for item in orders:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            h = u.int_in(item.get("h"), 5, 8)
            q = u.int_in(item.get("q"), 1, 10000000)
            s = u.int_in(item.get("s"), 0, 1000)
            g = u.int_in(item.get("g"), 0, 1000)
            if h is None or q is None or s is None or g is None:
                return u.inv(tid, "bad_input")
            idx = h - 5
            take = inv[idx] if inv[idx] < q else q
            inv[idx] -= take
            lack = q - take
            if lack > 0:
                short[idx] += lack
                total_short += lack
                if first_s == -1:
                    first_s = s
                    first_g = g
        return {
            "task_id": tid, "status": "valid", "rem_5_6": inv[0],
            "rem_6_7": inv[1], "rem_7_8": inv[2], "rem_8_9": inv[3],
            "short_total": total_short, "short_5_6": short[0],
            "short_6_7": short[1], "short_7_8": short[2], "short_8_9": short[3],
            "short_flag": 1 if total_short > 0 else 0,
            "first_short_species": first_s, "first_short_grade": first_g,
        }

    RENDER_FNS = {
        "mfg-cems-rata-24hr-drift-audit": fn_cems_rata,
        "mfg-center-pivot-depth-speed": fn_pivot_depth,
        "mfg-chemigation-backflow-ppm-qa": fn_chemigation,
        "mfg-chlorine-uv-ct-log-inactivate": fn_chlorine_ct,
        "mfg-christmas-tree-block-deplete": fn_tree_deplete,
    }
    return RENDER_FNS


def _init_b3():
    def fn_manure(tid, d, u):
        req = ("tons_per_acre", "n_lb_per_ton", "p2o5_lb_per_ton", "vol_pct", "avail_pct", "n_cap_lb", "p2o5_cap_lb")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for f, lo, hi in (("tons_per_acre", 1, 200), ("n_lb_per_ton", 1, 100), ("p2o5_lb_per_ton", 1, 100), ("vol_pct", 0, 80), ("avail_pct", 1, 100), ("n_cap_lb", 1, 500), ("p2o5_cap_lb", 1, 500)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        tons, npt, ppt, vol, avail, ncap, pcap = vals
        an = u.div_he(tons * npt * (100 - vol) * avail, 10000)
        ap = u.div_he(tons * ppt * avail, 100)
        if an > ncap or ap > pcap:
            return u.inv(tid, "cap_exceeded")
        return {"task_id": tid, "status": "valid", "avail_n_lb": an, "avail_p2o5_lb": ap, "headroom_n_lb": ncap - an, "headroom_p2o5_lb": pcap - ap}

    def fn_compost(tid, d, u):
        req = ("green_n", "green_c", "green_h2o", "green_bd", "brown_n", "brown_c", "brown_h2o", "brown_bd", "green_share_pct")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for f, lo, hi in (("green_n", 5, 80), ("green_c", 100, 700), ("green_h2o", 0, 900), ("green_bd", 200, 1500), ("brown_n", 2, 50), ("brown_c", 200, 900), ("brown_h2o", 0, 900), ("brown_bd", 100, 1200), ("green_share_pct", 1, 99)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        gn, gc, gh, gbd, bn, bc, bh, bbd, share = vals
        dg = share * (1000 - gh)
        db = (100 - share) * (1000 - bh)
        cnum = dg * gc + db * bc
        nnum = dg * gn + db * bn
        if nnum <= 0:
            return u.inv(tid, "out_of_spec")
        if not (25 * nnum <= cnum <= 35 * nnum):
            return u.inv(tid, "out_of_spec")
        mnum = share * gh + (100 - share) * bh
        if not (50000 <= mnum <= 60000):
            return u.inv(tid, "out_of_spec")
        return {"task_id": tid, "status": "valid", "cn_ratio": u.div_he(cnum, nnum), "moisture_permille": u.div_he(mnum, 100), "green_lb_per_yd3": u.div_he(share * gbd, 100), "brown_lb_per_yd3": u.div_he((100 - share) * bbd, 100)}

    def fn_pfrp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "mode" not in d or d["mode"] is None:
            return u.need(tid, ["mode"])
        mode = d["mode"]
        if type(mode) is not str or mode not in ("windrow", "asp"):
            return u.inv(tid, "bad_input")
        craw = d["daily_log_csv"] if "daily_log_csv" in d else None
        jraw = d["daily_log"] if "daily_log" in d else None
        if craw is None and jraw is None:
            return u.need(tid, ["daily_log", "daily_log_csv"])
        series = []
        if craw is not None:
            if type(craw) is not str:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(craw, ("temp_f", "turned"), max_rows=50)
            if not isinstance(rows, list) or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                if type(row[0]) is not str or type(row[1]) is not str:
                    return u.inv(tid, "bad_input")
                t = u.csv_int(row[0], -50, 500)
                b = u.csv_bool(row[1])
                if t is None or b is None:
                    return u.inv(tid, "bad_input")
                series.append((t, b))
        else:
            if not isinstance(jraw, list) or len(jraw) > 50:
                return u.inv(tid, "bad_input")
            for item in jraw:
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
        for i in range(len(series) - days + 1):
            ok = True
            turns = 0
            for j in range(i, i + days):
                t, b = series[j]
                if t < 131:
                    ok = False
                    break
                if b:
                    turns += 1
            if ok and turns >= min_turns:
                return {"task_id": tid, "status": "valid", "qualifying_days": days, "turns_in_window": turns}
        return u.inv(tid, "not_compliant")

    def fn_tower(tid, d, u):
        req = ("gpm", "tds_ppm", "drift_pct_bp", "hours_per_year")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for f, lo, hi in (("gpm", 10, 100000), ("tds_ppm", 100, 50000), ("drift_pct_bp", 1, 1000), ("hours_per_year", 1, 8784)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        gpm, tds, dbp, hrs = vals
        dgal = u.div_he(gpm * 60 * dbp, 10000)
        lbm = u.div_he(dgal * tds * 834, 100000)
        tpy = u.div_he(lbm * hrs, 2000)
        return {"task_id": tid, "status": "valid", "drift_gal_hr": dgal, "pm_lb_per_hr_x1000": lbm, "pm_tpy_x1000": tpy, "pm10_tpy_x1000": tpy, "pm25_tpy_x1000": tpy}

    def fn_cover(tid, d, u):
        req = ("legume_lbs_ac", "legume_n_permille", "legume_cn", "grass_lbs_ac", "grass_n_permille", "grass_cn")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for f, lo, hi in (("legume_lbs_ac", 0, 10000), ("legume_n_permille", 10, 80), ("legume_cn", 8, 25), ("grass_lbs_ac", 0, 10000), ("grass_n_permille", 5, 40), ("grass_cn", 20, 120)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        ll, ln, lc, gl, gn, gc = vals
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

    RENDER_FNS = {
        "mfg-cnmp-manure-npk-field-cap": fn_manure,
        "mfg-compost-cn-moisture-recipe": fn_compost,
        "mfg-compost-pfrp-131f-15day-qa": fn_pfrp,
        "mfg-cooling-tower-drift-pm10": fn_tower,
        "mfg-cover-crop-cn-ratio-release": fn_cover,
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
