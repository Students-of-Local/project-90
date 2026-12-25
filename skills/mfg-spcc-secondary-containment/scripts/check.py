#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-spcc-secondary-containment."""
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
  "mfg-spcc-secondary-containment": "mfg-spcc-secondary-containment",
  "mfg-split-nitrogen-credit-budget": "mfg-split-nitrogen-credit-budget",
  "mfg-sprayer-nozzle-gpa-cal-check": "mfg-sprayer-nozzle-gpa-cal-check",
  "mfg-stack-method5-isokinetic-qa": "mfg-stack-method5-isokinetic-qa",
  "mfg-stream-wolman-pebble-d50-lwd": "mfg-stream-wolman-pebble-d50-lwd",
  "mfg-uco-biodiesel-ffa-settlement": "mfg-uco-biodiesel-ffa-settlement",
  "mfg-urban-tree-ctla-canopy-audit": "mfg-urban-tree-ctla-canopy-audit",
  "mfg-usace-wetland-5020-dominance": "mfg-usace-wetland-5020-dominance",
  "mfg-usda-crp-midcontract-audit": "mfg-usda-crp-midcontract-audit",
  "mfg-usda-nop-organic-36mo-audit": "mfg-usda-nop-organic-36mo-audit",
  "mfg-ust-sir-tank-reconcile-qa": "mfg-ust-sir-tank-reconcile-qa",
  "mfg-vet-withdrawal-slaughter-qa": "mfg-vet-withdrawal-slaughter-qa",
  "mfg-vineyard-brix-ta-potential": "mfg-vineyard-brix-ta-potential",
  "mfg-visl-vapor-intrusion-rsl-qa": "mfg-visl-vapor-intrusion-rsl-qa",
  "mfg-vra-zone-prescription-balance": "mfg-vra-zone-prescription-balance",
  "mfg-water-right-acreft-meter-tie": "mfg-water-right-acreft-meter-tie",
  "mfg-water-tank-turnover-cl2-qa": "mfg-water-tank-turnover-cl2-qa",
  "mfg-well-drawdown-specific-cap": "mfg-well-drawdown-specific-cap",
  "mfg-wet-bioassay-lc50-tuc-audit": "mfg-wet-bioassay-lc50-tuc-audit",
  "mfg-wildlife-transect-cpue-index": "mfg-wildlife-transect-cpue-index"
}
REQ_FIELDS = {
  "mfg-spcc-secondary-containment": [
    "dike_length_ft",
    "dike_width_ft",
    "dike_height_ft",
    "rain_inches_x100",
    "tanks"
  ],
  "mfg-split-nitrogen-credit-budget": [
    "yield_goal_bu_ac",
    "n_lb_per_bu",
    "prev_crop",
    "legume_years",
    "manure_tons_ac",
    "manure_n_lb_per_ton",
    "manure_mineralization_bps",
    "water_ac_in_x100",
    "no3_n_ppm"
  ],
  "mfg-sprayer-nozzle-gpa-cal-check": [
    "speed_mph_x10",
    "nozzle_spacing_in",
    "current_psi",
    "spec_gpm_milli",
    "nozzles"
  ],
  "mfg-stack-method5-isokinetic-qa": [
    "dp_inh2o_milli",
    "stack_temp_f",
    "stack_press_x100",
    "cp_x100",
    "mw",
    "stack_area_x100",
    "moisture_x10",
    "nozzle_diam_milli",
    "sample_time_min",
    "sample_vol_x1000",
    "catch_mg"
  ],
  "mfg-stream-wolman-pebble-d50-lwd": [
    "pebble_bins",
    "bankfull_width_ft_x100",
    "bankfull_depth_ft_x100",
    "reach_length_ft",
    "lwd_count"
  ],
  "mfg-uco-biodiesel-ffa-settlement": [
    "receipt_id",
    "gross_lbs",
    "miu_bp",
    "ffa_bp",
    "price_cents_lb"
  ],
  "mfg-urban-tree-ctla-canopy-audit": [
    "parcel_sqft",
    "trees"
  ],
  "mfg-usace-wetland-5020-dominance": [
    "plot_id",
    "species",
    "hydric_soil",
    "hydrology"
  ],
  "mfg-usda-crp-midcontract-audit": [
    "activity",
    "done_date",
    "window_start",
    "window_end",
    "acres_bp",
    "rental_cents_per_acre",
    "reported_cents"
  ],
  "mfg-usda-nop-organic-36mo-audit": [
    "last_input_date",
    "harvest_date",
    "buffer_width_ft",
    "required_buffer_ft"
  ],
  "mfg-ust-sir-tank-reconcile-qa": [
    "tank_id",
    "opening_gal",
    "deliveries_gal",
    "sales_gal",
    "closing_gal",
    "period_days"
  ],
  "mfg-vet-withdrawal-slaughter-qa": [
    "animal_id",
    "treatment_date",
    "withdrawal_days",
    "as_of_date"
  ],
  "mfg-vineyard-brix-ta-potential": [
    "block_id"
  ],
  "mfg-visl-vapor-intrusion-rsl-qa": [
    "facility_id"
  ],
  "mfg-vra-zone-prescription-balance": [
    "field_id",
    "tender_lbs",
    "n_cap_lbs"
  ],
  "mfg-water-right-acreft-meter-tie": [
    "parcel_id",
    "permit_acre_ft"
  ],
  "mfg-water-tank-turnover-cl2-qa": [
    "tank_id",
    "tank_gal"
  ],
  "mfg-well-drawdown-specific-cap": [
    "well_id",
    "baseline_sc_x100",
    "pump_depth_ft_x100"
  ],
  "mfg-wet-bioassay-lc50-tuc-audit": [
    "test_id",
    "permit_tua_max",
    "permit_tuc_max"
  ],
  "mfg-wildlife-transect-cpue-index": [
    "survey_id",
    "effort_hours"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-spcc-secondary-containment": [
    "dike_height_ft",
    "dike_length_ft",
    "dike_width_ft",
    "rain_inches_x100",
    "tanks"
  ],
  "mfg-split-nitrogen-credit-budget": [
    "legume_years",
    "manure_mineralization_bps",
    "manure_n_lb_per_ton",
    "manure_tons_ac",
    "n_lb_per_bu",
    "no3_n_ppm",
    "prev_crop",
    "water_ac_in_x100",
    "yield_goal_bu_ac"
  ],
  "mfg-sprayer-nozzle-gpa-cal-check": [
    "current_psi",
    "nozzle_spacing_in",
    "nozzles",
    "spec_gpm_milli",
    "speed_mph_x10"
  ],
  "mfg-stack-method5-isokinetic-qa": [
    "catch_mg",
    "cp_x100",
    "dp_inh2o_milli",
    "moisture_x10",
    "mw",
    "nozzle_diam_milli",
    "sample_time_min",
    "sample_vol_x1000",
    "stack_area_x100",
    "stack_press_x100",
    "stack_temp_f"
  ],
  "mfg-stream-wolman-pebble-d50-lwd": [
    "bankfull_depth_ft_x100",
    "bankfull_width_ft_x100",
    "lwd_count",
    "pebble_bins",
    "reach_length_ft"
  ],
  "mfg-uco-biodiesel-ffa-settlement": [
    "ffa_bp",
    "gross_lbs",
    "miu_bp",
    "price_cents_lb",
    "receipt_id"
  ],
  "mfg-urban-tree-ctla-canopy-audit": [
    "parcel_sqft",
    "trees",
    "trees_csv"
  ],
  "mfg-usace-wetland-5020-dominance": [
    "hydric_soil",
    "hydrology",
    "plot_id",
    "species"
  ],
  "mfg-usda-crp-midcontract-audit": [
    "acres_bp",
    "activity",
    "done_date",
    "rental_cents_per_acre",
    "reported_cents",
    "window_end",
    "window_start"
  ],
  "mfg-usda-nop-organic-36mo-audit": [
    "buffer_width_ft",
    "harvest_date",
    "last_input_date",
    "required_buffer_ft"
  ],
  "mfg-ust-sir-tank-reconcile-qa": [
    "closing_gal",
    "deliveries_gal",
    "opening_gal",
    "period_days",
    "sales_gal",
    "tank_id"
  ],
  "mfg-vet-withdrawal-slaughter-qa": [
    "animal_id",
    "as_of_date",
    "treatment_date",
    "withdrawal_days"
  ],
  "mfg-vineyard-brix-ta-potential": [
    "block_id",
    "readings",
    "readings_csv"
  ],
  "mfg-visl-vapor-intrusion-rsl-qa": [
    "facility_id",
    "samples",
    "samples_csv"
  ],
  "mfg-vra-zone-prescription-balance": [
    "field_id",
    "n_cap_lbs",
    "tender_lbs",
    "zones",
    "zones_csv"
  ],
  "mfg-water-right-acreft-meter-tie": [
    "entries",
    "entries_csv",
    "parcel_id",
    "permit_acre_ft"
  ],
  "mfg-water-tank-turnover-cl2-qa": [
    "entries",
    "entries_csv",
    "tank_gal",
    "tank_id"
  ],
  "mfg-well-drawdown-specific-cap": [
    "baseline_sc_x100",
    "entries",
    "entries_csv",
    "pump_depth_ft_x100",
    "well_id"
  ],
  "mfg-wet-bioassay-lc50-tuc-audit": [
    "entries",
    "entries_csv",
    "permit_tua_max",
    "permit_tuc_max",
    "test_id"
  ],
  "mfg-wildlife-transect-cpue-index": [
    "effort_hours",
    "entries",
    "entries_csv",
    "survey_id"
  ]
}.items()}
CSV_MODES = {
  "mfg-urban-tree-ctla-canopy-audit": [
    "trees",
    "trees_csv"
  ],
  "mfg-vineyard-brix-ta-potential": [
    "readings",
    "readings_csv"
  ],
  "mfg-visl-vapor-intrusion-rsl-qa": [
    "samples",
    "samples_csv"
  ],
  "mfg-vra-zone-prescription-balance": [
    "zones",
    "zones_csv"
  ],
  "mfg-water-right-acreft-meter-tie": [
    "entries",
    "entries_csv"
  ],
  "mfg-water-tank-turnover-cl2-qa": [
    "entries",
    "entries_csv"
  ],
  "mfg-well-drawdown-specific-cap": [
    "entries",
    "entries_csv"
  ],
  "mfg-wet-bioassay-lc50-tuc-audit": [
    "entries",
    "entries_csv"
  ],
  "mfg-wildlife-transect-cpue-index": [
    "entries",
    "entries_csv"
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


def _init_b0():
    from math import isqrt

    _RENDER_NAMES = ("render_spcc", "render_n_budget", "render_sprayer", "render_method5", "render_wolman")

    _CHECK_NAMES = ("check_spcc", "check_n_budget", "check_sprayer", "check_method5", "check_wolman")

    _LN2_FP = 693147180

    _FP = 1000000000

    def _phi_to_mm_x1000(phi_x100):
        k, r = divmod(phi_x100, 100)
        x_fp = -((r * _LN2_FP) // 100)
        term = _FP
        total = _FP
        for n in range(1, 13):
            num = term * x_fp
            if num >= 0:
                term = (num + (_FP * n) // 2) // (_FP * n)
            else:
                term = -((-num + (_FP * n) // 2) // (_FP * n))
            total += term
        if total <= 0:
            return 0
        if k >= 0:
            return (1000 * total + (_FP * (1 << k)) // 2) // (_FP * (1 << k))
        return (1000 * total * (1 << (-k)) + _FP // 2) // _FP

    def check_spcc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = ("dike_length_ft", "dike_width_ft", "dike_height_ft", "rain_inches_x100", "tanks")
        lacking = [f for f in fields if d.get(f) is None]
        if lacking:
            return u.need(tid, lacking)
        dims = (
            u.int_in(d["dike_length_ft"], 1, 10000),
            u.int_in(d["dike_width_ft"], 1, 10000),
            u.int_in(d["dike_height_ft"], 1, 10000),
            u.int_in(d["rain_inches_x100"], 0, 100000),
        )
        if any(v is None for v in dims):
            return u.inv(tid, "bad_value")
        d_len, d_wid, d_ht, rain_x100 = dims
        t_src = d["tanks"]
        if type(t_src) is not list or not (1 <= len(t_src) <= 50):
            return u.inv(tid, "bad_tanks")
        caps = []
        disps = []
        for item in t_src:
            if type(item) is not dict:
                return u.inv(tid, "bad_tanks")
            t_id = u.str_id(item.get("tank_id"))
            cap_g = u.int_in(item.get("capacity_gal"), 1, 10**9)
            disp_c = u.int_in(item.get("displacement_cf"), 0, 10**9)
            ped_raw = item.get("pedestal_cf")
            ped_c = 0 if ped_raw is None else u.int_in(ped_raw, 0, 10**9)
            if t_id is None or cap_g is None or disp_c is None or ped_c is None:
                return u.inv(tid, "bad_tanks")
            caps.append(cap_g)
            disps.append(disp_c + ped_c)
        tot_disp = sum(disps)
        gross_vol = d_len * d_wid * d_ht
        if gross_vol <= tot_disp:
            return u.inv(tid, "bad_geometry")
        net_vol = gross_vol - tot_disp
        g_gal = u.div_he(gross_vol * 748052, 100000)
        n_gal = u.div_he(net_vol * 748052, 100000)
        r_gal = u.div_he(d_len * d_wid * rain_x100 * 748052, 120000000)
        max_tank = max(caps)
        req_gal = max_tank + r_gal
        rat = u.div_he(n_gal * 1000, req_gal) if req_gal > 0 else 0
        return {
            "task_id": tid, "status": "valid", "tank_count": len(caps),
            "gross_volume_cf": gross_vol, "displacement_cf": tot_disp, "net_volume_cf": net_vol,
            "gross_gal": g_gal, "net_gal": n_gal, "largest_tank_gal": max_tank,
            "rain_freeboard_gal": r_gal, "required_gal": req_gal,
            "containment_ratio_x1000": rat, "passes_112": n_gal >= req_gal,
        }

    def check_n_budget(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = (
            "yield_goal_bu_ac", "n_lb_per_bu", "prev_crop", "legume_years",
            "manure_tons_ac", "manure_n_lb_per_ton", "manure_mineralization_bps",
            "water_ac_in_x100", "no3_n_ppm",
        )
        lacking = [f for f in fields if d.get(f) is None]
        if lacking:
            return u.need(tid, lacking)
        prev = u.str_id(d["prev_crop"])
        nums = (
            u.int_in(d["yield_goal_bu_ac"], 0, 1000),
            u.int_in(d["n_lb_per_bu"], 0, 1000),
            u.int_in(d["legume_years"], 0, 5),
            u.int_in(d["manure_tons_ac"], 0, 1000),
            u.int_in(d["manure_n_lb_per_ton"], 0, 1000),
            u.int_in(d["manure_mineralization_bps"], 0, 10000),
            u.int_in(d["water_ac_in_x100"], 0, 100000),
            u.int_in(d["no3_n_ppm"], 0, 10000),
        )
        if prev not in {"soybean", "alfalfa", "corn", "wheat", "none"} or any(v is None for v in nums):
            return u.inv(tid, "bad_value")
        y_goal, n_bu, l_yrs, m_tons, m_n, m_bps, w_in, ppm_v = nums
        gross_n = y_goal * n_bu
        leg_c = 40 if (prev == "soybean" and l_yrs >= 1) else (150 if (prev == "alfalfa" and l_yrs >= 2) else (100 if (prev == "alfalfa" and l_yrs == 1) else 0))
        man_c = u.div_he(m_tons * m_n * m_bps, 10000)
        irr_c = u.div_he(w_in * ppm_v * 2263, 1000000)
        tot_c = leg_c + man_c + irr_c
        diff_n = gross_n - tot_c
        return {
            "task_id": tid, "status": "valid", "gross_n_lb_ac": gross_n,
            "legume_credit_lb_ac": leg_c, "manure_n_credit_lb_ac": man_c,
            "irrigation_n_credit_lb_ac": irr_c, "total_credits_lb_ac": tot_c,
            "net_side_dress_n_lb_ac": max(0, diff_n), "credit_exceeds_need": diff_n < 0,
        }

    def check_sprayer(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = ("speed_mph_x10", "nozzle_spacing_in", "current_psi", "spec_gpm_milli", "nozzles")
        lacking = [f for f in fields if d.get(f) is None]
        if lacking:
            return u.need(tid, lacking)
        params = (
            u.int_in(d["speed_mph_x10"], 1, 10000),
            u.int_in(d["nozzle_spacing_in"], 1, 1000),
            u.int_in(d["current_psi"], 1, 1000),
            u.int_in(d["spec_gpm_milli"], 1, 10000),
        )
        if any(v is None for v in params):
            return u.inv(tid, "bad_value")
        spd, spc, cur_psi, spec_gpm = params
        n_src = d["nozzles"]
        if type(n_src) is not list or not (1 <= len(n_src) <= 50):
            return u.inv(tid, "bad_nozzles")
        flows = []
        for item in n_src:
            if type(item) is not dict:
                return u.inv(tid, "bad_nozzles")
            if u.str_id(item.get("nozzle_id")) is None:
                return u.inv(tid, "bad_nozzles")
            ml = u.int_in(item.get("catch_ml_min"), 1, 1000000)
            if ml is None:
                return u.inv(tid, "bad_nozzles")
            g = u.div_he(ml * 264172, 1000000)
            if g <= 0:
                return u.inv(tid, "bad_nozzles")
            flows.append(g)
        worn_list = [abs(g - spec_gpm) * 10 > spec_gpm for g in flows]
        mean_g = u.div_he(sum(flows), len(flows))
        if mean_g <= 0:
            return u.inv(tid, "bad_nozzles")
        act_gpa = u.div_he(5940 * mean_g, spd * spc)
        tgt_gpa = u.div_he(5940 * spec_gpm, spd * spc)
        new_psi = u.div_he(cur_psi * spec_gpm * spec_gpm, mean_g * mean_g)
        return {
            "task_id": tid, "status": "valid", "nozzle_count": len(flows),
            "nozzle_gpm_milli": flows, "worn_flags": worn_list,
            "worn_count": sum(1 for w in worn_list if w), "avg_gpm_milli": mean_g,
            "gpa_x100": act_gpa, "spec_gpa_x100": tgt_gpa,
            "within_10pct": abs(act_gpa - tgt_gpa) * 10 <= tgt_gpa, "target_psi": new_psi,
        }

    def check_method5(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        specs = (
            ("dp_inh2o_milli", 1, 100000), ("stack_temp_f", 32, 2000),
            ("stack_press_x100", 1000, 4000), ("cp_x100", 50, 100),
            ("mw", 10, 100), ("stack_area_x100", 1, 1000000),
            ("moisture_x10", 0, 300), ("nozzle_diam_milli", 100, 10000),
            ("sample_time_min", 1, 10000), ("sample_vol_x1000", 1, 10**9),
            ("catch_mg", 0, 10**9),
        )
        lacking = [k for k, _, _ in specs if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        vals = {}
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, "bad_value")
            vals[k] = v
        tr_val = vals["stack_temp_f"] + 460
        dry_frac = 1000 - vals["moisture_x10"]
        v_sq = ((8549 * vals["cp_x100"]) ** 2 * vals["dp_inh2o_milli"] * tr_val) // (100000 * vals["stack_press_x100"] * vals["mw"])
        vel = isqrt(v_sq)
        if vel <= 0:
            return u.inv(tid, "bad_value")
        flow_dscfm = u.div_he(vel * vals["stack_area_x100"] * 60 * 528 * vals["stack_press_x100"] * dry_frac, 100 * tr_val * 2992 * 1000)
        grain_c = u.div_he(vals["catch_mg"] * 10**11, 6479891 * vals["sample_vol_x1000"])
        em_rate = u.div_he(grain_c * flow_dscfm * 3, 35000)
        iso_top = 314159 * (vals["nozzle_diam_milli"] ** 2) * vel * vals["sample_time_min"] * 60 * 528 * vals["stack_press_x100"] * dry_frac * 10**6
        iso_bot = 57600000000000 * 100 * tr_val * 2992 * 1000 * vals["sample_vol_x1000"]
        iso_pct = u.div_he(iso_top, iso_bot)
        return {
            "task_id": tid, "status": "valid", "velocity_fps_x100": vel,
            "dscfm_x100": flow_dscfm, "gr_dscf_x1000": grain_c, "lb_hr_x1000": em_rate,
            "isokinetic_pct_x10": iso_pct, "isokinetic_ok": 900 <= iso_pct <= 1100,
        }

    def check_wolman(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_value")
        fields = ("pebble_bins", "bankfull_width_ft_x100", "bankfull_depth_ft_x100", "reach_length_ft", "lwd_count")
        lacking = [f for f in fields if d.get(f) is None]
        if lacking:
            return u.need(tid, lacking)
        bw = u.int_in(d["bankfull_width_ft_x100"], 1, 1000000)
        bd = u.int_in(d["bankfull_depth_ft_x100"], 1, 1000000)
        rl = u.int_in(d["reach_length_ft"], 1, 1000000)
        lc = u.int_in(d["lwd_count"], 1, 10000)
        if any(v is None for v in (bw, bd, rl, lc)):
            return u.inv(tid, "bad_value")
        raw_bins = d["pebble_bins"]
        if type(raw_bins) is not list or not (1 <= len(raw_bins) <= 30):
            return u.inv(tid, "bad_bins")
        hist: dict[int, int] = {}
        for b in raw_bins:
            if type(b) is not dict:
                return u.inv(tid, "bad_bins")
            ph = u.int_in(b.get("phi"), -10, 20)
            ct = u.int_in(b.get("count"), 1, 10000)
            if ph is None or ct is None:
                return u.inv(tid, "bad_bins")
            hist[ph] = hist.get(ph, 0) + ct
        n_tot = sum(hist.values())
        if n_tot <= 0:
            return u.inv(tid, "bad_bins")
        desc_phis = sorted(hist.keys(), reverse=True)
        def interp_pct(pct_num):
            goal = n_tot * pct_num
            cum_prev = 0
            p_prev = desc_phis[0]
            for ph in desc_phis:
                cum_now = cum_prev + hist[ph]
                if cum_now * 100 >= goal:
                    if cum_prev == 0 and ph == p_prev:
                        return ph * 100
                    return p_prev * 100 + u.div_he((goal - cum_prev * 100) * (ph - p_prev), cum_now - cum_prev)
                p_prev = ph
                cum_prev = cum_now
            return desc_phis[-1] * 100
        p16, p50, p84 = interp_pct(16), interp_pct(50), interp_pct(84)
        return {
            "task_id": tid, "status": "valid", "pebble_total": n_tot,
            "d16_phi_x100": p16, "d50_phi_x100": p50, "d84_phi_x100": p84,
            "d16_mm_x1000": _phi_to_mm_x1000(p16), "d50_mm_x1000": _phi_to_mm_x1000(p50),
            "d84_mm_x1000": _phi_to_mm_x1000(p84),
            "bankfull_width_depth_ratio_x100": u.div_he(bw * 100, bd),
            "lwd_spacing_ft_x100": u.div_he(rl * 100, lc),
        }

    CHECK_FNS = {
        "mfg-spcc-secondary-containment": check_spcc,
        "mfg-split-nitrogen-credit-budget": check_n_budget,
        "mfg-sprayer-nozzle-gpa-cal-check": check_sprayer,
        "mfg-stack-method5-isokinetic-qa": check_method5,
        "mfg-stream-wolman-pebble-d50-lwd": check_wolman,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_uco(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("receipt_id", "gross_lbs", "miu_bp", "ffa_bp", "price_cents_lb")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        a = u.str_id(d.get("receipt_id"))
        b = u.int_in(d.get("gross_lbs"), 1, 100000000)
        c = u.int_in(d.get("miu_bp"), 0, 10000)
        e = u.int_in(d.get("ffa_bp"), 0, 10000)
        f = u.int_in(d.get("price_cents_lb"), 0, 10000000)
        if a is None or b is None or c is None or e is None or f is None:
            return u.inv(tid, "bad_input")
        tot = c + e
        if tot > 10000:
            return u.inv(tid, "bad_input")
        lbs = u.div_he(b * (10000 - tot), 10000)
        return {"task_id": tid, "status": "valid", "net_lbs": lbs, "net_cents": lbs * f, "discount_bp": tot}

    def fn_check_tree(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        pv = d.get("parcel_sqft")
        csv_raw = d.get("trees_csv")
        json_trees = d.get("trees")
        miss = []
        if pv is None:
            miss.append("parcel_sqft")
        if csv_raw is None and json_trees is None:
            miss.append("trees")
        if miss:
            return u.need(tid, miss)
        parcel = u.int_in(pv, 1, 100000000)
        if parcel is None:
            return u.inv(tid, "bad_input")
        kept = []
        if csv_raw is not None:
            if not isinstance(csv_raw, str) or csv_raw == "":
                return u.inv(tid, "bad_input")
            hdr = ("base_cents", "species_bp", "condition_bp", "location_bp", "crown_r_ft", "counted")
            rows = u.parse_csv(csv_raw, hdr, max_rows=50)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_input")
            if len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "bad_input")
                q = (u.csv_int(row[0], 0, 100000000), u.csv_int(row[1], 0, 100000), u.csv_int(row[2], 0, 100000),
                     u.csv_int(row[3], 0, 100000), u.csv_int(row[4], 0, 10000))
                flag = u.csv_bool(row[5])
                if any(v is None for v in q) or flag is None:
                    return u.inv(tid, "bad_input")
                if flag:
                    kept.append(q)
        else:
            if not isinstance(json_trees, list) or len(json_trees) == 0 or len(json_trees) > 50:
                return u.inv(tid, "bad_input")
            for obj in json_trees:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_input")
                flag = obj.get("counted")
                q = (u.int_in(obj.get("base_cents"), 0, 100000000), u.int_in(obj.get("species_bp"), 0, 100000),
                     u.int_in(obj.get("condition_bp"), 0, 100000), u.int_in(obj.get("location_bp"), 0, 100000),
                     u.int_in(obj.get("crown_r_ft"), 0, 10000))
                if any(v is None for v in q) or not isinstance(flag, bool):
                    return u.inv(tid, "bad_input")
                if flag:
                    kept.append(q)
        area = 0
        val = 0
        for b, s, c, l, rad in kept:
            area += u.div_he(314159 * rad * rad, 100000)
            val += u.div_he(b * s * c * l, 1000000000000)
        pct_bp = u.div_he(area * 10000, parcel)
        return {"task_id": tid, "status": "valid", "canopy_pct_bp": pct_bp, "crown_area_sqft": area, "tree_value_cents": val, "tree_count": len(kept)}

    def fn_check_wetland(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("plot_id", "species", "hydric_soil", "hydrology")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("plot_id"))
        soil = u.int_in(d.get("hydric_soil"), 0, 1)
        hyd = u.int_in(d.get("hydrology"), 0, 1)
        raw = d.get("species")
        if pid is None or soil is None or hyd is None:
            return u.inv(tid, "bad_input")
        if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 30:
            return u.inv(tid, "bad_input")
        items = []
        for obj in raw:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_input")
            name = u.str_id(obj.get("sp"))
            cov = u.int_in(obj.get("cover_pct"), 0, 100)
            wis = u.int_in(obj.get("wis"), 1, 5)
            if name is None or cov is None or wis is None:
                return u.inv(tid, "bad_input")
            items.append((name, cov, wis))
        total = sum(x[1] for x in items)
        if total <= 0:
            return u.inv(tid, "bad_input")
        ordered = sorted(items, key=lambda x: (-x[1], x[0]))
        dom = []
        dom_cov = 0
        for name, cov, wis in ordered:
            if cov * 5 >= total:
                dom.append(name)
                dom_cov += cov
        if dom_cov * 2 < total:
            for name, cov, wis in ordered:
                if name not in dom:
                    dom.append(name)
                    dom_cov += cov
                    if dom_cov * 2 >= total:
                        break
        pi_bp = u.div_he(sum(c * w for _, c, w in items) * 100, total)
        pi_ok = pi_bp <= 300
        triad = soil == 1 and hyd == 1
        return {"task_id": tid, "status": "valid", "dominant": dom, "pi_bp": pi_bp, "pi_ok": pi_ok, "triad_ok": triad, "delimited": pi_ok and triad}

    def fn_check_crp(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("activity", "done_date", "window_start", "window_end", "acres_bp", "rental_cents_per_acre", "reported_cents")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        act = u.str_id(d.get("activity"))
        done = u.parse_date(d.get("done_date"))
        ws = u.parse_date(d.get("window_start"))
        we = u.parse_date(d.get("window_end"))
        acres = u.int_in(d.get("acres_bp"), 1, 1000000000)
        rent = u.int_in(d.get("rental_cents_per_acre"), 0, 100000000)
        rep = u.int_in(d.get("reported_cents"), 0, 100000000000)
        if act not in ("burn", "disk", "interseed") or done is None or ws is None or we is None or acres is None or rent is None or rep is None:
            return u.inv(tid, "bad_input")
        if ws > we:
            return u.inv(tid, "bad_input")
        in_win = ws <= done <= we
        comp = u.div_he(acres * rent, 100)
        var = comp - rep
        tie = var == 0
        return {"task_id": tid, "status": "valid", "computed_cents": comp, "variance_cents": var, "rental_tie": tie, "mcm_in_window": in_win, "compliant": in_win and tie}

    def fn_check_nop(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("last_input_date", "harvest_date", "buffer_width_ft", "required_buffer_ft")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        last = u.parse_date(d.get("last_input_date"))
        harv = u.parse_date(d.get("harvest_date"))
        width = u.int_in(d.get("buffer_width_ft"), 0, 100000)
        need = u.int_in(d.get("required_buffer_ft"), 0, 100000)
        if last is None or harv is None or width is None or need is None:
            return u.inv(tid, "bad_input")
        ly, lm, ld = last.year, last.month, last.day
        hy, hm, hd = harv.year, harv.month, harv.day
        months = (hy - ly) * 12 + (hm - lm) - (1 if hd < ld else 0)
        p = lm - 1 + 36
        cy = ly + p // 12
        cm = p % 12 + 1
        if cm == 2:
            leap = cy % 4 == 0 and (cy % 100 != 0 or cy % 400 == 0)
            dim = 29 if leap else 28
        elif cm in (4, 6, 9, 11):
            dim = 30
        else:
            dim = 31
        cd = ld if ld <= dim else dim
        trans = (hy, hm, hd) >= (cy, cm, cd)
        buf = width >= need
        return {"task_id": tid, "status": "valid", "months_elapsed": months, "transition_ok": trans, "buffer_ok": buf, "compliant": trans and buf}

    CHECK_FNS = {
        "mfg-uco-biodiesel-ffa-settlement": fn_check_uco,
        "mfg-urban-tree-ctla-canopy-audit": fn_check_tree,
        "mfg-usace-wetland-5020-dominance": fn_check_wetland,
        "mfg-usda-crp-midcontract-audit": fn_check_crp,
        "mfg-usda-nop-organic-36mo-audit": fn_check_nop,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_ust(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("tank_id", "opening_gal", "deliveries_gal",
                  "sales_gal", "closing_gal", "period_days")
        missing = []
        for name in fields:
            if d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        tank_id = u.str_id(d.get("tank_id"), 80)
        opening = u.int_in(d.get("opening_gal"), 0, 1000000000)
        deliveries = u.int_in(d.get("deliveries_gal"), 0, 1000000000)
        sales = u.int_in(d.get("sales_gal"), 0, 1000000000)
        closing = u.int_in(d.get("closing_gal"), 0, 1000000000)
        days = u.int_in(d.get("period_days"), 1, 366)
        if None in (tank_id, opening, deliveries, sales, closing, days):
            return u.inv(tid, "bad_input")
        expected = opening + deliveries - sales
        variance = closing - expected
        gross = opening + deliveries
        absv = abs(variance)
        c1 = absv * 100 <= gross
        cm = absv * 30 <= 130 * days
        c01 = absv * 10 <= days * 24
        c02 = absv * 10 <= 2 * days * 24
        ok = c1 and cm and c01
        return {
            "task_id": tid, "status": "valid", "tank_id": tank_id,
            "expected_gal": expected, "variance_gal": variance,
            "within_1pct": c1, "within_130gal_month": cm,
            "within_01gph": c01, "within_02gph": c02,
            "compliant": bool(ok),
        }

    def fn_check_vet(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("animal_id", "treatment_date", "withdrawal_days", "as_of_date")
        missing = []
        for name in fields:
            if d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        animal_id = u.str_id(d.get("animal_id"), 80)
        treatment = u.parse_date(d.get("treatment_date"))
        as_of = u.parse_date(d.get("as_of_date"))
        days = u.int_in(d.get("withdrawal_days"), 0, 36500)
        if None in (animal_id, treatment, as_of, days):
            return u.inv(tid, "bad_input")
        clearance = treatment + datetime.timedelta(days)
        diff = (clearance - as_of).days
        cleared = diff <= 0
        remain = diff if diff > 0 else 0
        return {
            "task_id": tid, "status": "valid", "animal_id": animal_id,
            "clearance_date": clearance.isoformat(),
            "days_remaining": remain, "cleared": bool(cleared),
        }

    def fn_check_brix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("block_id") is None:
            missing.append("block_id")
        if d.get("readings_csv") is None and d.get("readings") is None:
            missing.append("readings")
        if missing:
            return u.need(tid, missing)
        block_id = u.str_id(d.get("block_id"), 80)
        if block_id is None:
            return u.inv(tid, "bad_input")
        pairs = []
        if d.get("readings_csv") is not None:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("brix", "ta_x10"), max_rows=50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                b = u.csv_int(row[0], 1, 600)
                ta = u.csv_int(row[1], 1, 2000)
                if b is None or ta is None:
                    return u.inv(tid, "bad_input")
                pairs.append((b, ta))
        else:
            rd = d.get("readings")
            if not isinstance(rd, list) or not rd or len(rd) > 50:
                return u.inv(tid, "bad_input")
            for item in rd:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                b = u.int_in(item.get("brix"), 1, 600)
                ta = u.int_in(item.get("ta_x10"), 1, 2000)
                if b is None or ta is None:
                    return u.inv(tid, "bad_input")
                pairs.append((b, ta))
        n = len(pairs)
        sum_b = sum(x[0] for x in pairs)
        sum_ta = sum(x[1] for x in pairs)
        mean_b10 = u.div_he(sum_b * 10, n)
        mean_ta = u.div_he(sum_ta, n)
        inner = 258600 - u.div_he(mean_b10 * 227100, 2582)
        sg = 1000 + u.div_he(mean_b10 * 100000, inner)
        abv = u.div_he(mean_b10 * 59, 10)
        ratio = u.div_he(mean_b10 * 100, mean_ta)
        meets = (220 <= mean_b10 <= 260) and (300 <= ratio <= 400)
        return {
            "task_id": tid, "status": "valid", "block_id": block_id,
            "readings_count": n, "brix_mean_x10": mean_b10,
            "ta_mean_x10": mean_ta, "sg_milli": sg,
            "potential_abv_centi": abv, "brix_ta_ratio_centi": ratio,
            "meets_target": bool(meets),
        }

    def fn_check_visl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("facility_id") is None:
            missing.append("facility_id")
        if d.get("samples_csv") is None and d.get("samples") is None:
            missing.append("samples")
        if missing:
            return u.need(tid, missing)
        facility_id = u.str_id(d.get("facility_id"), 80)
        if facility_id is None:
            return u.inv(tid, "bad_input")
        parsed = []
        header = ("voc", "subslab", "indoor", "gw", "rsl_c", "rsl_hi")
        if d.get("samples_csv") is not None:
            raw = d.get("samples_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "bad_input")
                voc = u.str_id(row[0], 80)
                sub = u.csv_int(row[1], 0, 1000000000)
                ind = u.csv_int(row[2], 0, 1000000000)
                gw = u.csv_int(row[3], 0, 1000000000)
                rc = u.csv_int(row[4], 1, 1000000000)
                rh = u.csv_int(row[5], 1, 1000000000)
                if None in (voc, sub, ind, gw, rc, rh):
                    return u.inv(tid, "bad_input")
                parsed.append((sub, ind, gw, rc, rh))
        else:
            sm = d.get("samples")
            if not isinstance(sm, list) or not sm or len(sm) > 50:
                return u.inv(tid, "bad_input")
            for item in sm:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                voc = u.str_id(item.get("voc"), 80)
                sub = u.int_in(item.get("subslab"), 0, 1000000000)
                ind = u.int_in(item.get("indoor"), 0, 1000000000)
                gw = u.int_in(item.get("gw"), 0, 1000000000)
                rc = u.int_in(item.get("rsl_c"), 1, 1000000000)
                rh = u.int_in(item.get("rsl_hi"), 1, 1000000000)
                if None in (voc, sub, ind, gw, rc, rh):
                    return u.inv(tid, "bad_input")
                parsed.append((sub, ind, gw, rc, rh))
        max_eff = 0
        c_ex = 0
        h_ex = 0
        for sub, ind, gw, rc, rh in parsed:
            e1 = u.div_he(sub * 3, 100)
            e2 = u.div_he(gw, 1000)
            eff = max(ind, e1, e2)
            if max_eff < eff:
                max_eff = eff
            if eff > rc:
                c_ex = c_ex + 1
            if eff > rh:
                h_ex = h_ex + 1
        return {
            "task_id": tid, "status": "valid", "facility_id": facility_id,
            "sample_count": len(parsed), "max_effective_ug_m3": max_eff,
            "cancer_exceedances": c_ex, "hi_exceedances": h_ex,
            "passes": bool(c_ex == 0 and h_ex == 0),
        }

    def fn_check_vra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("field_id", "tender_lbs", "n_cap_lbs"):
            if d.get(k) is None:
                missing.append(k)
        if d.get("zones_csv") is None and d.get("zones") is None:
            missing.append("zones")
        if missing:
            return u.need(tid, missing)
        field_id = u.str_id(d.get("field_id"), 80)
        tender = u.int_in(d.get("tender_lbs"), 1, 1000000000)
        cap = u.int_in(d.get("n_cap_lbs"), 0, 1000000000000)
        if None in (field_id, tender, cap):
            return u.inv(tid, "bad_input")
        parsed = []
        header = ("zone", "acres_x10", "rate_x10", "n_x10")
        if d.get("zones_csv") is not None:
            raw = d.get("zones_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                zone = u.str_id(row[0], 80)
                acres = u.csv_int(row[1], 0, 100000000)
                rate = u.csv_int(row[2], 0, 10000000)
                nraw = u.csv_int(row[3], 0, 1000)
                if None in (zone, acres, rate, nraw):
                    return u.inv(tid, "bad_input")
                parsed.append((acres, rate, nraw))
        else:
            zs = d.get("zones")
            if not isinstance(zs, list) or not zs or len(zs) > 50:
                return u.inv(tid, "bad_input")
            for item in zs:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                zone = u.str_id(item.get("zone"), 80)
                acres = u.int_in(item.get("acres_x10"), 0, 100000000)
                rate = u.int_in(item.get("rate_x10"), 0, 10000000)
                nraw = u.int_in(item.get("n_x10"), 0, 1000)
                if None in (zone, acres, rate, nraw):
                    return u.inv(tid, "bad_input")
                parsed.append((acres, rate, nraw))
        total_prod = 0
        total_n = 0
        for acres, rate, nraw in parsed:
            prod = acres * rate
            total_prod = total_prod + prod
            total_n = total_n + u.div_he(prod * nraw, 1000)
        cap_centi = cap * 100
        capacity = tender * 100
        loads = 0 if total_prod == 0 else (total_prod + capacity - 1) // capacity
        return {
            "task_id": tid, "status": "valid", "field_id": field_id,
            "zone_count": len(parsed),
            "total_product_lbs_centi": total_prod,
            "total_product_tons_centi": u.div_he(total_prod, 2000),
            "total_n_lbs_centi": total_n,
            "within_n_cap": bool(total_n <= cap_centi),
            "tender_loads": loads,
        }

    CHECK_FNS = {
        "mfg-ust-sir-tank-reconcile-qa": fn_check_ust,
        "mfg-vet-withdrawal-slaughter-qa": fn_check_vet,
        "mfg-vineyard-brix-ta-potential": fn_check_brix,
        "mfg-visl-vapor-intrusion-rsl-qa": fn_check_visl,
        "mfg-vra-zone-prescription-balance": fn_check_vra,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_water_right(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("parcel_id", "permit_acre_ft") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        p_id = u.str_id(d["parcel_id"])
        perm_af = u.int_in(d["permit_acre_ft"], 0, 10**9)
        if p_id is None or perm_af is None:
            return u.inv(tid, "bad_field")
        gallons = []
        if d.get("entries") is not None:
            src = d["entries"]
            if type(src) is not list or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_row")
            for rec in src:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_row")
                un = u.str_id(rec.get("units"), cap=8)
                amt = u.int_in(rec.get("value"), 0, 10**15)
                if un not in {"gal", "ccf"} or amt is None:
                    return u.inv(tid, "bad_row")
                gallons.append(amt * 748 if un == "ccf" else amt)
        elif d.get("entries_csv") is not None:
            txt = d["entries_csv"]
            if type(txt) is not str:
                return u.inv(tid, "bad_row")
            tbl = u.parse_csv(txt, ("units", "value"), max_rows=50)
            if not isinstance(tbl, list) or not tbl:
                return u.inv(tid, "bad_row")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_row")
                un = u.str_id(row[0], cap=8)
                amt = u.csv_int(row[1], 0, 10**15)
                if un not in {"gal", "ccf"} or amt is None:
                    return u.inv(tid, "bad_row")
                gallons.append(amt * 748 if un == "ccf" else amt)
        else:
            return u.need(tid, ["entries"])
        af_x100 = u.div_he(sum(gallons) * 100, 325851)
        lim_x100 = perm_af * 100
        status_flag = "over_100" if af_x100 > lim_x100 else ("over_90" if af_x100 * 10 > lim_x100 * 9 else "ok")
        return {
            "task_id": tid, "status": "valid", "parcel_id": p_id,
            "acre_ft_x100": af_x100, "permit_acre_ft": perm_af, "flag": status_flag,
        }

    def fn_check_tank(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("tank_id", "tank_gal") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        t_id = u.str_id(d["tank_id"])
        cap_g = u.int_in(d["tank_gal"], 1, 10**9)
        if t_id is None or cap_g is None:
            return u.inv(tid, "bad_field")
        cl_vals = []
        out_vals = []
        if d.get("entries") is not None:
            src = d["entries"]
            if type(src) is not list or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_row")
            for rec in src:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_row")
                quad = (
                    u.int_in(rec.get("hour"), 0, 23), u.int_in(rec.get("level_pct"), 0, 100),
                    u.int_in(rec.get("cl2_x100"), 0, 1000), u.int_in(rec.get("out_gal"), 0, 10**9),
                )
                if any(v is None for v in quad):
                    return u.inv(tid, "bad_row")
                cl_vals.append(quad[2])
                out_vals.append(quad[3])
        elif d.get("entries_csv") is not None:
            txt = d["entries_csv"]
            if type(txt) is not str:
                return u.inv(tid, "bad_row")
            tbl = u.parse_csv(txt, ("hour", "level_pct", "cl2_x100", "out_gal"), max_rows=50)
            if not isinstance(tbl, list) or not tbl:
                return u.inv(tid, "bad_row")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                quad = (
                    u.csv_int(row[0], 0, 23), u.csv_int(row[1], 0, 100),
                    u.csv_int(row[2], 0, 1000), u.csv_int(row[3], 0, 10**9),
                )
                if any(v is None for v in quad):
                    return u.inv(tid, "bad_row")
                cl_vals.append(quad[2])
                out_vals.append(quad[3])
        else:
            return u.need(tid, ["entries"])
        sum_out = sum(out_vals)
        if sum_out <= 0 or not cl_vals:
            return u.inv(tid, "bad_row")
        lo_cl = min(cl_vals)
        turn_x100 = u.div_he(sum_out * 10000, cap_g)
        if turn_x100 <= 0:
            return u.inv(tid, "bad_row")
        age_x100 = u.div_he(24000000, turn_x100)
        low_cl = lo_cl < 20
        old_w = age_x100 > 12000
        status_flag = "cl2_low_age" if (low_cl and old_w) else ("cl2_low" if low_cl else ("age_over_5d" if old_w else "ok"))
        return {
            "task_id": tid, "status": "valid", "tank_id": t_id,
            "turnover_pct_x100": turn_x100, "water_age_h_x100": age_x100,
            "min_cl2_x100": lo_cl, "flag": status_flag,
        }

    def fn_check_well(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("well_id", "baseline_sc_x100", "pump_depth_ft_x100") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        w_id = u.str_id(d["well_id"])
        base_sc = u.int_in(d["baseline_sc_x100"], 1, 10**9)
        p_depth = u.int_in(d["pump_depth_ft_x100"], 0, 10**9)
        if w_id is None or base_sc is None or p_depth is None:
            return u.inv(tid, "bad_field")
        samples = []
        if d.get("entries") is not None:
            src = d["entries"]
            if type(src) is not list or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_row")
            for rec in src:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_row")
                tri = (
                    u.int_in(rec.get("static_ft_x100"), 0, 10**9),
                    u.int_in(rec.get("pumping_ft_x100"), 0, 10**9),
                    u.int_in(rec.get("gpm"), 1, 10**9),
                )
                if any(v is None for v in tri) or tri[1] <= tri[0]:
                    return u.inv(tid, "bad_row")
                samples.append(tri)
        elif d.get("entries_csv") is not None:
            txt = d["entries_csv"]
            if type(txt) is not str:
                return u.inv(tid, "bad_row")
            tbl = u.parse_csv(txt, ("static_ft_x100", "pumping_ft_x100", "gpm"), max_rows=50)
            if not isinstance(tbl, list) or not tbl:
                return u.inv(tid, "bad_row")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_row")
                tri = (
                    u.csv_int(row[0], 0, 10**9),
                    u.csv_int(row[1], 0, 10**9),
                    u.csv_int(row[2], 1, 10**9),
                )
                if any(v is None for v in tri) or tri[1] <= tri[0]:
                    return u.inv(tid, "bad_row")
                samples.append(tri)
        else:
            return u.need(tid, ["entries"])
        if not samples:
            return u.inv(tid, "bad_row")
        scs = [u.div_he(g * 10000, pu - st) for st, pu, g in samples]
        decls = [u.div_he((base_sc - sc) * 10000, base_sc) for sc in scs]
        subs = [p_depth - pu for _, pu, _ in samples]
        lo_sc = min(scs)
        hi_dec = max(decls)
        lo_sub = min(subs)
        d_flag = hi_dec >= 1500
        s_flag = lo_sub < 500
        status_flag = "decline_low_sub" if (d_flag and s_flag) else ("decline_15pct" if d_flag else ("low_submergence" if s_flag else "ok"))
        return {
            "task_id": tid, "status": "valid", "well_id": w_id,
            "min_sc_x100": lo_sc, "decline_bp": hi_dec,
            "min_submergence_x100": lo_sub, "flag": status_flag,
        }

    def fn_check_wet(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("test_id", "permit_tua_max", "permit_tuc_max") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        t_id = u.str_id(d["test_id"])
        a_max = u.int_in(d["permit_tua_max"], 0, 10**9)
        c_max = u.int_in(d["permit_tuc_max"], 0, 10**9)
        if t_id is None or a_max is None or c_max is None:
            return u.inv(tid, "bad_field")
        pts = []
        if d.get("entries") is not None:
            src = d["entries"]
            if type(src) is not list or not (2 <= len(src) <= 50):
                return u.inv(tid, "bad_row")
            for rec in src:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_row")
                c_v = u.int_in(rec.get("conc_pct"), 0, 100)
                s_v = u.int_in(rec.get("survival_pct"), 0, 100)
                if c_v is None or s_v is None:
                    return u.inv(tid, "bad_row")
                pts.append((c_v, s_v))
        elif d.get("entries_csv") is not None:
            txt = d["entries_csv"]
            if type(txt) is not str:
                return u.inv(tid, "bad_row")
            tbl = u.parse_csv(txt, ("conc_pct", "survival_pct"), max_rows=50)
            if not isinstance(tbl, list) or len(tbl) < 2:
                return u.inv(tid, "bad_row")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_row")
                c_v = u.csv_int(row[0], 0, 100)
                s_v = u.csv_int(row[1], 0, 100)
                if c_v is None or s_v is None:
                    return u.inv(tid, "bad_row")
                pts.append((c_v, s_v))
        else:
            return u.need(tid, ["entries"])
        pts.sort(key=lambda p: p[0])
        if any(pts[i][0] <= pts[i - 1][0] for i in range(1, len(pts))):
            return u.inv(tid, "bad_row")
        lc_val = None
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if y1 > 50 and y2 <= 50 and y1 > y2:
                lc_val = x1 * 100 + u.div_he((y1 - 50) * (x2 - x1) * 100, y1 - y2)
                break
        if lc_val is None or lc_val <= 0:
            return u.inv(tid, "bad_row")
        noec_cands = [x for x, y in pts if y >= 90]
        noec_v = max(noec_cands) if noec_cands else -1
        if noec_v <= 0:
            return u.inv(tid, "bad_row")
        noec_100 = noec_v * 100
        tua_100 = u.div_he(1000000, lc_val)
        tuc_100 = u.div_he(1000000, noec_100)
        return {
            "task_id": tid, "status": "valid", "test_id": t_id,
            "lc50_x100": lc_val, "noec_x100": noec_100,
            "tua_x100": tua_100, "tuc_x100": tuc_100,
            "flag": "exceeded" if (tua_100 > a_max * 100 or tuc_100 > c_max * 100) else "ok",
        }

    def fn_check_cpue(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("survey_id", "effort_hours") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        s_id = u.str_id(d["survey_id"])
        eff_h = u.int_in(d["effort_hours"], 1, 10**9)
        if s_id is None or eff_h is None:
            return u.inv(tid, "bad_field")
        by_sp: dict[str, list[int]] = {}
        if d.get("entries") is not None:
            src = d["entries"]
            if type(src) is not list or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_row")
            for rec in src:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_row")
                sp_v = u.str_id(rec.get("species"))
                m_v = u.int_in(rec.get("minute"), 0, 10**9)
                if sp_v is None or m_v is None:
                    return u.inv(tid, "bad_row")
                by_sp.setdefault(sp_v, []).append(m_v)
        elif d.get("entries_csv") is not None:
            txt = d["entries_csv"]
            if type(txt) is not str:
                return u.inv(tid, "bad_row")
            tbl = u.parse_csv(txt, ("species", "minute"), max_rows=50)
            if not isinstance(tbl, list) or not tbl:
                return u.inv(tid, "bad_row")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_row")
                sp_v = u.str_id(row[0])
                m_v = u.csv_int(row[1], 0, 10**9)
                if sp_v is None or m_v is None:
                    return u.inv(tid, "bad_row")
                by_sp.setdefault(sp_v, []).append(m_v)
        else:
            return u.need(tid, ["entries"])
        indep_counts = []
        for mins_raw in by_sp.values():
            ms = sorted(mins_raw)
            n_kept = 1
            anchor = ms[0]
            for m_val in ms[1:]:
                if m_val - anchor >= 30:
                    n_kept += 1
                    anchor = m_val
            indep_counts.append(n_kept)
        det_tot = sum(indep_counts)
        if det_tot <= 0:
            return u.inv(tid, "bad_row")
        def log_scaled(x):
            scale = 1000000
            ln2 = 693147
            if x <= 1:
                return 0
            val = x * scale
            sh = 0
            while val >= 2 * scale:
                val //= 2
                sh += 1
            z = ((val - scale) * scale) // (val + scale)
            z2 = (z * z) // scale
            term = z
            acc = z
            for odd in range(3, 60, 2):
                term = (term * z2) // scale
                if term == 0:
                    break
                acc += term // odd
            return u.div_he((2 * acc + sh * ln2) * 10000, scale)
        cpue_v = u.div_he(det_tot * 1000, eff_h)
        weighted = sum(c * log_scaled(c) for c in indep_counts)
        sh_v = max(0, log_scaled(det_tot) - u.div_he(weighted, det_tot))
        return {
            "task_id": tid, "status": "valid", "survey_id": s_id,
            "detections": det_tot, "richness": len(indep_counts),
            "cpue_x1000": cpue_v, "shannon_x10000": sh_v,
        }

    CHECK_FNS = {
        "mfg-water-right-acreft-meter-tie": fn_check_water_right,
        "mfg-water-tank-turnover-cl2-qa": fn_check_tank,
        "mfg-well-drawdown-specific-cap": fn_check_well,
        "mfg-wet-bioassay-lc50-tuc-audit": fn_check_wet,
        "mfg-wildlife-transect-cpue-index": fn_check_cpue,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Aboveground oil-tank farm capacities + dike LxWxH & displacement to 40 CFR 112": "mfg-spcc-secondary-containment",
  "Yield goal + legume history, manure N & irrigation NO3 ppm to net side-dress N": "mfg-split-nitrogen-credit-budget",
  "Boom sprayer speed MPH, nozzle spacing & catch-cup mL/min to actual GPA": "mfg-sprayer-nozzle-gpa-cal-check",
  "EPA Method 5/29 stack traverse pitot dP, nozzle & dry-gas meter to % isokinetic": "mfg-stack-method5-isokinetic-qa",
  "Stream restoration Wolman 100-pebble count & cross-section to D50/D84 & LWD": "mfg-stream-wolman-pebble-d50-lwd",
  "Used cooking oil tank receipts + lab MIU% & FFA% to net biodiesel feedstock $": "mfg-uco-biodiesel-ffa-settlement",
  "Municipal arborist tree inventory CSV to canopy cover % & CTLA trunk value": "mfg-urban-tree-ctla-canopy-audit",
  "Wetland plot stratum % cover & WIS (OBL/FACW/FAC/UPL) to USACE 50/20 & PI QA": "mfg-usace-wetland-5020-dominance",
  "USDA CRP contract tracts, rental $/acre & MCM activities to compliance tie": "mfg-usda-crp-midcontract-audit",
  "Field input logs, prohibited-substance dates & buffer maps to USDA NOP QA": "mfg-usda-nop-organic-36mo-audit",
  "Gas-station/fleet UST daily stick-gauge, POS sales & deliveries to EPA SIR QA": "mfg-ust-sir-tank-reconcile-qa",
  "Animal ear-tag treatment logs + drug withdrawal days to safe market/milk gate": "mfg-vet-withdrawal-slaughter-qa",
  "Vineyard block Brix, pH, titratable acidity & berry weight CSV to harvest plan": "mfg-vineyard-brix-ta-potential",
  "Sub-slab soil-gas & indoor-air VOC ug/m3 CSV to EPA VISL attenuation screen": "mfg-visl-vapor-intrusion-rsl-qa",
  "Management-zone acreage & VRA fertilizer rates CSV to mass-balance blend": "mfg-vra-zone-prescription-balance",
  "Irrigation canal/well flowmeter totalizer CSV vs seasonal acre-ft permit": "mfg-water-right-acreft-meter-tie",
  "Potable storage tank hourly SCADA level & Cl2 residual CSV to water-age & min": "mfg-water-tank-turnover-cl2-qa",
  "Ag well static/pumping depth & GPM telemetry CSV to specific-capacity trend": "mfg-well-drawdown-specific-cap",
  "Whole Effluent Toxicity dilution survival/repro CSV to NOEC, LC50 & TUc": "mfg-wet-bioassay-lc50-tuc-audit",
  "Camera-trap / point-count transect survey CSV to CPUE, Shannon H' & richness": "mfg-wildlife-transect-cpue-index"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
