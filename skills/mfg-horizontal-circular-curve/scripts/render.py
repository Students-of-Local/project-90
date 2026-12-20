#!/usr/bin/env python3
"""Deterministic renderer for mfg-horizontal-circular-curve."""
from __future__ import annotations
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
  "mfg-horizontal-circular-curve": "mfg-horizontal-circular-curve",
  "mfg-ibc-ch29-plumbing-fixtures": "mfg-ibc-ch29-plumbing-fixtures",
  "mfg-ibc-ch5-allowable-height-area": "mfg-ibc-ch5-allowable-height-area",
  "mfg-ibc-egress-width-exit-sep": "mfg-ibc-egress-width-exit-sep",
  "mfg-ibc-fire-barrier-opening-qa": "mfg-ibc-fire-barrier-opening-qa",
  "mfg-ibc-travel-deadend-path-qa": "mfg-ibc-travel-deadend-path-qa",
  "mfg-iecc-ua-envelope-tradeoff": "mfg-iecc-ua-envelope-tradeoff",
  "mfg-ieee1547-volt-var-q-curve": "mfg-ieee1547-volt-var-q-curve",
  "mfg-ieee519-harmonic-tdd-kfactor": "mfg-ieee519-harmonic-tdd-kfactor",
  "mfg-ieee80-substation-step-touch": "mfg-ieee80-substation-step-touch",
  "mfg-ro-membrane-recovery-osmotic": "mfg-ro-membrane-recovery-osmotic",
  "mfg-rusle-soil-loss-silt-fence": "mfg-rusle-soil-loss-silt-fence",
  "mfg-sabine-rt60-acoustic-calc": "mfg-sabine-rt60-acoustic-calc",
  "mfg-sanitary-sewer-harmon-peak": "mfg-sanitary-sewer-harmon-peak",
  "mfg-scrubber-packed-htl-flood": "mfg-scrubber-packed-htl-flood",
  "mfg-tms402-masonry-wall-pm-qa": "mfg-tms402-masonry-wall-pm-qa",
  "mfg-transformer-dga-duval-rogers": "mfg-transformer-dga-duval-rogers",
  "mfg-uav-breguet-stall-wing-load": "mfg-uav-breguet-stall-wing-load",
  "mfg-ups-battery-peukert-runtime": "mfg-ups-battery-peukert-runtime",
  "mfg-uscs-aashto-soil-classify": "mfg-uscs-aashto-soil-classify"
}
REQ_FIELDS = {
  "mfg-horizontal-circular-curve": [
    "delta_deg",
    "radius_ft",
    "speed_mph",
    "e_pct",
    "station_pi_ft"
  ],
  "mfg-ibc-ch29-plumbing-fixtures": [
    "occupancy",
    "male_occ",
    "female_occ"
  ],
  "mfg-ibc-ch5-allowable-height-area": [
    "construction",
    "occupancy",
    "frontage_pct",
    "street_width_ft",
    "sprinklered",
    "stories",
    "proposed_area_sqft"
  ],
  "mfg-ibc-egress-width-exit-sep": [
    "occupant_load",
    "sprinklered",
    "stair_width_cin",
    "door_width_cin",
    "exits",
    "diagonal_ft",
    "exit_sep_ft"
  ],
  "mfg-ibc-fire-barrier-opening-qa": [
    "wall_rating_hr",
    "door_rating_min",
    "damper_type",
    "damper_rating_min"
  ],
  "mfg-ibc-travel-deadend-path-qa": [
    "rooms",
    "edges",
    "exits",
    "sprinklered",
    "dead_end_ft",
    "common_path_ft"
  ],
  "mfg-iecc-ua-envelope-tradeoff": [
    "climate_zone",
    "assemblies",
    "baseline_ua_milli"
  ],
  "mfg-ieee1547-volt-var-q-curve": [
    "s_kva",
    "p_kw",
    "v_milli",
    "f_milli",
    "v1_milli",
    "v2_milli",
    "v3_milli",
    "v4_milli",
    "qmax_kvar",
    "f_start_milli",
    "f_end_milli",
    "p_min_kw"
  ],
  "mfg-ieee519-harmonic-tdd-kfactor": [
    "i1_a",
    "isc_a",
    "il_a",
    "harmonics"
  ],
  "mfg-ieee80-substation-step-touch": [
    "rho_ohmm",
    "rho_s_ohmm",
    "cs_x1000",
    "tf_ms",
    "grid_l_m",
    "grid_w_m",
    "nx",
    "ny",
    "n_rods",
    "rod_len_m",
    "if_a"
  ],
  "mfg-ro-membrane-recovery-osmotic": [
    "tds_mg_l",
    "perm_tds_mg_l",
    "temp_c",
    "area_sqft",
    "pressure_psi",
    "feed_gpd",
    "perm_gpd",
    "spec_gfd"
  ],
  "mfg-rusle-soil-loss-silt-fence": [
    "r_x100",
    "k_x100",
    "ls_x100",
    "c_x100",
    "p_x100",
    "acres",
    "fence_ft",
    "fence_limit_ft"
  ],
  "mfg-sabine-rt60-acoustic-calc": [
    "volume_cuft",
    "surface_sqft",
    "a500_x100",
    "a1000_x100",
    "a2000_x100"
  ],
  "mfg-sanitary-sewer-harmon-peak": [
    "pipe_diameter_in",
    "slope_x1000"
  ],
  "mfg-scrubber-packed-htl-flood": [
    "gas_acfm",
    "liquid_gpm",
    "fp",
    "henry_k_x100",
    "hog_x10",
    "nog_x10",
    "diam_x10"
  ],
  "mfg-tms402-masonry-wall-pm-qa": [
    "h_in",
    "t_in",
    "d_in",
    "P_lb",
    "Mu_lb_in",
    "As_mil",
    "fy_psi",
    "f_m_psi"
  ],
  "mfg-transformer-dga-duval-rogers": [
    "h2_ppm",
    "ch4_ppm",
    "c2h2_ppm",
    "c2h4_ppm",
    "c2h6_ppm"
  ],
  "mfg-uav-breguet-stall-wing-load": [
    "mtow_g",
    "wing_cm2",
    "clmax_milli",
    "ld_ratio",
    "thrust_n",
    "speed_mps",
    "battery_wh",
    "eta_permille",
    "sfc_g_per_kwh",
    "fuel_g"
  ],
  "mfg-ups-battery-peukert-runtime": [
    "load_kw",
    "pf_permille",
    "inv_eff_permille",
    "aging_permille",
    "temp_permille",
    "cells_series",
    "cell_wh",
    "sla_min"
  ],
  "mfg-uscs-aashto-soil-classify": [
    "soil_rows"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-horizontal-circular-curve": [
    "delta_deg",
    "e_pct",
    "radius_ft",
    "speed_mph",
    "station_pi_ft"
  ],
  "mfg-ibc-ch29-plumbing-fixtures": [
    "female_occ",
    "male_occ",
    "occupancy"
  ],
  "mfg-ibc-ch5-allowable-height-area": [
    "construction",
    "frontage_pct",
    "occupancy",
    "proposed_area_sqft",
    "sprinklered",
    "stories",
    "street_width_ft"
  ],
  "mfg-ibc-egress-width-exit-sep": [
    "diagonal_ft",
    "door_width_cin",
    "exit_sep_ft",
    "exits",
    "occupant_load",
    "sprinklered",
    "stair_width_cin"
  ],
  "mfg-ibc-fire-barrier-opening-qa": [
    "damper_rating_min",
    "damper_type",
    "door_rating_min",
    "wall_rating_hr"
  ],
  "mfg-ibc-travel-deadend-path-qa": [
    "common_path_ft",
    "dead_end_ft",
    "edges",
    "exits",
    "rooms",
    "sprinklered"
  ],
  "mfg-iecc-ua-envelope-tradeoff": [
    "assemblies",
    "baseline_ua_milli",
    "climate_zone"
  ],
  "mfg-ieee1547-volt-var-q-curve": [
    "f_end_milli",
    "f_milli",
    "f_start_milli",
    "p_kw",
    "p_min_kw",
    "qmax_kvar",
    "s_kva",
    "v1_milli",
    "v2_milli",
    "v3_milli",
    "v4_milli",
    "v_milli"
  ],
  "mfg-ieee519-harmonic-tdd-kfactor": [
    "harmonics",
    "i1_a",
    "il_a",
    "isc_a"
  ],
  "mfg-ieee80-substation-step-touch": [
    "cs_x1000",
    "grid_l_m",
    "grid_w_m",
    "if_a",
    "n_rods",
    "nx",
    "ny",
    "rho_ohmm",
    "rho_s_ohmm",
    "rod_len_m",
    "tf_ms"
  ],
  "mfg-ro-membrane-recovery-osmotic": [
    "area_sqft",
    "feed_gpd",
    "perm_gpd",
    "perm_tds_mg_l",
    "pressure_psi",
    "spec_gfd",
    "tds_mg_l",
    "temp_c"
  ],
  "mfg-rusle-soil-loss-silt-fence": [
    "acres",
    "c_x100",
    "fence_ft",
    "fence_limit_ft",
    "k_x100",
    "ls_x100",
    "p_x100",
    "r_x100"
  ],
  "mfg-sabine-rt60-acoustic-calc": [
    "a1000_x100",
    "a2000_x100",
    "a500_x100",
    "surface_sqft",
    "volume_cuft"
  ],
  "mfg-sanitary-sewer-harmon-peak": [
    "pipe_diameter_in",
    "sewershed_csv",
    "sewershed_rows",
    "slope_x1000"
  ],
  "mfg-scrubber-packed-htl-flood": [
    "diam_x10",
    "fp",
    "gas_acfm",
    "henry_k_x100",
    "hog_x10",
    "liquid_gpm",
    "nog_x10"
  ],
  "mfg-tms402-masonry-wall-pm-qa": [
    "As_mil",
    "Mu_lb_in",
    "P_lb",
    "d_in",
    "f_m_psi",
    "fy_psi",
    "h_in",
    "t_in"
  ],
  "mfg-transformer-dga-duval-rogers": [
    "c2h2_ppm",
    "c2h4_ppm",
    "c2h6_ppm",
    "ch4_ppm",
    "h2_ppm"
  ],
  "mfg-uav-breguet-stall-wing-load": [
    "battery_wh",
    "clmax_milli",
    "eta_permille",
    "fuel_g",
    "ld_ratio",
    "mtow_g",
    "sfc_g_per_kwh",
    "speed_mps",
    "thrust_n",
    "wing_cm2"
  ],
  "mfg-ups-battery-peukert-runtime": [
    "aging_permille",
    "cell_wh",
    "cells_series",
    "inv_eff_permille",
    "load_kw",
    "pf_permille",
    "sla_min",
    "temp_permille"
  ],
  "mfg-uscs-aashto-soil-classify": [
    "lab_csv",
    "soil_rows"
  ]
}.items()}
CSV_MODES = {
  "mfg-sanitary-sewer-harmon-peak": [
    "sewershed_rows",
    "sewershed_csv"
  ],
  "mfg-uscs-aashto-soil-classify": [
    "soil_rows",
    "lab_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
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
        return _check_envelope(tid, {})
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
    def fn_curve_render(tid, d, u):
        delta = u.int_in(d.get("delta_deg"), 1, 179)
        rad = u.int_in(d.get("radius_ft"), 10, 100000)
        spd = u.int_in(d.get("speed_mph"), 5, 100)
        ep = u.int_in(d.get("e_pct"), 0, 12)
        sta = u.int_in(d.get("station_pi_ft"), 0, 1000000)
        if delta is None or rad is None or spd is None or ep is None or sta is None:
            return u.inv(tid, "bad_int")
        S = 1000000000000000
        PI = 3141592653589793

        def sn(a):
            a %= 3600
            sign = 1
            if a > 1800:
                sign = -1
                a = 3600 - a
            if a > 900:
                a = 1800 - a
            x = u.div_he(a * PI, 1800)
            x2 = u.div_he(x * x, S)
            term = x
            s = x
            for k in range(1, 12):
                term = -u.div_he(term * x2, (2 * k) * (2 * k + 1) * S)
                s += term
            return sign * s

        sd = sn(delta * 10)
        sh = sn(delta * 5)
        cd = sn(900 - delta * 10)
        ch = sn(900 - delta * 5)
        if S + cd <= 0 or ch <= 0:
            return u.inv(tid, "bad_int")
        T = u.div_he(rad * sd, S + cd)
        L = u.div_he(rad * delta * PI, 180 * S)
        LC = u.div_he(2 * rad * sh, S)
        E = u.div_he(rad * (S - ch), ch)
        M = u.div_he(rad * (S - ch), S)
        pc = sta - T
        pt = pc + L
        runoff = 48 * ep
        return {
            "task_id": tid,
            "status": "valid",
            "T_ft": T,
            "L_ft": L,
            "LC_ft": LC,
            "E_ft": E,
            "M_ft": M,
            "pc_station_ft": pc,
            "pt_station_ft": pt,
            "chord_deflection_cdeg": delta * 50,
            "runoff_length_ft": runoff,
            "design_speed_mph": spd,
        }

    def fn_plumb_render(tid, d, u):
        occ = u.str_id(d.get("occupancy"), 16)
        m = u.int_in(d.get("male_occ"), 0, 100000)
        f = u.int_in(d.get("female_occ"), 0, 100000)
        if occ is None:
            return u.inv(tid, "bad_occ")
        if m is None or f is None:
            return u.inv(tid, "bad_int")
        ratios = {
            "A": (125, 200, 0, 500),
            "B": (25, 40, 0, 100),
            "E": (50, 75, 0, 100),
            "F": (50, 75, 100, 100),
            "I": (50, 75, 100, 100),
            "M": (75, 100, 0, 250),
            "R": (20, 20, 20, 100),
            "S": (100, 100, 100, 500),
            "U": (50, 75, 0, 200),
        }
        if occ not in ratios:
            return u.inv(tid, "bad_occ")
        wcr, lavr, shr, fpr = ratios[occ]

        def ceil_div(n, r):
            if n == 0 or r == 0:
                return 0
            return (n + r - 1) // r

        mwc = ceil_div(m, wcr)
        fwc = ceil_div(f, wcr)
        total = m + f
        return {
            "task_id": tid,
            "status": "valid",
            "male_wc": mwc,
            "female_wc": fwc,
            "total_wc": mwc + fwc,
            "max_urinals": (mwc * 2) // 3,
            "lavatories": ceil_div(total, lavr),
            "showers": ceil_div(total, shr),
            "drinking_fountains": ceil_div(total, fpr),
            "total_occupants": total,
        }

    def fn_ibc5_render(tid, d, u):
        ct = u.str_id(d.get("construction"), 8)
        occ = u.str_id(d.get("occupancy"), 4)
        fp = u.int_in(d.get("frontage_pct"), 0, 100)
        sw = u.int_in(d.get("street_width_ft"), 10, 200)
        sp = u.int_in(d.get("sprinklered"), 0, 1)
        st = u.int_in(d.get("stories"), 1, 100)
        ar = u.int_in(d.get("proposed_area_sqft"), 1, 10000000)
        if ct is None or occ is None:
            return u.inv(tid, "bad_enum")
        if fp is None or sw is None or sp is None or st is None or ar is None:
            return u.inv(tid, "bad_int")
        CT = {
            "IA": (40, 640, 100000), "IB": (12, 180, 60000), "IIA": (12, 180, 50000),
            "IIB": (6, 90, 30000), "IIIA": (6, 90, 30000), "IIIB": (4, 75, 20000),
            "IVA": (5, 80, 30000), "IVB": (4, 70, 20000), "VA": (3, 60, 20000),
            "VB": (2, 50, 12000),
        }
        OC = {
            "A": (60, 70, 40), "B": (100, 100, 100), "E": (80, 85, 80),
            "F": (100, 100, 60), "I": (60, 75, 60), "M": (80, 80, 80),
            "R": (100, 95, 60), "S": (90, 90, 60), "U": (100, 100, 80),
        }
        if ct not in CT or occ not in OC:
            return u.inv(tid, "bad_enum")
        bs, bh, ba = CT[ct]
        sm, hm, am = OC[occ]
        allow_st = max(1, (bs * sm) // 100)
        allow_ht = max(10, (bh * hm) // 100)
        base_area = (ba * am) // 100
        inc = u.div_he(max(0, fp - 25) * sw, 30)
        if inc > 50:
            inc = 50
        if inc < 0:
            inc = 0
        sf = 3 if sp == 1 else 1
        allow_area = u.div_he(base_area * (100 + inc) * sf, 100)
        s_ratio = u.div_he(st * 1000000, allow_st)
        a_ratio = u.div_he(ar * 1000000, allow_area)
        if s_ratio > 1000000:
            s_ratio = 1000000
        if a_ratio > 1000000:
            a_ratio = 1000000
        return {
            "task_id": tid,
            "status": "valid",
            "allowable_stories": allow_st,
            "allowable_height_ft": allow_ht,
            "base_area_sqft": base_area,
            "frontage_increase_pct": inc,
            "sprinkler_factor": sf,
            "allowable_area_sqft": allow_area,
            "stories_ratio_ppm": s_ratio,
            "area_ratio_ppm": a_ratio,
            "compliant": 1 if st <= allow_st and ar <= allow_area else 0,
        }

    def fn_egress_render(tid, d, u):
        load = u.int_in(d.get("occupant_load"), 1, 100000)
        sp = u.int_in(d.get("sprinklered"), 0, 1)
        sw = u.int_in(d.get("stair_width_cin"), 0, 100000)
        dw = u.int_in(d.get("door_width_cin"), 0, 100000)
        ex = u.int_in(d.get("exits"), 1, 20)
        dg = u.int_in(d.get("diagonal_ft"), 1, 10000)
        spd = u.int_in(d.get("exit_sep_ft"), 0, 10000)
        if load is None or sp is None or sw is None or dw is None or ex is None or dg is None or spd is None:
            return u.inv(tid, "bad_int")
        req_sw = load * (20 if sp == 1 else 30)
        req_dw = load * (15 if sp == 1 else 20)
        stair_ok = 1 if sw >= req_sw else 0
        door_ok = 1 if dw >= req_dw else 0
        if load <= 49:
            req_ex = 1
        elif load <= 500:
            req_ex = 2
        elif load <= 1000:
            req_ex = 3
        else:
            req_ex = 4
        exits_ok = 1 if ex >= req_ex else 0
        min_sep = u.div_he(dg, 3 if sp == 1 else 2)
        sep_ok = 1 if spd >= min_sep else 0
        return {
            "task_id": tid,
            "status": "valid",
            "stair_required_cin": req_sw,
            "door_required_cin": req_dw,
            "stair_ok": stair_ok,
            "door_ok": door_ok,
            "required_exits": req_ex,
            "exits_ok": exits_ok,
            "min_exit_sep_ft": min_sep,
            "sep_ok": sep_ok,
            "compliant": 1 if stair_ok and door_ok and exits_ok and sep_ok else 0,
        }

    def fn_fire_render(tid, d, u):
        wr = u.int_in(d.get("wall_rating_hr"), 1, 3)
        dr = u.int_in(d.get("door_rating_min"), 0, 240)
        dt = u.str_id(d.get("damper_type"), 8)
        dm = u.int_in(d.get("damper_rating_min"), 0, 240)
        if wr is None or dr is None or dm is None:
            return u.inv(tid, "bad_int")
        if dt is None:
            return u.inv(tid, "bad_enum")
        if dt != "fire" and dt != "smoke":
            return u.inv(tid, "bad_enum")
        if dr not in (20, 45, 90, 180) or dm not in (20, 45, 90, 180):
            return u.inv(tid, "bad_rate")
        req_door = 45 if wr == 1 else (90 if wr == 2 else 180)
        if wr == 3:
            req_damper = 180
            damper_ok = 1 if dt == "fire" and dm >= 180 else 0
        elif wr == 2:
            req_damper = 90
            damper_ok = 1 if dt == "fire" and dm >= 90 else 0
        else:
            req_damper = 20
            damper_ok = 1 if dm >= 20 else 0
        door_ok = 1 if dr >= req_door else 0
        return {
            "task_id": tid,
            "status": "valid",
            "wall_rating_hr": wr,
            "door_rating_min": dr,
            "door_required_min": req_door,
            "door_ok": door_ok,
            "damper_required_min": req_damper,
            "damper_ok": damper_ok,
            "compliant": 1 if door_ok and damper_ok else 0,
        }

    RENDER_FNS = {
        "mfg-horizontal-circular-curve": fn_curve_render,
        "mfg-ibc-ch29-plumbing-fixtures": fn_plumb_render,
        "mfg-ibc-ch5-allowable-height-area": fn_ibc5_render,
        "mfg-ibc-egress-width-exit-sep": fn_egress_render,
        "mfg-ibc-fire-barrier-opening-qa": fn_fire_render,
    }
    return RENDER_FNS


def _init_b1():
    def render_corridor(tid, d, u):
        rooms = d.get("rooms")
        edges = d.get("edges")
        exits = d.get("exits")
        if type(rooms) is not list or not (1 <= len(rooms) <= 40):
            return u.inv(tid, "bad_input")
        if type(edges) is not list or len(edges) > 60:
            return u.inv(tid, "bad_input")
        if type(exits) is not list or not (1 <= len(exits) <= 10):
            return u.inv(tid, "bad_input")
        if type(d.get("sprinklered")) is not bool:
            return u.inv(tid, "bad_input")
        dead = u.int_in(d.get("dead_end_ft"), 0, 5000)
        common = u.int_in(d.get("common_path_ft"), 0, 5000)
        if dead is None or common is None:
            return u.inv(tid, "bad_input")
        nodes = set()
        rset = set()
        for x in rooms:
            s = u.str_id(x, 24)
            if s is None or s in rset:
                return u.inv(tid, "bad_input")
            rset.add(s)
            nodes.add(s)
        adj = {}
        for e in edges:
            if type(e) is not list or len(e) != 3:
                return u.inv(tid, "bad_input")
            a = u.str_id(e[0], 24)
            b = u.str_id(e[1], 24)
            w = u.int_in(e[2], 1, 5000)
            if a is None or b is None or w is None or a == b:
                return u.inv(tid, "bad_input")
            nodes.add(a)
            nodes.add(b)
            adj.setdefault(a, []).append((b, w))
            adj.setdefault(b, []).append((a, w))
        ex = []
        exset = set()
        for x in exits:
            s = u.str_id(x, 24)
            if s is None or s not in nodes or s in exset:
                return u.inv(tid, "bad_input")
            exset.add(s)
            ex.append(s)
        inf = 10**12
        dist = {n: inf for n in nodes}
        for s in ex:
            dist[s] = 0
        todo = set(nodes)
        while todo:
            cur = None
            best = inf
            for n in todo:
                if dist[n] < best:
                    best = dist[n]
                    cur = n
            if cur is None:
                break
            todo.remove(cur)
            for nb, w in adj.get(cur, ()):
                nd = dist[cur] + w
                if nd < dist[nb]:
                    dist[nb] = nd
        shortest = {}
        unreach = []
        for r in sorted(rset):
            if dist[r] >= inf:
                shortest[r] = -1
                unreach.append(r)
            else:
                shortest[r] = dist[r]
        reach = [v for v in shortest.values() if v >= 0]
        maxd = max(reach) if reach else 0
        if d["sprinklered"]:
            cl, tl, dl = 100, 300, 50
        else:
            cl, tl, dl = 75, 200, 20
        c_ok = common <= cl
        t_ok = (not unreach) and maxd <= tl
        d_ok = dead <= dl
        return {
            "task_id": tid,
            "status": "valid",
            "limits": {"common": cl, "travel": tl, "dead_end": dl},
            "shortest_ft": shortest,
            "max_travel_ft": maxd,
            "unreachable": unreach,
            "checks": {"common": c_ok, "travel": t_ok, "dead_end": d_ok},
            "compliant": c_ok and t_ok and d_ok,
        }

    def render_envelope(tid, d, u):
        cz = u.int_in(d.get("climate_zone"), 1, 8)
        ref = u.int_in(d.get("baseline_ua_milli"), 0, 10**12)
        asm = d.get("assemblies")
        if cz is None or ref is None or type(asm) is not list or not (1 <= len(asm) <= 30):
            return u.inv(tid, "bad_input")
        kinds = ("roof", "wall", "slab_edge", "fenestration")
        totals = {k: 0 for k in kinds}
        for item in asm:
            if type(item) is not list or len(item) != 3:
                return u.inv(tid, "bad_input")
            k = item[0]
            if type(k) is not str or k not in kinds:
                return u.inv(tid, "bad_input")
            area = u.int_in(item[1], 1, 200000)
            um = u.int_in(item[2], 1, 5000)
            if area is None or um is None:
                return u.inv(tid, "bad_input")
            totals[k] += area * um
        total = sum(totals.values())
        by_kind = {k: totals[k] for k in kinds if totals[k] > 0}
        return {
            "task_id": tid,
            "status": "valid",
            "climate_zone": cz,
            "ua_prop_milli": total,
            "ua_ref_milli": ref,
            "margin_milli": ref - total,
            "by_kind_milli": by_kind,
            "compliant": total <= ref,
        }

    def render_voltvar(tid, d, u):
        s = u.int_in(d.get("s_kva"), 1, 100000)
        p = u.int_in(d.get("p_kw"), 0, 100000)
        v = u.int_in(d.get("v_milli"), 500, 1500)
        f = u.int_in(d.get("f_milli"), 55000, 65000)
        v1 = u.int_in(d.get("v1_milli"), 500, 1500)
        v2 = u.int_in(d.get("v2_milli"), 500, 1500)
        v3 = u.int_in(d.get("v3_milli"), 500, 1500)
        v4 = u.int_in(d.get("v4_milli"), 500, 1500)
        qmax = u.int_in(d.get("qmax_kvar"), 0, 100000)
        fs = u.int_in(d.get("f_start_milli"), 55000, 65000)
        fe = u.int_in(d.get("f_end_milli"), 55000, 65000)
        pmin = u.int_in(d.get("p_min_kw"), 0, 100000)
        if any(x is None for x in (s, p, v, f, v1, v2, v3, v4, qmax, fs, fe, pmin)):
            return u.inv(tid, "bad_input")
        if not (v1 < v2 <= v3 < v4) or not (fs < fe) or p > s or pmin > p or qmax > s:
            return u.inv(tid, "bad_input")
        if v <= v1:
            q = qmax
        elif v < v2:
            q = u.div_he(qmax * (v2 - v), v2 - v1)
        elif v <= v3:
            q = 0
        elif v < v4:
            q = -u.div_he(qmax * (v - v3), v4 - v3)
        else:
            q = -qmax
        if f <= fs:
            po = p
        elif f >= fe:
            po = pmin
        else:
            po = p - u.div_he((p - pmin) * (f - fs), fe - fs)
        return {
            "task_id": tid,
            "status": "valid",
            "q_kvar": q,
            "p_kw": po,
            "within_kva": po * po + q * q <= s * s,
            "curtailed": po < p,
        }

    def render_harmonics(tid, d, u):
        import math
        i1 = u.int_in(d.get("i1_a"), 1, 100000)
        isc = u.int_in(d.get("isc_a"), 100, 10000000)
        il = u.int_in(d.get("il_a"), 1, 100000)
        har = d.get("harmonics")
        if i1 is None or isc is None or il is None or type(har) is not list or not (1 <= len(har) <= 49):
            return u.inv(tid, "bad_input")
        if isc <= il:
            return u.inv(tid, "bad_input")
        seen = set()
        pairs = []
        for item in har:
            if type(item) is not list or len(item) != 2:
                return u.inv(tid, "bad_input")
            h = u.int_in(item[0], 2, 50)
            cur = u.int_in(item[1], 0, 100000)
            if h is None or cur is None or h in seen:
                return u.inv(tid, "bad_input")
            seen.add(h)
            pairs.append((h, cur))
        if isc < 20 * il:
            lims = (50, 40, 20, 15, 6, 3)
        elif isc < 50 * il:
            lims = (80, 70, 35, 25, 10, 5)
        elif isc < 100 * il:
            lims = (120, 100, 45, 40, 15, 7)
        elif isc < 1000 * il:
            lims = (150, 120, 55, 50, 20, 10)
        else:
            lims = (200, 150, 70, 60, 25, 14)
        rss_sq = 0
        weighted = i1 * i1
        for h, cur in pairs:
            sq = cur * cur
            rss_sq += sq
            weighted += h * h * sq
        tdd_tenths = u.div_he(math.isqrt(rss_sq * 1000000), il)
        viol = []
        for h, cur in pairs:
            if h < 11:
                lim = lims[1]
            elif h < 17:
                lim = lims[2]
            elif h < 23:
                lim = lims[3]
            elif h < 35:
                lim = lims[4]
            else:
                lim = lims[5]
            if h % 2 == 0:
                lim = u.div_he(lim, 4)
            if u.div_he(1000 * cur, il) > lim:
                viol.append(h)
        viol.sort()
        total_sq = i1 * i1 + rss_sq
        kx100 = u.div_he(100 * weighted, total_sq)
        rating = 50
        for r in (1, 4, 9, 13, 20, 26, 40, 50):
            if 100 * r >= kx100:
                rating = r
                break
        return {
            "task_id": tid,
            "status": "valid",
            "tdd_tenths_pct": tdd_tenths,
            "tdd_limit_tenths": lims[0],
            "individual_violations": viol,
            "tdd_ok": tdd_tenths <= lims[0],
            "individual_ok": len(viol) == 0,
            "k_factor_x100": kx100,
            "k_rating": rating,
            "compliant": tdd_tenths <= lims[0] and len(viol) == 0,
        }

    def render_substation(tid, d, u):
        import math
        rho = u.int_in(d.get("rho_ohmm"), 10, 100000)
        rho_s = u.int_in(d.get("rho_s_ohmm"), 10, 100000)
        cs = u.int_in(d.get("cs_x1000"), 100, 1000)
        tf = u.int_in(d.get("tf_ms"), 10, 5000)
        gl = u.int_in(d.get("grid_l_m"), 5, 500)
        gw = u.int_in(d.get("grid_w_m"), 5, 500)
        nx = u.int_in(d.get("nx"), 2, 60)
        ny = u.int_in(d.get("ny"), 2, 60)
        nr = u.int_in(d.get("n_rods"), 0, 100)
        rlen = u.int_in(d.get("rod_len_m"), 0, 50)
        fa = u.int_in(d.get("if_a"), 100, 100000)
        if any(x is None for x in (rho, rho_s, cs, tf, gl, gw, nx, ny, nr, rlen, fa)):
            return u.inv(tid, "bad_input")
        if nr > 0 and rlen < 1:
            return u.inv(tid, "bad_input")
        lt = nx * gw + ny * gl + nr * rlen
        area = gl * gw
        sq = math.isqrt(20 * area)
        rg = u.div_he(rho * 1000 * (sq + lt), lt * sq)
        gpr = u.div_he(fa * rg, 1000)
        root = math.isqrt(tf * 1000)
        touch_num = 2000000 + 3 * cs * rho_s
        step_num = 2000000 + 12 * cs * rho_s
        touch = u.div_he(touch_num * 58, root)
        step_tol = u.div_he(step_num * 58, root)
        ki = 644 + 148 * max(nx, ny)
        km = 1000 + u.div_he(1000 * max(gl, gw), min(nx, ny) * 20)
        ks = 1000 + u.div_he(1000 * rlen, max(gl, gw))
        em = u.div_he(rho * fa * km * ki, lt * 1000)
        eff_s = max(1, lt // 2)
        es = u.div_he(rho * fa * ks * ki, eff_s * 1000)
        mesh_ok = em < touch
        step_ok = es < step_tol
        return {
            "task_id": tid,
            "status": "valid",
            "etouch50_mv": touch,
            "estep50_mv": step_tol,
            "rg_mohm": rg,
            "gpr_v": gpr,
            "em_mv": em,
            "es_mv": es,
            "mesh_margin_mv": touch - em,
            "step_margin_mv": step_tol - es,
            "mesh_ok": mesh_ok,
            "step_ok": step_ok,
            "compliant": mesh_ok and step_ok,
        }

    RENDER_FNS = {
        "mfg-ibc-travel-deadend-path-qa": render_corridor,
        "mfg-iecc-ua-envelope-tradeoff": render_envelope,
        "mfg-ieee1547-volt-var-q-curve": render_voltvar,
        "mfg-ieee519-harmonic-tdd-kfactor": render_harmonics,
        "mfg-ieee80-substation-step-touch": render_substation,
    }
    return RENDER_FNS


def _init_b2():
    RO = "mfg-ro-membrane-recovery-osmotic"

    RUSLE = "mfg-rusle-soil-loss-silt-fence"

    SAB = "mfg-sabine-rt60-acoustic-calc"

    SEW = "mfg-sanitary-sewer-harmon-peak"

    SCR = "mfg-scrubber-packed-htl-flood"

    def fn_render_ro(tid, d, u):
        limits = (("tds_mg_l", 100, 50000), ("perm_tds_mg_l", 0, 50000), ("temp_c", 0, 60),
                  ("area_sqft", 1, 100000), ("pressure_psi", 50, 1500), ("feed_gpd", 1, 2000000),
                  ("perm_gpd", 0, 2000000), ("spec_gfd", 1, 100))
        v = {}
        for k, lo, hi in limits:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_value")
            v[k] = x
        if v["perm_gpd"] > v["feed_gpd"] or v["perm_tds_mg_l"] > v["tds_mg_l"]:
            return u.inv(tid, "bad_value")
        pi = u.div_he(v["tds_mg_l"] * (v["temp_c"] + 273) * 412, 10000000)
        ndp = v["pressure_psi"] - pi
        recovery = u.div_he(v["perm_gpd"] * 100, v["feed_gpd"])
        flux = u.div_he(v["perm_gpd"], v["area_sqft"])
        rejection = u.div_he((v["tds_mg_l"] - v["perm_tds_mg_l"]) * 100, v["tds_mg_l"])
        return {"task_id": tid, "status": "valid", "osmotic_pressure_psi": pi,
                "net_driving_pressure_psi": ndp, "recovery_pct": recovery, "flux_gfd": flux,
                "flux_ok": flux <= v["spec_gfd"], "salt_rejection_pct": rejection}

    def fn_render_rusle(tid, d, u):
        limits = (("r_x100", 1, 100000), ("k_x100", 1, 10000), ("ls_x100", 1, 100000),
                  ("c_x100", 0, 100), ("p_x100", 0, 100), ("acres", 1, 1000000),
                  ("fence_ft", 0, 1000000), ("fence_limit_ft", 1, 1000000))
        v = {}
        for k, lo, hi in limits:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_value")
            v[k] = x
        prod = v["r_x100"] * v["k_x100"] * v["ls_x100"] * v["c_x100"] * v["p_x100"]
        a_x100 = u.div_he(prod, 100000000)
        return {"task_id": tid, "status": "valid", "soil_loss_tons_per_acre_yr_x100": a_x100,
                "basin_volume_cuft": v["acres"] * 3600,
                "fence_ok": v["fence_ft"] <= v["fence_limit_ft"]}

    def fn_render_sab(tid, d, u):
        limits = (("volume_cuft", 1, 10000000), ("surface_sqft", 1, 10000000),
                  ("a500_x100", 1, 100), ("a1000_x100", 1, 100), ("a2000_x100", 1, 100))
        v = {}
        for k, lo, hi in limits:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_value")
            v[k] = x
        r500 = u.div_he(490 * v["volume_cuft"], v["surface_sqft"] * v["a500_x100"])
        r1000 = u.div_he(490 * v["volume_cuft"], v["surface_sqft"] * v["a1000_x100"])
        r2000 = u.div_he(490 * v["volume_cuft"], v["surface_sqft"] * v["a2000_x100"])
        mx = max(r500, r1000, r2000)
        return {"task_id": tid, "status": "valid", "rt60_500_s_x100": r500,
                "rt60_1000_s_x100": r1000, "rt60_2000_s_x100": r2000,
                "max_rt60_s_x100": mx, "within_ansi": mx <= 60}

    def fn_render_sew(tid, d, u):
        rows_val = d.get("sewershed_rows")
        csv_val = d.get("sewershed_csv")
        pipe_d = u.int_in(d["pipe_diameter_in"], 1, 120)
        slope = u.int_in(d["slope_x1000"], 0, 1000)
        if pipe_d is None or slope is None:
            return u.inv(tid, "bad_value")
        total_pop = total_edu = total_gw = active = 0
        if rows_val is not None:
            if not isinstance(rows_val, list) or len(rows_val) < 1 or len(rows_val) > 50:
                return u.inv(tid, "bad_value")
            for row in rows_val:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_value")
                pop = u.int_in(row[0], 0, 10000000)
                edu = u.int_in(row[1], 0, 10000000)
                gw = u.int_in(row[2], 0, 100000000)
                flag = row[3]
                if pop is None or edu is None or gw is None or type(flag) is not bool:
                    return u.inv(tid, "bad_value")
                if flag:
                    total_pop += pop
                    total_edu += edu
                    total_gw += gw
                    active += 1
        else:
            if not isinstance(csv_val, str):
                return u.inv(tid, "bad_value")
            parsed = u.parse_csv(csv_val, ("population", "edu", "groundwater_gpd", "active"), max_rows=50)
            if parsed is None or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_value")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_value")
                pop = u.csv_int(row[0], 0, 10000000)
                edu = u.csv_int(row[1], 0, 10000000)
                gw = u.csv_int(row[2], 0, 100000000)
                flag = u.csv_bool(row[3])
                if pop is None or edu is None or gw is None or flag is None:
                    return u.inv(tid, "bad_value")
                if flag:
                    total_pop += pop
                    total_edu += edu
                    total_gw += gw
                    active += 1
        if active < 1 or total_pop < 1:
            return u.inv(tid, "bad_value")
        import math
        s = math.isqrt(total_pop * 1000)
        pf = 100 + u.div_he(1400000, 4000 + s)
        avg = total_pop * 80 + total_edu * 200 + total_gw
        peak_mgd_x1000 = u.div_he(avg * pf, 100000)
        vel_x100 = u.div_he(avg * pf * 65088, 229442535 * pipe_d * pipe_d)
        return {"task_id": tid, "status": "valid", "avg_daily_flow_gpd": avg,
                "groundwater_iii_gpd": total_gw, "harmon_pf_x100": pf,
                "peak_flow_mgd_x1000": peak_mgd_x1000, "velocity_fps_x100": vel_x100,
                "scour_ok": vel_x100 >= 200, "slope_ok": slope >= 4}

    def fn_render_scr(tid, d, u):
        limits = (("gas_acfm", 1, 1000000), ("liquid_gpm", 0, 100000), ("fp", 1, 1000),
                  ("henry_k_x100", 1, 100000), ("hog_x10", 1, 100000), ("nog_x10", 1, 100000),
                  ("diam_x10", 1, 1000))
        v = {}
        for k, lo, hi in limits:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_value")
            v[k] = x
        import math
        gas = v["gas_acfm"]
        liq = v["liquid_gpm"]
        x_x1000 = u.div_he(liq * 5000 * 347, gas * 45 * 10)
        base = math.isqrt(267900000 // v["fp"])
        v_flood = u.div_he(base * 100, 100 + x_x1000)
        if v_flood < 1:
            return u.inv(tid, "bad_value")
        d10 = v["diam_x10"]
        actual = u.div_he(gas * 45200, 213 * d10 * d10)
        flood_pct = u.div_he(actual * 100, v_flood)
        v_design = u.div_he(v_flood * 70, 100)
        if v_design < 1:
            return u.inv(tid, "bad_value")
        gas_cfs_x100 = u.div_he(gas * 100, 60)
        area_x100 = u.div_he(gas_cfs_x100 * 100, v_design)
        diam_d2 = u.div_he(400 * area_x100 * 113, 355)
        diameter_x100 = math.isqrt(diam_d2) if diam_d2 > 0 else 0
        height_x100 = v["hog_x10"] * v["nog_x10"]
        return {"task_id": tid, "status": "valid", "flood_pct": flood_pct,
                "flood_ok": flood_pct <= 70, "tower_height_ft_x100": height_x100,
                "diameter_ft_x100": diameter_x100, "henry_k_x100": v["henry_k_x100"]}

    RENDER_FNS = {
        RO: fn_render_ro,
        RUSLE: fn_render_rusle,
        SAB: fn_render_sab,
        SEW: fn_render_sew,
        SCR: fn_render_scr,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_tms402(tid, d, u):
        import math
        spec = (("h_in", 1, 2000), ("t_in", 1, 500), ("d_in", 1, 500), ("P_lb", 0, 100000000),
                ("Mu_lb_in", 0, 10000000000), ("As_mil", 1, 100000), ("fy_psi", 1000, 200000), ("f_m_psi", 100, 20000))
        v = {}
        for name, lo, hi in spec:
            x = u.int_in(d[name], lo, hi)
            if x is None:
                return u.inv(tid, "bad_input")
            v[name] = x
        h = v["h_in"]
        t = v["t_in"]
        d_eff = v["d_in"]
        P = v["P_lb"]
        Mu = v["Mu_lb_in"]
        As = v["As_mil"]
        fy = v["fy_psi"]
        fm = v["f_m_psi"]
        b = 12
        Em = 900 * fm
        n = u.div_he(29000000, Em)
        if n < 1:
            n = 1
        scale = 1000000
        q_scaled = u.div_he(n * As * scale, 1000 * b * d_eff)
        k_scaled = math.isqrt(q_scaled * q_scaled + 2 * q_scaled * scale) - q_scaled
        if k_scaled < 0:
            k_scaled = 0
        kd_scaled = k_scaled * d_eff
        delta = d_eff * scale - kd_scaled
        t1 = u.div_he(b * kd_scaled * kd_scaled * kd_scaled, 3 * scale * scale * scale)
        t2 = u.div_he(n * As * delta * delta, 1000 * scale * scale)
        Icr = t1 + t2
        if Icr <= 0:
            return u.inv(tid, "bad_input")
        slend = u.div_he(h * 100, t)
        Pcr = u.div_he(10 * Em * Icr, h * h)
        if Pcr <= P:
            return u.inv(tid, "bad_input")
        M_mag = u.div_he(Mu * Pcr, Pcr - P)
        Mn = u.div_he(As * fy * d_eff, 1000)
        return {"task_id": tid, "status": "valid", "slenderness_x100": slend, "i_cr_in4": Icr,
                "m_magnified_lb_in": M_mag, "mn_lb_in": Mn, "mn_ok": bool(Mn >= M_mag)}

    def fn_render_dga(tid, d, u):
        spec = (("h2_ppm", 0, 1000000), ("ch4_ppm", 0, 1000000), ("c2h2_ppm", 0, 1000000),
                ("c2h4_ppm", 0, 1000000), ("c2h6_ppm", 0, 1000000))
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_input")
            v[k] = x
        s = v["ch4_ppm"] + v["c2h4_ppm"] + v["c2h2_ppm"]
        if s <= 0:
            return u.inv(tid, "bad_input")
        pc4 = u.div_he(v["ch4_ppm"] * 10000, s)
        pe4 = u.div_he(v["c2h4_ppm"] * 10000, s)
        pa2 = u.div_he(v["c2h2_ppm"] * 10000, s)
        if pa2 >= 1300:
            fault = "D2" if pa2 >= 2900 else "D1"
        elif pe4 >= 5000:
            fault = "T3"
        elif pc4 >= 5000:
            fault = "PD" if pa2 < 200 else "T1"
        else:
            fault = "T2"
        tdcg = v["h2_ppm"] + v["ch4_ppm"] + v["c2h2_ppm"] + v["c2h4_ppm"] + v["c2h6_ppm"]
        if tdcg <= 720:
            cond = 1
        elif tdcg <= 1920:
            cond = 2
        elif tdcg <= 4630:
            cond = 3
        else:
            cond = 4
        return {"task_id": tid, "status": "valid", "pct_ch4_x100": pc4, "pct_c2h4_x100": pe4,
                "pct_c2h2_x100": pa2, "duval_fault": fault, "tdcg_ppm": tdcg, "tdcg_condition": cond}

    def fn_render_uav(tid, d, u):
        import math
        spec = (("mtow_g", 1000, 50000000), ("wing_cm2", 100, 10000000), ("clmax_milli", 100, 3000),
                ("ld_ratio", 1, 100), ("thrust_n", 1, 10000000), ("speed_mps", 1, 300),
                ("battery_wh", 0, 10000000), ("eta_permille", 1, 1000),
                ("sfc_g_per_kwh", 1, 10000), ("fuel_g", 0, 10000000))
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_input")
            v[k] = x
        W = u.div_he(v["mtow_g"] * 981, 100000)
        if W <= 0:
            return u.inv(tid, "bad_input")
        q = u.div_he(2 * W * 100000000000000, 1225 * v["wing_cm2"] * v["clmax_milli"])
        vs_cm = math.isqrt(q)
        wl = u.div_he(W * 10000, v["wing_cm2"])
        margin = v["thrust_n"] - u.div_he(W, v["ld_ratio"])
        p_w = u.div_he(W * v["speed_mps"] * 1000, v["ld_ratio"] * v["eta_permille"])
        if p_w <= 0:
            return u.inv(tid, "bad_input")
        end_e = u.div_he(v["battery_wh"] * 60, p_w)
        rng_e = u.div_he(v["speed_mps"] * end_e * 60, 1000)
        fuel_wh = u.div_he(v["fuel_g"] * 1000, v["sfc_g_per_kwh"])
        end_f = u.div_he(fuel_wh * 60, p_w)
        rng_f = u.div_he(v["speed_mps"] * end_f * 60, 1000)
        return {"task_id": tid, "status": "valid", "stall_speed_cm_s": vs_cm, "wing_loading_pa": wl,
                "climb_margin_n": margin, "electric_endurance_min": end_e, "electric_range_km": rng_e,
                "fuel_endurance_min": end_f, "fuel_range_km": rng_f}

    def fn_render_ups(tid, d, u):
        spec = (("load_kw", 1, 100000), ("pf_permille", 100, 1000), ("inv_eff_permille", 100, 1000),
                ("aging_permille", 100, 1000), ("temp_permille", 100, 1000),
                ("cells_series", 1, 1000), ("cell_wh", 1, 100000), ("sla_min", 1, 100000))
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_input")
            v[k] = x
        dc = u.div_he(v["load_kw"] * 1000000000, v["pf_permille"] * v["inv_eff_permille"])
        if dc <= 0:
            return u.inv(tid, "bad_input")
        wpc = u.div_he(dc, v["cells_series"])
        usable = u.div_he(v["cells_series"] * v["cell_wh"] * v["aging_permille"] * v["temp_permille"], 1000000)
        runtime = u.div_he(usable * 60, dc)
        return {"task_id": tid, "status": "valid", "dc_watts": dc, "dc_watts_per_cell": wpc,
                "usable_wh": usable, "runtime_min": runtime, "sla_ok": bool(runtime >= v["sla_min"])}

    def fn_render_soil(tid, d, u):
        hdr = ("p4", "p10", "p40", "p200", "ll", "pl", "organic")
        if "lab_csv" in d and d["lab_csv"] is not None:
            raw = d["lab_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, hdr, 5)
            if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], list) or len(rows[0]) != 7:
                return u.inv(tid, "bad_input")
            r = rows[0]
            p4 = u.csv_int(r[0], 0, 100)
            p10 = u.csv_int(r[1], 0, 100)
            p40 = u.csv_int(r[2], 0, 100)
            p200 = u.csv_int(r[3], 0, 100)
            ll = u.csv_int(r[4], 0, 100)
            pl = u.csv_int(r[5], 0, 100)
            organic = u.csv_bool(r[6])
            if p4 is None or p10 is None or p40 is None or p200 is None or ll is None or pl is None or not isinstance(organic, bool):
                return u.inv(tid, "bad_input")
        else:
            rows = d["soil_rows"]
            if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
                return u.inv(tid, "bad_input")
            r = rows[0]
            p4 = u.int_in(r.get("p4"), 0, 100)
            p10 = u.int_in(r.get("p10"), 0, 100)
            p40 = u.int_in(r.get("p40"), 0, 100)
            p200 = u.int_in(r.get("p200"), 0, 100)
            ll = u.int_in(r.get("ll"), 0, 100)
            pl = u.int_in(r.get("pl"), 0, 100)
            organic = r.get("organic")
            if p4 is None or p10 is None or p40 is None or p200 is None or ll is None or pl is None or not isinstance(organic, bool):
                return u.inv(tid, "bad_input")
        if not (p4 >= p10 >= p40 >= p200) or pl > ll:
            return u.inv(tid, "bad_input")
        pi = ll - pl
        offset = pi * 100 - 73 * (ll - 20)
        pts = ((75, p200), (425, p40), (2000, p10), (4750, p4))
        ds = []
        for target in (10, 30, 60):
            if p200 >= target:
                dv = u.div_he(75 * target, p200 if p200 > 0 else 1)
            elif p4 <= target:
                dv = u.div_he(4750 * target, p4 if p4 > 0 else 1)
            else:
                dv = 0
                for i in range(3):
                    s1, y1 = pts[i]
                    s2, y2 = pts[i + 1]
                    if y1 <= target <= y2:
                        dv = s1 if y1 == y2 else s1 + u.div_he((target - y1) * (s2 - s1), y2 - y1)
                        break
                if dv == 0:
                    dv = 75
            ds.append(dv if dv > 0 else 1)
        d10, d30, d60 = ds
        cu = u.div_he(d60 * 100, d10)
        cc = u.div_he(d30 * d30 * 100, d10 * d60)
        if p200 >= 50:
            if organic:
                uscs = "OH" if ll >= 50 else "OL"
            elif ll >= 50:
                uscs = "CH" if pi >= 20 else "MH"
            elif offset > 0:
                if pi >= 10:
                    uscs = "CL"
                elif pi >= 4:
                    uscs = "CL-ML"
                else:
                    uscs = "ML"
            else:
                uscs = "ML"
        else:
            gravel = 100 - p4
            sand = p4 - p200
            if gravel >= sand:
                uscs = "GW" if (cu >= 400 and 100 <= cc <= 300) else "GP"
            else:
                uscs = "SW" if (cu >= 600 and 100 <= cc <= 300) else "SP"
        if p200 <= 35:
            if p200 <= 15 and p40 >= 25:
                aashto = "A-1"
            elif p200 <= 25 and p40 >= 15:
                aashto = "A-3"
            else:
                aashto = "A-2"
        elif ll <= 40:
            aashto = "A-4" if pi <= 10 else "A-6"
        elif pi <= 10:
            aashto = "A-5"
        else:
            aashto = "A-7-5" if pi <= ll - 30 else "A-7-6"
        fg = min(max(p200, 35), 75)
        gi = u.div_he((fg - 35) * (200 + 5 * max(0, ll - 40)), 1000) + u.div_he((fg - 15) * max(0, pi - 10), 100)
        return {"task_id": tid, "status": "valid", "cu_x100": cu, "cc_x100": cc, "pi": pi,
                "aline_offset_x100": offset, "uscs": uscs, "aashto": aashto, "group_index": gi}

    RENDER_FNS = {
        "mfg-tms402-masonry-wall-pm-qa": fn_render_tms402,
        "mfg-transformer-dga-duval-rogers": fn_render_dga,
        "mfg-uav-breguet-stall-wing-load": fn_render_uav,
        "mfg-ups-battery-peukert-runtime": fn_render_ups,
        "mfg-uscs-aashto-soil-classify": fn_render_soil,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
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
