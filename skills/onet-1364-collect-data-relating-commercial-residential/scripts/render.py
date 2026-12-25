#!/usr/bin/env python3
"""Deterministic renderer for onet-1364-collect-data-relating-commercial-residential."""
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
  "onet-1364-collect-data-relating-commercial-residential": "onet-1364-collect-data-relating-commercial-residential",
  "onet-1365-conduct-field-surveys-study-maps": "onet-1365-conduct-field-surveys-study-maps",
  "onet-1366-prepare-review-update-environmental-investigation": "onet-1366-prepare-review-update-environmental-investigation",
  "onet-1370-monitor-progress-environmental-improvement-program": "onet-1370-monitor-progress-environmental-improvement-program",
  "onet-1373-develop-proposed-project-objectives-targets": "onet-1373-develop-proposed-project-objectives-targets",
  "onet-1383-prepare-hazardous-waste-manifests-land": "onet-1383-prepare-hazardous-waste-manifests-land",
  "onet-1387-develop-implement-manage-plans-programs": "onet-1387-develop-implement-manage-plans-programs",
  "onet-1392-develop-manufacturing-methods-labor-utilization": "onet-1392-develop-manufacturing-methods-labor-utilization",
  "onet-1399-review-production-schedules-engineering-specificat": "onet-1399-review-production-schedules-engineering-specificat",
  "onet-1408-complete-production-reports-purchase-orders": "onet-1408-complete-production-reports-purchase-orders",
  "onet-1409-schedule-deliveries-production-forecasts-material": "onet-1409-schedule-deliveries-production-forecasts-material",
  "onet-1413-research-analyze-customer-design-proposals": "onet-1413-research-analyze-customer-design-proposals",
  "onet-1427-establish-coordinate-maintenance-safety-service": "onet-1427-establish-coordinate-maintenance-safety-service",
  "onet-1461-calculate-dimensions-square-footage-profile": "onet-1461-calculate-dimensions-square-footage-profile",
  "onet-1463-analyze-proposed-site-factors-design": "onet-1463-analyze-proposed-site-factors-design",
  "onet-1465-prepare-reports-document-project-data": "onet-1465-prepare-reports-document-project-data",
  "onet-1469-develop-plans-estimate-costs-installation": "onet-1469-develop-plans-estimate-costs-installation",
  "onet-147-compute-load-grade-requirements-water": "onet-147-compute-load-grade-requirements-water",
  "onet-1474-prepare-parts-sketches-write-orders": "onet-1474-prepare-parts-sketches-write-orders",
  "onet-1477-review-project-instructions-specifications-identif": "onet-1477-review-project-instructions-specifications-identif"
}
REQ_FIELDS = {
  "onet-1364-collect-data-relating-commercial-residential": [
    "data_type",
    "year",
    "population"
  ],
  "onet-1365-conduct-field-surveys-study-maps": [
    "survey_date",
    "problem_count",
    "resolution_rate"
  ],
  "onet-1366-prepare-review-update-environmental-investigation": [
    "report_id",
    "assessment_date",
    "score"
  ],
  "onet-1370-monitor-progress-environmental-improvement-program": [
    "program_id",
    "start_date",
    "completion_pct"
  ],
  "onet-1373-develop-proposed-project-objectives-targets": [
    "project_code",
    "quarter",
    "target_met"
  ],
  "onet-1383-prepare-hazardous-waste-manifests-land": [
    "waste_code",
    "quantity_kg",
    "disposal_date"
  ],
  "onet-1387-develop-implement-manage-plans-programs": [
    "resource_type",
    "area_hectares",
    "plan_years"
  ],
  "onet-1392-develop-manufacturing-methods-labor-utilization": [
    "operation_time",
    "units_produced",
    "workers"
  ],
  "onet-1399-review-production-schedules-engineering-specificat": [
    "schedule_days",
    "order_quantity",
    "spec_tolerance"
  ],
  "onet-1408-complete-production-reports-purchase-orders": [
    "material_cost",
    "tool_count",
    "equipment_hours"
  ],
  "onet-1409-schedule-deliveries-production-forecasts-material": [
    "forecasts",
    "storage_capacity",
    "handling_rate"
  ],
  "onet-1413-research-analyze-customer-design-proposals": [
    "proposals",
    "specifications"
  ],
  "onet-1427-establish-coordinate-maintenance-safety-service": [
    "procedures",
    "schedule"
  ],
  "onet-1461-calculate-dimensions-square-footage-profile": [
    "dimensions",
    "material_cost"
  ],
  "onet-1463-analyze-proposed-site-factors-design": [
    "site_factors",
    "designs"
  ],
  "onet-1465-prepare-reports-document-project-data": [
    "title",
    "author",
    "date",
    "hours",
    "pages",
    "tables",
    "figures"
  ],
  "onet-1469-develop-plans-estimate-costs-installation": [
    "area_m2",
    "unit_cost_cents",
    "labor_hours",
    "labor_rate_cents",
    "overhead_bps"
  ],
  "onet-147-compute-load-grade-requirements-water": [
    "area_ha",
    "rain_mm_hr",
    "runoff_bps",
    "len_m",
    "grade_bps"
  ],
  "onet-1474-prepare-parts-sketches-write-orders": [
    "part_id",
    "qty",
    "unit_price_cents",
    "setup_cents",
    "lead_days",
    "rush_bps"
  ],
  "onet-1477-review-project-instructions-specifications-identif": [
    "spec_id",
    "revision",
    "pages",
    "open_items",
    "review_min_per_page",
    "risk_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-1364-collect-data-relating-commercial-residential": [
    "commercial_units",
    "data_type",
    "population",
    "year"
  ],
  "onet-1365-conduct-field-surveys-study-maps": [
    "map_references",
    "problem_count",
    "resolution_rate",
    "survey_date"
  ],
  "onet-1366-prepare-review-update-environmental-investigation": [
    "assessment_date",
    "recommendations",
    "report_id",
    "score"
  ],
  "onet-1370-monitor-progress-environmental-improvement-program": [
    "budget_used",
    "completion_pct",
    "program_id",
    "start_date"
  ],
  "onet-1373-develop-proposed-project-objectives-targets": [
    "milestones",
    "project_code",
    "quarter",
    "target_met"
  ],
  "onet-1383-prepare-hazardous-waste-manifests-land": [
    "disposal_date",
    "generator_id",
    "quantity_kg",
    "transporter_id",
    "waste_code"
  ],
  "onet-1387-develop-implement-manage-plans-programs": [
    "area_hectares",
    "budget_cents",
    "conservation_goal",
    "plan_years",
    "resource_type"
  ],
  "onet-1392-develop-manufacturing-methods-labor-utilization": [
    "efficiency_target",
    "operation_time",
    "setup_minutes",
    "units_produced",
    "workers"
  ],
  "onet-1399-review-production-schedules-engineering-specificat": [
    "order_quantity",
    "priority_level",
    "quality_check",
    "schedule_days",
    "spec_tolerance"
  ],
  "onet-1408-complete-production-reports-purchase-orders": [
    "equipment_hours",
    "material_cost",
    "purchase_order_id",
    "report_date",
    "tool_count"
  ],
  "onet-1409-schedule-deliveries-production-forecasts-material": [
    "delivery_dates",
    "forecasts",
    "handling_rate",
    "storage_capacity",
    "substitutions"
  ],
  "onet-1413-research-analyze-customer-design-proposals": [
    "analysis_date",
    "manuals",
    "proposals",
    "specifications"
  ],
  "onet-1427-establish-coordinate-maintenance-safety-service": [
    "maintenance_cost",
    "procedures",
    "safety_level",
    "schedule"
  ],
  "onet-1461-calculate-dimensions-square-footage-profile": [
    "dimensions",
    "material_cost",
    "profile",
    "quantity",
    "waste_factor"
  ],
  "onet-1463-analyze-proposed-site-factors-design": [
    "analysis_notes",
    "designs",
    "maps",
    "site_factors"
  ],
  "onet-1465-prepare-reports-document-project-data": [
    "author",
    "date",
    "figures",
    "hours",
    "pages",
    "tables",
    "title"
  ],
  "onet-1469-develop-plans-estimate-costs-installation": [
    "area_m2",
    "labor_hours",
    "labor_rate_cents",
    "overhead_bps",
    "unit_cost_cents"
  ],
  "onet-147-compute-load-grade-requirements-water": [
    "area_ha",
    "grade_bps",
    "len_m",
    "rain_mm_hr",
    "runoff_bps"
  ],
  "onet-1474-prepare-parts-sketches-write-orders": [
    "lead_days",
    "part_id",
    "qty",
    "rush_bps",
    "setup_cents",
    "unit_price_cents"
  ],
  "onet-1477-review-project-instructions-specifications-identif": [
    "open_items",
    "pages",
    "review_min_per_page",
    "revision",
    "risk_bps",
    "spec_id"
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

    from typing import Any, Dict, List, Tuple, Optional


    def render_collect_data(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        dt = u.str_id(d.get("data_type"))
        yr = u.int_in(d.get("year"), 2000, 2100)
        pop = u.int_in(d.get("population"), 0, 10000000)
        if dt is None or yr is None or pop is None:
            return u.inv(tid, "bad_range")
        if "commercial_units" in d and d["commercial_units"] is not None:
            comm = u.int_in(d["commercial_units"], 0, 10000)
            if comm is None:
                return u.inv(tid, "bad_range")
        else:
            comm = None
        density = u.div_he(pop * 100, yr - 1999) if yr > 2000 else 0
        return {"task_id": tid, "status": "valid", "data_type": dt, "year": yr, "population": pop,
                "density_index": density, "commercial_units": comm}

    def render_field_surveys(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        sd = u.parse_date(d.get("survey_date"))
        pc = u.int_in(d.get("problem_count"), 1, 500)
        rr = u.int_in(d.get("resolution_rate"), 0, 10000)
        if sd is None or pc is None or rr is None:
            return u.inv(tid, "bad_range")
        if "map_references" in d and d["map_references"] is not None:
            mr = u.str_id(d["map_references"])
            if mr is None:
                return u.inv(tid, "bad_range")
        else:
            mr = None
        eff = u.div_he(rr * 100, pc) if pc > 0 else 0
        return {"task_id": tid, "status": "valid", "survey_date": sd.isoformat(), "problem_count": pc,
                "resolution_rate": rr, "efficiency": eff, "map_references": mr}

    def render_env_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        rid = u.str_id(d.get("report_id"))
        ad = u.parse_date(d.get("assessment_date"))
        sc = u.int_in(d.get("score"), 0, 1000)
        if rid is None or ad is None or sc is None:
            return u.inv(tid, "bad_range")
        if "recommendations" in d and d["recommendations"] is not None:
            rec = u.str_id(d["recommendations"])
            if rec is None:
                return u.inv(tid, "bad_range")
        else:
            rec = None
        grade = "pass" if sc >= 700 else "fail" if sc <= 300 else "review"
        return {"task_id": tid, "status": "valid", "report_id": rid, "assessment_date": ad.isoformat(),
                "score": sc, "grade": grade, "recommendations": rec}

    def render_monitor_progress(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        pid = u.str_id(d.get("program_id"))
        sd = u.parse_date(d.get("start_date"))
        cp = u.int_in(d.get("completion_pct"), 0, 10000)
        if pid is None or sd is None or cp is None:
            return u.inv(tid, "bad_range")
        if "budget_used" in d and d["budget_used"] is not None:
            bu = u.int_in(d["budget_used"], 0, 1000000)
            if bu is None:
                return u.inv(tid, "bad_range")
        else:
            bu = None
        ref_day = datetime.date(2026, 12, 31)
        if sd >= ref_day:
            pace = 0
        else:
            delta = (ref_day - sd).days
            pace = u.div_he(cp * 100, delta) if delta > 0 else 0
        return {"task_id": tid, "status": "valid", "program_id": pid, "start_date": sd.isoformat(),
                "completion_pct": cp, "daily_pace": pace, "budget_used": bu}

    def render_project_objectives(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        pc = u.str_id(d.get("project_code"))
        qr = u.str_id(d.get("quarter"))
        tm = u.int_in(d.get("target_met"), 0, 100)
        if pc is None or qr is None or tm is None:
            return u.inv(tid, "bad_range")
        if "milestones" in d and d["milestones"] is not None:
            ms = u.str_id(d["milestones"])
            if ms is None:
                return u.inv(tid, "bad_range")
        else:
            ms = None
        perf = "exceeded" if tm >= 90 else "met" if tm >= 70 else "below"
        return {"task_id": tid, "status": "valid", "project_code": pc, "quarter": qr, "target_met": tm,
                "performance": perf, "milestones": ms}

    RENDER_FNS = {
        "onet-1364-collect-data-relating-commercial-residential": render_collect_data,
        "onet-1365-conduct-field-surveys-study-maps": render_field_surveys,
        "onet-1366-prepare-review-update-environmental-investigation": render_env_reports,
        "onet-1370-monitor-progress-environmental-improvement-program": render_monitor_progress,
        "onet-1373-develop-proposed-project-objectives-targets": render_project_objectives
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_hazardous_waste(tid, d, u):
        waste_code = u.str_id(d.get("waste_code"), 12)
        quantity = u.int_in(d.get("quantity_kg"), 1, 1000000)
        disposal_date = u.parse_date(d.get("disposal_date"))
        if waste_code is None:
            return u.inv(tid, "bad_value")
        if quantity is None:
            return u.inv(tid, "bad_range")
        if disposal_date is None:
            return u.inv(tid, "bad_date")
        raw_t = d.get("transporter_id")
        if raw_t is None or raw_t == "":
            transporter = ""
        else:
            transporter = u.str_id(raw_t, 20)
            if transporter is None:
                return u.inv(tid, "bad_value")
        raw_g = d.get("generator_id")
        if raw_g is None or raw_g == "":
            generator = ""
        else:
            generator = u.str_id(raw_g, 20)
            if generator is None:
                return u.inv(tid, "bad_value")
        total = quantity * 100
        return {"task_id": tid, "status": "valid", "manifest_id": f"MW-{waste_code}-{quantity}", "total_cents": total, "transporter": transporter, "generator": generator}

    def fn_render_natural_resources(tid, d, u):
        resource = u.str_id(d.get("resource_type"), 30)
        area = u.int_in(d.get("area_hectares"), 1, 1000000)
        years = u.int_in(d.get("plan_years"), 1, 50)
        if resource is None:
            return u.inv(tid, "bad_value")
        if area is None:
            return u.inv(tid, "bad_range")
        if years is None:
            return u.inv(tid, "bad_range")
        budget = u.int_in(d.get("budget_cents", 0), 0, 10**9)
        if budget is None:
            return u.inv(tid, "bad_value")
        raw_g = d.get("conservation_goal")
        if raw_g is None or raw_g == "":
            goal = ""
        else:
            goal = u.str_id(raw_g, 40)
            if goal is None:
                return u.inv(tid, "bad_value")
        annual = u.div_he(area * 100, years)
        return {"task_id": tid, "status": "valid", "plan_key": f"NR-{resource[:8]}", "annual_hectares": annual, "budget_cents": budget, "goal": goal}

    def fn_render_manufacturing_standards(tid, d, u):
        op_time = u.int_in(d.get("operation_time"), 1, 1440)
        units = u.int_in(d.get("units_produced"), 1, 100000)
        workers = u.int_in(d.get("workers"), 1, 100)
        if op_time is None:
            return u.inv(tid, "bad_range")
        if units is None:
            return u.inv(tid, "bad_range")
        if workers is None:
            return u.inv(tid, "bad_range")
        setup = u.int_in(d.get("setup_minutes", 0), 0, 480)
        if setup is None:
            return u.inv(tid, "bad_value")
        target = u.int_in(d.get("efficiency_target", 100), 50, 200)
        if target is None:
            return u.inv(tid, "bad_value")
        rate = u.div_he(units * 1000, op_time)
        per_worker = u.div_he(units, workers)
        return {"task_id": tid, "status": "valid", "standard_id": f"MS-{op_time}-{units}", "rate_per_minute": rate, "units_per_worker": per_worker, "setup_minutes": setup, "target_percent": target}

    def fn_render_production_review(tid, d, u):
        days = u.int_in(d.get("schedule_days"), 1, 365)
        order_qty = u.int_in(d.get("order_quantity"), 1, 1000000)
        tolerance = u.int_in(d.get("spec_tolerance"), 0, 1000)
        if days is None:
            return u.inv(tid, "bad_range")
        if order_qty is None:
            return u.inv(tid, "bad_range")
        if tolerance is None:
            return u.inv(tid, "bad_range")
        priority = u.int_in(d.get("priority_level", 1), 1, 5)
        if priority is None:
            return u.inv(tid, "bad_value")
        raw_q = d.get("quality_check")
        if raw_q is None or raw_q == "":
            quality = ""
        else:
            quality = u.str_id(raw_q, 10)
            if quality is None:
                return u.inv(tid, "bad_value")
        daily = u.div_he(order_qty, days)
        max_var = u.div_he(order_qty * tolerance, 10000)
        return {"task_id": tid, "status": "valid", "review_code": f"PR-{days}-{order_qty}", "daily_output": daily, "max_variance": max_var, "priority": priority, "quality_check": quality}

    def fn_render_production_reports(tid, d, u):
        cost = u.int_in(d.get("material_cost"), 0, 10**8)
        tools = u.int_in(d.get("tool_count"), 0, 1000)
        hours = u.int_in(d.get("equipment_hours"), 0, 10000)
        if cost is None:
            return u.inv(tid, "bad_range")
        if tools is None:
            return u.inv(tid, "bad_range")
        if hours is None:
            return u.inv(tid, "bad_range")
        raw_p = d.get("purchase_order_id")
        if raw_p is None or raw_p == "":
            po = ""
        else:
            po = u.str_id(raw_p, 15)
            if po is None:
                return u.inv(tid, "bad_value")
        raw_d = d.get("report_date")
        if raw_d is None or raw_d == "":
            report_date = None
        else:
            report_date = u.parse_date(raw_d)
            if report_date is None:
                return u.inv(tid, "bad_date")
        hour_cost = u.div_he(cost, max(1, hours))
        total_items = tools + (1 if hours > 0 else 0)
        return {"task_id": tid, "status": "valid", "report_id": f"RP-{cost//1000}", "cost_per_hour": hour_cost, "total_items": total_items, "purchase_order": po, "report_date": report_date.isoformat() if report_date else ""}

    RENDER_FNS = {
        "onet-1383-prepare-hazardous-waste-manifests-land": fn_render_hazardous_waste,
        "onet-1387-develop-implement-manage-plans-programs": fn_render_natural_resources,
        "onet-1392-develop-manufacturing-methods-labor-utilization": fn_render_manufacturing_standards,
        "onet-1399-review-production-schedules-engineering-specificat": fn_render_production_review,
        "onet-1408-complete-production-reports-purchase-orders": fn_render_production_reports
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_1409(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        forecasts = d.get("forecasts")
        if not isinstance(forecasts, list) or len(forecasts) == 0:
            return u.inv(tid, "bad_value")
        for f in forecasts:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_value")
            if "product" not in f or "quantity" not in f or "date" not in f:
                return u.inv(tid, "bad_value")
            if not isinstance(f["product"], str) or len(f["product"]) == 0:
                return u.inv(tid, "bad_value")
            q = u.int_in(f["quantity"], 1, 1000000)
            if q is None:
                return u.inv(tid, "bad_range")
            dt = u.parse_date(f["date"])
            if dt is None:
                return u.inv(tid, "bad_date")
        sc = u.int_in(d.get("storage_capacity"), 100, 1000000)
        if sc is None:
            return u.inv(tid, "bad_range")
        hr = u.int_in(d.get("handling_rate"), 10, 10000)
        if hr is None:
            return u.inv(tid, "bad_range")
        subs = d.get("substitutions", [])
        if not isinstance(subs, list):
            return u.inv(tid, "bad_value")
        for s in subs:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_value")
            if "original" not in s or "replacement" not in s:
                return u.inv(tid, "bad_value")
        total_qty = sum(u.int_in(f["quantity"], 1, 1000000) for f in forecasts)
        days_needed = u.div_he(total_qty, hr)
        return {"task_id": tid, "status": "valid", "delivery_days": days_needed, "storage_used": total_qty}

    def fn_render_1413(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        proposals = d.get("proposals")
        if not isinstance(proposals, list) or len(proposals) == 0:
            return u.inv(tid, "bad_value")
        for p in proposals:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_value")
            if "id" not in p or "pages" not in p:
                return u.inv(tid, "bad_value")
            pid = u.str_id(p["id"])
            if pid is None:
                return u.inv(tid, "bad_value")
            pages = u.int_in(p["pages"], 1, 1000)
            if pages is None:
                return u.inv(tid, "bad_range")
        specs = d.get("specifications")
        if not isinstance(specs, list):
            return u.inv(tid, "bad_value")
        for s in specs:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_value")
            if "section" not in s or "requirements" not in s:
                return u.inv(tid, "bad_value")
        total_pages = sum(u.int_in(p["pages"], 1, 1000) for p in proposals)
        return {"task_id": tid, "status": "valid", "total_pages": total_pages, "proposal_count": len(proposals)}

    def fn_render_1427(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        procedures = d.get("procedures")
        if not isinstance(procedures, list) or len(procedures) == 0:
            return u.inv(tid, "bad_value")
        for proc in procedures:
            if not isinstance(proc, dict):
                return u.inv(tid, "bad_value")
            if "code" not in proc or "frequency" not in proc:
                return u.inv(tid, "bad_value")
            if not isinstance(proc["code"], str) or len(proc["code"]) == 0:
                return u.inv(tid, "bad_value")
            freq = u.int_in(proc["frequency"], 1, 365)
            if freq is None:
                return u.inv(tid, "bad_range")
        schedule = d.get("schedule")
        if not isinstance(schedule, list):
            return u.inv(tid, "bad_value")
        for sched in schedule:
            if not isinstance(sched, dict):
                return u.inv(tid, "bad_value")
            if "date" not in sched or "procedure" not in sched:
                return u.inv(tid, "bad_value")
            dt = u.parse_date(sched["date"])
            if dt is None:
                return u.inv(tid, "bad_date")
        total_freq = sum(u.int_in(p["frequency"], 1, 365) for p in procedures)
        return {"task_id": tid, "status": "valid", "total_frequency": total_freq, "procedure_count": len(procedures)}

    def fn_render_1461(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        dimensions = d.get("dimensions")
        if not isinstance(dimensions, list) or len(dimensions) == 0:
            return u.inv(tid, "bad_value")
        for dim in dimensions:
            if not isinstance(dim, dict):
                return u.inv(tid, "bad_value")
            if "length" not in dim or "width" not in dim:
                return u.inv(tid, "bad_value")
            l = u.int_in(dim["length"], 1, 10000)
            w = u.int_in(dim["width"], 1, 10000)
            if l is None or w is None:
                return u.inv(tid, "bad_range")
        material_cost = u.int_in(d.get("material_cost"), 1, 1000000)
        if material_cost is None:
            return u.inv(tid, "bad_range")
        total_area = sum(u.int_in(d["length"], 1, 10000) * u.int_in(d["width"], 1, 10000) for d in dimensions)
        total_cost = u.div_he(total_area * material_cost, 100)
        return {"task_id": tid, "status": "valid", "total_area": total_area, "total_cost": total_cost}

    def fn_render_1463(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        site_factors = d.get("site_factors")
        if not isinstance(site_factors, list) or len(site_factors) == 0:
            return u.inv(tid, "bad_value")
        for sf in site_factors:
            if not isinstance(sf, dict):
                return u.inv(tid, "bad_value")
            if "factor" not in sf or "score" not in sf:
                return u.inv(tid, "bad_value")
            if not isinstance(sf["factor"], str) or len(sf["factor"]) == 0:
                return u.inv(tid, "bad_value")
            score = u.int_in(sf["score"], 1, 100)
            if score is None:
                return u.inv(tid, "bad_range")
        designs = d.get("designs")
        if not isinstance(designs, list):
            return u.inv(tid, "bad_value")
        for des in designs:
            if not isinstance(des, dict):
                return u.inv(tid, "bad_value")
            if "type" not in des or "complexity" not in des:
                return u.inv(tid, "bad_value")
        total_score = sum(u.int_in(sf["score"], 1, 100) for sf in site_factors)
        avg_score = u.div_he(total_score, len(site_factors))
        return {"task_id": tid, "status": "valid", "total_score": total_score, "average_score": avg_score}

    RENDER_FNS = {
        "onet-1409-schedule-deliveries-production-forecasts-material": fn_render_1409,
        "onet-1413-research-analyze-customer-design-proposals": fn_render_1413,
        "onet-1427-establish-coordinate-maintenance-safety-service": fn_render_1427,
        "onet-1461-calculate-dimensions-square-footage-profile": fn_render_1461,
        "onet-1463-analyze-proposed-site-factors-design": fn_render_1463
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_reports(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        t = u.str_id(d["title"]); a = u.str_id(d["author"]); dt = u.parse_date(d["date"])
        h = u.int_in(d["hours"], 0, 10000); p = u.int_in(d["pages"], 0, 100000)
        tb = u.int_in(d["tables"], 0, 10000); fg = u.int_in(d["figures"], 0, 10000)
        if None in (t, a, dt, h, p, tb, fg): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "units": p + 2 * tb + 3 * fg, "effort_min": h * 60}

    def fn_render_cost_plan(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        ar = u.int_in(d["area_m2"], 0, 1000000); uc = u.int_in(d["unit_cost_cents"], 0, 1000000000)
        lh = u.int_in(d["labor_hours"], 0, 1000000); lr = u.int_in(d["labor_rate_cents"], 0, 1000000000)
        ob = u.int_in(d["overhead_bps"], 0, 10000)
        if None in (ar, uc, lh, lr, ob): return u.inv(tid, "bad_input")
        mat = ar * uc; lab = lh * lr; sub = mat + lab; ov = u.div_he(sub * ob, 10000)
        return {"task_id": tid, "status": "valid", "material_cents": mat, "labor_cents": lab, "overhead_cents": ov, "total_cents": sub + ov}

    def fn_render_flow_load(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        ah = u.int_in(d["area_ha"], 0, 1000000); rm = u.int_in(d["rain_mm_hr"], 0, 100000)
        rb = u.int_in(d["runoff_bps"], 0, 10000); ln = u.int_in(d["len_m"], 0, 1000000)
        gb = u.int_in(d["grade_bps"], 0, 10000)
        if None in (ah, rm, rb, ln, gb): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "flow_lps": u.div_he(ah * rm * rb, 3600), "rise_mm": u.div_he(ln * gb, 10)}

    def fn_render_parts_order(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        pid = u.str_id(d["part_id"]); q = u.int_in(d["qty"], 1, 1000000)
        up = u.int_in(d["unit_price_cents"], 0, 1000000000); sc = u.int_in(d["setup_cents"], 0, 1000000000)
        ld = u.int_in(d["lead_days"], 0, 3650); rb = u.int_in(d["rush_bps"], 0, 10000)
        if None in (pid, q, up, sc, ld, rb): return u.inv(tid, "bad_input")
        base = q * up + sc; rush = u.div_he(base * rb, 10000)
        return {"task_id": tid, "status": "valid", "base_cents": base, "rush_cents": rush, "total_cents": base + rush}

    def fn_render_spec_review(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        sid = u.str_id(d["spec_id"]); rev = u.int_in(d["revision"], 0, 10000)
        pg = u.int_in(d["pages"], 1, 100000); oi = u.int_in(d["open_items"], 0, 10000)
        rp = u.int_in(d["review_min_per_page"], 1, 600); rb = u.int_in(d["risk_bps"], 0, 10000)
        if None in (sid, rev, pg, oi, rp, rb): return u.inv(tid, "bad_input")
        base = pg * rp; risk = u.div_he(base * rb, 10000)
        return {"task_id": tid, "status": "valid", "review_min": base, "risk_min": risk, "total_min": base + risk}

    RENDER_FNS = {
        "onet-1465-prepare-reports-document-project-data": fn_render_reports,
        "onet-1469-develop-plans-estimate-costs-installation": fn_render_cost_plan,
        "onet-147-compute-load-grade-requirements-water": fn_render_flow_load,
        "onet-1474-prepare-parts-sketches-write-orders": fn_render_parts_order,
        "onet-1477-review-project-instructions-specifications-identif": fn_render_spec_review,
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
