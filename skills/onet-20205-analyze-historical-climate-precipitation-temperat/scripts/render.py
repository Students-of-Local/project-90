#!/usr/bin/env python3
"""Deterministic renderer for onet-20205-analyze-historical-climate-precipitation-temperat."""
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
  "onet-20205-analyze-historical-climate-precipitation-temperat": "onet-20205-analyze-historical-climate-precipitation-temperat",
  "onet-20206-prepare-weather-reports-maps-analysis": "onet-20206-prepare-weather-reports-maps-analysis",
  "onet-20209-interpret-data-reports-maps-photographs": "onet-20209-interpret-data-reports-maps-photographs",
  "onet-20211-prepare-scientific-atmospheric-climate-reports": "onet-20211-prepare-scientific-atmospheric-climate-reports",
  "onet-20214-prepare-reports-manuscripts-proposals-technical": "onet-20214-prepare-reports-manuscripts-proposals-technical",
  "onet-20226-write-articles-white-papers-reports": "onet-20226-write-articles-white-papers-reports",
  "onet-20394-maintain-records-testing-results-documents": "onet-20394-maintain-records-testing-results-documents",
  "onet-20495-analyze-electronics-requirements-capacity-cost": "onet-20495-analyze-electronics-requirements-capacity-cost",
  "onet-20500-prepare-budget-cost-estimates-equipment": "onet-20500-prepare-budget-cost-estimates-equipment",
  "onet-20513-record-laboratory-field-data-numerical": "onet-20513-record-laboratory-field-data-numerical",
  "onet-20516-test-selected-products-specified-stages": "onet-20516-test-selected-products-specified-stages",
  "onet-20729-estimate-labor-material-construction-costs": "onet-20729-estimate-labor-material-construction-costs",
  "onet-20736-specify-components-direct-modification-products": "onet-20736-specify-components-direct-modification-products",
  "onet-20738-estimate-costs-submit-bids-engineering": "onet-20738-estimate-costs-submit-bids-engineering",
  "onet-20743-prepare-written-documentation-electromechanical-t": "onet-20743-prepare-written-documentation-electromechanical-t",
  "onet-20855-conduct-energy-audits-evaluate-energy": "onet-20855-conduct-energy-audits-evaluate-energy",
  "onet-20858-verify-energy-bills-meter-readings": "onet-20858-verify-energy-bills-meter-readings",
  "onet-20859-collect-data-energy-conservation-analyses": "onet-20859-collect-data-energy-conservation-analyses",
  "onet-20860-review-architectural-mechanical-electrical-plans": "onet-20860-review-architectural-mechanical-electrical-plans",
  "onet-20861-prepare-energy-project-reports-documentation": "onet-20861-prepare-energy-project-reports-documentation"
}
REQ_FIELDS = {
  "onet-20205-analyze-historical-climate-precipitation-temperat": [
    "start_date",
    "end_date",
    "location",
    "metric"
  ],
  "onet-20206-prepare-weather-reports-maps-analysis": [
    "report_date",
    "region",
    "map_type",
    "data_points"
  ],
  "onet-20209-interpret-data-reports-maps-photographs": [
    "forecast_date",
    "source_type",
    "prediction_period",
    "confidence"
  ],
  "onet-20211-prepare-scientific-atmospheric-climate-reports": [
    "study_period",
    "research_topic",
    "publication_type",
    "data_sources"
  ],
  "onet-20214-prepare-reports-manuscripts-proposals-technical": [
    "document_type",
    "target_audience",
    "completion_date",
    "sections"
  ],
  "onet-20226-write-articles-white-papers-reports": [
    "word_count",
    "figures",
    "citations",
    "review_rounds"
  ],
  "onet-20394-maintain-records-testing-results-documents": [
    "test_date",
    "retention_years",
    "samples_tested",
    "samples_passed",
    "min_pass_bps"
  ],
  "onet-20495-analyze-electronics-requirements-capacity-cost": [
    "channels",
    "ma_per_channel",
    "supply_mv",
    "psu_mw",
    "unit_bom_cents",
    "qty",
    "budget_cents"
  ],
  "onet-20500-prepare-budget-cost-estimates-equipment": [
    "equip_cents",
    "install_cents",
    "contingency_bps",
    "cap_cents"
  ],
  "onet-20513-record-laboratory-field-data-numerical": [
    "readings",
    "min_valid",
    "max_valid"
  ],
  "onet-20516-test-selected-products-specified-stages": [
    "product_id",
    "stage",
    "lot_size",
    "sample_size",
    "defects"
  ],
  "onet-20729-estimate-labor-material-construction-costs": [
    "labor_hours",
    "labor_rate_cents",
    "material_cents",
    "overhead_bps"
  ],
  "onet-20736-specify-components-direct-modification-products": [
    "component_id",
    "spec_code",
    "mod_level",
    "approved"
  ],
  "onet-20738-estimate-costs-submit-bids-engineering": [
    "project_id",
    "bid_id",
    "base_cents",
    "risk_bps"
  ],
  "onet-20743-prepare-written-documentation-electromechanical-t": [
    "test_id",
    "voltage_mv",
    "current_ma",
    "passed"
  ],
  "onet-20855-conduct-energy-audits-evaluate-energy": [
    "audit_date",
    "energy_use_kwh",
    "cost_reduction_pct"
  ],
  "onet-20858-verify-energy-bills-meter-readings": [
    "bill_date",
    "meter_reading",
    "billed_amount_cents"
  ],
  "onet-20859-collect-data-energy-conservation-analyses": [
    "observation_date",
    "submeter_id",
    "measured_value"
  ],
  "onet-20860-review-architectural-mechanical-electrical-plans": [
    "plan_id",
    "efficiency_score",
    "review_date"
  ],
  "onet-20861-prepare-energy-project-reports-documentation": [
    "report_id",
    "project_date",
    "total_savings_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-20205-analyze-historical-climate-precipitation-temperat": [
    "aggregation",
    "end_date",
    "location",
    "metric",
    "start_date",
    "units"
  ],
  "onet-20206-prepare-weather-reports-maps-analysis": [
    "data_points",
    "distribution_channels",
    "graphics_format",
    "map_type",
    "region",
    "report_date"
  ],
  "onet-20209-interpret-data-reports-maps-photographs": [
    "confidence",
    "forecast_date",
    "prediction_period",
    "source_type",
    "verification_date",
    "weather_patterns"
  ],
  "onet-20211-prepare-scientific-atmospheric-climate-reports": [
    "authors",
    "data_sources",
    "publication_type",
    "research_topic",
    "review_status",
    "study_period"
  ],
  "onet-20214-prepare-reports-manuscripts-proposals-technical": [
    "approval_level",
    "completion_date",
    "document_type",
    "references",
    "sections",
    "target_audience"
  ],
  "onet-20226-write-articles-white-papers-reports": [
    "citations",
    "figures",
    "review_rounds",
    "word_count"
  ],
  "onet-20394-maintain-records-testing-results-documents": [
    "min_pass_bps",
    "retention_years",
    "samples_passed",
    "samples_tested",
    "test_date"
  ],
  "onet-20495-analyze-electronics-requirements-capacity-cost": [
    "budget_cents",
    "channels",
    "ma_per_channel",
    "psu_mw",
    "qty",
    "supply_mv",
    "unit_bom_cents"
  ],
  "onet-20500-prepare-budget-cost-estimates-equipment": [
    "cap_cents",
    "contingency_bps",
    "equip_cents",
    "install_cents"
  ],
  "onet-20513-record-laboratory-field-data-numerical": [
    "max_valid",
    "min_valid",
    "readings"
  ],
  "onet-20516-test-selected-products-specified-stages": [
    "defects",
    "lot_size",
    "product_id",
    "sample_size",
    "stage"
  ],
  "onet-20729-estimate-labor-material-construction-costs": [
    "labor_hours",
    "labor_rate_cents",
    "material_cents",
    "overhead_bps"
  ],
  "onet-20736-specify-components-direct-modification-products": [
    "approved",
    "component_id",
    "mod_level",
    "spec_code"
  ],
  "onet-20738-estimate-costs-submit-bids-engineering": [
    "base_cents",
    "bid_id",
    "project_id",
    "risk_bps"
  ],
  "onet-20743-prepare-written-documentation-electromechanical-t": [
    "current_ma",
    "passed",
    "test_id",
    "voltage_mv"
  ],
  "onet-20855-conduct-energy-audits-evaluate-energy": [
    "audit_date",
    "auditor_id",
    "cost_reduction_pct",
    "energy_use_kwh",
    "facility_type"
  ],
  "onet-20858-verify-energy-bills-meter-readings": [
    "bill_date",
    "billed_amount_cents",
    "meter_reading",
    "utility_type",
    "verified_by"
  ],
  "onet-20859-collect-data-energy-conservation-analyses": [
    "collector_id",
    "data_type",
    "measured_value",
    "observation_date",
    "submeter_id"
  ],
  "onet-20860-review-architectural-mechanical-electrical-plans": [
    "efficiency_score",
    "plan_id",
    "plan_type",
    "review_date",
    "reviewer_id"
  ],
  "onet-20861-prepare-energy-project-reports-documentation": [
    "author_id",
    "project_date",
    "report_id",
    "report_type",
    "total_savings_cents"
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

    import re

    from typing import Any, Dict, List, Optional, Tuple, Union


    def fn_render_analyze_historical_climate(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        start_date = u.parse_date(d.get("start_date"))
        end_date = u.parse_date(d.get("end_date"))
        location = u.str_id(d.get("location"))
        metric = u.str_id(d.get("metric"))
        if start_date is None or end_date is None or location is None or metric is None:
            missing = []
            if start_date is None: missing.append("start_date")
            if end_date is None: missing.append("end_date")
            if location is None: missing.append("location")
            if metric is None: missing.append("metric")
            return u.need(tid, sorted(missing))
        if end_date < start_date:
            return u.inv(tid, "bad_date")
        if not isinstance(metric, str) or metric not in {"precipitation", "temperature", "humidity", "pressure"}:
            return u.inv(tid, "bad_value")
        agg = d.get("aggregation", "average")
        if not isinstance(agg, str) or agg not in {"average", "maximum", "minimum", "sum"}:
            return u.inv(tid, "bad_value")
        units = d.get("units", "metric")
        if not isinstance(units, str) or units not in {"metric", "imperial"}:
            return u.inv(tid, "bad_value")
        days = (end_date - start_date).days + 1
        if days > 3650:
            return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "analysis_days": days, "metric": metric, "aggregation": agg, "units": units}

    def fn_render_prepare_weather_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        report_date = u.parse_date(d.get("report_date"))
        region = u.str_id(d.get("region"))
        map_type = u.str_id(d.get("map_type"))
        data_points = u.int_in(d.get("data_points"), 1, 10000)
        if report_date is None or region is None or map_type is None or data_points is None:
            missing = []
            if report_date is None: missing.append("report_date")
            if region is None: missing.append("region")
            if map_type is None: missing.append("map_type")
            if data_points is None: missing.append("data_points")
            return u.need(tid, sorted(missing))
        if not isinstance(map_type, str) or map_type not in {"temperature", "precipitation", "wind", "pressure", "cloud"}:
            return u.inv(tid, "bad_value")
        fmt = d.get("graphics_format", "vector")
        if not isinstance(fmt, str) or fmt not in {"vector", "raster", "interactive"}:
            return u.inv(tid, "bad_value")
        channels = d.get("distribution_channels", [])
        if not isinstance(channels, list):
            return u.inv(tid, "bad_value")
        valid_channels = {"broadcast", "web", "print", "mobile"}
        for ch in channels:
            if not isinstance(ch, str) or ch not in valid_channels:
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "map_type": map_type, "data_points": data_points, "graphics_format": fmt, "channel_count": len(channels)}

    def fn_render_interpret_data_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        forecast_date = u.parse_date(d.get("forecast_date"))
        source_type = u.str_id(d.get("source_type"))
        prediction_period = u.int_in(d.get("prediction_period"), 1, 365)
        confidence = u.int_in(d.get("confidence"), 50, 100)
        if forecast_date is None or source_type is None or prediction_period is None or confidence is None:
            missing = []
            if forecast_date is None: missing.append("forecast_date")
            if source_type is None: missing.append("source_type")
            if prediction_period is None: missing.append("prediction_period")
            if confidence is None: missing.append("confidence")
            return u.need(tid, sorted(missing))
        if not isinstance(source_type, str) or source_type not in {"satellite", "radar", "station", "model"}:
            return u.inv(tid, "bad_value")
        patterns = d.get("weather_patterns", [])
        if not isinstance(patterns, list):
            return u.inv(tid, "bad_value")
        valid_patterns = {"front", "cyclone", "anticyclone", "trough", "ridge"}
        for p in patterns:
            if not isinstance(p, str) or p not in valid_patterns:
                return u.inv(tid, "bad_value")
        vd = d.get("verification_date")
        if vd is not None:
            vdate = u.parse_date(vd)
            if vdate is None or vdate < forecast_date:
                return u.inv(tid, "bad_date")
        return {"task_id": tid, "status": "valid", "source_type": source_type, "prediction_days": prediction_period, "confidence": confidence, "pattern_count": len(patterns)}

    def fn_render_prepare_scientific_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        study_period = u.str_id(d.get("study_period"))
        research_topic = u.str_id(d.get("research_topic"))
        publication_type = u.str_id(d.get("publication_type"))
        data_sources = d.get("data_sources")
        if study_period is None or research_topic is None or publication_type is None or not isinstance(data_sources, list):
            missing = []
            if study_period is None: missing.append("study_period")
            if research_topic is None: missing.append("research_topic")
            if publication_type is None: missing.append("publication_type")
            if not isinstance(data_sources, list): missing.append("data_sources")
            return u.need(tid, sorted(missing))
        if len(data_sources) < 1:
            return u.inv(tid, "bad_value")
        for src in data_sources:
            if not isinstance(src, str) or len(src) > 100:
                return u.inv(tid, "bad_value")
        if not isinstance(publication_type, str) or publication_type not in {"journal", "conference", "technical", "review"}:
            return u.inv(tid, "bad_value")
        authors = d.get("authors", [])
        if not isinstance(authors, list):
            return u.inv(tid, "bad_value")
        for a in authors:
            if not isinstance(a, str) or len(a) > 80:
                return u.inv(tid, "bad_value")
        review = d.get("review_status", "draft")
        if not isinstance(review, str) or review not in {"draft", "submitted", "accepted", "published"}:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "publication_type": publication_type, "data_source_count": len(data_sources), "author_count": len(authors), "review_status": review}

    def fn_render_prepare_reports_manuscripts(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        document_type = u.str_id(d.get("document_type"))
        target_audience = u.str_id(d.get("target_audience"))
        completion_date = u.parse_date(d.get("completion_date"))
        sections = u.int_in(d.get("sections"), 1, 50)
        if document_type is None or target_audience is None or completion_date is None or sections is None:
            missing = []
            if document_type is None: missing.append("document_type")
            if target_audience is None: missing.append("target_audience")
            if completion_date is None: missing.append("completion_date")
            if sections is None: missing.append("sections")
            return u.need(tid, sorted(missing))
        if not isinstance(document_type, str) or document_type not in {"report", "manuscript", "proposal", "manual"}:
            return u.inv(tid, "bad_value")
        if not isinstance(target_audience, str) or target_audience not in {"scientists", "engineers", "managers", "public"}:
            return u.inv(tid, "bad_value")
        approval = d.get("approval_level", "pending")
        if not isinstance(approval, str) or approval not in {"pending", "reviewed", "approved", "final"}:
            return u.inv(tid, "bad_value")
        refs = d.get("references", 0)
        ref_count = u.int_in(refs, 0, 200)
        if ref_count is None:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "document_type": document_type, "target_audience": target_audience, "sections": sections, "approval_level": approval, "references": ref_count}

    RENDER_FNS = {
        "onet-20205-analyze-historical-climate-precipitation-temperat": fn_render_analyze_historical_climate,
        "onet-20206-prepare-weather-reports-maps-analysis": fn_render_prepare_weather_reports,
        "onet-20209-interpret-data-reports-maps-photographs": fn_render_interpret_data_reports,
        "onet-20211-prepare-scientific-atmospheric-climate-reports": fn_render_prepare_scientific_reports,
        "onet-20214-prepare-reports-manuscripts-proposals-technical": fn_render_prepare_reports_manuscripts
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_article(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wc = u.int_in(d["word_count"], 1, 500000)
        figs = u.int_in(d["figures"], 0, 500)
        cites = u.int_in(d["citations"], 0, 5000)
        rounds = u.int_in(d["review_rounds"], 0, 50)
        if None in (wc, figs, cites, rounds):
            return u.inv(tid, "bad_input")
        est_pages = (wc + 499) // 500 + figs
        read_min = (wc + 199) // 200
        review_hrs = est_pages * rounds + (cites + 19) // 20
        return {
            "task_id": tid,
            "status": "valid",
            "est_pages": est_pages,
            "read_min": read_min,
            "review_hrs": review_hrs,
        }

    def fn_render_agency_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.parse_date(d["test_date"])
        ret_y = u.int_in(d["retention_years"], 1, 100)
        tested = u.int_in(d["samples_tested"], 1, 1000000)
        passed = u.int_in(d["samples_passed"], 0, 1000000)
        min_bps = u.int_in(d["min_pass_bps"], 0, 10000)
        if None in (dt, ret_y, tested, passed, min_bps) or passed > tested:
            return u.inv(tid, "bad_input")
        y, m, day = dt.year, dt.month, dt.day
        ret_year = y + ret_y
        if m == 2 and day == 29 and not (ret_year % 4 == 0 and (ret_year % 100 != 0 or ret_year % 400 == 0)):
            day = 28
        ret_until = f"{ret_year:04d}-{m:02d}-{day:02d}"
        pass_bps = u.div_he(passed * 10000, tested)
        return {
            "task_id": tid,
            "status": "valid",
            "retain_until": ret_until,
            "failed_count": tested - passed,
            "pass_bps": pass_bps,
            "compliant": pass_bps >= min_bps,
        }

    def fn_render_elec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["channels"], 1, 10000)
        ma = u.int_in(d["ma_per_channel"], 1, 100000)
        mv = u.int_in(d["supply_mv"], 100, 1000000)
        psu = u.int_in(d["psu_mw"], 1, 10**12)
        bom = u.int_in(d["unit_bom_cents"], 0, 10**9)
        qty = u.int_in(d["qty"], 1, 10**6)
        bud = u.int_in(d["budget_cents"], 0, 10**15)
        if None in (ch, ma, mv, psu, bom, qty, bud):
            return u.inv(tid, "bad_input")
        load_mw = u.div_he(ch * ma * mv, 1000)
        headroom_mw = psu - load_mw
        total_bom = bom * qty
        feasible = (load_mw <= psu) and (total_bom <= bud)
        return {
            "task_id": tid,
            "status": "valid",
            "load_mw": load_mw,
            "headroom_mw": headroom_mw,
            "total_bom_cents": total_bom,
            "feasible": feasible,
        }

    def fn_render_equip_budget(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eq = u.int_in(d["equip_cents"], 0, 10**14)
        inst = u.int_in(d["install_cents"], 0, 10**14)
        cbps = u.int_in(d["contingency_bps"], 0, 10000)
        cap = u.int_in(d["cap_cents"], 0, 10**14)
        if None in (eq, inst, cbps, cap):
            return u.inv(tid, "bad_input")
        sub = eq + inst
        cont = u.div_he(sub * cbps, 10000)
        tot = sub + cont
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_cents": sub,
            "contingency_cents": cont,
            "total_cents": tot,
            "variance_cents": cap - tot,
            "within_cap": tot <= cap,
        }

    def fn_render_lab_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["readings"]
        lo_b = u.int_in(d["min_valid"], -10**9, 10**9)
        hi_b = u.int_in(d["max_valid"], -10**9, 10**9)
        if lo_b is None or hi_b is None or lo_b > hi_b or not isinstance(raw, list) or not (1 <= len(raw) <= 200):
            return u.inv(tid, "bad_input")
        vals = []
        outliers = 0
        for x in raw:
            xi = u.int_in(x, -10**9, 10**9)
            if xi is None:
                return u.inv(tid, "bad_input")
            vals.append(xi)
            if xi < lo_b or xi > hi_b:
                outliers += 1
        in_vals = [v for v in vals if lo_b <= v <= hi_b]
        valid_mean = u.div_he(sum(in_vals), len(in_vals)) if in_vals else None
        return {
            "task_id": tid,
            "status": "valid",
            "total_count": len(vals),
            "valid_count": len(in_vals),
            "outlier_count": outliers,
            "valid_mean": valid_mean,
        }

    RENDER_FNS = {
        "onet-20226-write-articles-white-papers-reports": fn_render_article,
        "onet-20394-maintain-records-testing-results-documents": fn_render_agency_log,
        "onet-20495-analyze-electronics-requirements-capacity-cost": fn_render_elec,
        "onet-20500-prepare-budget-cost-estimates-equipment": fn_render_equip_budget,
        "onet-20513-record-laboratory-field-data-numerical": fn_render_lab_log,
    }
    return RENDER_FNS


def _init_b2():

    def r1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        pid = u.str_id(d["product_id"]); stg = u.str_id(d["stage"])
        if pid is None or stg is None or stg not in ("in_process", "final", "pre_release"): return u.inv(tid, "bad_input")
        lot = u.int_in(d["lot_size"], 1, 1000000000)
        if lot is None: return u.inv(tid, "bad_input")
        smp = u.int_in(d["sample_size"], 1, lot)
        if smp is None: return u.inv(tid, "bad_input")
        dfc = u.int_in(d["defects"], 0, smp)
        if dfc is None: return u.inv(tid, "bad_input")
        pr = u.div_he((smp - dfc) * 10000, smp)
        dr = u.div_he(dfc * 10000, smp)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": pr, "defect_rate_bps": dr, "accepted": pr >= 9800}

    def r2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        hrs = u.int_in(d["labor_hours"], 0, 1000000)
        rate = u.int_in(d["labor_rate_cents"], 0, 10000000)
        mat = u.int_in(d["material_cents"], 0, 1000000000000)
        oh = u.int_in(d["overhead_bps"], 0, 10000)
        if hrs is None or rate is None or mat is None or oh is None: return u.inv(tid, "bad_input")
        lab = hrs * rate
        sub = lab + mat
        ohc = u.div_he(sub * oh, 10000)
        return {"task_id": tid, "status": "valid", "labor_cents": lab, "material_cents": mat, "overhead_cents": ohc, "total_cents": sub + ohc}

    def r3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        cid = u.str_id(d["component_id"]); sc = u.str_id(d["spec_code"])
        ml = u.int_in(d["mod_level"], 0, 10); ap = d["approved"]
        if cid is None or sc is None or ml is None or type(ap) is not bool: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "mod_level": ml, "approved": ap, "spec_ok": sc.startswith("E") and len(sc) >= 3}

    def r4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        pid = u.str_id(d["project_id"]); bid = u.str_id(d["bid_id"])
        base = u.int_in(d["base_cents"], 0, 1000000000000)
        risk = u.int_in(d["risk_bps"], 0, 5000)
        if pid is None or bid is None or base is None or risk is None: return u.inv(tid, "bad_input")
        rc = u.div_he(base * risk, 10000)
        return {"task_id": tid, "status": "valid", "base_cents": base, "risk_cents": rc, "bid_cents": base + rc, "bid_valid": risk <= 2500}

    def r5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for k in d:
            if type(k) is not str: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        tidv = u.str_id(d["test_id"])
        vm = u.int_in(d["voltage_mv"], 0, 100000)
        cm = u.int_in(d["current_ma"], 0, 100000)
        ps = d["passed"]
        if tidv is None or vm is None or cm is None or type(ps) is not bool: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "voltage_mv": vm, "current_ma": cm, "power_mw": u.div_he(vm * cm, 1000), "passed": ps}

    RENDER_FNS = {
        "onet-20516-test-selected-products-specified-stages": r1,
        "onet-20729-estimate-labor-material-construction-costs": r2,
        "onet-20736-specify-components-direct-modification-products": r3,
        "onet-20738-estimate-costs-submit-bids-engineering": r4,
        "onet-20743-prepare-written-documentation-electromechanical-t": r5,
    }
    return RENDER_FNS


def _init_b3():
    import datetime

    import decimal

    import json

    import math

    import re

    from typing import Any, Dict, List, Optional, Tuple, Union


    def fn_render_conduct_energy_audits(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        audit_date = u.parse_date(d.get("audit_date"))
        if audit_date is None:
            return u.inv(tid, "bad_date")
        energy_use = u.int_in(d.get("energy_use_kwh"), 0, 1000000)
        if energy_use is None:
            return u.inv(tid, "bad_range")
        cost_reduction = u.int_in(d.get("cost_reduction_pct"), 0, 100)
        if cost_reduction is None:
            return u.inv(tid, "bad_range")
        if d.get("auditor_id") is not None and u.str_id(d.get("auditor_id"), 50) is None:
            return u.inv(tid, "bad_value")
        if d.get("facility_type") is not None and u.str_id(d.get("facility_type"), 30) is None:
            return u.inv(tid, "bad_value")
        projected_savings = u.div_he(energy_use * cost_reduction, 100)
        return {"task_id": tid, "status": "valid", "audit_date": str(audit_date), "energy_use_kwh": energy_use, "cost_reduction_pct": cost_reduction, "projected_savings_kwh": projected_savings}

    def fn_render_verify_energy_bills(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        bill_date = u.parse_date(d.get("bill_date"))
        if bill_date is None:
            return u.inv(tid, "bad_date")
        meter_reading = u.int_in(d.get("meter_reading"), 0, 999999999)
        if meter_reading is None:
            return u.inv(tid, "bad_range")
        billed_amount = u.int_in(d.get("billed_amount_cents"), 0, 100000000)
        if billed_amount is None:
            return u.inv(tid, "bad_range")
        if d.get("verified_by") is not None and u.str_id(d.get("verified_by"), 50) is None:
            return u.inv(tid, "bad_value")
        if d.get("utility_type") is not None and u.str_id(d.get("utility_type"), 20) is None:
            return u.inv(tid, "bad_value")
        verification_status = "verified" if billed_amount % 100 == 0 else "needs_review"
        return {"task_id": tid, "status": "valid", "bill_date": str(bill_date), "meter_reading": meter_reading, "billed_amount_cents": billed_amount, "verification_status": verification_status}

    def fn_render_collect_data_analyses(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        obs_date = u.parse_date(d.get("observation_date"))
        if obs_date is None:
            return u.inv(tid, "bad_date")
        submeter_id = u.str_id(d.get("submeter_id"), 40)
        if submeter_id is None:
            return u.inv(tid, "bad_value")
        measured = u.int_in(d.get("measured_value"), -10000, 1000000)
        if measured is None:
            return u.inv(tid, "bad_range")
        if d.get("collector_id") is not None and u.str_id(d.get("collector_id"), 50) is None:
            return u.inv(tid, "bad_value")
        if d.get("data_type") is not None and u.str_id(d.get("data_type"), 25) is None:
            return u.inv(tid, "bad_value")
        is_positive = measured >= 0
        return {"task_id": tid, "status": "valid", "observation_date": str(obs_date), "submeter_id": submeter_id, "measured_value": measured, "is_positive": is_positive}

    def fn_render_review_plans_specs(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        plan_id = u.str_id(d.get("plan_id"), 60)
        if plan_id is None:
            return u.inv(tid, "bad_value")
        efficiency = u.int_in(d.get("efficiency_score"), 1, 100)
        if efficiency is None:
            return u.inv(tid, "bad_range")
        review_date = u.parse_date(d.get("review_date"))
        if review_date is None:
            return u.inv(tid, "bad_date")
        if d.get("reviewer_id") is not None and u.str_id(d.get("reviewer_id"), 50) is None:
            return u.inv(tid, "bad_value")
        if d.get("plan_type") is not None and u.str_id(d.get("plan_type"), 30) is None:
            return u.inv(tid, "bad_value")
        efficiency_category = "high" if efficiency >= 80 else "medium" if efficiency >= 50 else "low"
        return {"task_id": tid, "status": "valid", "plan_id": plan_id, "efficiency_score": efficiency, "review_date": str(review_date), "efficiency_category": efficiency_category}

    def fn_render_prepare_energy_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        report_id = u.str_id(d.get("report_id"), 70)
        if report_id is None:
            return u.inv(tid, "bad_value")
        project_date = u.parse_date(d.get("project_date"))
        if project_date is None:
            return u.inv(tid, "bad_date")
        total_savings = u.int_in(d.get("total_savings_cents"), 0, 1000000000)
        if total_savings is None:
            return u.inv(tid, "bad_range")
        if d.get("author_id") is not None and u.str_id(d.get("author_id"), 50) is None:
            return u.inv(tid, "bad_value")
        if d.get("report_type") is not None and u.str_id(d.get("report_type"), 40) is None:
            return u.inv(tid, "bad_value")
        savings_dollars = u.div_he(total_savings, 100)
        return {"task_id": tid, "status": "valid", "report_id": report_id, "project_date": str(project_date), "total_savings_cents": total_savings, "savings_dollars": savings_dollars}

    RENDER_FNS = {
        "onet-20855-conduct-energy-audits-evaluate-energy": fn_render_conduct_energy_audits,
        "onet-20858-verify-energy-bills-meter-readings": fn_render_verify_energy_bills,
        "onet-20859-collect-data-energy-conservation-analyses": fn_render_collect_data_analyses,
        "onet-20860-review-architectural-mechanical-electrical-plans": fn_render_review_plans_specs,
        "onet-20861-prepare-energy-project-reports-documentation": fn_render_prepare_energy_reports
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
