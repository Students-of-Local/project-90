#!/usr/bin/env python3
"""Deterministic renderer for mfg-spcc-secondary-containment."""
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

    def render_spcc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("dike_length_ft", "dike_width_ft", "dike_height_ft", "rain_inches_x100", "tanks")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        dl = u.int_in(d.get("dike_length_ft"), 1, 10000)
        dw = u.int_in(d.get("dike_width_ft"), 1, 10000)
        dh = u.int_in(d.get("dike_height_ft"), 1, 10000)
        rain = u.int_in(d.get("rain_inches_x100"), 0, 100000)
        tanks = d.get("tanks")
        if dl is None or dw is None or dh is None or rain is None:
            return u.inv(tid, "bad_value")
        if not isinstance(tanks, list) or not tanks or len(tanks) > 50:
            return u.inv(tid, "bad_tanks")
        disp = 0
        largest = 0
        n_tanks = 0
        for tk in tanks:
            if not isinstance(tk, dict):
                return u.inv(tid, "bad_tanks")
            tid_ok = u.str_id(tk.get("tank_id"))
            cap = u.int_in(tk.get("capacity_gal"), 1, 1000000000)
            dcf = u.int_in(tk.get("displacement_cf"), 0, 1000000000)
            pcf = 0
            if tk.get("pedestal_cf") is not None:
                pcf = u.int_in(tk.get("pedestal_cf"), 0, 1000000000)
                if pcf is None:
                    return u.inv(tid, "bad_tanks")
            if tid_ok is None or cap is None or dcf is None:
                return u.inv(tid, "bad_tanks")
            disp += dcf + pcf
            if cap > largest:
                largest = cap
            n_tanks += 1
        gross_cf = dl * dw * dh
        if gross_cf <= disp:
            return u.inv(tid, "bad_geometry")
        net_cf = gross_cf - disp
        gross_gal = u.div_he(gross_cf * 748052, 100000)
        net_gal = u.div_he(net_cf * 748052, 100000)
        rain_gal = u.div_he(dl * dw * rain * 748052, 120000000)
        required = largest + rain_gal
        ratio_x1000 = u.div_he(net_gal * 1000, required) if required > 0 else 0
        return {"task_id": tid, "status": "valid", "tank_count": n_tanks,
                "gross_volume_cf": gross_cf, "displacement_cf": disp, "net_volume_cf": net_cf,
                "gross_gal": gross_gal, "net_gal": net_gal, "largest_tank_gal": largest,
                "rain_freeboard_gal": rain_gal, "required_gal": required,
                "containment_ratio_x1000": ratio_x1000, "passes_112": net_gal >= required}

    def render_n_budget(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("yield_goal_bu_ac", "n_lb_per_bu", "prev_crop", "legume_years", "manure_tons_ac", "manure_n_lb_per_ton", "manure_mineralization_bps", "water_ac_in_x100", "no3_n_ppm")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        yg = u.int_in(d.get("yield_goal_bu_ac"), 0, 1000)
        nf = u.int_in(d.get("n_lb_per_bu"), 0, 1000)
        crop = u.str_id(d.get("prev_crop"))
        ly = u.int_in(d.get("legume_years"), 0, 5)
        mt = u.int_in(d.get("manure_tons_ac"), 0, 1000)
        mn = u.int_in(d.get("manure_n_lb_per_ton"), 0, 1000)
        mb = u.int_in(d.get("manure_mineralization_bps"), 0, 10000)
        wa = u.int_in(d.get("water_ac_in_x100"), 0, 100000)
        ppm = u.int_in(d.get("no3_n_ppm"), 0, 10000)
        if yg is None or nf is None or ly is None or mt is None or mn is None or mb is None or wa is None or ppm is None:
            return u.inv(tid, "bad_value")
        if crop not in ("soybean", "alfalfa", "corn", "wheat", "none"):
            return u.inv(tid, "bad_value")
        gross = yg * nf
        legume = 0
        if crop == "soybean" and ly >= 1:
            legume = 40
        elif crop == "alfalfa":
            if ly >= 2:
                legume = 150
            elif ly == 1:
                legume = 100
        manure = u.div_he(mt * mn * mb, 10000)
        irrigation = u.div_he(wa * ppm * 2263, 1000000)
        credits = legume + manure + irrigation
        raw_net = gross - credits
        net = raw_net if raw_net > 0 else 0
        return {"task_id": tid, "status": "valid", "gross_n_lb_ac": gross,
                "legume_credit_lb_ac": legume, "manure_n_credit_lb_ac": manure,
                "irrigation_n_credit_lb_ac": irrigation, "total_credits_lb_ac": credits,
                "net_side_dress_n_lb_ac": net, "credit_exceeds_need": raw_net < 0}

    def render_sprayer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("speed_mph_x10", "nozzle_spacing_in", "current_psi", "spec_gpm_milli", "nozzles")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sp = u.int_in(d.get("speed_mph_x10"), 1, 10000)
        spacing = u.int_in(d.get("nozzle_spacing_in"), 1, 1000)
        psi = u.int_in(d.get("current_psi"), 1, 1000)
        spec = u.int_in(d.get("spec_gpm_milli"), 1, 10000)
        nozzles = d.get("nozzles")
        if sp is None or spacing is None or psi is None or spec is None:
            return u.inv(tid, "bad_value")
        if not isinstance(nozzles, list) or not nozzles or len(nozzles) > 50:
            return u.inv(tid, "bad_nozzles")
        gpms = []
        worn_flags = []
        total_gpm = 0
        worn_count = 0
        for nz in nozzles:
            if not isinstance(nz, dict):
                return u.inv(tid, "bad_nozzles")
            nid = u.str_id(nz.get("nozzle_id"))
            catch = u.int_in(nz.get("catch_ml_min"), 1, 1000000)
            if nid is None or catch is None:
                return u.inv(tid, "bad_nozzles")
            gpm = u.div_he(catch * 264172, 1000000)
            if gpm <= 0:
                return u.inv(tid, "bad_nozzles")
            worn = abs(gpm - spec) * 10 > spec
            if worn:
                worn_count += 1
            gpms.append(gpm)
            worn_flags.append(worn)
            total_gpm += gpm
        avg = u.div_he(total_gpm, len(gpms))
        if avg <= 0:
            return u.inv(tid, "bad_nozzles")
        gpa_x100 = u.div_he(5940 * avg, sp * spacing)
        spec_gpa_x100 = u.div_he(5940 * spec, sp * spacing)
        target_psi = u.div_he(psi * spec * spec, avg * avg)
        return {"task_id": tid, "status": "valid", "nozzle_count": len(gpms),
                "nozzle_gpm_milli": gpms, "worn_flags": worn_flags, "worn_count": worn_count,
                "avg_gpm_milli": avg, "gpa_x100": gpa_x100,
                "spec_gpa_x100": spec_gpa_x100, "within_10pct": abs(gpa_x100 - spec_gpa_x100) * 10 <= spec_gpa_x100,
                "target_psi": target_psi}

    def render_method5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("dp_inh2o_milli", "stack_temp_f", "stack_press_x100", "cp_x100", "mw", "stack_area_x100", "moisture_x10", "nozzle_diam_milli", "sample_time_min", "sample_vol_x1000", "catch_mg")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        dp = u.int_in(d.get("dp_inh2o_milli"), 1, 100000)
        tf = u.int_in(d.get("stack_temp_f"), 32, 2000)
        press = u.int_in(d.get("stack_press_x100"), 1000, 4000)
        cp = u.int_in(d.get("cp_x100"), 50, 100)
        mw = u.int_in(d.get("mw"), 10, 100)
        area = u.int_in(d.get("stack_area_x100"), 1, 1000000)
        moist = u.int_in(d.get("moisture_x10"), 0, 300)
        diam = u.int_in(d.get("nozzle_diam_milli"), 100, 10000)
        tmin = u.int_in(d.get("sample_time_min"), 1, 10000)
        svol = u.int_in(d.get("sample_vol_x1000"), 1, 1000000000)
        catch = u.int_in(d.get("catch_mg"), 0, 1000000000)
        if dp is None or tf is None or press is None or cp is None or mw is None or area is None or moist is None or diam is None or tmin is None or svol is None or catch is None:
            return u.inv(tid, "bad_value")
        t_r = tf + 460
        num_sq = (8549 * cp) ** 2 * dp * t_r
        den_sq = 100000 * press * mw
        vel_x100 = isqrt(num_sq // den_sq)
        if vel_x100 <= 0:
            return u.inv(tid, "bad_value")
        qnum = vel_x100 * area * 60 * 528 * press * (1000 - moist)
        qden = 100 * t_r * 2992 * 1000
        if qden <= 0:
            return u.inv(tid, "bad_value")
        dscfm_x100 = u.div_he(qnum, qden)
        gr_x1000 = u.div_he(catch * 100000000000, 6479891 * svol)
        lb_x1000 = u.div_he(gr_x1000 * dscfm_x100 * 3, 35000)
        iso_num = 314159 * diam * diam * vel_x100 * tmin * 60 * 528 * press * (1000 - moist) * 1000000
        iso_den = 57600000000000 * 100 * t_r * 2992 * 1000 * svol
        iso_x10 = u.div_he(iso_num, iso_den)
        return {"task_id": tid, "status": "valid", "velocity_fps_x100": vel_x100,
                "dscfm_x100": dscfm_x100, "gr_dscf_x1000": gr_x1000,
                "lb_hr_x1000": lb_x1000, "isokinetic_pct_x10": iso_x10,
                "isokinetic_ok": 900 <= iso_x10 <= 1100}

    def render_wolman(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("pebble_bins", "bankfull_width_ft_x100", "bankfull_depth_ft_x100", "reach_length_ft", "lwd_count")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        bins = d.get("pebble_bins")
        w = u.int_in(d.get("bankfull_width_ft_x100"), 1, 1000000)
        dep = u.int_in(d.get("bankfull_depth_ft_x100"), 1, 1000000)
        reach = u.int_in(d.get("reach_length_ft"), 1, 1000000)
        lwd = u.int_in(d.get("lwd_count"), 1, 10000)
        if w is None or dep is None or reach is None or lwd is None:
            return u.inv(tid, "bad_value")
        if not isinstance(bins, list) or not bins or len(bins) > 30:
            return u.inv(tid, "bad_bins")
        agg = {}
        for b in bins:
            if not isinstance(b, dict):
                return u.inv(tid, "bad_bins")
            phi = u.int_in(b.get("phi"), -10, 20)
            cnt = u.int_in(b.get("count"), 1, 10000)
            if phi is None or cnt is None:
                return u.inv(tid, "bad_bins")
            agg[phi] = agg.get(phi, 0) + cnt
        total = sum(agg.values())
        if total <= 0:
            return u.inv(tid, "bad_bins")
        ordered = sorted(agg.keys(), reverse=True)
        def pct_phi(percent):
            target = total * percent
            c0 = 0
            prev_phi = ordered[0]
            for phi in ordered:
                c1 = c0 + agg[phi]
                if c1 * 100 >= target:
                    if phi == prev_phi and c0 == 0:
                        return phi * 100
                    return prev_phi * 100 + u.div_he((target - c0 * 100) * (phi - prev_phi), c1 - c0)
                prev_phi = phi
                c0 = c1
            return ordered[-1] * 100
        d16_phi = pct_phi(16)
        d50_phi = pct_phi(50)
        d84_phi = pct_phi(84)
        return {"task_id": tid, "status": "valid", "pebble_total": total,
                "d16_phi_x100": d16_phi, "d50_phi_x100": d50_phi, "d84_phi_x100": d84_phi,
                "d16_mm_x1000": _phi_to_mm_x1000(d16_phi),
                "d50_mm_x1000": _phi_to_mm_x1000(d50_phi),
                "d84_mm_x1000": _phi_to_mm_x1000(d84_phi),
                "bankfull_width_depth_ratio_x100": u.div_he(w * 100, dep),
                "lwd_spacing_ft_x100": u.div_he(reach * 100, lwd)}

    RENDER_FNS = {
        "mfg-spcc-secondary-containment": render_spcc,
        "mfg-split-nitrogen-credit-budget": render_n_budget,
        "mfg-sprayer-nozzle-gpa-cal-check": render_sprayer,
        "mfg-stack-method5-isokinetic-qa": render_method5,
        "mfg-stream-wolman-pebble-d50-lwd": render_wolman,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_uco(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("receipt_id", "gross_lbs", "miu_bp", "ffa_bp", "price_cents_lb")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        rid = u.str_id(d.get("receipt_id"))
        gross = u.int_in(d.get("gross_lbs"), 1, 100000000)
        miu = u.int_in(d.get("miu_bp"), 0, 10000)
        ffa = u.int_in(d.get("ffa_bp"), 0, 10000)
        price = u.int_in(d.get("price_cents_lb"), 0, 10000000)
        if rid is None or gross is None or miu is None or ffa is None or price is None:
            return u.inv(tid, "bad_input")
        disc = miu + ffa
        if disc > 10000:
            return u.inv(tid, "bad_input")
        net_lbs = u.div_he(gross * (10000 - disc), 10000)
        return {"task_id": tid, "status": "valid", "net_lbs": net_lbs, "net_cents": net_lbs * price, "discount_bp": disc}

    def fn_render_tree(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        pv = d.get("parcel_sqft")
        csv_raw = d.get("trees_csv")
        json_trees = d.get("trees")
        missing = []
        if pv is None:
            missing.append("parcel_sqft")
        if csv_raw is None and json_trees is None:
            missing.append("trees")
        if missing:
            return u.need(tid, missing)
        parcel = u.int_in(pv, 1, 100000000)
        if parcel is None:
            return u.inv(tid, "bad_input")
        rows = []
        if csv_raw is not None:
            if not isinstance(csv_raw, str) or csv_raw == "":
                return u.inv(tid, "bad_input")
            header = ("base_cents", "species_bp", "condition_bp", "location_bp", "crown_r_ft", "counted")
            parsed = u.parse_csv(csv_raw, header, max_rows=50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_input")
            if len(parsed) > 50:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 6:
                    return u.inv(tid, "bad_input")
                b = u.csv_int(r[0], 0, 100000000)
                s = u.csv_int(r[1], 0, 100000)
                c = u.csv_int(r[2], 0, 100000)
                l = u.csv_int(r[3], 0, 100000)
                rad = u.csv_int(r[4], 0, 10000)
                cnt = u.csv_bool(r[5])
                if b is None or s is None or c is None or l is None or rad is None or cnt is None:
                    return u.inv(tid, "bad_input")
                if cnt:
                    rows.append((b, s, c, l, rad))
        else:
            if not isinstance(json_trees, list) or len(json_trees) == 0 or len(json_trees) > 50:
                return u.inv(tid, "bad_input")
            for it in json_trees:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                b = u.int_in(it.get("base_cents"), 0, 100000000)
                s = u.int_in(it.get("species_bp"), 0, 100000)
                c = u.int_in(it.get("condition_bp"), 0, 100000)
                l = u.int_in(it.get("location_bp"), 0, 100000)
                rad = u.int_in(it.get("crown_r_ft"), 0, 10000)
                cnt = it.get("counted")
                if b is None or s is None or c is None or l is None or rad is None or not isinstance(cnt, bool):
                    return u.inv(tid, "bad_input")
                if cnt:
                    rows.append((b, s, c, l, rad))
        area = 0
        val = 0
        for b, s, c, l, rad in rows:
            area += u.div_he(314159 * rad * rad, 100000)
            val += u.div_he(b * s * c * l, 1000000000000)
        pct_bp = u.div_he(area * 10000, parcel)
        return {"task_id": tid, "status": "valid", "canopy_pct_bp": pct_bp, "crown_area_sqft": area, "tree_value_cents": val, "tree_count": len(rows)}

    def fn_render_wetland(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("plot_id", "species", "hydric_soil", "hydrology")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d.get("plot_id"))
        soil = u.int_in(d.get("hydric_soil"), 0, 1)
        hyd = u.int_in(d.get("hydrology"), 0, 1)
        raw = d.get("species")
        if pid is None or soil is None or hyd is None:
            return u.inv(tid, "bad_input")
        if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 30:
            return u.inv(tid, "bad_input")
        items = []
        for it in raw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            name = u.str_id(it.get("sp"))
            cov = u.int_in(it.get("cover_pct"), 0, 100)
            wis = u.int_in(it.get("wis"), 1, 5)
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

    def fn_render_crp(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("activity", "done_date", "window_start", "window_end", "acres_bp", "rental_cents_per_acre", "reported_cents")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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

    def fn_render_nop(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("last_input_date", "harvest_date", "buffer_width_ft", "required_buffer_ft")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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

    RENDER_FNS = {
        "mfg-uco-biodiesel-ffa-settlement": fn_render_uco,
        "mfg-urban-tree-ctla-canopy-audit": fn_render_tree,
        "mfg-usace-wetland-5020-dominance": fn_render_wetland,
        "mfg-usda-crp-midcontract-audit": fn_render_crp,
        "mfg-usda-nop-organic-36mo-audit": fn_render_nop,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_ust(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("tank_id", "opening_gal", "deliveries_gal",
               "sales_gal", "closing_gal", "period_days")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        tank_id = u.str_id(d.get("tank_id"), 80)
        opening = u.int_in(d.get("opening_gal"), 0, 1000000000)
        deliveries = u.int_in(d.get("deliveries_gal"), 0, 1000000000)
        sales = u.int_in(d.get("sales_gal"), 0, 1000000000)
        closing = u.int_in(d.get("closing_gal"), 0, 1000000000)
        days = u.int_in(d.get("period_days"), 1, 366)
        if (tank_id is None or opening is None or deliveries is None or
                sales is None or closing is None or days is None):
            return u.inv(tid, "bad_input")
        expected = opening + deliveries - sales
        variance = closing - expected
        gross = opening + deliveries
        absv = -variance if variance < 0 else variance
        within_1 = absv * 100 <= gross
        within_month = absv * 30 <= 130 * days
        within_01 = absv * 10 <= days * 24
        within_02 = absv * 10 <= 2 * days * 24
        return {
            "task_id": tid, "status": "valid", "tank_id": tank_id,
            "expected_gal": expected, "variance_gal": variance,
            "within_1pct": within_1, "within_130gal_month": within_month,
            "within_01gph": within_01, "within_02gph": within_02,
            "compliant": bool(within_1 and within_month and within_01),
        }

    def fn_render_vet(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("animal_id", "treatment_date", "withdrawal_days", "as_of_date")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        animal_id = u.str_id(d.get("animal_id"), 80)
        treatment = u.parse_date(d.get("treatment_date"))
        as_of = u.parse_date(d.get("as_of_date"))
        days = u.int_in(d.get("withdrawal_days"), 0, 36500)
        if animal_id is None or treatment is None or as_of is None or days is None:
            return u.inv(tid, "bad_input")
        clearance = treatment + datetime.timedelta(days=days)
        remaining = (clearance - as_of).days
        cleared = remaining <= 0
        if remaining < 0:
            remaining = 0
        return {
            "task_id": tid, "status": "valid", "animal_id": animal_id,
            "clearance_date": clearance.isoformat(),
            "days_remaining": remaining, "cleared": bool(cleared),
        }

    def fn_render_brix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("block_id") is None:
            miss.append("block_id")
        if d.get("readings") is None and d.get("readings_csv") is None:
            miss.append("readings")
        if miss:
            return u.need(tid, miss)
        block_id = u.str_id(d.get("block_id"), 80)
        if block_id is None:
            return u.inv(tid, "bad_input")
        pairs = []
        if d.get("readings_csv") is not None:
            raw = d.get("readings_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("brix", "ta_x10"), max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0:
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
            if not isinstance(rd, list) or len(rd) == 0 or len(rd) > 50:
                return u.inv(tid, "bad_input")
            for item in rd:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                b = u.int_in(item.get("brix"), 1, 600)
                ta = u.int_in(item.get("ta_x10"), 1, 2000)
                if b is None or ta is None:
                    return u.inv(tid, "bad_input")
                pairs.append((b, ta))
        sum_b = 0
        sum_ta = 0
        for b, ta in pairs:
            sum_b += b
            sum_ta += ta
        n = len(pairs)
        mean_b10 = u.div_he(sum_b * 10, n)
        mean_ta = u.div_he(sum_ta, n)
        inner = 258600 - u.div_he(mean_b10 * 227100, 2582)
        sg = 1000 + u.div_he(mean_b10 * 100000, inner)
        abv = u.div_he(mean_b10 * 59, 10)
        ratio = u.div_he(mean_b10 * 100, mean_ta)
        meets = 220 <= mean_b10 <= 260 and 300 <= ratio <= 400
        return {
            "task_id": tid, "status": "valid", "block_id": block_id,
            "readings_count": n, "brix_mean_x10": mean_b10,
            "ta_mean_x10": mean_ta, "sg_milli": sg,
            "potential_abv_centi": abv, "brix_ta_ratio_centi": ratio,
            "meets_target": bool(meets),
        }

    def fn_render_visl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("facility_id") is None:
            miss.append("facility_id")
        if d.get("samples") is None and d.get("samples_csv") is None:
            miss.append("samples")
        if miss:
            return u.need(tid, miss)
        facility_id = u.str_id(d.get("facility_id"), 80)
        if facility_id is None:
            return u.inv(tid, "bad_input")
        rows2 = []
        header = ("voc", "subslab", "indoor", "gw", "rsl_c", "rsl_hi")
        if d.get("samples_csv") is not None:
            raw = d.get("samples_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0:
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
                if (voc is None or sub is None or ind is None or gw is None or
                        rc is None or rh is None):
                    return u.inv(tid, "bad_input")
                rows2.append((sub, ind, gw, rc, rh))
        else:
            sm = d.get("samples")
            if not isinstance(sm, list) or len(sm) == 0 or len(sm) > 50:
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
                if (voc is None or sub is None or ind is None or gw is None or
                        rc is None or rh is None):
                    return u.inv(tid, "bad_input")
                rows2.append((sub, ind, gw, rc, rh))
        max_eff = 0
        c_ex = 0
        h_ex = 0
        for sub, ind, gw, rc, rh in rows2:
            att_sub = u.div_he(sub * 3, 100)
            att_gw = u.div_he(gw, 1000)
            eff = ind
            if att_sub > eff:
                eff = att_sub
            if att_gw > eff:
                eff = att_gw
            if eff > max_eff:
                max_eff = eff
            if eff > rc:
                c_ex += 1
            if eff > rh:
                h_ex += 1
        return {
            "task_id": tid, "status": "valid", "facility_id": facility_id,
            "sample_count": len(rows2), "max_effective_ug_m3": max_eff,
            "cancer_exceedances": c_ex, "hi_exceedances": h_ex,
            "passes": bool(c_ex == 0 and h_ex == 0),
        }

    def fn_render_vra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("field_id", "tender_lbs", "n_cap_lbs"):
            if d.get(k) is None:
                miss.append(k)
        if d.get("zones") is None and d.get("zones_csv") is None:
            miss.append("zones")
        if miss:
            return u.need(tid, miss)
        field_id = u.str_id(d.get("field_id"), 80)
        tender = u.int_in(d.get("tender_lbs"), 1, 1000000000)
        cap = u.int_in(d.get("n_cap_lbs"), 0, 1000000000000)
        if field_id is None or tender is None or cap is None:
            return u.inv(tid, "bad_input")
        rows2 = []
        header = ("zone", "acres_x10", "rate_x10", "n_x10")
        if d.get("zones_csv") is not None:
            raw = d.get("zones_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                zone = u.str_id(row[0], 80)
                acres = u.csv_int(row[1], 0, 100000000)
                rate = u.csv_int(row[2], 0, 10000000)
                nraw = u.csv_int(row[3], 0, 1000)
                if zone is None or acres is None or rate is None or nraw is None:
                    return u.inv(tid, "bad_input")
                rows2.append((acres, rate, nraw))
        else:
            zs = d.get("zones")
            if not isinstance(zs, list) or len(zs) == 0 or len(zs) > 50:
                return u.inv(tid, "bad_input")
            for item in zs:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                zone = u.str_id(item.get("zone"), 80)
                acres = u.int_in(item.get("acres_x10"), 0, 100000000)
                rate = u.int_in(item.get("rate_x10"), 0, 10000000)
                nraw = u.int_in(item.get("n_x10"), 0, 1000)
                if zone is None or acres is None or rate is None or nraw is None:
                    return u.inv(tid, "bad_input")
                rows2.append((acres, rate, nraw))
        total_prod = 0
        total_n = 0
        for acres, rate, nraw in rows2:
            prod = acres * rate
            total_prod += prod
            total_n += u.div_he(prod * nraw, 1000)
        cap_centi = cap * 100
        capacity = tender * 100
        if total_prod > 0:
            loads = (total_prod + capacity - 1) // capacity
        else:
            loads = 0
        return {
            "task_id": tid, "status": "valid", "field_id": field_id,
            "zone_count": len(rows2),
            "total_product_lbs_centi": total_prod,
            "total_product_tons_centi": u.div_he(total_prod, 2000),
            "total_n_lbs_centi": total_n,
            "within_n_cap": bool(total_n <= cap_centi),
            "tender_loads": loads,
        }

    RENDER_FNS = {
        "mfg-ust-sir-tank-reconcile-qa": fn_render_ust,
        "mfg-vet-withdrawal-slaughter-qa": fn_render_vet,
        "mfg-vineyard-brix-ta-potential": fn_render_brix,
        "mfg-visl-vapor-intrusion-rsl-qa": fn_render_visl,
        "mfg-vra-zone-prescription-balance": fn_render_vra,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_water_right(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("parcel_id", "permit_acre_ft") if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("parcel_id"))
        if pid is None:
            return u.inv(tid, "bad_field")
        permit = u.int_in(d.get("permit_acre_ft"), 0, 1000000000)
        if permit is None:
            return u.inv(tid, "bad_field")
        total = 0
        if "entries" in d and d["entries"] is not None:
            rows = d["entries"]
            if not isinstance(rows, list) or not rows or len(rows) > 50:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                units = u.str_id(r.get("units"), cap=8)
                val = u.int_in(r.get("value"), 0, 1000000000000000)
                if units not in ("gal", "ccf") or val is None:
                    return u.inv(tid, "bad_row")
                total += val * (748 if units == "ccf" else 1)
        elif "entries_csv" in d and d["entries_csv"] is not None:
            raw = d["entries_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_row")
            hdr = ("units", "value")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 2:
                    return u.inv(tid, "bad_row")
                units = u.str_id(r[0], cap=8)
                val = u.csv_int(r[1], 0, 1000000000000000)
                if units not in ("gal", "ccf") or val is None:
                    return u.inv(tid, "bad_row")
                total += val * (748 if units == "ccf" else 1)
        else:
            return u.need(tid, ["entries"])
        acre = u.div_he(total * 100, 325851)
        cap = permit * 100
        if acre > cap:
            flag = "over_100"
        elif acre * 10 > cap * 9:
            flag = "over_90"
        else:
            flag = "ok"
        return {"task_id": tid, "status": "valid", "parcel_id": pid, "acre_ft_x100": acre, "permit_acre_ft": permit, "flag": flag}

    def fn_render_tank(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("tank_id", "tank_gal") if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        tk = u.str_id(d.get("tank_id"))
        if tk is None:
            return u.inv(tid, "bad_field")
        gal = u.int_in(d.get("tank_gal"), 1, 1000000000)
        if gal is None:
            return u.inv(tid, "bad_field")
        total_out = 0
        min_cl2 = None
        if "entries" in d and d["entries"] is not None:
            rows = d["entries"]
            if not isinstance(rows, list) or not rows or len(rows) > 50:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                hr = u.int_in(r.get("hour"), 0, 23)
                lv = u.int_in(r.get("level_pct"), 0, 100)
                cl = u.int_in(r.get("cl2_x100"), 0, 1000)
                og = u.int_in(r.get("out_gal"), 0, 1000000000)
                if hr is None or lv is None or cl is None or og is None:
                    return u.inv(tid, "bad_row")
                total_out += og
                if min_cl2 is None or cl < min_cl2:
                    min_cl2 = cl
        elif "entries_csv" in d and d["entries_csv"] is not None:
            raw = d["entries_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_row")
            hdr = ("hour", "level_pct", "cl2_x100", "out_gal")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_row")
                hr = u.csv_int(r[0], 0, 23)
                lv = u.csv_int(r[1], 0, 100)
                cl = u.csv_int(r[2], 0, 1000)
                og = u.csv_int(r[3], 0, 1000000000)
                if hr is None or lv is None or cl is None or og is None:
                    return u.inv(tid, "bad_row")
                total_out += og
                if min_cl2 is None or cl < min_cl2:
                    min_cl2 = cl
        else:
            return u.need(tid, ["entries"])
        if total_out <= 0 or min_cl2 is None:
            return u.inv(tid, "bad_row")
        turnover = u.div_he(total_out * 10000, gal)
        if turnover <= 0:
            return u.inv(tid, "bad_row")
        age = u.div_he(24000000, turnover)
        age_over = age > 12000
        cl_low = min_cl2 < 20
        if cl_low and age_over:
            flag = "cl2_low_age"
        elif cl_low:
            flag = "cl2_low"
        elif age_over:
            flag = "age_over_5d"
        else:
            flag = "ok"
        return {"task_id": tid, "status": "valid", "tank_id": tk, "turnover_pct_x100": turnover, "water_age_h_x100": age, "min_cl2_x100": min_cl2, "flag": flag}

    def fn_render_well(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("well_id", "baseline_sc_x100", "pump_depth_ft_x100") if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        wid = u.str_id(d.get("well_id"))
        if wid is None:
            return u.inv(tid, "bad_field")
        base = u.int_in(d.get("baseline_sc_x100"), 1, 1000000000)
        pump = u.int_in(d.get("pump_depth_ft_x100"), 0, 1000000000)
        if base is None or pump is None:
            return u.inv(tid, "bad_field")
        min_sc = None
        max_decl = None
        min_sub = None
        if "entries" in d and d["entries"] is not None:
            rows = d["entries"]
            if not isinstance(rows, list) or not rows or len(rows) > 50:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                st = u.int_in(r.get("static_ft_x100"), 0, 1000000000)
                pu = u.int_in(r.get("pumping_ft_x100"), 0, 1000000000)
                gpm = u.int_in(r.get("gpm"), 1, 1000000000)
                if st is None or pu is None or gpm is None or pu <= st:
                    return u.inv(tid, "bad_row")
                dd = pu - st
                sc = u.div_he(gpm * 10000, dd)
                decl = u.div_he((base - sc) * 10000, base)
                sub = pump - pu
                if min_sc is None or sc < min_sc:
                    min_sc = sc
                if max_decl is None or decl > max_decl:
                    max_decl = decl
                if min_sub is None or sub < min_sub:
                    min_sub = sub
        elif "entries_csv" in d and d["entries_csv"] is not None:
            raw = d["entries_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_row")
            hdr = ("static_ft_x100", "pumping_ft_x100", "gpm")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 3:
                    return u.inv(tid, "bad_row")
                st = u.csv_int(r[0], 0, 1000000000)
                pu = u.csv_int(r[1], 0, 1000000000)
                gpm = u.csv_int(r[2], 1, 1000000000)
                if st is None or pu is None or gpm is None or pu <= st:
                    return u.inv(tid, "bad_row")
                dd = pu - st
                sc = u.div_he(gpm * 10000, dd)
                decl = u.div_he((base - sc) * 10000, base)
                sub = pump - pu
                if min_sc is None or sc < min_sc:
                    min_sc = sc
                if max_decl is None or decl > max_decl:
                    max_decl = decl
                if min_sub is None or sub < min_sub:
                    min_sub = sub
        else:
            return u.need(tid, ["entries"])
        if min_sc is None or max_decl is None or min_sub is None:
            return u.inv(tid, "bad_row")
        dec = max_decl >= 1500
        low = min_sub < 500
        if dec and low:
            flag = "decline_low_sub"
        elif dec:
            flag = "decline_15pct"
        elif low:
            flag = "low_submergence"
        else:
            flag = "ok"
        return {"task_id": tid, "status": "valid", "well_id": wid, "min_sc_x100": min_sc, "decline_bp": max_decl, "min_submergence_x100": min_sub, "flag": flag}

    def fn_render_wet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("test_id", "permit_tua_max", "permit_tuc_max") if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        test = u.str_id(d.get("test_id"))
        if test is None:
            return u.inv(tid, "bad_field")
        lim_a = u.int_in(d.get("permit_tua_max"), 0, 1000000000)
        lim_c = u.int_in(d.get("permit_tuc_max"), 0, 1000000000)
        if lim_a is None or lim_c is None:
            return u.inv(tid, "bad_field")
        pairs = []
        if "entries" in d and d["entries"] is not None:
            rows = d["entries"]
            if not isinstance(rows, list) or len(rows) < 2 or len(rows) > 50:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                cc = u.int_in(r.get("conc_pct"), 0, 100)
                sv = u.int_in(r.get("survival_pct"), 0, 100)
                if cc is None or sv is None:
                    return u.inv(tid, "bad_row")
                pairs.append((cc, sv))
        elif "entries_csv" in d and d["entries_csv"] is not None:
            raw = d["entries_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_row")
            hdr = ("conc_pct", "survival_pct")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list) or len(rows) < 2:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 2:
                    return u.inv(tid, "bad_row")
                cc = u.csv_int(r[0], 0, 100)
                sv = u.csv_int(r[1], 0, 100)
                if cc is None or sv is None:
                    return u.inv(tid, "bad_row")
                pairs.append((cc, sv))
        else:
            return u.need(tid, ["entries"])
        pairs.sort()
        for i in range(1, len(pairs)):
            if pairs[i][0] <= pairs[i - 1][0]:
                return u.inv(tid, "bad_row")
        lc = None
        for i in range(len(pairs) - 1):
            x1, y1 = pairs[i]
            x2, y2 = pairs[i + 1]
            if y1 > 50 and y2 <= 50 and y1 > y2:
                lc = x1 * 100 + u.div_he((y1 - 50) * (x2 - x1) * 100, y1 - y2)
                break
        if lc is None or lc <= 0:
            return u.inv(tid, "bad_row")
        noec = -1
        for x, y in pairs:
            if y >= 90 and x > noec:
                noec = x
        if noec <= 0:
            return u.inv(tid, "bad_row")
        noec_x100 = noec * 100
        tua = u.div_he(1000000, lc)
        tuc = u.div_he(1000000, noec_x100)
        over = tua > lim_a * 100 or tuc > lim_c * 100
        flag = "exceeded" if over else "ok"
        return {"task_id": tid, "status": "valid", "test_id": test, "lc50_x100": lc, "noec_x100": noec_x100, "tua_x100": tua, "tuc_x100": tuc, "flag": flag}

    def fn_render_cpue(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("survey_id", "effort_hours") if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d.get("survey_id"))
        if sid is None:
            return u.inv(tid, "bad_field")
        effort = u.int_in(d.get("effort_hours"), 1, 1000000000)
        if effort is None:
            return u.inv(tid, "bad_field")
        groups = {}
        if "entries" in d and d["entries"] is not None:
            rows = d["entries"]
            if not isinstance(rows, list) or not rows or len(rows) > 50:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                sp = u.str_id(r.get("species"))
                mn = u.int_in(r.get("minute"), 0, 1000000000)
                if sp is None or mn is None:
                    return u.inv(tid, "bad_row")
                groups.setdefault(sp, []).append(mn)
        elif "entries_csv" in d and d["entries_csv"] is not None:
            raw = d["entries_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_row")
            hdr = ("species", "minute")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_row")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 2:
                    return u.inv(tid, "bad_row")
                sp = u.str_id(r[0])
                mn = u.csv_int(r[1], 0, 1000000000)
                if sp is None or mn is None:
                    return u.inv(tid, "bad_row")
                groups.setdefault(sp, []).append(mn)
        else:
            return u.need(tid, ["entries"])
        counts = []
        total = 0
        for sp in groups:
            mins = groups[sp]
            mins.sort()
            kept = 1
            last = mins[0]
            for mn in mins[1:]:
                if mn - last >= 30:
                    kept += 1
                    last = mn
            counts.append(kept)
            total += kept
        if total <= 0:
            return u.inv(tid, "bad_row")
        def iln(x):
            F = 1000000
            LN2 = 693147
            if x <= 1:
                return 0
            y = x * F
            k = 0
            while y >= 2 * F:
                y = y // 2
                k += 1
            t = ((y - F) * F) // (y + F)
            t2 = (t * t) // F
            power = t
            s = t
            n = 3
            while n < 60:
                power = (power * t2) // F
                if power == 0:
                    break
                s += power // n
                n += 2
            return u.div_he((2 * s + k * LN2) * 10000, F)
        cpue = u.div_he(total * 1000, effort)
        inner = 0
        for c in counts:
            inner += c * iln(c)
        shannon = iln(total) - u.div_he(inner, total)
        if shannon < 0:
            shannon = 0
        return {"task_id": tid, "status": "valid", "survey_id": sid, "detections": total, "richness": len(counts), "cpue_x1000": cpue, "shannon_x10000": shannon}

    RENDER_FNS = {
        "mfg-water-right-acreft-meter-tie": fn_render_water_right,
        "mfg-water-tank-turnover-cl2-qa": fn_render_tank,
        "mfg-well-drawdown-specific-cap": fn_render_well,
        "mfg-wet-bioassay-lc50-tuc-audit": fn_render_wet,
        "mfg-wildlife-transect-cpue-index": fn_render_cpue,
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
