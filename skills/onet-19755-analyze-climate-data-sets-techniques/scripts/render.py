#!/usr/bin/env python3
"""Deterministic renderer for onet-19755-analyze-climate-data-sets-techniques."""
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

    def render_analyze_climate_data(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("dataset_id", "start_year", "end_year", "metrics")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        dataset_id = u.str_id(d.get("dataset_id"))
        start_year = u.int_in(d.get("start_year"), 1900, 2100)
        end_year = u.int_in(d.get("end_year"), 1900, 2100)
        metrics = _validate_metrics(d.get("metrics"))
        if None in (dataset_id, start_year, end_year, metrics):
            return u.inv(tid, "bad_value")
        if end_year <= start_year:
            return u.inv(tid, "bad_range")
        if "resolution" in d and d["resolution"] is not None:
            resolution = u.str_id(d["resolution"], 20)
            if resolution is None:
                return u.inv(tid, "bad_value")
        else:
            resolution = "default"

        years = end_year - start_year + 1
        data_points = years * 365
        if "temperature" in metrics:
            data_points = (data_points * 3 + 1) // 2
        if "precipitation" in metrics:
            data_points = data_points + years * 12

        return {
            "task_id": tid,
            "status": "valid",
            "dataset": dataset_id,
            "period_years": years,
            "total_points": data_points,
            "resolution": resolution,
            "metrics_count": len(metrics)
        }

    def render_create_visualizations(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("region", "variable", "time_period")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        region = u.str_id(d.get("region"))
        variable = u.str_id(d.get("variable"))
        time_period = u.str_id(d.get("time_period"))
        if None in (region, variable, time_period):
            return u.inv(tid, "bad_value")

        allowed_vars = {"temperature", "precipitation", "sea_level", "co2"}
        if variable not in allowed_vars:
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

        complexity = len(region) * len(time_period)
        if variable == "temperature":
            complexity = (complexity * 5 + 1) // 2
        elif variable == "co2":
            complexity = complexity * 3

        return {
            "task_id": tid,
            "status": "valid",
            "region": region,
            "variable": variable,
            "time_period": time_period,
            "color_scheme": color_scheme,
            "output_format": output_format,
            "complexity_score": complexity
        }

    def render_estimate_effects(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("region_code", "baseline_year", "projection_year", "scenario")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        region_code = u.int_in(d.get("region_code"), 1, 999)
        baseline_year = u.int_in(d.get("baseline_year"), 1950, 2100)
        projection_year = u.int_in(d.get("projection_year"), 1950, 2100)
        scenario = u.str_id(d.get("scenario"))
        if None in (region_code, baseline_year, projection_year, scenario):
            return u.inv(tid, "bad_value")

        if projection_year <= baseline_year:
            return u.inv(tid, "bad_range")
        if baseline_year > 2020 or projection_year < 2021:
            return u.inv(tid, "bad_range")

        allowed_scenarios = {"rcp45", "rcp85", "ssp126", "ssp585"}
        if scenario not in allowed_scenarios:
            return u.inv(tid, "bad_value")

        if "confidence_level" in d and d["confidence_level"] is not None:
            confidence = u.int_in(d["confidence_level"], 50, 99)
            if confidence is None:
                return u.inv(tid, "bad_value")
        else:
            confidence = 90
        years = projection_year - baseline_year
        temp_change = years * 2
        if scenario in {"rcp85", "ssp585"}:
            temp_change = (temp_change * 3 + 1) // 2

        sea_level_rise = (years * region_code + 50) // 100

        return {
            "task_id": tid,
            "status": "valid",
            "region": region_code,
            "years_projected": years,
            "temp_change_celsius": temp_change,
            "sea_level_rise_mm": sea_level_rise,
            "confidence": confidence,
            "scenario": scenario
        }

    def render_apply_remote_sensing(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("sensor_type", "acquisition_date", "coordinates")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        sensor_type = u.str_id(d.get("sensor_type"))
        acquisition_date = u.parse_date(d.get("acquisition_date"))
        coordinates = _validate_coordinates(d.get("coordinates"), u)
        if None in (sensor_type, acquisition_date, coordinates):
            return u.inv(tid, "bad_value")

        allowed_sensors = {"landsat", "sentinel", "modis", "viirs"}
        if sensor_type not in allowed_sensors:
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

        area = abs(coordinates[2] - coordinates[0]) * abs(coordinates[3] - coordinates[1])
        if sensor_type == "sentinel":
            area = (area * 5 + 1) // 2

        quality_score = 100 - cloud_cover
        if processing_level == "L2":
            quality_score = quality_score + 10

        return {
            "task_id": tid,
            "status": "valid",
            "sensor": sensor_type,
            "acquisition_date": str(acquisition_date),
            "area_sqkm": area,
            "cloud_cover": cloud_cover,
            "processing_level": processing_level,
            "quality_score": quality_score
        }

    def render_use_remote_sensing(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        req = ("area_id", "start_date", "end_date", "carbon_metric")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        area_id = u.str_id(d.get("area_id"))
        start_date = u.parse_date(d.get("start_date"))
        end_date = u.parse_date(d.get("end_date"))
        carbon_metric = u.str_id(d.get("carbon_metric"))
        if None in (area_id, start_date, end_date, carbon_metric):
            return u.inv(tid, "bad_value")

        if end_date <= start_date:
            return u.inv(tid, "bad_date")

        allowed_metrics = {"biomass", "carbon_stock", "ndvi", "lai"}
        if carbon_metric not in allowed_metrics:
            return u.inv(tid, "bad_value")

        if "validation_method" in d and d["validation_method"] is not None:
            validation_method = u.str_id(d["validation_method"], 20)
            if validation_method is None:
                return u.inv(tid, "bad_value")
        else:
            validation_method = "ground_truth"
        days = (end_date - start_date).days
        carbon_value = days * len(area_id)
        if carbon_metric == "carbon_stock":
            carbon_value = (carbon_value * 5 + 1) // 2

        uncertainty = (days * 10 + 182) // 365

        return {
            "task_id": tid,
            "status": "valid",
            "area": area_id,
            "monitoring_days": days,
            "carbon_value": carbon_value,
            "carbon_metric": carbon_metric,
            "validation_method": validation_method,
            "uncertainty_percent": uncertainty
        }

    RENDER_FNS = {
        ROUTES["analyze_climate_data"]: render_analyze_climate_data,
        ROUTES["create_visualizations"]: render_create_visualizations,
        ROUTES["estimate_effects"]: render_estimate_effects,
        ROUTES["apply_remote_sensing"]: render_apply_remote_sensing,
        ROUTES["use_remote_sensing"]: render_use_remote_sensing
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_eplan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["base_kwh"], 1, 10**9)
        cb = u.int_in(d["cut_bps"], 1, 10000)
        rc = u.int_in(d["rate_cents_kwh"], 1, 10000)
        cc = u.int_in(d["cost_cents"], 1, 10**14)
        if None in (bk, cb, rc, cc):
            return u.inv(tid, "bad_input")
        saved_kwh = u.div_he(bk * cb, 10000)
        annual_save = saved_kwh * rc
        payback_mo = (cc * 12 + annual_save - 1) // annual_save if annual_save > 0 else None
        return {
            "task_id": tid,
            "status": "valid",
            "saved_kwh": saved_kwh,
            "annual_save_cents": annual_save,
            "payback_months": payback_mo,
        }

    def fn_render_waste(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rk = u.int_in(d["recycled_kg"], 0, 10**9)
        lk = u.int_in(d["landfill_kg"], 0, 10**9)
        hk = u.int_in(d["haz_kg"], 0, 10**9)
        md = u.int_in(d["min_divert_bps"], 0, 10000)
        if None in (rk, lk, hk, md) or rk + lk + hk < 1:
            return u.inv(tid, "bad_input")
        tot = rk + lk + hk
        div_bps = u.div_he(rk * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_kg": tot,
            "diversion_bps": div_bps,
            "meets_goal": div_bps >= md,
            "haz_present": hk > 0,
        }

    def fn_render_haz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = u.int_in(d["severity"], 1, 5)
        lk = u.int_in(d["likelihood"], 1, 5)
        cc = u.int_in(d["controls_cnt"], 0, 10)
        mr = u.int_in(d["max_risk"], 1, 25)
        if None in (sv, lk, cc, mr):
            return u.inv(tid, "bad_input")
        raw = sv * lk
        resid = max(1, raw - cc * 2)
        return {
            "task_id": tid,
            "status": "valid",
            "inherent_risk": raw,
            "residual_risk": resid,
            "acceptable": resid <= mr,
        }

    def fn_render_bf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["conc_ug_kg"], 0, 10**9)
        sc = u.int_in(d["screen_ug_kg"], 1, 10**9)
        sm = u.int_in(d["samples"], 1, 10000)
        ex = u.int_in(d["exceed_cnt"], 0, 10000)
        if None in (cn, sc, sm, ex) or ex > sm:
            return u.inv(tid, "bad_input")
        hq_x100 = u.div_he(cn * 100, sc)
        ex_bps = u.div_he(ex * 10000, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "hq_x100": hq_x100,
            "exceed_bps": ex_bps,
            "remediation_needed": (hq_x100 > 100) or (ex > 0),
        }

    def fn_render_hvac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["design_cfm"], 1, 1000000)
        mc = u.int_in(d["measured_cfm"], 0, 1000000)
        tb = u.int_in(d["tol_bps"], 0, 5000)
        co = u.int_in(d["co2_ppm"], 200, 10000)
        if None in (dc, mc, tb, co):
            return u.inv(tid, "bad_input")
        dev_bps = u.div_he((mc - dc) * 10000, dc)
        flow_ok = abs(dev_bps) <= tb
        iaq_ok = co <= 1000
        return {
            "task_id": tid,
            "status": "valid",
            "dev_bps": dev_bps,
            "flow_ok": flow_ok,
            "iaq_ok": iaq_ok,
            "balanced": flow_ok and iaq_ok,
        }

    RENDER_FNS = {
        "onet-19778-identify-opportunities-develop-plans-sustainabili": fn_render_eplan,
        "onet-19798-develop-implement-site-recycling-hazardous": fn_render_waste,
        "onet-19813-collect-data-regarding-potential-hazards": fn_render_haz,
        "onet-19814-collect-data-ecological-human-health": fn_render_bf,
        "onet-19817-test-balance-newly-installed-hvac": fn_render_hvac,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        dept = u.str_id(d["dept"], 40)
        sd = u.parse_date(d["start_date"])
        ed = u.parse_date(d["end_date"])
        th = u.int_in(d["test_hours"], 1, 100000)
        ld = u.int_in(d["lead_days"], 0, 365)
        ch = u.int_in(d["capacity_hours"], 1, 200000)
        if None in (dept, sd, ed, th, ld, ch): return u.inv(tid, "bad_input")
        if ed < sd: return u.inv(tid, "bad_input")
        span = (ed - sd).days + 1
        slack = ch - (th + ld * 8)
        return {"task_id": tid, "status": "valid", "span_days": span, "slack_hours": slack, "feasible": slack >= 0 and ld <= span}

    def fn_render_2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        ck = u.int_in(d["capacity_kw"], 1, 1000000)
        cf = u.int_in(d["capacity_factor_bps"], 1, 10000)
        hrs = u.int_in(d["hours"], 1, 8784)
        cc = u.int_in(d["cost_cents"], 0, 1000000000000)
        fc = u.int_in(d["fuel_cents_per_kwh"], 0, 100000)
        eg = u.int_in(d["emissions_g_per_kwh"], 0, 100000)
        if None in (ck, cf, hrs, cc, fc, eg): return u.inv(tid, "bad_input")
        energy = u.div_he(ck * hrs * cf, 10000)
        total = cc + energy * fc
        emis = energy * eg
        per = u.div_he(total, energy) if energy > 0 else 0
        return {"task_id": tid, "status": "valid", "energy_kwh": energy, "total_cost_cents": total, "emissions_g": emis, "cost_per_kwh_cents": per}

    def fn_render_3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        sc = u.str_id(d["scenario"], 60)
        cx = u.int_in(d["capex_cents"], 0, 1000000000000)
        sv = u.int_in(d["annual_savings_cents"], 1, 1000000000000)
        yr = u.int_in(d["years"], 1, 50)
        db = u.int_in(d["discount_bps"], 0, 10000)
        es = u.int_in(d["emissions_saved_kg"], 0, 1000000000000)
        if None in (sc, cx, sv, yr, db, es): return u.inv(tid, "bad_input")
        gross = sv * yr
        net = gross - cx
        disc = u.div_he(gross * (10000 - db), 10000) - cx
        pay = u.div_he(cx * 10000, sv)
        return {"task_id": tid, "status": "valid", "net_benefit_cents": net, "discounted_net_cents": disc, "payback_bps": pay, "viable": disc > 0 and pay <= yr * 10000}

    def fn_render_4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        pg = u.str_id(d["program"], 60)
        bl = u.int_in(d["baseline_kg"], 1, 1000000000000)
        af = u.int_in(d["after_kg"], 0, 1000000000000)
        sn = u.int_in(d["sample_n"], 1, 1000000)
        tr = u.int_in(d["target_reduction_bps"], 0, 10000)
        cc = u.int_in(d["cost_cents"], 0, 1000000000000)
        if None in (pg, bl, af, sn, tr, cc): return u.inv(tid, "bad_input")
        red = bl - af
        rbps = u.div_he(red * 10000, bl)
        cpk = u.div_he(cc, red) if red > 0 else 0
        return {"task_id": tid, "status": "valid", "reduction_kg": red, "reduction_bps": rbps, "meets_target": rbps >= tr, "cost_per_kg_cents": cpk}

    def fn_render_5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        pg = u.str_id(d["program"], 60)
        gr = u.int_in(d["goal_reduction_kg"], 1, 1000000000000)
        cc = u.int_in(d["cost_cents"], 0, 1000000000000)
        cu = u.int_in(d["covered_units"], 1, 1000000000)
        ur = u.int_in(d["unit_reduction_kg"], 1, 1000000)
        bc = u.int_in(d["budget_cents"], 0, 1000000000000)
        if None in (pg, gr, cc, cu, ur, bc): return u.inv(tid, "bad_input")
        ach = cu * ur
        cpk = u.div_he(cc, ach)
        return {"task_id": tid, "status": "valid", "achieved_kg": ach, "cost_per_kg_cents": cpk, "within_budget": cc <= bc, "meets_goal": ach >= gr}

    RENDER_FNS = {
        "onet-19947-coordinate-fuel-cell-engineering-test": fn_render_1,
        "onet-19953-evaluate-power-output-cost-environmental": fn_render_2,
        "onet-19964-develop-alternative-energy-investment-scenarios": fn_render_3,
        "onet-19969-evaluate-effectiveness-industrial-ecology-program": fn_render_4,
        "onet-19984-develop-programs-policy-recommendations-achieve": fn_render_5,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_cba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cost_cents"], 1, 10**14)
        bc = u.int_in(d["benefit_cents"], 0, 10**14)
        yr = u.int_in(d["years"], 1, 100)
        mb = u.int_in(d["min_bcr_bps"], 1, 100000)
        if None in (cc, bc, yr, mb):
            return u.inv(tid, "bad_input")
        net = bc - cc
        bcr = u.div_he(bc * 10000, cc)
        ann_net = u.div_he(net, yr)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cents": net,
            "annual_net_cents": ann_net,
            "bcr_bps": bcr,
            "favorable": bcr >= mb,
        }

    def fn_render_spol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["baseline_tons"], 1, 10**9)
        tt = u.int_in(d["target_tons"], 0, 10**9)
        pc = u.int_in(d["prog_cut_tons"], 1, 10**9)
        bd = u.int_in(d["budget_cents"], 0, 10**14)
        if None in (bt, tt, pc, bd) or tt > bt:
            return u.inv(tid, "bad_input")
        proj = max(0, bt - pc)
        cpt = u.div_he(bd, pc)
        return {
            "task_id": tid,
            "status": "valid",
            "projected_tons": proj,
            "gap_tons": max(0, proj - tt),
            "cents_per_ton": cpt,
            "meets_target": proj <= tt,
        }

    def fn_render_eperm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["req_docs"], 1, 500)
        sd = u.int_in(d["submitted_docs"], 0, 500)
        de = u.int_in(d["days_to_expiry"], 0, 3650)
        ml = u.int_in(d["min_lead_days"], 1, 3650)
        if None in (rd, sd, de, ml) or sd > rd:
            return u.inv(tid, "bad_input")
        missing_docs = rd - sd
        complete = missing_docs == 0
        timely = de >= ml
        return {
            "task_id": tid,
            "status": "valid",
            "missing_docs": missing_docs,
            "complete": complete,
            "timely": timely,
            "ready": complete and timely,
        }

    def fn_render_econ(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        c0 = u.int_in(d["cpi_start_x100"], 1, 10**7)
        c1 = u.int_in(d["cpi_end_x100"], 1, 10**7)
        nom = u.int_in(d["nominal_cents"], 0, 10**14)
        if None in (c0, c1, nom):
            return u.inv(tid, "bad_input")
        infl_bps = u.div_he((c1 - c0) * 10000, c0)
        real_c = u.div_he(nom * c0, c1)
        return {
            "task_id": tid,
            "status": "valid",
            "inflation_bps": infl_bps,
            "real_cents": real_c,
        }

    def fn_render_med(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tp = u.int_in(d["true_pos"], 0, 10**7)
        fp = u.int_in(d["false_pos"], 0, 10**7)
        tn = u.int_in(d["true_neg"], 0, 10**7)
        fn = u.int_in(d["false_neg"], 0, 10**7)
        if None in (tp, fp, tn, fn) or tp + fn < 1 or tn + fp < 1:
            return u.inv(tid, "bad_input")
        sens = u.div_he(tp * 10000, tp + fn)
        spec = u.div_he(tn * 10000, tn + fp)
        acc = u.div_he((tp + tn) * 10000, tp + fp + tn + fn)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cases": tp + fp + tn + fn,
            "sensitivity_bps": sens,
            "specificity_bps": spec,
            "accuracy_bps": acc,
        }

    RENDER_FNS = {
        "onet-19985-assess-costs-benefits-various-policies": fn_render_cba,
        "onet-19986-develop-programs-policy-recommendations-promote": fn_render_spol,
        "onet-20033-prepare-permit-applications-review-compliance": fn_render_eperm,
        "onet-20053-conduct-research-economic-issues-disseminate": fn_render_econ,
        "onet-20200-conduct-research-develop-methodologies-instrument": fn_render_med,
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
