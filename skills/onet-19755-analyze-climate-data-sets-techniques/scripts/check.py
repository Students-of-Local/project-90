#!/usr/bin/env python3
"""Clean-room independent verifier for onet-19755-analyze-climate-data-sets-techniques."""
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
  "onet-19755-analyze-climate-data-sets-techniques": "onet-19755-analyze-climate-data-sets-techniques",
  "onet-19757-create-visualizations-illustrate-historical-futur": "onet-19757-create-visualizations-illustrate-historical-futur",
  "onet-19758-estimate-predict-effects-global-warming": "onet-19758-estimate-predict-effects-global-warming",
  "onet-19773-apply-remote-sensing-data-techniques": "onet-19773-apply-remote-sensing-data-techniques",
  "onet-19774-use-remote-sensing-data-forest": "onet-19774-use-remote-sensing-data-forest",
  "onet-19778-identify-opportunities-develop-plans-sustainabili": "onet-19778-identify-opportunities-develop-plans-sustainabili",
  "onet-19798-develop-implement-site-recycling-hazardous": "onet-19798-develop-implement-site-recycling-hazardous",
  "onet-19813-collect-data-regarding-potential-hazards": "onet-19813-collect-data-regarding-potential-hazards",
  "onet-19814-collect-data-ecological-human-health": "onet-19814-collect-data-ecological-human-health",
  "onet-19817-test-balance-newly-installed-hvac": "onet-19817-test-balance-newly-installed-hvac",
  "onet-19947-coordinate-fuel-cell-engineering-test": "onet-19947-coordinate-fuel-cell-engineering-test",
  "onet-19953-evaluate-power-output-cost-environmental": "onet-19953-evaluate-power-output-cost-environmental",
  "onet-19964-develop-alternative-energy-investment-scenarios": "onet-19964-develop-alternative-energy-investment-scenarios",
  "onet-19969-evaluate-effectiveness-industrial-ecology-program": "onet-19969-evaluate-effectiveness-industrial-ecology-program",
  "onet-19984-develop-programs-policy-recommendations-achieve": "onet-19984-develop-programs-policy-recommendations-achieve",
  "onet-19985-assess-costs-benefits-various-policies": "onet-19985-assess-costs-benefits-various-policies",
  "onet-19986-develop-programs-policy-recommendations-promote": "onet-19986-develop-programs-policy-recommendations-promote",
  "onet-20033-prepare-permit-applications-review-compliance": "onet-20033-prepare-permit-applications-review-compliance",
  "onet-20053-conduct-research-economic-issues-disseminate": "onet-20053-conduct-research-economic-issues-disseminate",
  "onet-20200-conduct-research-develop-methodologies-instrument": "onet-20200-conduct-research-develop-methodologies-instrument"
}
REQ_FIELDS = {
  "onet-19755-analyze-climate-data-sets-techniques": [
    "dataset_id",
    "start_year",
    "end_year",
    "metrics"
  ],
  "onet-19757-create-visualizations-illustrate-historical-futur": [
    "region",
    "variable",
    "time_period"
  ],
  "onet-19758-estimate-predict-effects-global-warming": [
    "region_code",
    "baseline_year",
    "projection_year",
    "scenario"
  ],
  "onet-19773-apply-remote-sensing-data-techniques": [
    "sensor_type",
    "acquisition_date",
    "coordinates"
  ],
  "onet-19774-use-remote-sensing-data-forest": [
    "area_id",
    "start_date",
    "end_date",
    "carbon_metric"
  ],
  "onet-19778-identify-opportunities-develop-plans-sustainabili": [
    "base_kwh",
    "cut_bps",
    "rate_cents_kwh",
    "cost_cents"
  ],
  "onet-19798-develop-implement-site-recycling-hazardous": [
    "recycled_kg",
    "landfill_kg",
    "haz_kg",
    "min_divert_bps"
  ],
  "onet-19813-collect-data-regarding-potential-hazards": [
    "severity",
    "likelihood",
    "controls_cnt",
    "max_risk"
  ],
  "onet-19814-collect-data-ecological-human-health": [
    "conc_ug_kg",
    "screen_ug_kg",
    "samples",
    "exceed_cnt"
  ],
  "onet-19817-test-balance-newly-installed-hvac": [
    "design_cfm",
    "measured_cfm",
    "tol_bps",
    "co2_ppm"
  ],
  "onet-19947-coordinate-fuel-cell-engineering-test": [
    "dept",
    "start_date",
    "end_date",
    "test_hours",
    "lead_days",
    "capacity_hours"
  ],
  "onet-19953-evaluate-power-output-cost-environmental": [
    "capacity_kw",
    "capacity_factor_bps",
    "hours",
    "cost_cents",
    "fuel_cents_per_kwh",
    "emissions_g_per_kwh"
  ],
  "onet-19964-develop-alternative-energy-investment-scenarios": [
    "scenario",
    "capex_cents",
    "annual_savings_cents",
    "years",
    "discount_bps",
    "emissions_saved_kg"
  ],
  "onet-19969-evaluate-effectiveness-industrial-ecology-program": [
    "program",
    "baseline_kg",
    "after_kg",
    "sample_n",
    "target_reduction_bps",
    "cost_cents"
  ],
  "onet-19984-develop-programs-policy-recommendations-achieve": [
    "program",
    "goal_reduction_kg",
    "cost_cents",
    "covered_units",
    "unit_reduction_kg",
    "budget_cents"
  ],
  "onet-19985-assess-costs-benefits-various-policies": [
    "cost_cents",
    "benefit_cents",
    "years",
    "min_bcr_bps"
  ],
  "onet-19986-develop-programs-policy-recommendations-promote": [
    "baseline_tons",
    "target_tons",
    "prog_cut_tons",
    "budget_cents"
  ],
  "onet-20033-prepare-permit-applications-review-compliance": [
    "req_docs",
    "submitted_docs",
    "days_to_expiry",
    "min_lead_days"
  ],
  "onet-20053-conduct-research-economic-issues-disseminate": [
    "cpi_start_x100",
    "cpi_end_x100",
    "nominal_cents"
  ],
  "onet-20200-conduct-research-develop-methodologies-instrument": [
    "true_pos",
    "false_pos",
    "true_neg",
    "false_neg"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-19755-analyze-climate-data-sets-techniques": [
    "dataset_id",
    "end_year",
    "metrics",
    "resolution",
    "start_year"
  ],
  "onet-19757-create-visualizations-illustrate-historical-futur": [
    "color_scheme",
    "output_format",
    "region",
    "time_period",
    "variable"
  ],
  "onet-19758-estimate-predict-effects-global-warming": [
    "baseline_year",
    "confidence_level",
    "projection_year",
    "region_code",
    "scenario"
  ],
  "onet-19773-apply-remote-sensing-data-techniques": [
    "acquisition_date",
    "cloud_cover",
    "coordinates",
    "processing_level",
    "sensor_type"
  ],
  "onet-19774-use-remote-sensing-data-forest": [
    "area_id",
    "carbon_metric",
    "end_date",
    "start_date",
    "validation_method"
  ],
  "onet-19778-identify-opportunities-develop-plans-sustainabili": [
    "base_kwh",
    "cost_cents",
    "cut_bps",
    "rate_cents_kwh"
  ],
  "onet-19798-develop-implement-site-recycling-hazardous": [
    "haz_kg",
    "landfill_kg",
    "min_divert_bps",
    "recycled_kg"
  ],
  "onet-19813-collect-data-regarding-potential-hazards": [
    "controls_cnt",
    "likelihood",
    "max_risk",
    "severity"
  ],
  "onet-19814-collect-data-ecological-human-health": [
    "conc_ug_kg",
    "exceed_cnt",
    "samples",
    "screen_ug_kg"
  ],
  "onet-19817-test-balance-newly-installed-hvac": [
    "co2_ppm",
    "design_cfm",
    "measured_cfm",
    "tol_bps"
  ],
  "onet-19947-coordinate-fuel-cell-engineering-test": [
    "capacity_hours",
    "dept",
    "end_date",
    "lead_days",
    "start_date",
    "test_hours"
  ],
  "onet-19953-evaluate-power-output-cost-environmental": [
    "capacity_factor_bps",
    "capacity_kw",
    "cost_cents",
    "emissions_g_per_kwh",
    "fuel_cents_per_kwh",
    "hours"
  ],
  "onet-19964-develop-alternative-energy-investment-scenarios": [
    "annual_savings_cents",
    "capex_cents",
    "discount_bps",
    "emissions_saved_kg",
    "scenario",
    "years"
  ],
  "onet-19969-evaluate-effectiveness-industrial-ecology-program": [
    "after_kg",
    "baseline_kg",
    "cost_cents",
    "program",
    "sample_n",
    "target_reduction_bps"
  ],
  "onet-19984-develop-programs-policy-recommendations-achieve": [
    "budget_cents",
    "cost_cents",
    "covered_units",
    "goal_reduction_kg",
    "program",
    "unit_reduction_kg"
  ],
  "onet-19985-assess-costs-benefits-various-policies": [
    "benefit_cents",
    "cost_cents",
    "min_bcr_bps",
    "years"
  ],
  "onet-19986-develop-programs-policy-recommendations-promote": [
    "baseline_tons",
    "budget_cents",
    "prog_cut_tons",
    "target_tons"
  ],
  "onet-20033-prepare-permit-applications-review-compliance": [
    "days_to_expiry",
    "min_lead_days",
    "req_docs",
    "submitted_docs"
  ],
  "onet-20053-conduct-research-economic-issues-disseminate": [
    "cpi_end_x100",
    "cpi_start_x100",
    "nominal_cents"
  ],
  "onet-20200-conduct-research-develop-methodologies-instrument": [
    "false_neg",
    "false_pos",
    "true_neg",
    "true_pos"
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
    import datetime

    import json

    import math

    import statistics

    from typing import Any, Dict, List, Tuple, Optional

    ROUTES = {
        "analyze_climate_data": "onet-19755-analyze-climate-data-sets-techniques",
        "create_visualizations": "onet-19757-create-visualizations-illustrate-historical-futur",
        "estimate_effects": "onet-19758-estimate-predict-effects-global-warming",
        "apply_remote_sensing": "onet-19773-apply-remote-sensing-data-techniques",
        "use_remote_sensing": "onet-19774-use-remote-sensing-data-forest"
    }

    def _validate_coordinates(coords: Any, u) -> Optional[List[int]]:
        if not isinstance(coords, list) or len(coords) != 4:
            return None
        result = []
        for v in coords:
            n = u.int_in(v, -180, 180)
            if n is None:
                return None
            result.append(n)
        return result

    def _validate_metrics(metrics: Any) -> Optional[List[str]]:
        if not isinstance(metrics, list) or not metrics:
            return None
        allowed = {"temperature", "precipitation", "humidity", "pressure"}
        result = []
        for m in metrics:
            if not isinstance(m, str) or m not in allowed:
                return None
            result.append(m)
        return result

    def check_analyze_climate_data(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("dataset_id", "start_year", "end_year", "metrics")
        lack = [k for k in req if k not in d or d[k] is None]
        if lack:
            return u.need(tid, lack)
        did = u.str_id(d.get("dataset_id"))
        sy = u.int_in(d.get("start_year"), 1900, 2100)
        ey = u.int_in(d.get("end_year"), 1900, 2100)
        mtr_raw = d.get("metrics")
        mtr = None
        if isinstance(mtr_raw, list) and mtr_raw:
            valid_metrics = {"temperature", "precipitation", "humidity", "pressure"}
            if all(isinstance(item, str) and item in valid_metrics for item in mtr_raw):
                mtr = list(mtr_raw)
        if None in (did, sy, ey, mtr):
            return u.inv(tid, "bad_value")
        if ey <= sy:
            return u.inv(tid, "bad_range")
        if "resolution" in d and d["resolution"] is not None:
            resolution = u.str_id(d["resolution"], 20)
            if resolution is None:
                return u.inv(tid, "bad_value")
        else:
            resolution = "default"
        yrs = ey - sy + 1
        pts = yrs * 365
        if "temperature" in mtr:
            pts = (pts * 3 + 1) // 2
        if "precipitation" in mtr:
            pts = pts + yrs * 12
        return {
            "task_id": tid,
            "status": "valid",
            "dataset": did,
            "period_years": yrs,
            "total_points": pts,
            "resolution": resolution,
            "metrics_count": len(mtr)
        }

    def check_create_visualizations(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("region", "variable", "time_period")
        lack = [k for k in req if k not in d or d[k] is None]
        if lack:
            return u.need(tid, lack)
        reg = u.str_id(d.get("region"))
        var = u.str_id(d.get("variable"))
        tp = u.str_id(d.get("time_period"))
        if None in (reg, var, tp):
            return u.inv(tid, "bad_value")
        valid_vars = {"temperature", "precipitation", "sea_level", "co2"}
        if var not in valid_vars:
            return u.inv(tid, "bad_value")
        if "color_scheme" in d and d["color_scheme"] is not None:
            color_scheme = u.str_id(d["color_scheme"], 15)
            if color_scheme is None:
                return u.inv(tid, "bad_value")
        else:
            color_scheme = "viridis"
        if "output_format" in d and d["output_format"] is not None:
            output_format = u.str_id(d["output_format"], 10)
            if output_format is None:
                return u.inv(tid, "bad_value")
        else:
            output_format = "png"
        comp = len(reg) * len(tp)
        if var == "temperature":
            comp = (comp * 5 + 1) // 2
        elif var == "co2":
            comp = comp * 3
        return {
            "task_id": tid,
            "status": "valid",
            "region": reg,
            "variable": var,
            "time_period": tp,
            "color_scheme": color_scheme,
            "output_format": output_format,
            "complexity_score": comp
        }

    def check_estimate_effects(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("region_code", "baseline_year", "projection_year", "scenario")
        lack = [k for k in req if k not in d or d[k] is None]
        if lack:
            return u.need(tid, lack)
        rc = u.int_in(d.get("region_code"), 1, 999)
        by = u.int_in(d.get("baseline_year"), 1950, 2100)
        py = u.int_in(d.get("projection_year"), 1950, 2100)
        sc = u.str_id(d.get("scenario"))
        if None in (rc, by, py, sc):
            return u.inv(tid, "bad_value")
        if py <= by or by > 2020 or py < 2021:
            return u.inv(tid, "bad_range")
        valid_scens = {"rcp45", "rcp85", "ssp126", "ssp585"}
        if sc not in valid_scens:
            return u.inv(tid, "bad_value")
        if "confidence_level" in d and d["confidence_level"] is not None:
            conf = u.int_in(d["confidence_level"], 50, 99)
            if conf is None:
                return u.inv(tid, "bad_value")
        else:
            conf = 90
        yrs = py - by
        temp = yrs * 2
        if sc in {"rcp85", "ssp585"}:
            temp = (temp * 3 + 1) // 2
        slr = (yrs * rc + 50) // 100
        return {
            "task_id": tid,
            "status": "valid",
            "region": rc,
            "years_projected": yrs,
            "temp_change_celsius": temp,
            "sea_level_rise_mm": slr,
            "confidence": conf,
            "scenario": sc
        }

    def check_apply_remote_sensing(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("sensor_type", "acquisition_date", "coordinates")
        lack = [k for k in req if k not in d or d[k] is None]
        if lack:
            return u.need(tid, lack)
        st = u.str_id(d.get("sensor_type"))
        date_obj = u.parse_date(d.get("acquisition_date"))
        coords_raw = d.get("coordinates")
        valid_coords = None
        if isinstance(coords_raw, list) and len(coords_raw) == 4:
            parsed_c = [u.int_in(v, -180, 180) for v in coords_raw]
            if all(n is not None for n in parsed_c):
                valid_coords = parsed_c
        if None in (st, date_obj, valid_coords):
            return u.inv(tid, "bad_value")
        allowed_sensors = {"landsat", "sentinel", "modis", "viirs"}
        if st not in allowed_sensors:
            return u.inv(tid, "bad_value")
        if "cloud_cover" in d and d["cloud_cover"] is not None:
            cloud_cover = u.int_in(d["cloud_cover"], 0, 100)
            if cloud_cover is None:
                return u.inv(tid, "bad_value")
        else:
            cloud_cover = 0
        if "processing_level" in d and d["processing_level"] is not None:
            processing_level = u.str_id(d["processing_level"], 10)
            if processing_level is None:
                return u.inv(tid, "bad_value")
        else:
            processing_level = "L1"
        area = abs(valid_coords[2] - valid_coords[0]) * abs(valid_coords[3] - valid_coords[1])
        if st == "sentinel":
            area = (area * 5 + 1) // 2
        qs = 100 - cloud_cover
        if processing_level == "L2":
            qs = qs + 10
        return {
            "task_id": tid,
            "status": "valid",
            "sensor": st,
            "acquisition_date": str(date_obj),
            "area_sqkm": area,
            "cloud_cover": cloud_cover,
            "processing_level": processing_level,
            "quality_score": qs
        }

    def check_use_remote_sensing(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("area_id", "start_date", "end_date", "carbon_metric")
        lack = [k for k in req if k not in d or d[k] is None]
        if lack:
            return u.need(tid, lack)
        aid = u.str_id(d.get("area_id"))
        start_obj = u.parse_date(d.get("start_date"))
        end_obj = u.parse_date(d.get("end_date"))
        cm = u.str_id(d.get("carbon_metric"))
        if None in (aid, start_obj, end_obj, cm):
            return u.inv(tid, "bad_value")
        if end_obj <= start_obj:
            return u.inv(tid, "bad_date")
        valid_metrics = {"biomass", "carbon_stock", "ndvi", "lai"}
        if cm not in valid_metrics:
            return u.inv(tid, "bad_value")
        if "validation_method" in d and d["validation_method"] is not None:
            validation_method = u.str_id(d["validation_method"], 20)
            if validation_method is None:
                return u.inv(tid, "bad_value")
        else:
            validation_method = "ground_truth"
        days = (end_obj - start_obj).days
        carbon = days * len(aid)
        if cm == "carbon_stock":
            carbon = (carbon * 5 + 1) // 2
        unc = (days * 10 + 182) // 365
        return {
            "task_id": tid,
            "status": "valid",
            "area": aid,
            "monitoring_days": days,
            "carbon_value": carbon,
            "carbon_metric": cm,
            "validation_method": validation_method,
            "uncertainty_percent": unc
        }

    CHECK_FNS = {
        ROUTES["analyze_climate_data"]: check_analyze_climate_data,
        ROUTES["create_visualizations"]: check_create_visualizations,
        ROUTES["estimate_effects"]: check_estimate_effects,
        ROUTES["apply_remote_sensing"]: check_apply_remote_sensing,
        ROUTES["use_remote_sensing"]: check_use_remote_sensing
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_eplan(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        kwh = u.int_in(d["base_kwh"], 1, 10**9)
        bps = u.int_in(d["cut_bps"], 1, 10000)
        rate = u.int_in(d["rate_cents_kwh"], 1, 10000)
        cost = u.int_in(d["cost_cents"], 1, 10**14)
        if any(v is None for v in (kwh, bps, rate, cost)):
            return u.inv(tid, "bad_input")
        cut = he(kwh * bps, 10000)
        save = cut * rate
        mos = -((-(cost * 12)) // save) if save > 0 else None
        return {
            "task_id": tid,
            "status": "valid",
            "saved_kwh": cut,
            "annual_save_cents": save,
            "payback_months": mos,
        }

    def fn_check_waste(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["recycled_kg"], 0, 10**9)
        l = u.int_in(d["landfill_kg"], 0, 10**9)
        h = u.int_in(d["haz_kg"], 0, 10**9)
        g = u.int_in(d["min_divert_bps"], 0, 10000)
        if any(x is None for x in (r, l, h, g)) or r + l + h == 0:
            return u.inv(tid, "bad_input")
        all_kg = sum((r, l, h))
        bps = bankers(r * 10000, all_kg)
        return {
            "task_id": tid,
            "status": "valid",
            "total_kg": all_kg,
            "diversion_bps": bps,
            "meets_goal": bps >= g,
            "haz_present": h > 0,
        }

    def fn_check_haz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["severity"], 1, 5)
        l = u.int_in(d["likelihood"], 1, 5)
        c = u.int_in(d["controls_cnt"], 0, 10)
        lim = u.int_in(d["max_risk"], 1, 25)
        if any(v is None for v in (s, l, c, lim)):
            return u.inv(tid, "bad_input")
        base = s * l
        net = base - 2 * c
        if net < 1:
            net = 1
        return {
            "task_id": tid,
            "status": "valid",
            "inherent_risk": base,
            "residual_risk": net,
            "acceptable": net <= lim,
        }

    def fn_check_bf(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["conc_ug_kg"], 0, 10**9)
        s = u.int_in(d["screen_ug_kg"], 1, 10**9)
        n = u.int_in(d["samples"], 1, 10000)
        e = u.int_in(d["exceed_cnt"], 0, 10000)
        if any(v is None for v in (c, s, n, e)) or e > n:
            return u.inv(tid, "bad_input")
        hq = he(c * 100, s)
        ebps = he(e * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "hq_x100": hq,
            "exceed_bps": ebps,
            "remediation_needed": hq > 100 or e > 0,
        }

    def fn_check_hvac(tid, d, u):
        def round_he(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        des = u.int_in(d["design_cfm"], 1, 1000000)
        meas = u.int_in(d["measured_cfm"], 0, 1000000)
        tol = u.int_in(d["tol_bps"], 0, 5000)
        ppm = u.int_in(d["co2_ppm"], 200, 10000)
        if any(v is None for v in (des, meas, tol, ppm)):
            return u.inv(tid, "bad_input")
        diff = round_he((meas - des) * 10000, des)
        f_ok = -tol <= diff <= tol
        c_ok = ppm <= 1000
        return {
            "task_id": tid,
            "status": "valid",
            "dev_bps": diff,
            "flow_ok": f_ok,
            "iaq_ok": c_ok,
            "balanced": f_ok and c_ok,
        }

    CHECK_FNS = {
        "onet-19778-identify-opportunities-develop-plans-sustainabili": fn_check_eplan,
        "onet-19798-develop-implement-site-recycling-hazardous": fn_check_waste,
        "onet-19813-collect-data-regarding-potential-hazards": fn_check_haz,
        "onet-19814-collect-data-ecological-human-health": fn_check_bf,
        "onet-19817-test-balance-newly-installed-hvac": fn_check_hvac,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [n for n in REQ_FIELDS[tid] if n not in d]
        if absent: return u.need(tid, absent)
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        v_dept = u.str_id(d["dept"], 40)
        v_s = u.parse_date(d["start_date"])
        v_e = u.parse_date(d["end_date"])
        v_h = u.int_in(d["test_hours"], 1, 100000)
        v_l = u.int_in(d["lead_days"], 0, 365)
        v_c = u.int_in(d["capacity_hours"], 1, 200000)
        if v_dept is None or v_s is None or v_e is None or v_h is None or v_l is None or v_c is None:
            return u.inv(tid, "bad_input")
        if v_e < v_s: return u.inv(tid, "bad_input")
        span = (v_e - v_s).days + 1
        slack = v_c - v_h - v_l * 8
        ok = (slack >= 0) and (v_l <= span)
        return {"task_id": tid, "status": "valid", "span_days": span, "slack_hours": slack, "feasible": ok}

    def fn_check_2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [n for n in REQ_FIELDS[tid] if n not in d]
        if absent: return u.need(tid, absent)
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        specs = (("capacity_kw", 1, 1000000), ("capacity_factor_bps", 1, 10000), ("hours", 1, 8784), ("cost_cents", 0, 1000000000000), ("fuel_cents_per_kwh", 0, 100000), ("emissions_g_per_kwh", 0, 100000))
        vals = {}
        for name, lo, hi in specs:
            got = u.int_in(d[name], lo, hi)
            if got is None: return u.inv(tid, "bad_input")
            vals[name] = got
        kwh = u.div_he(vals["capacity_kw"] * vals["hours"] * vals["capacity_factor_bps"], 10000)
        tot = vals["cost_cents"] + kwh * vals["fuel_cents_per_kwh"]
        grams = kwh * vals["emissions_g_per_kwh"]
        unit = u.div_he(tot, kwh) if kwh > 0 else 0
        return {"task_id": tid, "status": "valid", "energy_kwh": kwh, "total_cost_cents": tot, "emissions_g": grams, "cost_per_kwh_cents": unit}

    def fn_check_3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [n for n in REQ_FIELDS[tid] if n not in d]
        if absent: return u.need(tid, absent)
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        nm = u.str_id(d["scenario"], 60)
        capex = u.int_in(d["capex_cents"], 0, 1000000000000)
        sav = u.int_in(d["annual_savings_cents"], 1, 1000000000000)
        yrs = u.int_in(d["years"], 1, 50)
        dbps = u.int_in(d["discount_bps"], 0, 10000)
        esaved = u.int_in(d["emissions_saved_kg"], 0, 1000000000000)
        if nm is None or capex is None or sav is None or yrs is None or dbps is None or esaved is None:
            return u.inv(tid, "bad_input")
        gross = sav * yrs
        net = gross - capex
        disc = u.div_he(gross * (10000 - dbps), 10000) - capex
        pay = u.div_he(capex * 10000, sav)
        viable = (disc > 0) and (pay <= yrs * 10000)
        return {"task_id": tid, "status": "valid", "net_benefit_cents": net, "discounted_net_cents": disc, "payback_bps": pay, "viable": viable}

    def fn_check_4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [n for n in REQ_FIELDS[tid] if n not in d]
        if absent: return u.need(tid, absent)
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        nm = u.str_id(d["program"], 60)
        base = u.int_in(d["baseline_kg"], 1, 1000000000000)
        aft = u.int_in(d["after_kg"], 0, 1000000000000)
        n = u.int_in(d["sample_n"], 1, 1000000)
        tgt = u.int_in(d["target_reduction_bps"], 0, 10000)
        cost = u.int_in(d["cost_cents"], 0, 1000000000000)
        if nm is None or base is None or aft is None or n is None or tgt is None or cost is None:
            return u.inv(tid, "bad_input")
        red = base - aft
        bps = u.div_he(red * 10000, base)
        per = u.div_he(cost, red) if red > 0 else 0
        return {"task_id": tid, "status": "valid", "reduction_kg": red, "reduction_bps": bps, "meets_target": bps >= tgt, "cost_per_kg_cents": per}

    def fn_check_5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [n for n in REQ_FIELDS[tid] if n not in d]
        if absent: return u.need(tid, absent)
        for key in d.keys():
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        nm = u.str_id(d["program"], 60)
        goal = u.int_in(d["goal_reduction_kg"], 1, 1000000000000)
        cost = u.int_in(d["cost_cents"], 0, 1000000000000)
        units = u.int_in(d["covered_units"], 1, 1000000000)
        per_unit = u.int_in(d["unit_reduction_kg"], 1, 1000000)
        budget = u.int_in(d["budget_cents"], 0, 1000000000000)
        if nm is None or goal is None or cost is None or units is None or per_unit is None or budget is None:
            return u.inv(tid, "bad_input")
        total = units * per_unit
        per_kg = u.div_he(cost, total)
        return {"task_id": tid, "status": "valid", "achieved_kg": total, "cost_per_kg_cents": per_kg, "within_budget": cost <= budget, "meets_goal": total >= goal}

    CHECK_FNS = {
        "onet-19947-coordinate-fuel-cell-engineering-test": fn_check_1,
        "onet-19953-evaluate-power-output-cost-environmental": fn_check_2,
        "onet-19964-develop-alternative-energy-investment-scenarios": fn_check_3,
        "onet-19969-evaluate-effectiveness-industrial-ecology-program": fn_check_4,
        "onet-19984-develop-programs-policy-recommendations-achieve": fn_check_5,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_cba(tid, d, u):
        def round_he(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cost_cents"], 1, 10**14)
        b = u.int_in(d["benefit_cents"], 0, 10**14)
        y = u.int_in(d["years"], 1, 100)
        lim = u.int_in(d["min_bcr_bps"], 1, 100000)
        if any(x is None for x in (c, b, y, lim)):
            return u.inv(tid, "bad_input")
        diff = b - c
        ratio = round_he(b * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cents": diff,
            "annual_net_cents": round_he(diff, y),
            "bcr_bps": ratio,
            "favorable": ratio >= lim,
        }

    def fn_check_spol(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b0 = u.int_in(d["baseline_tons"], 1, 10**9)
        goal = u.int_in(d["target_tons"], 0, 10**9)
        cut = u.int_in(d["prog_cut_tons"], 1, 10**9)
        bud = u.int_in(d["budget_cents"], 0, 10**14)
        if any(v is None for v in (b0, goal, cut, bud)) or goal > b0:
            return u.inv(tid, "bad_input")
        after = b0 - cut if b0 > cut else 0
        short = after - goal if after > goal else 0
        return {
            "task_id": tid,
            "status": "valid",
            "projected_tons": after,
            "gap_tons": short,
            "cents_per_ton": bankers(bud, cut),
            "meets_target": after <= goal,
        }

    def fn_check_eperm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        need_n = u.int_in(d["req_docs"], 1, 500)
        got_n = u.int_in(d["submitted_docs"], 0, 500)
        left = u.int_in(d["days_to_expiry"], 0, 3650)
        floor = u.int_in(d["min_lead_days"], 1, 3650)
        if any(x is None for x in (need_n, got_n, left, floor)) or got_n > need_n:
            return u.inv(tid, "bad_input")
        gap = need_n - got_n
        c = gap == 0
        t = left >= floor
        return {
            "task_id": tid,
            "status": "valid",
            "missing_docs": gap,
            "complete": c,
            "timely": t,
            "ready": c and t,
        }

    def fn_check_econ(tid, d, u):
        def round_he(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["cpi_start_x100"], 1, 10**7)
        e = u.int_in(d["cpi_end_x100"], 1, 10**7)
        val = u.int_in(d["nominal_cents"], 0, 10**14)
        if any(v is None for v in (s, e, val)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "inflation_bps": round_he((e - s) * 10000, s),
            "real_cents": round_he(val * s, e),
        }

    def fn_check_med(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tp = u.int_in(d["true_pos"], 0, 10**7)
        fp = u.int_in(d["false_pos"], 0, 10**7)
        tn = u.int_in(d["true_neg"], 0, 10**7)
        fn = u.int_in(d["false_neg"], 0, 10**7)
        if any(v is None for v in (tp, fp, tn, fn)) or tp + fn == 0 or tn + fp == 0:
            return u.inv(tid, "bad_input")
        pos = tp + fn
        neg = tn + fp
        tot = pos + neg
        return {
            "task_id": tid,
            "status": "valid",
            "total_cases": tot,
            "sensitivity_bps": he(tp * 10000, pos),
            "specificity_bps": he(tn * 10000, neg),
            "accuracy_bps": he((tp + tn) * 10000, tot),
        }

    CHECK_FNS = {
        "onet-19985-assess-costs-benefits-various-policies": fn_check_cba,
        "onet-19986-develop-programs-policy-recommendations-promote": fn_check_spol,
        "onet-20033-prepare-permit-applications-review-compliance": fn_check_eperm,
        "onet-20053-conduct-research-economic-issues-disseminate": fn_check_econ,
        "onet-20200-conduct-research-develop-methodologies-instrument": fn_check_med,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Analyze climate data sets": "onet-19755-analyze-climate-data-sets-techniques",
  "Create visualizations to illustrate historical or future changes in the Earth's climate": "onet-19757-create-visualizations-illustrate-historical-futur",
  "Estimate or predict the effects of global warming over time for specific geographic regions": "onet-19758-estimate-predict-effects-global-warming",
  "Apply remote sensing data or techniques": "onet-19773-apply-remote-sensing-data-techniques",
  "Use remote sensing data for forest or carbon tracking activities to assess the impact of environmental change": "onet-19774-use-remote-sensing-data-forest",
  "Identify opportunities or develop plans for sustainability projects or programs to improve energy efficiency": "onet-19778-identify-opportunities-develop-plans-sustainabili",
  "Develop or implement site recycling or hazardous waste stream programs": "onet-19798-develop-implement-site-recycling-hazardous",
  "Collect data regarding potential hazards from new equipment or products linked to green practices": "onet-19813-collect-data-regarding-potential-hazards",
  "Collect data related to ecological or human health risks at brownfield sites": "onet-19814-collect-data-ecological-human-health",
  "Test or balance newly installed HVAC systems to determine whether indoor air quality standards are met": "onet-19817-test-balance-newly-installed-hvac",
  "Coordinate fuel cell engineering or test schedules with departments outside engineering, such as manufacturing": "onet-19947-coordinate-fuel-cell-engineering-test",
  "Evaluate the power output, system cost": "onet-19953-evaluate-power-output-cost-environmental",
  "Develop alternative energy investment scenarios to compare economic and environmental costs and benefits": "onet-19964-develop-alternative-energy-investment-scenarios",
  "Evaluate the effectiveness of industrial ecology programs, using statistical analysis and applications": "onet-19969-evaluate-effectiveness-industrial-ecology-program",
  "Develop programs or policy recommendations to achieve environmental goals in cost-effective ways": "onet-19984-develop-programs-policy-recommendations-achieve",
  "Assess the costs and benefits of various activities, policies": "onet-19985-assess-costs-benefits-various-policies",
  "Develop programs or policy recommendations to promote sustainability and sustainable development": "onet-19986-develop-programs-policy-recommendations-promote",
  "Prepare permit applications or review compliance with environmental permits": "onet-20033-prepare-permit-applications-review-compliance",
  "Conduct research on economic issues": "onet-20053-conduct-research-economic-issues-disseminate",
  "Conduct research to develop methodologies, instrumentation, and procedures for medical application": "onet-20200-conduct-research-develop-methodologies-instrument"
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
