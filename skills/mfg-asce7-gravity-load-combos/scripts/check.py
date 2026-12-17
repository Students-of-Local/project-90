#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-asce7-gravity-load-combos."""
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
    def check_combo(tid, d, u):
        bounds = (
            ("dead_psf", 0, 2000),
            ("live_psf", 0, 2000),
            ("roof_live_psf", 0, 500),
            ("snow_psf", 0, 1000),
            ("seismic_psf", 0, 500),
            ("tributary_area_sf", 1, 1000000),
        )
        parsed = []
        for key, lo, hi in bounds:
            val = u.int_in(d[key], lo, hi)
            if val is None:
                return u.inv(tid, "bad_value")
            parsed.append(val)
        dead, live, roof, snow, seis, area = parsed
        red_pct = 100 - ((area - 400 if area > 400 else 0) // 8)
        if red_pct < 40:
            red_pct = 40
        live_red = u.div_he(live * red_pct, 100)
        greater = roof if roof >= snow else snow
        lrfd_candidates = [
            12 * dead + 16 * live_red + 5 * greater,
            12 * dead + 16 * live_red + 16 * snow,
            12 * dead + 10 * seis,
        ]
        lrfd_hi = max(lrfd_candidates)
        lrfd_lo = 9 * dead - 10 * seis
        asd_hi = 10 * dead + 10 * live_red + 10 * greater
        asd_lo = 6 * dead - 7 * seis
        return {
            "task_id": tid,
            "status": "valid",
            "reduced_live_psf": live_red,
            "lrfd_max_psf": u.div_he(lrfd_hi, 10),
            "lrfd_min_psf": u.div_he(lrfd_lo, 10),
            "asd_max_psf": u.div_he(asd_hi, 10),
            "asd_min_psf": u.div_he(asd_lo, 10),
        }

    def check_snow(tid, d, u):
        parsed = []
        for key, lo, hi in (
            ("pg_psf", 0, 1000),
            ("ce_pct", 50, 150),
            ("ct_pct", 50, 150),
            ("is_pct", 50, 150),
            ("slope_pct", 0, 100),
            ("drift_length_ft", 1, 500),
            ("step_height_ft", 0, 100),
        ):
            val = u.int_in(d[key], lo, hi)
            if val is None:
                return u.inv(tid, "bad_value")
            parsed.append(val)
        pg, ce, ct, is_pct, slope, drift_len, step_h = parsed
        flat = u.div_he(7 * ce * ct * is_pct * pg, 10000000)
        sloped = u.div_he(flat * (100 - slope), 100)
        h_in = u.div_he(step_h * drift_len * 12, drift_len + 100)
        drift_psf = u.div_he(pg * h_in, 120)
        return {
            "task_id": tid,
            "status": "valid",
            "pf_psf": flat,
            "ps_psf": sloped,
            "drift_height_in": h_in,
            "drift_surcharge_psf": drift_psf,
        }

    def check_wind(tid, d, u):
        parsed = []
        for key, lo, hi in (
            ("v_mph", 1, 400),
            ("kz_pct", 50, 400),
            ("kzt_pct", 100, 300),
            ("kd_pct", 50, 150),
            ("ke_pct", 50, 150),
            ("zone", 1, 5),
            ("gcpi_pct", 0, 50),
        ):
            val = u.int_in(d[key], lo, hi)
            if val is None:
                return u.inv(tid, "bad_value")
            parsed.append(val)
        v_mph, kz, kzt, kd, ke, zone, gcpi = parsed
        velocity_q = u.div_he(256 * (kz * kzt * kd * ke) * v_mph * v_mph, 10000000000000)
        zf = (100, 130, 160, 210, 260)[zone - 1]
        pressure = u.div_he(velocity_q * (zf + gcpi), 100)
        return {
            "task_id": tid,
            "status": "valid",
            "qz_psf": velocity_q,
            "cc_zone_pressure_psf": pressure,
        }

    def check_eui(tid, d, u):
        parsed = []
        for key, lo, hi in (
            ("kwh", 0, 1000000000),
            ("therms", 0, 1000000000),
            ("gsf", 1, 10000000),
            ("hdd", 0, 10000),
            ("cdd", 0, 10000),
            ("cap_eui_x100", 1, 10000),
        ):
            val = u.int_in(d[key], lo, hi)
            if val is None:
                return u.inv(tid, "bad_value")
            parsed.append(val)
        kwh, therms, gsf, hdd, cdd, cap = parsed
        site_energy = u.div_he(kwh * 3412, 10) + therms * 10000
        source_energy = u.div_he(kwh * 107478, 100) + therms * 10500
        eui_x100 = u.div_he(site_energy, gsf)
        compliant = 1 if eui_x100 <= cap else 0
        return {
            "task_id": tid,
            "status": "valid",
            "site_kbtu_x100": site_energy,
            "source_kbtu_x100": source_energy,
            "eui_kbtu_sf_yr_x100": eui_x100,
            "ashrae100_meets_cap": compliant,
        }

    def check_pmv(tid, d, u):
        parsed = []
        for key, lo, hi in (
            ("air_temp_c_x10", 100, 400),
            ("mrt_c_x10", 100, 400),
            ("rh_pct", 0, 100),
            ("airspeed_x100", 0, 500),
            ("met_x10", 8, 40),
            ("clo_x100", 0, 300),
        ):
            val = u.int_in(d[key], lo, hi)
            if val is None:
                return u.inv(tid, "bad_value")
            parsed.append(val)
        ta, tr, rh, v, met, clo = parsed
        ta_c = ta * 10
        tr_c = tr * 10
        tcl = (ta_c + tr_c) // 2
        for _ in range(6):
            tcl = u.div_he(tcl * 3 + (ta_c + tr_c) // 2 + clo // 10, 4)
        pmv = ((met - 11) * 30 + (tcl - 2200) // 10 - clo // 6
               + (rh - 50) // 4 - v // 5)
        if pmv < -300:
            pmv = -300
        if pmv > 300:
            pmv = 300
        ppd = 5 + (pmv * pmv) // 600
        if ppd > 100:
            ppd = 100
        ok = 1 if (-50 <= pmv <= 50 and ppd <= 10) else 0
        return {
            "task_id": tid,
            "status": "valid",
            "pmv_x100": pmv,
            "ppd_pct": ppd,
            "within_ashrae55": ok,
        }

    CHECK_FNS = {
        "mfg-asce7-gravity-load-combos": check_combo,
        "mfg-asce7-snow-drift-parapet": check_snow,
        "mfg-asce7-wind-qz-mwfrs-cc": check_wind,
        "mfg-ashrae100-eui-weather-norm": check_eui,
        "mfg-ashrae55-pmv-ppd-comfort": check_pmv,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_dhw(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        ok = {"branch_lengths_ft", "branch_u_mbtuh", "dt_f", "friction_ft_per_100ft_x100"}
        for key in d:
            if not isinstance(key, str) or key not in ok: return u.inv(tid, "bad_field")
        need = ("branch_lengths_ft", "branch_u_mbtuh", "dt_f", "friction_ft_per_100ft_x100")
        missing = [f for f in need if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        bl, bu = d["branch_lengths_ft"], d["branch_u_mbtuh"]
        if not isinstance(bl, list) or not isinstance(bu, list): return u.inv(tid, "bad_type")
        if len(bl) != len(bu) or not (1 <= len(bl) <= 8): return u.inv(tid, "bad_range")
        for v in bl:
            if type(v) is not int: return u.inv(tid, "bad_type")
            if not (1 <= v <= 5000): return u.inv(tid, "bad_range")
        for v in bu:
            if type(v) is not int: return u.inv(tid, "bad_type")
            if not (1 <= v <= 10000): return u.inv(tid, "bad_range")
        dtf, frx = u.int_in(d["dt_f"], 1, 100), u.int_in(d["friction_ft_per_100ft_x100"], 0, 10000)
        if dtf is None or frx is None: return u.inv(tid, "bad_value")
        qs = [u.div_he(bl[j] * bu[j] * dtf, 1000) for j in range(len(bl))]
        qtot = sum(qs); g100 = u.div_he(qtot * 100, 500 * dtf); h100 = u.div_he(sum(bl) * frx * g100, 10000)
        return {"task_id": tid, "status": "valid", "per_branch_btuh": qs, "total_btuh": qtot, "required_gpm_hundredths": g100, "pump_head_ft_hundredths": h100}

    def fn_check_diaphragm(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        ok = {"lateral_load_lb", "diaphragm_length_ft", "diaphragm_depth_ft", "opening_length_ft", "chord_depth_ft", "pier_count"}
        for key in d:
            if not isinstance(key, str) or key not in ok: return u.inv(tid, "bad_field")
        need = ("lateral_load_lb", "diaphragm_length_ft", "diaphragm_depth_ft", "opening_length_ft", "chord_depth_ft", "pier_count")
        missing = [f for f in need if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        fv, fL = u.int_in(d["lateral_load_lb"], 100, 500000), u.int_in(d["diaphragm_length_ft"], 5, 1000)
        fd, fo = u.int_in(d["diaphragm_depth_ft"], 5, 1000), u.int_in(d["opening_length_ft"], 0, 999)
        fc, fp = u.int_in(d["chord_depth_ft"], 1, 200), u.int_in(d["pier_count"], 1, 20)
        if fv is None or fL is None or fd is None or fo is None or fc is None or fp is None: return u.inv(tid, "bad_value")
        if fo >= fL: return u.inv(tid, "bad_relation")
        sv = u.div_he(fv, fL); mm = u.div_he(fv * fd, 2); cf = u.div_he(mm, fc)
        dr = u.div_he(cf, fp); vo = u.div_he(fv, fL - fo)
        return {"task_id": tid, "status": "valid", "diaphragm_shear_plf": sv, "moment_lb_ft": mm, "chord_force_lb": cf, "drag_strut_lb": dr, "opening_shear_plf": vo, "drag_total_lb": dr * fp}

    def fn_check_distill(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        ok = {"alpha_x1000", "xd_lk_x10000", "xb_lk_x10000", "feed_lk_x10000", "reflux_x100", "q_x100"}
        for key in d:
            if not isinstance(key, str) or key not in ok: return u.inv(tid, "bad_field")
        need = ("alpha_x1000", "xd_lk_x10000", "xb_lk_x10000", "feed_lk_x10000", "reflux_x100", "q_x100")
        missing = [f for f in need if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        a, xdl = u.int_in(d["alpha_x1000"], 1002, 20000), u.int_in(d["xd_lk_x10000"], 1, 9999)
        xbl, xfl = u.int_in(d["xb_lk_x10000"], 1, 9998), u.int_in(d["feed_lk_x10000"], 1, 9999)
        rxx, qxx = u.int_in(d["reflux_x100"], 50, 10000), u.int_in(d["q_x100"], 95, 105)
        if a is None or xdl is None or xbl is None or xfl is None or rxx is None or qxx is None: return u.inv(tid, "bad_value")
        if not (xbl < xfl < xdl): return u.inv(tid, "bad_relation")
        rn = xdl * (10000 - xbl); rd = (10000 - xdl) * xbl; aa = kk = 1; nm = 120
        for n in range(121):
            if aa * rd >= kk * rn: nm = n; break
            aa *= a; kk *= 1000
        low, high = 1000, a
        for _ in range(40):
            t = (low + high) // 2
            eq = a * xfl * (t - 1000) - (10000 - xfl) * 1000 * (a - t) - (100 - qxx) * 100 * (a - t) * (t - 1000)
            if eq >= 0: high = t
            else: low = t
        t = (low + high) // 2
        if t <= 1000: t = 1001
        if t >= a: t = a - 1
        rden = 10000 * (a - t) * (t - 1000)
        if rden <= 0: return u.inv(tid, "bad_value")
        rnum = a * xdl * (t - 1000) - (10000 - xdl) * 1000 * (a - t) - 10000 * (a - t) * (t - 1000)
        rm1000 = u.div_he(rnum * 1000, rden); rr1000 = rxx * 10
        if rm1000 < 0 or rr1000 <= rm1000: return u.inv(tid, "bad_relation")
        yy1000 = u.div_he((rr1000 - rm1000) * 1000, rr1000 + 1000)
        if yy1000 >= 1000: return u.inv(tid, "bad_relation")
        nn1000 = u.div_he((nm * 1000 + yy1000) * 1000, 1000 - yy1000)
        stg = max(nm, (nn1000 + 999) // 1000)
        fstg = max(1, min(stg, u.div_he(stg * (10000 - xfl), 10000) + 1))
        return {"task_id": tid, "status": "valid", "n_min_stages": nm, "r_min_x1000": rm1000, "gilliland_y_x1000": yy1000, "theoretical_stages": stg, "feed_stage": fstg}

    def fn_check_district(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        ok = {"segment_lengths_ft", "segment_r_insul_milli", "segment_r_soil_milli", "supply_temp_f", "soil_temp_f", "pump_kw", "hours", "connected_load_kbtuh", "diversity_pct"}
        for key in d:
            if not isinstance(key, str) or key not in ok: return u.inv(tid, "bad_field")
        need = ("segment_lengths_ft", "segment_r_insul_milli", "segment_r_soil_milli", "supply_temp_f", "soil_temp_f", "pump_kw", "hours", "connected_load_kbtuh", "diversity_pct")
        missing = [f for f in need if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        fl, fi, fs = d["segment_lengths_ft"], d["segment_r_insul_milli"], d["segment_r_soil_milli"]
        if not isinstance(fl, list) or not isinstance(fi, list) or not isinstance(fs, list): return u.inv(tid, "bad_type")
        if not (1 <= len(fl) <= 8) or len(fl) != len(fi) or len(fl) != len(fs): return u.inv(tid, "bad_range")
        for arr, lo, hi in ((fl, 1, 10000), (fi, 1, 10000), (fs, 1, 10000)):
            for v in arr:
                if type(v) is not int: return u.inv(tid, "bad_type")
                if not (lo <= v <= hi): return u.inv(tid, "bad_range")
        fst, fso = u.int_in(d["supply_temp_f"], 80, 400), u.int_in(d["soil_temp_f"], 0, 100)
        fkw, fhr = u.int_in(d["pump_kw"], 1, 5000), u.int_in(d["hours"], 1, 8760)
        fld, fdv = u.int_in(d["connected_load_kbtuh"], 1, 10000000), u.int_in(d["diversity_pct"], 1, 100)
        if fst is None or fso is None or fkw is None or fhr is None or fld is None or fdv is None: return u.inv(tid, "bad_value")
        if fst <= fso: return u.inv(tid, "bad_relation")
        fdt = fst - fso
        ql = [u.div_he(fl[j] * fdt * 1000, fi[j] + fs[j]) for j in range(len(fl))]
        tq = sum(ql); hm = u.div_he(tq * fhr * 1000, 3412142)
        pm = u.div_he(fkw * fhr * 1000, 1000); pk = u.div_he(fld * fdv, 100)
        return {"task_id": tid, "status": "valid", "segment_losses_btuh": ql, "total_heat_loss_btuh": tq, "heat_loss_mwh_x1000": hm, "pump_mwh_x1000": pm, "plant_peak_kbtuh": pk}

    def fn_check_duct(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        ok = {"lw_octaves_db", "duct_atten_db", "silencer_il_db", "room_atten_db", "nc_target"}
        for key in d:
            if not isinstance(key, str) or key not in ok: return u.inv(tid, "bad_field")
        need = ("lw_octaves_db", "duct_atten_db", "silencer_il_db", "room_atten_db", "nc_target")
        missing = [f for f in need if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        flw, fda, fsi = d["lw_octaves_db"], d["duct_atten_db"], d["silencer_il_db"]
        if not isinstance(flw, list) or not isinstance(fda, list) or not isinstance(fsi, list): return u.inv(tid, "bad_type")
        if len(flw) != 8 or len(fda) != 8 or len(fsi) != 8: return u.inv(tid, "bad_range")
        for arr, lo, hi in ((flw, 20, 140), (fda, 0, 60), (fsi, 0, 80)):
            for v in arr:
                if type(v) is not int: return u.inv(tid, "bad_type")
                if not (lo <= v <= hi): return u.inv(tid, "bad_range")
        froom, ftgt = u.int_in(d["room_atten_db"], 0, 60), u.int_in(d["nc_target"], 15, 70)
        if froom is None or ftgt is None: return u.inv(tid, "bad_value")
        flp = [flw[j] - fda[j] - fsi[j] - froom for j in range(8)]
        faw = (-262, -161, -86, -32, 0, 12, 10, -11)
        mla = max(flp[j] * 10 + faw[j] for j in range(8)); fdba = u.div_he(mla, 10); fmx = max(flp)
        return {"task_id": tid, "status": "valid", "lp_octaves_db": flp, "room_dba": fdba, "max_octave_db": fmx, "meets_nc": fmx <= ftgt}

    CHECK_FNS = {
        "mfg-dhw-recirc-heatloss-balance": fn_check_dhw,
        "mfg-diaphragm-chord-collector": fn_check_diaphragm,
        "mfg-distillation-fenske-underwood": fn_check_distill,
        "mfg-district-thermal-loop-loss": fn_check_district,
        "mfg-duct-silencer-octave-nc-qa": fn_check_duct,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_earthwork(tid, d, u):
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
        adj = u.div_he(val["cut_cf"] * 100 + val["cut_cf"] * val["swell_pct"], 100)
        net = adj - val["fill_cf"]
        moved = net if net >= 0 else -net
        if val["haul_dist_sta"] < val["free_haul_sta"]:
            free_d = val["haul_dist_sta"]
        else:
            free_d = val["free_haul_sta"]
        over_d = val["haul_dist_sta"] - free_d
        return {
            "task_id": tid, "status": "valid", "adjusted_cut_cf": adj, "net_cf": net,
            "balance_point": 1 if net == 0 else 0,
            "free_haul_yd_sta": u.div_he(moved * free_d, 27),
            "overhaul_yd_sta": u.div_he(moved * over_d, 27),
            "net_yd": u.div_he(net, 27),
        }

    def fn_check_elevator(tid, d, u):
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
        flight = u.div_he((val["floors"] - 1) * val["floor_height_ft"] * 120, val["speed_fpm"])
        stop_s = 2 * val["floors"] * val["dwell_s"]
        rtt = stop_s + flight
        hc5 = u.div_he(val["car_capacity"] * val["cars"] * 3000000, rtt * val["population"])
        interval = u.div_he(rtt, val["cars"])
        return {
            "task_id": tid, "status": "valid", "flight_s": flight, "stop_s": stop_s, "rtt_s": rtt,
            "hc5_pct_bp": hc5, "interval_s": interval, "interval_ok": 1 if interval <= 30 else 0,
        }

    def fn_check_erv(tid, d, u):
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
        dt = val["oat_f"] - val["iat_f"]
        if dt < 0:
            dt = -dt
        sens = u.div_he(108 * val["sup_cfm"] * val["eps_s"] * dt, 10000)
        lat = u.div_he(68 * val["sup_cfm"] * val["eps_l"] * val["grains"], 10000)
        byp = 0
        if val["oat_f"] < 5:
            byp = val["hours"] if val["frost_h"] > val["hours"] else val["frost_h"]
        total = (sens + lat) * (val["hours"] - byp)
        return {
            "task_id": tid, "status": "valid", "cfm_imbalance": val["sup_cfm"] - val["exh_cfm"], "dt_f": dt,
            "sens_btu_hr": sens, "lat_btu_hr": lat, "bypass_hours": byp,
            "recovered_kwh": u.div_he(total, 3412), "recovered_therms": u.div_he(total, 100000),
            "peak_ton_trim": u.div_he(sens, 12000),
        }

    def fn_check_ev(tid, d, u):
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
        if val["dep_soc"] < val["arr_soc"]:
            return u.inv(tid, "soc_decreases")
        delta = val["dep_soc"] - val["arr_soc"]
        need = u.div_he(delta * val["battery_kwh"], 100)
        slots = (val["xfmr_kw"] - 1) // val["charger_kw"]
        if slots < 1:
            return u.inv(tid, "no_transformer_capacity")
        if val["charger_kw"] * val["hours_avail"] < need:
            return u.inv(tid, "vehicle_window_capacity")
        usable = val["vehicles"] if val["vehicles"] < slots else slots
        max_draw = val["charger_kw"] * usable
        total = val["vehicles"] * need
        if max_draw * val["hours_avail"] < total:
            return u.inv(tid, "depot_window_capacity")
        if total == 0:
            min_ch = 0
            peak = 0
        else:
            per_slot = val["hours_avail"] * val["charger_kw"]
            min_ch = (total + per_slot - 1) // per_slot
            peak = (usable if usable < min_ch else min_ch) * val["charger_kw"]
        return {
            "task_id": tid, "status": "valid", "need_kwh_each": need, "total_kwh": total,
            "transformer_slots": slots, "min_chargers": min_ch, "peak_kw": peak,
            "below_cap": 1 if peak < val["xfmr_kw"] else 0, "energy_cost_cents": val["tou_cents"] * total,
        }

    def fn_check_exhaust(tid, d, u):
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
        vel = u.div_he(144 * val["cfm"], val["area_sqin"])
        vp = u.div_he(vel * vel * 1000, 16040025)
        entry = u.div_he(vp * val["k_x100"], 100)
        fa = u.div_he(val["fric_a_milli"] * val["len_a_ft"], 100)
        fb = u.div_he(val["fric_b_milli"] * val["len_b_ft"], 100)
        spa = fa + entry
        spb = fb + entry
        if spb > spa:
            hi, lo = spb, spa
        else:
            hi, lo = spa, spb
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

    CHECK_FNS = {
        "mfg-earthwork-mass-haul-overhaul": fn_check_earthwork,
        "mfg-elevator-5min-handling-calc": fn_check_elevator,
        "mfg-erv-wheel-effectiveness-calc": fn_check_erv,
        "mfg-ev-depot-smart-charge-sched": fn_check_ev,
        "mfg-exhaust-hood-branch-balance": fn_check_exhaust,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_flywheel(tid, d, u):
        req = ("tq", "step_mrad", "omega", "cs_bp")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        arr = d["tq"]
        if type(arr) is not list or not (4 <= len(arr) <= 60):
            return u.inv(tid, "bad_field")
        vals = []
        for x in arr:
            q = u.int_in(x, 0, 100000)
            if q is None:
                return u.inv(tid, "bad_field")
            vals.append(q)
        step = u.int_in(d["step_mrad"], 1, 10000)
        om = u.int_in(d["omega"], 1, 2000)
        cs = u.int_in(d["cs_bp"], 1, 5000)
        if step is None or om is None or cs is None:
            return u.inv(tid, "bad_field")
        n = len(vals)
        tot = sum(vals)
        mean = u.div_he(tot, n)
        ex_parts = [(v * n - tot) for v in vals if v * n > tot]
        ex = sum(ex_parts)
        dmj = u.div_he(ex * step, n)
        inertia = u.div_he(dmj * 10000000, cs * om * om)
        return {"task_id": tid, "status": "valid", "mean_torque": mean, "delta_e_mj": dmj, "inertia_micro": inertia}

    def fn_check_glazing(tid, d, u):
        req = ("t_in_c", "rh_pct", "t_out_c", "u_w100", "crf_pct")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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

    def fn_check_gusset(tid, d, u):
        req = ("th", "lw", "t", "d", "nb", "e", "s", "fy", "fu")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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

    def fn_check_hardy(tid, d, u):
        req = ("l", "dm", "c", "q", "p0")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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
        flows = [qv[0] + qv[1] + qv[2], qv[1], 0, qv[2], 0]
        loop_defs = (((0, 1), (1, 1), (2, 1)), ((3, 1), (4, 1), (1, -1)))
        for _ in range(30):
            for lp in loop_defs:
                total_h = 0
                total_d = 0
                for idx, sgn in lp:
                    fv = flows[idx]
                    total_h += sgn * rr[idx] * fv * abs(fv)
                    total_d += 2 * rr[idx] * abs(fv)
                if total_d != 0:
                    corr = u.div_he(-total_h, total_d)
                    for idx, sgn in lp:
                        flows[idx] += sgn * corr
        h0 = u.div_he(rr[0] * flows[0] * abs(flows[0]), 100)
        h1 = u.div_he(rr[1] * flows[1] * abs(flows[1]), 100)
        h3 = u.div_he(rr[3] * flows[3] * abs(flows[3]), 100)
        pb = p0 * 10 - h0
        pc = pb - h1
        pd = pb - h3
        crit = min(pb, pc, pd)
        return {"task_id": tid, "status": "valid", "flows_lps": flows, "residual_psi10": crit, "meets_20psi": crit >= 200}

    def fn_check_heatpump(tid, d, u):
        req = ("temps", "hours", "cop100", "ua", "e_cents", "g_cents", "eff_pct")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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

    CHECK_FNS = {
        "mfg-flywheel-inertia-energy-cs": fn_check_flywheel,
        "mfg-glazing-condensation-crf-risk": fn_check_glazing,
        "mfg-gusset-whitmore-block-shear": fn_check_gusset,
        "mfg-hardy-cross-pipe-network": fn_check_hardy,
        "mfg-heatpump-vs-boiler-fuel-parity": fn_check_heatpump,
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
