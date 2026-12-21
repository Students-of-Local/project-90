#!/usr/bin/env python3
"""Clean-room independent verifier for onet-20205-analyze-historical-climate-precipitation-temperat."""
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


    def fn_check_analyze_historical_climate(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        sd = u.parse_date(d.get("start_date"))
        ed = u.parse_date(d.get("end_date"))
        loc = u.str_id(d.get("location"))
        met = u.str_id(d.get("metric"))
        if sd is None or ed is None or loc is None or met is None:
            missing = []
            if sd is None: missing.append("start_date")
            if ed is None: missing.append("end_date")
            if loc is None: missing.append("location")
            if met is None: missing.append("metric")
            return u.need(tid, sorted(missing))
        if ed < sd:
            return u.inv(tid, "bad_date")
        allowed_metrics = {"precipitation", "temperature", "humidity", "pressure"}
        if not isinstance(met, str) or met not in allowed_metrics:
            return u.inv(tid, "bad_value")
        agg_val = d.get("aggregation", "average")
        allowed_aggs = {"average", "maximum", "minimum", "sum"}
        if not isinstance(agg_val, str) or agg_val not in allowed_aggs:
            return u.inv(tid, "bad_value")
        unit_val = d.get("units", "metric")
        if not isinstance(unit_val, str) or unit_val not in {"metric", "imperial"}:
            return u.inv(tid, "bad_value")
        day_count = (ed - sd).days + 1
        if day_count > 3650:
            return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "analysis_days": day_count, "metric": met, "aggregation": agg_val, "units": unit_val}

    def fn_check_prepare_weather_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        rd = u.parse_date(d.get("report_date"))
        reg = u.str_id(d.get("region"))
        mt = u.str_id(d.get("map_type"))
        dp = u.int_in(d.get("data_points"), 1, 10000)
        if rd is None or reg is None or mt is None or dp is None:
            missing = []
            if rd is None: missing.append("report_date")
            if reg is None: missing.append("region")
            if mt is None: missing.append("map_type")
            if dp is None: missing.append("data_points")
            return u.need(tid, sorted(missing))
        allowed_maps = {"temperature", "precipitation", "wind", "pressure", "cloud"}
        if not isinstance(mt, str) or mt not in allowed_maps:
            return u.inv(tid, "bad_value")
        gf = d.get("graphics_format", "vector")
        if not isinstance(gf, str) or gf not in {"vector", "raster", "interactive"}:
            return u.inv(tid, "bad_value")
        chans = d.get("distribution_channels", [])
        if not isinstance(chans, list):
            return u.inv(tid, "bad_value")
        valid_chans = {"broadcast", "web", "print", "mobile"}
        for c in chans:
            if not isinstance(c, str) or c not in valid_chans:
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "map_type": mt, "data_points": dp, "graphics_format": gf, "channel_count": len(chans)}

    def fn_check_interpret_data_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        fd = u.parse_date(d.get("forecast_date"))
        st = u.str_id(d.get("source_type"))
        pp = u.int_in(d.get("prediction_period"), 1, 365)
        conf = u.int_in(d.get("confidence"), 50, 100)
        if fd is None or st is None or pp is None or conf is None:
            missing = []
            if fd is None: missing.append("forecast_date")
            if st is None: missing.append("source_type")
            if pp is None: missing.append("prediction_period")
            if conf is None: missing.append("confidence")
            return u.need(tid, sorted(missing))
        allowed_sources = {"satellite", "radar", "station", "model"}
        if not isinstance(st, str) or st not in allowed_sources:
            return u.inv(tid, "bad_value")
        pats = d.get("weather_patterns", [])
        if not isinstance(pats, list):
            return u.inv(tid, "bad_value")
        valid_pats = {"front", "cyclone", "anticyclone", "trough", "ridge"}
        for pat in pats:
            if not isinstance(pat, str) or pat not in valid_pats:
                return u.inv(tid, "bad_value")
        vdate_str = d.get("verification_date")
        if vdate_str is not None:
            vd = u.parse_date(vdate_str)
            if vd is None or vd < fd:
                return u.inv(tid, "bad_date")
        return {"task_id": tid, "status": "valid", "source_type": st, "prediction_days": pp, "confidence": conf, "pattern_count": len(pats)}

    def fn_check_prepare_scientific_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        sp = u.str_id(d.get("study_period"))
        rt = u.str_id(d.get("research_topic"))
        pt = u.str_id(d.get("publication_type"))
        ds = d.get("data_sources")
        if sp is None or rt is None or pt is None or not isinstance(ds, list):
            missing = []
            if sp is None: missing.append("study_period")
            if rt is None: missing.append("research_topic")
            if pt is None: missing.append("publication_type")
            if not isinstance(ds, list): missing.append("data_sources")
            return u.need(tid, sorted(missing))
        if len(ds) < 1:
            return u.inv(tid, "bad_value")
        for source in ds:
            if not isinstance(source, str) or len(source) > 100:
                return u.inv(tid, "bad_value")
        allowed_pubs = {"journal", "conference", "technical", "review"}
        if not isinstance(pt, str) or pt not in allowed_pubs:
            return u.inv(tid, "bad_value")
        auths = d.get("authors", [])
        if not isinstance(auths, list):
            return u.inv(tid, "bad_value")
        for auth in auths:
            if not isinstance(auth, str) or len(auth) > 80:
                return u.inv(tid, "bad_value")
        rs = d.get("review_status", "draft")
        if not isinstance(rs, str) or rs not in {"draft", "submitted", "accepted", "published"}:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "publication_type": pt, "data_source_count": len(ds), "author_count": len(auths), "review_status": rs}

    def fn_check_prepare_reports_manuscripts(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        dt = u.str_id(d.get("document_type"))
        ta = u.str_id(d.get("target_audience"))
        cd = u.parse_date(d.get("completion_date"))
        sec = u.int_in(d.get("sections"), 1, 50)
        if dt is None or ta is None or cd is None or sec is None:
            missing = []
            if dt is None: missing.append("document_type")
            if ta is None: missing.append("target_audience")
            if cd is None: missing.append("completion_date")
            if sec is None: missing.append("sections")
            return u.need(tid, sorted(missing))
        allowed_docs = {"report", "manuscript", "proposal", "manual"}
        if not isinstance(dt, str) or dt not in allowed_docs:
            return u.inv(tid, "bad_value")
        allowed_aud = {"scientists", "engineers", "managers", "public"}
        if not isinstance(ta, str) or ta not in allowed_aud:
            return u.inv(tid, "bad_value")
        app = d.get("approval_level", "pending")
        if not isinstance(app, str) or app not in {"pending", "reviewed", "approved", "final"}:
            return u.inv(tid, "bad_value")
        ref_val = d.get("references", 0)
        ref_int = u.int_in(ref_val, 0, 200)
        if ref_int is None:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "document_type": dt, "target_audience": ta, "sections": sec, "approval_level": app, "references": ref_int}

    CHECK_FNS = {
        "onet-20205-analyze-historical-climate-precipitation-temperat": fn_check_analyze_historical_climate,
        "onet-20206-prepare-weather-reports-maps-analysis": fn_check_prepare_weather_reports,
        "onet-20209-interpret-data-reports-maps-photographs": fn_check_interpret_data_reports,
        "onet-20211-prepare-scientific-atmospheric-climate-reports": fn_check_prepare_scientific_reports,
        "onet-20214-prepare-reports-manuscripts-proposals-technical": fn_check_prepare_reports_manuscripts
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_article(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        words = u.int_in(d["word_count"], 1, 500000)
        figs = u.int_in(d["figures"], 0, 500)
        refs = u.int_in(d["citations"], 0, 5000)
        passes = u.int_in(d["review_rounds"], 0, 50)
        if any(x is None for x in (words, figs, refs, passes)):
            return u.inv(tid, "bad_input")
        text_pages = -((-words) // 500)
        total_pages = text_pages + figs
        reading = -((-words) // 200)
        cite_hrs = -((-refs) // 20)
        return {
            "task_id": tid,
            "status": "valid",
            "est_pages": total_pages,
            "read_min": reading,
            "review_hrs": total_pages * passes + cite_hrs,
        }

    def fn_check_agency_log(tid, d, u):
        def round_even(num, den):
            q, r = divmod(num, den)
            return q + 1 if 2 * r > den or (2 * r == den and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [f for f in req if d.get(f) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        parsed = u.parse_date(d["test_date"])
        yrs = u.int_in(d["retention_years"], 1, 100)
        tot = u.int_in(d["samples_tested"], 1, 1000000)
        ok = u.int_in(d["samples_passed"], 0, 1000000)
        floor_bps = u.int_in(d["min_pass_bps"], 0, 10000)
        if parsed is None or any(v is None for v in (yrs, tot, ok, floor_bps)) or ok > tot:
            return u.inv(tid, "bad_input")
        yy = parsed.year + yrs
        mm = parsed.month
        dd = parsed.day
        leap = (yy % 400 == 0) or (yy % 4 == 0 and yy % 100 != 0)
        if mm == 2 and dd == 29 and not leap:
            dd = 28
        rate = round_even(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "retain_until": "%04d-%02d-%02d" % (yy, mm, dd),
            "failed_count": tot - ok,
            "pass_bps": rate,
            "compliant": rate >= floor_bps,
        }

    def fn_check_elec(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if b * 2 > q or (b * 2 == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["channels"], 1, 10000)
        cur = u.int_in(d["ma_per_channel"], 1, 100000)
        volts_mv = u.int_in(d["supply_mv"], 100, 1000000)
        cap_mw = u.int_in(d["psu_mw"], 1, 10**12)
        unit_c = u.int_in(d["unit_bom_cents"], 0, 10**9)
        cnt = u.int_in(d["qty"], 1, 10**6)
        lim_c = u.int_in(d["budget_cents"], 0, 10**15)
        if any(x is None for x in (ch, cur, volts_mv, cap_mw, unit_c, cnt, lim_c)):
            return u.inv(tid, "bad_input")
        draw_mw = he(ch * cur * volts_mv, 1000)
        bom_c = unit_c * cnt
        return {
            "task_id": tid,
            "status": "valid",
            "load_mw": draw_mw,
            "headroom_mw": cap_mw - draw_mw,
            "total_bom_cents": bom_c,
            "feasible": draw_mw <= cap_mw and bom_c <= lim_c,
        }

    def fn_check_equip_budget(tid, d, u):
        def bankers(num, den):
            q, r = divmod(num, den)
            return q + 1 if 2 * r > den or (2 * r == den and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [nm for nm in req if d.get(nm) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["equip_cents"], 0, 10**14)
        i = u.int_in(d["install_cents"], 0, 10**14)
        b = u.int_in(d["contingency_bps"], 0, 10000)
        c = u.int_in(d["cap_cents"], 0, 10**14)
        if any(v is None for v in (e, i, b, c)):
            return u.inv(tid, "bad_input")
        base = sum((e, i))
        buf = bankers(base * b, 10000)
        grand = base + buf
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_cents": base,
            "contingency_cents": buf,
            "total_cents": grand,
            "variance_cents": c - grand,
            "within_cap": grand <= c,
        }

    def fn_check_lab_log(tid, d, u):
        def round_he(num, den):
            if num >= 0:
                q, r = divmod(num, den)
                return q + 1 if 2 * r > den or (2 * r == den and (q & 1)) else q
            q, r = divmod(-num, den)
            res = q + 1 if 2 * r > den or (2 * r == den and (q & 1)) else q
            return -res
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["readings"]
        lo = u.int_in(d["min_valid"], -10**9, 10**9)
        hi = u.int_in(d["max_valid"], -10**9, 10**9)
        if lo is None or hi is None or lo > hi or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        kept = []
        dropped = 0
        for item in seq:
            v = u.int_in(item, -10**9, 10**9)
            if v is None:
                return u.inv(tid, "bad_input")
            if lo <= v <= hi:
                kept.append(v)
            else:
                dropped += 1
        avg = round_he(sum(kept), len(kept)) if kept else None
        return {
            "task_id": tid,
            "status": "valid",
            "total_count": len(kept) + dropped,
            "valid_count": len(kept),
            "outlier_count": dropped,
            "valid_mean": avg,
        }

    CHECK_FNS = {
        "onet-20226-write-articles-white-papers-reports": fn_check_article,
        "onet-20394-maintain-records-testing-results-documents": fn_check_agency_log,
        "onet-20495-analyze-electronics-requirements-capacity-cost": fn_check_elec,
        "onet-20500-prepare-budget-cost-estimates-equipment": fn_check_equip_budget,
        "onet-20513-record-laboratory-field-data-numerical": fn_check_lab_log,
    }
    return CHECK_FNS


def _init_b2():

    def c1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = list(d.keys())
        if any(type(k) is not str for k in keys): return u.inv(tid, "bad_input")
        absent = sorted([f for f in REQ_FIELDS[tid] if f not in d])
        if absent: return u.need(tid, absent)
        if set(keys) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        lot = u.int_in(d["lot_size"], 1, 1000000000)
        if lot is None: return u.inv(tid, "bad_input")
        smp = u.int_in(d["sample_size"], 1, lot)
        if smp is None: return u.inv(tid, "bad_input")
        dfc = u.int_in(d["defects"], 0, smp)
        if dfc is None: return u.inv(tid, "bad_input")
        stg = u.str_id(d["stage"]); pid = u.str_id(d["product_id"])
        if pid is None or stg is None or stg not in ("in_process", "final", "pre_release"): return u.inv(tid, "bad_input")
        dr = u.div_he(dfc * 10000, smp)
        pr = u.div_he((smp - dfc) * 10000, smp)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": pr, "defect_rate_bps": dr, "accepted": pr >= 9800}

    def c2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = list(d.keys())
        if any(type(k) is not str for k in keys): return u.inv(tid, "bad_input")
        absent = sorted([f for f in REQ_FIELDS[tid] if f not in d])
        if absent: return u.need(tid, absent)
        if set(keys) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        mat = u.int_in(d["material_cents"], 0, 1000000000000)
        oh = u.int_in(d["overhead_bps"], 0, 10000)
        hrs = u.int_in(d["labor_hours"], 0, 1000000)
        rate = u.int_in(d["labor_rate_cents"], 0, 10000000)
        if mat is None or oh is None or hrs is None or rate is None: return u.inv(tid, "bad_input")
        lab = hrs * rate
        sub = mat + lab
        ohc = u.div_he(sub * oh, 10000)
        return {"task_id": tid, "status": "valid", "labor_cents": lab, "material_cents": mat, "overhead_cents": ohc, "total_cents": sub + ohc}

    def c3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = list(d.keys())
        if any(type(k) is not str for k in keys): return u.inv(tid, "bad_input")
        absent = sorted([f for f in REQ_FIELDS[tid] if f not in d])
        if absent: return u.need(tid, absent)
        if set(keys) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        ap = d["approved"]
        ml = u.int_in(d["mod_level"], 0, 10)
        sc = u.str_id(d["spec_code"])
        cid = u.str_id(d["component_id"])
        if type(ap) is not bool or ml is None or sc is None or cid is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "mod_level": ml, "approved": ap, "spec_ok": sc.startswith("E") and len(sc) >= 3}

    def c4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = list(d.keys())
        if any(type(k) is not str for k in keys): return u.inv(tid, "bad_input")
        absent = sorted([f for f in REQ_FIELDS[tid] if f not in d])
        if absent: return u.need(tid, absent)
        if set(keys) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        risk = u.int_in(d["risk_bps"], 0, 5000)
        base = u.int_in(d["base_cents"], 0, 1000000000000)
        bid = u.str_id(d["bid_id"])
        pid = u.str_id(d["project_id"])
        if risk is None or base is None or bid is None or pid is None: return u.inv(tid, "bad_input")
        rc = u.div_he(base * risk, 10000)
        return {"task_id": tid, "status": "valid", "base_cents": base, "risk_cents": rc, "bid_cents": base + rc, "bid_valid": risk <= 2500}

    def c5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = list(d.keys())
        if any(type(k) is not str for k in keys): return u.inv(tid, "bad_input")
        absent = sorted([f for f in REQ_FIELDS[tid] if f not in d])
        if absent: return u.need(tid, absent)
        if set(keys) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        ps = d["passed"]
        cm = u.int_in(d["current_ma"], 0, 100000)
        vm = u.int_in(d["voltage_mv"], 0, 100000)
        tidv = u.str_id(d["test_id"])
        if type(ps) is not bool or cm is None or vm is None or tidv is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "voltage_mv": vm, "current_ma": cm, "power_mw": u.div_he(vm * cm, 1000), "passed": ps}

    CHECK_FNS = {
        "onet-20516-test-selected-products-specified-stages": c1,
        "onet-20729-estimate-labor-material-construction-costs": c2,
        "onet-20736-specify-components-direct-modification-products": c3,
        "onet-20738-estimate-costs-submit-bids-engineering": c4,
        "onet-20743-prepare-written-documentation-electromechanical-t": c5,
    }
    return CHECK_FNS


def _init_b3():
    import datetime

    import decimal

    import json

    import math

    import re

    from typing import Any, Dict, List, Optional, Tuple, Union


    def fn_check_conduct_energy_audits(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        required = ("audit_date", "energy_use_kwh", "cost_reduction_pct")
        absent = [r for r in required if r not in d]
        if absent:
            return u.need(tid, absent)
        for key in d:
            if key not in {"audit_date", "energy_use_kwh", "cost_reduction_pct", "auditor_id", "facility_type"}:
                return u.inv(tid, "bad_value")
        dt = u.parse_date(d["audit_date"])
        if dt is None:
            return u.inv(tid, "bad_date")
        eu = u.int_in(d["energy_use_kwh"], 0, 1000000)
        if eu is None:
            return u.inv(tid, "bad_range")
        cr = u.int_in(d["cost_reduction_pct"], 0, 100)
        if cr is None:
            return u.inv(tid, "bad_range")
        aid = d.get("auditor_id")
        if aid is not None:
            if u.str_id(aid, 50) is None:
                return u.inv(tid, "bad_value")
        ft = d.get("facility_type")
        if ft is not None:
            if u.str_id(ft, 30) is None:
                return u.inv(tid, "bad_value")
        ps = u.div_he(eu * cr, 100)
        return {"task_id": tid, "status": "valid", "audit_date": str(dt), "energy_use_kwh": eu, "cost_reduction_pct": cr, "projected_savings_kwh": ps}

    def fn_check_verify_energy_bills(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        needed = ("bill_date", "meter_reading", "billed_amount_cents")
        not_present = [n for n in needed if n not in d]
        if not_present:
            return u.need(tid, not_present)
        allowed = {"bill_date", "meter_reading", "billed_amount_cents", "verified_by", "utility_type"}
        for field in d:
            if field not in allowed:
                return u.inv(tid, "bad_value")
        bd = u.parse_date(d["bill_date"])
        if bd is None:
            return u.inv(tid, "bad_date")
        mr = u.int_in(d["meter_reading"], 0, 999999999)
        if mr is None:
            return u.inv(tid, "bad_range")
        ba = u.int_in(d["billed_amount_cents"], 0, 100000000)
        if ba is None:
            return u.inv(tid, "bad_range")
        vb = d.get("verified_by")
        if vb is not None:
            if u.str_id(vb, 50) is None:
                return u.inv(tid, "bad_value")
        ut = d.get("utility_type")
        if ut is not None:
            if u.str_id(ut, 20) is None:
                return u.inv(tid, "bad_value")
        vs = "verified" if ba % 100 == 0 else "needs_review"
        return {"task_id": tid, "status": "valid", "bill_date": str(bd), "meter_reading": mr, "billed_amount_cents": ba, "verification_status": vs}

    def fn_check_collect_data_analyses(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        required_fields = ("observation_date", "submeter_id", "measured_value")
        missing_fields = [rf for rf in required_fields if rf not in d]
        if missing_fields:
            return u.need(tid, missing_fields)
        permissible = {"observation_date", "submeter_id", "measured_value", "collector_id", "data_type"}
        for key in d:
            if key not in permissible:
                return u.inv(tid, "bad_value")
        od = u.parse_date(d["observation_date"])
        if od is None:
            return u.inv(tid, "bad_date")
        si = u.str_id(d["submeter_id"], 40)
        if si is None:
            return u.inv(tid, "bad_value")
        mv = u.int_in(d["measured_value"], -10000, 1000000)
        if mv is None:
            return u.inv(tid, "bad_range")
        cid = d.get("collector_id")
        if cid is not None:
            if u.str_id(cid, 50) is None:
                return u.inv(tid, "bad_value")
        dt = d.get("data_type")
        if dt is not None:
            if u.str_id(dt, 25) is None:
                return u.inv(tid, "bad_value")
        ip = mv >= 0
        return {"task_id": tid, "status": "valid", "observation_date": str(od), "submeter_id": si, "measured_value": mv, "is_positive": ip}

    def fn_check_review_plans_specs(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        mandatory = ("plan_id", "efficiency_score", "review_date")
        lacking = [m for m in mandatory if m not in d]
        if lacking:
            return u.need(tid, lacking)
        acceptable = {"plan_id", "efficiency_score", "review_date", "reviewer_id", "plan_type"}
        for k in d:
            if k not in acceptable:
                return u.inv(tid, "bad_value")
        pid = u.str_id(d["plan_id"], 60)
        if pid is None:
            return u.inv(tid, "bad_value")
        es = u.int_in(d["efficiency_score"], 1, 100)
        if es is None:
            return u.inv(tid, "bad_range")
        rd = u.parse_date(d["review_date"])
        if rd is None:
            return u.inv(tid, "bad_date")
        rid = d.get("reviewer_id")
        if rid is not None:
            if u.str_id(rid, 50) is None:
                return u.inv(tid, "bad_value")
        pt = d.get("plan_type")
        if pt is not None:
            if u.str_id(pt, 30) is None:
                return u.inv(tid, "bad_value")
        ec = "high" if es >= 80 else "medium" if es >= 50 else "low"
        return {"task_id": tid, "status": "valid", "plan_id": pid, "efficiency_score": es, "review_date": str(rd), "efficiency_category": ec}

    def fn_check_prepare_energy_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        essential = ("report_id", "project_date", "total_savings_cents")
        absent_essential = [e for e in essential if e not in d]
        if absent_essential:
            return u.need(tid, absent_essential)
        allowed_keys = {"report_id", "project_date", "total_savings_cents", "author_id", "report_type"}
        for key in d:
            if key not in allowed_keys:
                return u.inv(tid, "bad_value")
        rid = u.str_id(d["report_id"], 70)
        if rid is None:
            return u.inv(tid, "bad_value")
        pd = u.parse_date(d["project_date"])
        if pd is None:
            return u.inv(tid, "bad_date")
        ts = u.int_in(d["total_savings_cents"], 0, 1000000000)
        if ts is None:
            return u.inv(tid, "bad_range")
        aid = d.get("author_id")
        if aid is not None:
            if u.str_id(aid, 50) is None:
                return u.inv(tid, "bad_value")
        rt = d.get("report_type")
        if rt is not None:
            if u.str_id(rt, 40) is None:
                return u.inv(tid, "bad_value")
        sd = u.div_he(ts, 100)
        return {"task_id": tid, "status": "valid", "report_id": rid, "project_date": str(pd), "total_savings_cents": ts, "savings_dollars": sd}

    CHECK_FNS = {
        "onet-20855-conduct-energy-audits-evaluate-energy": fn_check_conduct_energy_audits,
        "onet-20858-verify-energy-bills-meter-readings": fn_check_verify_energy_bills,
        "onet-20859-collect-data-energy-conservation-analyses": fn_check_collect_data_analyses,
        "onet-20860-review-architectural-mechanical-electrical-plans": fn_check_review_plans_specs,
        "onet-20861-prepare-energy-project-reports-documentation": fn_check_prepare_energy_reports
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Analyze historical climate information": "onet-20205-analyze-historical-climate-precipitation-temperat",
  "Prepare weather reports or maps for analysis, distribution, or use in weather broadcasts, using computer graphics": "onet-20206-prepare-weather-reports-maps-analysis",
  "Interpret data, reports, maps, photographs, or charts to predict long- or short-range weather conditions": "onet-20209-interpret-data-reports-maps-photographs",
  "Prepare scientific atmospheric or climate reports, articles, or texts": "onet-20211-prepare-scientific-atmospheric-climate-reports",
  "Prepare reports, manuscripts, proposals, and technical manuals for use by other scientists and requestors": "onet-20214-prepare-reports-manuscripts-proposals-technical",
  "Write articles, white papers, or reports to share research findings and educate others": "onet-20226-write-articles-white-papers-reports",
  "Maintain records of testing results or other documents as required by state or other governing agencies": "onet-20394-maintain-records-testing-results-documents",
  "Analyze electronics system requirements, capacity, cost, or customer needs to determine project feasibility": "onet-20495-analyze-electronics-requirements-capacity-cost",
  "Prepare budget or cost estimates for equipment, construction, or installation projects or control expenditures": "onet-20500-prepare-budget-cost-estimates-equipment",
  "Record laboratory or field data": "onet-20513-record-laboratory-field-data-numerical",
  "Test selected products at specified stages in the production process": "onet-20516-test-selected-products-specified-stages",
  "Estimate labor, material, or construction costs for budget preparation purposes": "onet-20729-estimate-labor-material-construction-costs",
  "Specify system components or direct modification of products to ensure conformance with engineering design": "onet-20736-specify-components-direct-modification-products",
  "Estimate costs or submit bids for engineering, construction, or extraction projects": "onet-20738-estimate-costs-submit-bids-engineering",
  "Prepare written documentation of electromechanical test results": "onet-20743-prepare-written-documentation-electromechanical-t",
  "Conduct energy audits to evaluate energy use and to identify conservation and cost reduction measures": "onet-20855-conduct-energy-audits-evaluate-energy",
  "Verify energy bills and meter readings": "onet-20858-verify-energy-bills-meter-readings",
  "Collect data for energy conservation analyses, using jobsite observation, field inspections, or sub-metering": "onet-20859-collect-data-energy-conservation-analyses",
  "Review architectural, mechanical, or electrical plans or specifications to evaluate energy efficiency": "onet-20860-review-architectural-mechanical-electrical-plans",
  "Prepare energy-related project reports or related documentation": "onet-20861-prepare-energy-project-reports-documentation"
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
