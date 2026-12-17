#!/usr/bin/env python3
"""Deterministic renderer for mfg-asce7-gravity-load-combos."""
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
  "mfg-asce7-gravity-load-combos": "mfg-asce7-gravity-load-combos",
  "mfg-asce7-snow-drift-parapet": "mfg-asce7-snow-drift-parapet",
  "mfg-asce7-wind-qz-mwfrs-cc": "mfg-asce7-wind-qz-mwfrs-cc",
  "mfg-ashrae100-eui-weather-norm": "mfg-ashrae100-eui-weather-norm",
  "mfg-ashrae55-pmv-ppd-comfort": "mfg-ashrae55-pmv-ppd-comfort",
  "mfg-dhw-recirc-heatloss-balance": "mfg-dhw-recirc-heatloss-balance",
  "mfg-diaphragm-chord-collector": "mfg-diaphragm-chord-collector",
  "mfg-distillation-fenske-underwood": "mfg-distillation-fenske-underwood",
  "mfg-district-thermal-loop-loss": "mfg-district-thermal-loop-loss",
  "mfg-duct-silencer-octave-nc-qa": "mfg-duct-silencer-octave-nc-qa",
  "mfg-earthwork-mass-haul-overhaul": "mfg-earthwork-mass-haul-overhaul",
  "mfg-elevator-5min-handling-calc": "mfg-elevator-5min-handling-calc",
  "mfg-erv-wheel-effectiveness-calc": "mfg-erv-wheel-effectiveness-calc",
  "mfg-ev-depot-smart-charge-sched": "mfg-ev-depot-smart-charge-sched",
  "mfg-exhaust-hood-branch-balance": "mfg-exhaust-hood-branch-balance",
  "mfg-flywheel-inertia-energy-cs": "mfg-flywheel-inertia-energy-cs",
  "mfg-glazing-condensation-crf-risk": "mfg-glazing-condensation-crf-risk",
  "mfg-gusset-whitmore-block-shear": "mfg-gusset-whitmore-block-shear",
  "mfg-hardy-cross-pipe-network": "mfg-hardy-cross-pipe-network",
  "mfg-heatpump-vs-boiler-fuel-parity": "mfg-heatpump-vs-boiler-fuel-parity"
}
REQ_FIELDS = {
  "mfg-asce7-gravity-load-combos": [
    "dead_psf",
    "live_psf",
    "roof_live_psf",
    "snow_psf",
    "seismic_psf",
    "tributary_area_sf"
  ],
  "mfg-asce7-snow-drift-parapet": [
    "pg_psf",
    "ce_pct",
    "ct_pct",
    "is_pct",
    "slope_pct",
    "drift_length_ft",
    "step_height_ft"
  ],
  "mfg-asce7-wind-qz-mwfrs-cc": [
    "v_mph",
    "kz_pct",
    "kzt_pct",
    "kd_pct",
    "ke_pct",
    "zone",
    "gcpi_pct"
  ],
  "mfg-ashrae100-eui-weather-norm": [
    "kwh",
    "therms",
    "gsf",
    "hdd",
    "cdd",
    "cap_eui_x100"
  ],
  "mfg-ashrae55-pmv-ppd-comfort": [
    "air_temp_c_x10",
    "mrt_c_x10",
    "rh_pct",
    "airspeed_x100",
    "met_x10",
    "clo_x100"
  ],
  "mfg-dhw-recirc-heatloss-balance": [
    "branch_lengths_ft",
    "branch_u_mbtuh",
    "dt_f",
    "friction_ft_per_100ft_x100"
  ],
  "mfg-diaphragm-chord-collector": [
    "lateral_load_lb",
    "diaphragm_length_ft",
    "diaphragm_depth_ft",
    "opening_length_ft",
    "chord_depth_ft",
    "pier_count"
  ],
  "mfg-distillation-fenske-underwood": [
    "alpha_x1000",
    "xd_lk_x10000",
    "xb_lk_x10000",
    "feed_lk_x10000",
    "reflux_x100",
    "q_x100"
  ],
  "mfg-district-thermal-loop-loss": [
    "segment_lengths_ft",
    "segment_r_insul_milli",
    "segment_r_soil_milli",
    "supply_temp_f",
    "soil_temp_f",
    "pump_kw",
    "hours",
    "connected_load_kbtuh",
    "diversity_pct"
  ],
  "mfg-duct-silencer-octave-nc-qa": [
    "lw_octaves_db",
    "duct_atten_db",
    "silencer_il_db",
    "room_atten_db",
    "nc_target"
  ],
  "mfg-earthwork-mass-haul-overhaul": [
    "cut_cf",
    "fill_cf",
    "swell_pct",
    "free_haul_sta",
    "haul_dist_sta"
  ],
  "mfg-elevator-5min-handling-calc": [
    "population",
    "floors",
    "cars",
    "car_capacity",
    "floor_height_ft",
    "speed_fpm",
    "dwell_s"
  ],
  "mfg-erv-wheel-effectiveness-calc": [
    "sup_cfm",
    "exh_cfm",
    "eps_s",
    "eps_l",
    "oat_f",
    "iat_f",
    "grains",
    "hours",
    "frost_h"
  ],
  "mfg-ev-depot-smart-charge-sched": [
    "vehicles",
    "battery_kwh",
    "charger_kw",
    "xfmr_kw",
    "arr_soc",
    "dep_soc",
    "hours_avail",
    "tou_cents"
  ],
  "mfg-exhaust-hood-branch-balance": [
    "cfm",
    "area_sqin",
    "min_fpm",
    "k_x100",
    "fric_a_milli",
    "len_a_ft",
    "fric_b_milli",
    "len_b_ft"
  ],
  "mfg-flywheel-inertia-energy-cs": [
    "tq",
    "step_mrad",
    "omega",
    "cs_bp"
  ],
  "mfg-glazing-condensation-crf-risk": [
    "t_in_c",
    "rh_pct",
    "t_out_c",
    "u_w100",
    "crf_pct"
  ],
  "mfg-gusset-whitmore-block-shear": [
    "th",
    "lw",
    "t",
    "d",
    "nb",
    "e",
    "s",
    "fy",
    "fu"
  ],
  "mfg-hardy-cross-pipe-network": [
    "l",
    "dm",
    "c",
    "q",
    "p0"
  ],
  "mfg-heatpump-vs-boiler-fuel-parity": [
    "temps",
    "hours",
    "cop100",
    "ua",
    "e_cents",
    "g_cents",
    "eff_pct"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-asce7-gravity-load-combos": [
    "dead_psf",
    "live_psf",
    "roof_live_psf",
    "seismic_psf",
    "snow_psf",
    "tributary_area_sf"
  ],
  "mfg-asce7-snow-drift-parapet": [
    "ce_pct",
    "ct_pct",
    "drift_length_ft",
    "is_pct",
    "pg_psf",
    "slope_pct",
    "step_height_ft"
  ],
  "mfg-asce7-wind-qz-mwfrs-cc": [
    "gcpi_pct",
    "kd_pct",
    "ke_pct",
    "kz_pct",
    "kzt_pct",
    "v_mph",
    "zone"
  ],
  "mfg-ashrae100-eui-weather-norm": [
    "cap_eui_x100",
    "cdd",
    "gsf",
    "hdd",
    "kwh",
    "therms"
  ],
  "mfg-ashrae55-pmv-ppd-comfort": [
    "air_temp_c_x10",
    "airspeed_x100",
    "clo_x100",
    "met_x10",
    "mrt_c_x10",
    "rh_pct"
  ],
  "mfg-dhw-recirc-heatloss-balance": [
    "branch_lengths_ft",
    "branch_u_mbtuh",
    "dt_f",
    "friction_ft_per_100ft_x100"
  ],
  "mfg-diaphragm-chord-collector": [
    "chord_depth_ft",
    "diaphragm_depth_ft",
    "diaphragm_length_ft",
    "lateral_load_lb",
    "opening_length_ft",
    "pier_count"
  ],
  "mfg-distillation-fenske-underwood": [
    "alpha_x1000",
    "feed_lk_x10000",
    "q_x100",
    "reflux_x100",
    "xb_lk_x10000",
    "xd_lk_x10000"
  ],
  "mfg-district-thermal-loop-loss": [
    "connected_load_kbtuh",
    "diversity_pct",
    "hours",
    "pump_kw",
    "segment_lengths_ft",
    "segment_r_insul_milli",
    "segment_r_soil_milli",
    "soil_temp_f",
    "supply_temp_f"
  ],
  "mfg-duct-silencer-octave-nc-qa": [
    "duct_atten_db",
    "lw_octaves_db",
    "nc_target",
    "room_atten_db",
    "silencer_il_db"
  ],
  "mfg-earthwork-mass-haul-overhaul": [
    "cut_cf",
    "fill_cf",
    "free_haul_sta",
    "haul_dist_sta",
    "swell_pct"
  ],
  "mfg-elevator-5min-handling-calc": [
    "car_capacity",
    "cars",
    "dwell_s",
    "floor_height_ft",
    "floors",
    "population",
    "speed_fpm"
  ],
  "mfg-erv-wheel-effectiveness-calc": [
    "eps_l",
    "eps_s",
    "exh_cfm",
    "frost_h",
    "grains",
    "hours",
    "iat_f",
    "oat_f",
    "sup_cfm"
  ],
  "mfg-ev-depot-smart-charge-sched": [
    "arr_soc",
    "battery_kwh",
    "charger_kw",
    "dep_soc",
    "hours_avail",
    "tou_cents",
    "vehicles",
    "xfmr_kw"
  ],
  "mfg-exhaust-hood-branch-balance": [
    "area_sqin",
    "cfm",
    "fric_a_milli",
    "fric_b_milli",
    "k_x100",
    "len_a_ft",
    "len_b_ft",
    "min_fpm"
  ],
  "mfg-flywheel-inertia-energy-cs": [
    "cs_bp",
    "omega",
    "step_mrad",
    "tq"
  ],
  "mfg-glazing-condensation-crf-risk": [
    "crf_pct",
    "rh_pct",
    "t_in_c",
    "t_out_c",
    "u_w100"
  ],
  "mfg-gusset-whitmore-block-shear": [
    "d",
    "e",
    "fu",
    "fy",
    "lw",
    "nb",
    "s",
    "t",
    "th"
  ],
  "mfg-hardy-cross-pipe-network": [
    "c",
    "dm",
    "l",
    "p0",
    "q"
  ],
  "mfg-heatpump-vs-boiler-fuel-parity": [
    "cop100",
    "e_cents",
    "eff_pct",
    "g_cents",
    "hours",
    "temps",
    "ua"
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
    def render_combo(tid, d, u):
        vals = [u.int_in(d[k], lo, hi) for k, lo, hi in (
            ("dead_psf", 0, 2000),
            ("live_psf", 0, 2000),
            ("roof_live_psf", 0, 500),
            ("snow_psf", 0, 1000),
            ("seismic_psf", 0, 500),
            ("tributary_area_sf", 1, 1000000),
        )]
        if any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        dead, live, roof, snow, seis, area = vals
        excess = area - 400 if area > 400 else 0
        red = 100 - excess // 8
        if red < 40:
            red = 40
        reduced = u.div_he(live * red, 100)
        combos = (
            12 * dead + 16 * reduced + 5 * max(roof, snow),
            12 * dead + 16 * reduced + 16 * snow,
            12 * dead + 10 * seis,
        )
        lrfd_max_x10 = max(combos)
        lrfd_min_x10 = 9 * dead - 10 * seis
        asd_max_x10 = 10 * dead + 10 * reduced + 10 * max(roof, snow)
        asd_min_x10 = 6 * dead - 7 * seis
        return {
            "task_id": tid,
            "status": "valid",
            "reduced_live_psf": reduced,
            "lrfd_max_psf": u.div_he(lrfd_max_x10, 10),
            "lrfd_min_psf": u.div_he(lrfd_min_x10, 10),
            "asd_max_psf": u.div_he(asd_max_x10, 10),
            "asd_min_psf": u.div_he(asd_min_x10, 10),
        }

    def render_snow(tid, d, u):
        vals = [u.int_in(d[k], lo, hi) for k, lo, hi in (
            ("pg_psf", 0, 1000),
            ("ce_pct", 50, 150),
            ("ct_pct", 50, 150),
            ("is_pct", 50, 150),
            ("slope_pct", 0, 100),
            ("drift_length_ft", 1, 500),
            ("step_height_ft", 0, 100),
        )]
        if any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        pg, ce, ct, is_pct, slope, drift_len, step_h = vals
        pf = u.div_he(7 * ce * ct * is_pct * pg, 10000000)
        ps = u.div_he(pf * (100 - slope), 100)
        drift_h_in = u.div_he(step_h * drift_len * 12, drift_len + 100)
        surcharge = u.div_he(pg * drift_h_in, 120)
        return {
            "task_id": tid,
            "status": "valid",
            "pf_psf": pf,
            "ps_psf": ps,
            "drift_height_in": drift_h_in,
            "drift_surcharge_psf": surcharge,
        }

    def render_wind(tid, d, u):
        vals = [u.int_in(d[k], lo, hi) for k, lo, hi in (
            ("v_mph", 1, 400),
            ("kz_pct", 50, 400),
            ("kzt_pct", 100, 300),
            ("kd_pct", 50, 150),
            ("ke_pct", 50, 150),
            ("zone", 1, 5),
            ("gcpi_pct", 0, 50),
        )]
        if any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        v_mph, kz, kzt, kd, ke, zone, gcpi = vals
        prod = kz * kzt * kd * ke
        qz = u.div_he(256 * prod * v_mph * v_mph, 10000000000000)
        zone_factor = (100, 130, 160, 210, 260)[zone - 1]
        cc_pressure = u.div_he(qz * (zone_factor + gcpi), 100)
        return {
            "task_id": tid,
            "status": "valid",
            "qz_psf": qz,
            "cc_zone_pressure_psf": cc_pressure,
        }

    def render_eui(tid, d, u):
        vals = [u.int_in(d[k], lo, hi) for k, lo, hi in (
            ("kwh", 0, 1000000000),
            ("therms", 0, 1000000000),
            ("gsf", 1, 10000000),
            ("hdd", 0, 10000),
            ("cdd", 0, 10000),
            ("cap_eui_x100", 1, 10000),
        )]
        if any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        kwh, therms, gsf, hdd, cdd, cap = vals
        site = u.div_he(kwh * 3412, 10) + therms * 10000
        source = u.div_he(kwh * 107478, 100) + therms * 10500
        eui = u.div_he(site, gsf)
        meets = 1 if eui <= cap else 0
        return {
            "task_id": tid,
            "status": "valid",
            "site_kbtu_x100": site,
            "source_kbtu_x100": source,
            "eui_kbtu_sf_yr_x100": eui,
            "ashrae100_meets_cap": meets,
        }

    def render_pmv(tid, d, u):
        vals = [u.int_in(d[k], lo, hi) for k, lo, hi in (
            ("air_temp_c_x10", 100, 400),
            ("mrt_c_x10", 100, 400),
            ("rh_pct", 0, 100),
            ("airspeed_x100", 0, 500),
            ("met_x10", 8, 40),
            ("clo_x100", 0, 300),
        )]
        if any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        ta, tr, rh, v, met, clo = vals
        ta100 = ta * 10
        tr100 = tr * 10
        tcl = (ta100 + tr100) // 2
        for _ in range(6):
            tcl = u.div_he(tcl * 3 + (ta100 + tr100) // 2 + clo // 10, 4)
        n = ((met - 11) * 30 + (tcl - 2200) // 10 - clo // 6
             + (rh - 50) // 4 - v // 5)
        if n < -300:
            n = -300
        if n > 300:
            n = 300
        ppd = 5 + (n * n) // 600
        if ppd > 100:
            ppd = 100
        within = 1 if (-50 <= n <= 50 and ppd <= 10) else 0
        return {
            "task_id": tid,
            "status": "valid",
            "pmv_x100": n,
            "ppd_pct": ppd,
            "within_ashrae55": within,
        }

    RENDER_FNS = {
        "mfg-asce7-gravity-load-combos": render_combo,
        "mfg-asce7-snow-drift-parapet": render_snow,
        "mfg-asce7-wind-qz-mwfrs-cc": render_wind,
        "mfg-ashrae100-eui-weather-norm": render_eui,
        "mfg-ashrae55-pmv-ppd-comfort": render_pmv,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_dhw(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        A = {"branch_lengths_ft", "branch_u_mbtuh", "dt_f", "friction_ft_per_100ft_x100"}
        for k in d:
            if not isinstance(k, str) or k not in A: return u.inv(tid, "bad_field")
        R = ("branch_lengths_ft", "branch_u_mbtuh", "dt_f", "friction_ft_per_100ft_x100")
        M = [k for k in R if k not in d or d[k] is None]
        if M: return u.need(tid, M)
        L, U = d["branch_lengths_ft"], d["branch_u_mbtuh"]
        if not isinstance(L, list) or not isinstance(U, list): return u.inv(tid, "bad_type")
        if len(L) != len(U) or not (1 <= len(L) <= 8): return u.inv(tid, "bad_range")
        for x in L:
            if type(x) is not int: return u.inv(tid, "bad_type")
            if not (1 <= x <= 5000): return u.inv(tid, "bad_range")
        for x in U:
            if type(x) is not int: return u.inv(tid, "bad_type")
            if not (1 <= x <= 10000): return u.inv(tid, "bad_range")
        dt, fr = u.int_in(d["dt_f"], 1, 100), u.int_in(d["friction_ft_per_100ft_x100"], 0, 10000)
        if dt is None or fr is None: return u.inv(tid, "bad_value")
        P = [u.div_he(L[i] * U[i] * dt, 1000) for i in range(len(L))]
        Q = sum(P); g = u.div_he(Q * 100, 500 * dt); h = u.div_he(sum(L) * fr * g, 10000)
        return {"task_id": tid, "status": "valid", "per_branch_btuh": P, "total_btuh": Q, "required_gpm_hundredths": g, "pump_head_ft_hundredths": h}

    def fn_render_diaphragm(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        A = {"lateral_load_lb", "diaphragm_length_ft", "diaphragm_depth_ft", "opening_length_ft", "chord_depth_ft", "pier_count"}
        for k in d:
            if not isinstance(k, str) or k not in A: return u.inv(tid, "bad_field")
        R = ("lateral_load_lb", "diaphragm_length_ft", "diaphragm_depth_ft", "opening_length_ft", "chord_depth_ft", "pier_count")
        M = [k for k in R if k not in d or d[k] is None]
        if M: return u.need(tid, M)
        v, L = u.int_in(d["lateral_load_lb"], 100, 500000), u.int_in(d["diaphragm_length_ft"], 5, 1000)
        dep, op = u.int_in(d["diaphragm_depth_ft"], 5, 1000), u.int_in(d["opening_length_ft"], 0, 999)
        chd, piers = u.int_in(d["chord_depth_ft"], 1, 200), u.int_in(d["pier_count"], 1, 20)
        if v is None or L is None or dep is None or op is None or chd is None or piers is None: return u.inv(tid, "bad_value")
        if op >= L: return u.inv(tid, "bad_relation")
        shear = u.div_he(v, L); mom = u.div_he(v * dep, 2); chord = u.div_he(mom, chd)
        drag = u.div_he(chord, piers); v_open = u.div_he(v, L - op)
        return {"task_id": tid, "status": "valid", "diaphragm_shear_plf": shear, "moment_lb_ft": mom, "chord_force_lb": chord, "drag_strut_lb": drag, "opening_shear_plf": v_open, "drag_total_lb": drag * piers}

    def fn_render_distill(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        A = {"alpha_x1000", "xd_lk_x10000", "xb_lk_x10000", "feed_lk_x10000", "reflux_x100", "q_x100"}
        for k in d:
            if not isinstance(k, str) or k not in A: return u.inv(tid, "bad_field")
        R = ("alpha_x1000", "xd_lk_x10000", "xb_lk_x10000", "feed_lk_x10000", "reflux_x100", "q_x100")
        M = [k for k in R if k not in d or d[k] is None]
        if M: return u.need(tid, M)
        alpha, xd = u.int_in(d["alpha_x1000"], 1002, 20000), u.int_in(d["xd_lk_x10000"], 1, 9999)
        xb, xf = u.int_in(d["xb_lk_x10000"], 1, 9998), u.int_in(d["feed_lk_x10000"], 1, 9999)
        rx, qx = u.int_in(d["reflux_x100"], 50, 10000), u.int_in(d["q_x100"], 95, 105)
        if alpha is None or xd is None or xb is None or xf is None or rx is None or qx is None: return u.inv(tid, "bad_value")
        if not (xb < xf < xd): return u.inv(tid, "bad_relation")
        num = xd * (10000 - xb); den = (10000 - xd) * xb; pa = pk = 1; nmin = 120
        for n in range(121):
            if pa * den >= pk * num: nmin = n; break
            pa *= alpha; pk *= 1000
        lo, hi = 1000, alpha
        for _ in range(40):
            th = (lo + hi) // 2
            fv = alpha * xf * (th - 1000) - (10000 - xf) * 1000 * (alpha - th) - (100 - qx) * 100 * (alpha - th) * (th - 1000)
            if fv >= 0: hi = th
            else: lo = th
        th = (lo + hi) // 2
        if th <= 1000: th = 1001
        if th >= alpha: th = alpha - 1
        denr = 10000 * (alpha - th) * (th - 1000)
        if denr <= 0: return u.inv(tid, "bad_value")
        numr = alpha * xd * (th - 1000) - (10000 - xd) * 1000 * (alpha - th) - 10000 * (alpha - th) * (th - 1000)
        rmin1000 = u.div_he(numr * 1000, denr); r1000 = rx * 10
        if rmin1000 < 0 or r1000 <= rmin1000: return u.inv(tid, "bad_relation")
        y1000 = u.div_he((r1000 - rmin1000) * 1000, r1000 + 1000)
        if y1000 >= 1000: return u.inv(tid, "bad_relation")
        nx1000 = u.div_he((nmin * 1000 + y1000) * 1000, 1000 - y1000)
        stages = max(nmin, (nx1000 + 999) // 1000)
        feed_stage = max(1, min(stages, u.div_he(stages * (10000 - xf), 10000) + 1))
        return {"task_id": tid, "status": "valid", "n_min_stages": nmin, "r_min_x1000": rmin1000, "gilliland_y_x1000": y1000, "theoretical_stages": stages, "feed_stage": feed_stage}

    def fn_render_district(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        A = {"segment_lengths_ft", "segment_r_insul_milli", "segment_r_soil_milli", "supply_temp_f", "soil_temp_f", "pump_kw", "hours", "connected_load_kbtuh", "diversity_pct"}
        for k in d:
            if not isinstance(k, str) or k not in A: return u.inv(tid, "bad_field")
        R = ("segment_lengths_ft", "segment_r_insul_milli", "segment_r_soil_milli", "supply_temp_f", "soil_temp_f", "pump_kw", "hours", "connected_load_kbtuh", "diversity_pct")
        M = [k for k in R if k not in d or d[k] is None]
        if M: return u.need(tid, M)
        Ls, Ri, Rs = d["segment_lengths_ft"], d["segment_r_insul_milli"], d["segment_r_soil_milli"]
        if not isinstance(Ls, list) or not isinstance(Ri, list) or not isinstance(Rs, list): return u.inv(tid, "bad_type")
        if not (1 <= len(Ls) <= 8) or len(Ls) != len(Ri) or len(Ls) != len(Rs): return u.inv(tid, "bad_range")
        for arr, lo, hi in ((Ls, 1, 10000), (Ri, 1, 10000), (Rs, 1, 10000)):
            for x in arr:
                if type(x) is not int: return u.inv(tid, "bad_type")
                if not (lo <= x <= hi): return u.inv(tid, "bad_range")
        st, so = u.int_in(d["supply_temp_f"], 80, 400), u.int_in(d["soil_temp_f"], 0, 100)
        kw, hr = u.int_in(d["pump_kw"], 1, 5000), u.int_in(d["hours"], 1, 8760)
        load, div = u.int_in(d["connected_load_kbtuh"], 1, 10000000), u.int_in(d["diversity_pct"], 1, 100)
        if st is None or so is None or kw is None or hr is None or load is None or div is None: return u.inv(tid, "bad_value")
        if st <= so: return u.inv(tid, "bad_relation")
        dt = st - so
        losses = [u.div_he(Ls[i] * dt * 1000, Ri[i] + Rs[i]) for i in range(len(Ls))]
        tot = sum(losses); hmwh1000 = u.div_he(tot * hr * 1000, 3412142)
        pmwh1000 = u.div_he(kw * hr * 1000, 1000); peak = u.div_he(load * div, 100)
        return {"task_id": tid, "status": "valid", "segment_losses_btuh": losses, "total_heat_loss_btuh": tot, "heat_loss_mwh_x1000": hmwh1000, "pump_mwh_x1000": pmwh1000, "plant_peak_kbtuh": peak}

    def fn_render_duct(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        A = {"lw_octaves_db", "duct_atten_db", "silencer_il_db", "room_atten_db", "nc_target"}
        for k in d:
            if not isinstance(k, str) or k not in A: return u.inv(tid, "bad_field")
        R = ("lw_octaves_db", "duct_atten_db", "silencer_il_db", "room_atten_db", "nc_target")
        M = [k for k in R if k not in d or d[k] is None]
        if M: return u.need(tid, M)
        lw, da, si = d["lw_octaves_db"], d["duct_atten_db"], d["silencer_il_db"]
        if not isinstance(lw, list) or not isinstance(da, list) or not isinstance(si, list): return u.inv(tid, "bad_type")
        if len(lw) != 8 or len(da) != 8 or len(si) != 8: return u.inv(tid, "bad_range")
        for arr, lo, hi in ((lw, 20, 140), (da, 0, 60), (si, 0, 80)):
            for x in arr:
                if type(x) is not int: return u.inv(tid, "bad_type")
                if not (lo <= x <= hi): return u.inv(tid, "bad_range")
        room, target = u.int_in(d["room_atten_db"], 0, 60), u.int_in(d["nc_target"], 15, 70)
        if room is None or target is None: return u.inv(tid, "bad_value")
        lp = [lw[i] - da[i] - si[i] - room for i in range(8)]
        aw = (-262, -161, -86, -32, 0, 12, 10, -11)
        max_la = max(lp[i] * 10 + aw[i] for i in range(8)); dba = u.div_he(max_la, 10); mx = max(lp)
        return {"task_id": tid, "status": "valid", "lp_octaves_db": lp, "room_dba": dba, "max_octave_db": mx, "meets_nc": mx <= target}

    RENDER_FNS = {
        "mfg-dhw-recirc-heatloss-balance": fn_render_dhw,
        "mfg-diaphragm-chord-collector": fn_render_diaphragm,
        "mfg-distillation-fenske-underwood": fn_render_distill,
        "mfg-district-thermal-loop-loss": fn_render_district,
        "mfg-duct-silencer-octave-nc-qa": fn_render_duct,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_earthwork(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        specs = (("cut_cf", 0, 1000000000), ("fill_cf", 0, 1000000000), ("swell_pct", 0, 500), ("free_haul_sta", 0, 1000), ("haul_dist_sta", 0, 1000))
        allowed = tuple(k for k, _, _ in specs)
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = [k for k, _, _ in specs if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        val = {}
        for k, lo, hi in specs:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_" + k)
            val[k] = x
        cut = val["cut_cf"]
        fill = val["fill_cf"]
        adj = u.div_he(cut * (100 + val["swell_pct"]), 100)
        net = adj - fill
        moved = -net if net < 0 else net
        free_d = val["haul_dist_sta"] if val["haul_dist_sta"] < val["free_haul_sta"] else val["free_haul_sta"]
        over_d = val["haul_dist_sta"] - free_d
        return {
            "task_id": tid, "status": "valid", "adjusted_cut_cf": adj, "net_cf": net,
            "balance_point": 1 if net == 0 else 0,
            "free_haul_yd_sta": u.div_he(moved * free_d, 27),
            "overhaul_yd_sta": u.div_he(moved * over_d, 27),
            "net_yd": u.div_he(net, 27),
        }

    def fn_render_elevator(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        specs = (("population", 1, 100000), ("floors", 2, 200), ("cars", 1, 50), ("car_capacity", 1, 100), ("floor_height_ft", 5, 30), ("speed_fpm", 50, 2000), ("dwell_s", 1, 60))
        allowed = tuple(k for k, _, _ in specs)
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = [k for k, _, _ in specs if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        val = {}
        for k, lo, hi in specs:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_" + k)
            val[k] = x
        flight = u.div_he(2 * (val["floors"] - 1) * val["floor_height_ft"] * 60, val["speed_fpm"])
        stop_s = val["floors"] * 2 * val["dwell_s"]
        rtt = flight + stop_s
        hc5 = u.div_he(300 * val["car_capacity"] * val["cars"] * 10000, rtt * val["population"])
        interval = u.div_he(rtt, val["cars"])
        return {
            "task_id": tid, "status": "valid", "flight_s": flight, "stop_s": stop_s, "rtt_s": rtt,
            "hc5_pct_bp": hc5, "interval_s": interval, "interval_ok": 1 if interval <= 30 else 0,
        }

    def fn_render_erv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        specs = (("sup_cfm", 10, 100000), ("exh_cfm", 10, 100000), ("eps_s", 0, 100), ("eps_l", 0, 100), ("oat_f", -60, 140), ("iat_f", 40, 100), ("grains", 0, 200), ("hours", 1, 8784), ("frost_h", 0, 8784))
        allowed = tuple(k for k, _, _ in specs)
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = [k for k, _, _ in specs if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        val = {}
        for k, lo, hi in specs:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_" + k)
            val[k] = x
        dt = val["iat_f"] - val["oat_f"]
        if dt < 0:
            dt = -dt
        sens = u.div_he(108 * val["sup_cfm"] * dt * val["eps_s"], 10000)
        lat = u.div_he(68 * val["sup_cfm"] * val["grains"] * val["eps_l"], 10000)
        byp = 0
        if val["oat_f"] < 5:
            byp = val["frost_h"] if val["frost_h"] < val["hours"] else val["hours"]
        total = (sens + lat) * (val["hours"] - byp)
        return {
            "task_id": tid, "status": "valid", "cfm_imbalance": val["sup_cfm"] - val["exh_cfm"], "dt_f": dt,
            "sens_btu_hr": sens, "lat_btu_hr": lat, "bypass_hours": byp,
            "recovered_kwh": u.div_he(total, 3412), "recovered_therms": u.div_he(total, 100000),
            "peak_ton_trim": u.div_he(sens, 12000),
        }

    def fn_render_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        specs = (("vehicles", 1, 100), ("battery_kwh", 1, 1000), ("charger_kw", 1, 1000), ("xfmr_kw", 2, 10000), ("arr_soc", 0, 100), ("dep_soc", 0, 100), ("hours_avail", 1, 24), ("tou_cents", 1, 100))
        allowed = tuple(k for k, _, _ in specs)
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = [k for k, _, _ in specs if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        val = {}
        for k, lo, hi in specs:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_" + k)
            val[k] = x
        delta = val["dep_soc"] - val["arr_soc"]
        if delta < 0:
            return u.inv(tid, "soc_decreases")
        need = u.div_he(val["battery_kwh"] * delta, 100)
        slots = (val["xfmr_kw"] - 1) // val["charger_kw"]
        if slots < 1:
            return u.inv(tid, "no_transformer_capacity")
        if need > val["charger_kw"] * val["hours_avail"]:
            return u.inv(tid, "vehicle_window_capacity")
        usable = slots if slots < val["vehicles"] else val["vehicles"]
        max_draw = usable * val["charger_kw"]
        total = need * val["vehicles"]
        if total > max_draw * val["hours_avail"]:
            return u.inv(tid, "depot_window_capacity")
        if total == 0:
            min_ch = 0
            peak = 0
        else:
            per_slot = val["charger_kw"] * val["hours_avail"]
            min_ch = (total + per_slot - 1) // per_slot
            peak = (min_ch if min_ch < usable else usable) * val["charger_kw"]
        return {
            "task_id": tid, "status": "valid", "need_kwh_each": need, "total_kwh": total,
            "transformer_slots": slots, "min_chargers": min_ch, "peak_kw": peak,
            "below_cap": 1 if peak < val["xfmr_kw"] else 0, "energy_cost_cents": total * val["tou_cents"],
        }

    def fn_render_exhaust(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        specs = (("cfm", 100, 1000000), ("area_sqin", 1, 10000), ("min_fpm", 500, 6000), ("k_x100", 1, 10000), ("fric_a_milli", 0, 10000), ("len_a_ft", 1, 1000), ("fric_b_milli", 0, 10000), ("len_b_ft", 1, 1000))
        allowed = tuple(k for k, _, _ in specs)
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = [k for k, _, _ in specs if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        val = {}
        for k, lo, hi in specs:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_" + k)
            val[k] = x
        vel = u.div_he(val["cfm"] * 144, val["area_sqin"])
        vp = u.div_he(vel * vel * 1000, 16040025)
        entry = u.div_he(val["k_x100"] * vp, 100)
        fa = u.div_he(val["fric_a_milli"] * val["len_a_ft"], 100)
        fb = u.div_he(val["fric_b_milli"] * val["len_b_ft"], 100)
        spa = entry + fa
        spb = entry + fb
        if spa >= spb:
            hi, lo = spa, spb
        else:
            hi, lo = spb, spa
        if hi == 0:
            imb = 0
            balanced = 1
        else:
            imb = u.div_he((hi - lo) * 1000, hi)
            balanced = 1 if imb <= 50 else 0
        return {
            "task_id": tid, "status": "valid", "velocity_fpm": vel, "velocity_ok": 1 if vel >= val["min_fpm"] else 0,
            "vp_milli_inwg": vp, "entry_loss_milli_inwg": entry, "branch_a_sp_milli": spa, "branch_b_sp_milli": spb,
            "imbalance_permille": imb, "balanced": balanced,
        }

    RENDER_FNS = {
        "mfg-earthwork-mass-haul-overhaul": fn_render_earthwork,
        "mfg-elevator-5min-handling-calc": fn_render_elevator,
        "mfg-erv-wheel-effectiveness-calc": fn_render_erv,
        "mfg-ev-depot-smart-charge-sched": fn_render_ev,
        "mfg-exhaust-hood-branch-balance": fn_render_exhaust,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_flywheel(tid, d, u):
        req = ("tq", "step_mrad", "omega", "cs_bp")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tq = d["tq"]
        if type(tq) is not list or not (4 <= len(tq) <= 60):
            return u.inv(tid, "bad_field")
        vs = []
        for x in tq:
            v = u.int_in(x, 0, 100000)
            if v is None:
                return u.inv(tid, "bad_field")
            vs.append(v)
        step = u.int_in(d["step_mrad"], 1, 10000)
        om = u.int_in(d["omega"], 1, 2000)
        cs = u.int_in(d["cs_bp"], 1, 5000)
        if step is None or om is None or cs is None:
            return u.inv(tid, "bad_field")
        n = len(vs)
        s = sum(vs)
        mean = u.div_he(s, n)
        ex = 0
        for v in vs:
            if v * n > s:
                ex += v * n - s
        dmj = u.div_he(ex * step, n)
        inertia = u.div_he(dmj * 10000000, cs * om * om)
        return {"task_id": tid, "status": "valid", "mean_torque": mean, "delta_e_mj": dmj, "inertia_micro": inertia}

    def fn_render_glazing(tid, d, u):
        req = ("t_in_c", "rh_pct", "t_out_c", "u_w100", "crf_pct")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tin = u.int_in(d["t_in_c"], 10, 40)
        rh = u.int_in(d["rh_pct"], 1, 100)
        tout = u.int_in(d["t_out_c"], -60, 40)
        uw = u.int_in(d["u_w100"], 10, 1000)
        crf = u.int_in(d["crf_pct"], 1, 100)
        if tin is None or rh is None or tout is None or uw is None or crf is None:
            return u.inv(tid, "bad_field")
        if tin <= tout:
            return u.inv(tid, "bad_field")
        dew = tin * 10 - (100 - rh) * 2
        drop = u.div_he((tin - tout) * 10 * uw * 100, uw * 100 + 800 * crf)
        surf = tin * 10 - drop
        margin = surf - dew
        return {"task_id": tid, "status": "valid", "surface_temp_tenths": surf, "dewpoint_tenths": dew, "margin_tenths": margin, "risk": margin <= 0}

    def fn_render_gusset(tid, d, u):
        req = ("th", "lw", "t", "d", "nb", "e", "s", "fy", "fu")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        th = u.int_in(d["th"], 30, 60)
        lw = u.int_in(d["lw"], 1, 1000)
        t = u.int_in(d["t"], 1, 100)
        dia = u.int_in(d["d"], 1, 60)
        nb = u.int_in(d["nb"], 1, 12)
        e = u.int_in(d["e"], 1, 500)
        s = u.int_in(d["s"], 1, 500)
        fy = u.int_in(d["fy"], 100, 1000)
        fu = u.int_in(d["fu"], 100, 1500)
        if None in (th, lw, t, dia, nb, e, s, fy, fu):
            return u.inv(tid, "bad_field")
        if th == 30:
            tanv = 5774
        elif th == 45:
            tanv = 10000
        elif th == 60:
            tanv = 17321
        else:
            return u.inv(tid, "bad_field")
        weff = u.div_he(2 * lw * tanv, 10000)
        lcr = u.div_he(lw * 10000, tanv)
        hole = dia + 2
        an = (weff - nb * hole) * t
        lv = e + (nb - 1) * s
        anv = 2 * (lv - nb * hole) * t
        ant = (e - hole) * t
        if weff <= 0 or an <= 0 or anv <= 0 or ant <= 0:
            return u.inv(tid, "bad_field")
        gy = fy * weff * t
        nr = fu * an
        agv = 2 * lv * t
        bs1 = u.div_he(6 * fu * (anv + ant), 10)
        bs2 = u.div_he(6 * fy * agv, 10) + fu * ant
        bs = min(bs1, bs2)
        return {"task_id": tid, "status": "valid", "w_eff_mm": weff, "lcr_mm": lcr, "gross_yield_n": gy, "net_rupture_n": nr, "block_shear_n": bs}

    def fn_render_hardy(tid, d, u):
        req = ("l", "dm", "c", "q", "p0")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ls = d["l"]
        dms = d["dm"]
        qs = d["q"]
        if type(ls) is not list or type(dms) is not list or type(qs) is not list:
            return u.inv(tid, "bad_field")
        if len(ls) != 5 or len(dms) != 5 or len(qs) != 3:
            return u.inv(tid, "bad_field")
        lv = []
        dv = []
        qv = []
        for x in ls:
            v = u.int_in(x, 1, 10000)
            if v is None:
                return u.inv(tid, "bad_field")
            lv.append(v)
        for x in dms:
            v = u.int_in(x, 25, 2000)
            if v is None:
                return u.inv(tid, "bad_field")
            dv.append(v)
        for x in qs:
            v = u.int_in(x, 1, 100)
            if v is None:
                return u.inv(tid, "bad_field")
            qv.append(v)
        c = u.int_in(d["c"], 50, 200)
        p0 = u.int_in(d["p0"], 20, 300)
        if c is None or p0 is None:
            return u.inv(tid, "bad_field")
        rr = []
        for i in range(5):
            r = u.div_he(lv[i] * 100000000000000, c * c * (dv[i] ** 5))
            rr.append(r if r > 0 else 1)
        f = [qv[0] + qv[1] + qv[2], qv[1], 0, qv[2], 0]
        loops = (((0, 1), (1, 1), (2, 1)), ((3, 1), (4, 1), (1, -1)))
        for _ in range(30):
            for lp in loops:
                sh = 0
                dvsum = 0
                for idx, sgn in lp:
                    fv = f[idx]
                    sh += sgn * rr[idx] * fv * abs(fv)
                    dvsum += 2 * rr[idx] * abs(fv)
                if dvsum != 0:
                    dq = u.div_he(-sh, dvsum)
                    for idx, sgn in lp:
                        f[idx] += sgn * dq
        h0 = u.div_he(rr[0] * f[0] * abs(f[0]), 100)
        h1 = u.div_he(rr[1] * f[1] * abs(f[1]), 100)
        h3 = u.div_he(rr[3] * f[3] * abs(f[3]), 100)
        pb = p0 * 10 - h0
        pc = pb - h1
        pd = pb - h3
        crit = min(pb, pc, pd)
        return {"task_id": tid, "status": "valid", "flows_lps": f, "residual_psi10": crit, "meets_20psi": crit >= 200}

    def fn_render_heatpump(tid, d, u):
        req = ("temps", "hours", "cop100", "ua", "e_cents", "g_cents", "eff_pct")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ts = d["temps"]
        hs = d["hours"]
        cs = d["cop100"]
        if type(ts) is not list or type(hs) is not list or type(cs) is not list:
            return u.inv(tid, "bad_field")
        if len(ts) != len(hs) or len(ts) != len(cs) or not (2 <= len(ts) <= 12):
            return u.inv(tid, "bad_field")
        tv = []
        hv = []
        cv = []
        for x in ts:
            v = u.int_in(x, -60, 80)
            if v is None:
                return u.inv(tid, "bad_field")
            tv.append(v)
        for x in hs:
            v = u.int_in(x, 1, 8784)
            if v is None:
                return u.inv(tid, "bad_field")
            hv.append(v)
        for x in cs:
            v = u.int_in(x, 100, 600)
            if v is None:
                return u.inv(tid, "bad_field")
            cv.append(v)
        ua = u.int_in(d["ua"], 1, 100000)
        ep = u.int_in(d["e_cents"], 1, 100)
        gp = u.int_in(d["g_cents"], 1, 1000)
        eff = u.int_in(d["eff_pct"], 1, 100)
        if ua is None or ep is None or gp is None or eff is None:
            return u.inv(tid, "bad_field")
        btu = 0
        kwh = 0
        for i in range(len(tv)):
            dt = 65 - tv[i]
            if dt < 0:
                dt = 0
            qh = ua * dt
            btu += qh * hv[i]
            if dt > 0:
                kwh += u.div_he(qh * hv[i] * 100, cv[i] * 3412)
        therms = u.div_he(btu, eff * 1000)
        hp_cost = kwh * ep
        bo_cost = therms * gp
        hp_co2 = u.div_he(kwh * 2, 5)
        bo_co2 = u.div_he(therms * 53, 10)
        return {"task_id": tid, "status": "valid", "hp_cost_cents": hp_cost, "boiler_cost_cents": bo_cost, "delta_cost_cents": bo_cost - hp_cost, "hp_co2_kg": hp_co2, "boiler_co2_kg": bo_co2, "delta_tco2e_kg": bo_co2 - hp_co2, "hp_cheaper": hp_cost < bo_cost}

    RENDER_FNS = {
        "mfg-flywheel-inertia-energy-cs": fn_render_flywheel,
        "mfg-glazing-condensation-crf-risk": fn_render_glazing,
        "mfg-gusset-whitmore-block-shear": fn_render_gusset,
        "mfg-hardy-cross-pipe-network": fn_render_hardy,
        "mfg-heatpump-vs-boiler-fuel-parity": fn_render_heatpump,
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
