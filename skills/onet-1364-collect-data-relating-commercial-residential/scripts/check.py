#!/usr/bin/env python3
"""Clean-room independent verifier for onet-1364-collect-data-relating-commercial-residential."""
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


    def check_collect_data(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        req = ("data_type", "year", "population")
        absent = [f for f in req if f not in d]
        if absent:
            return u.need(tid, absent)
        for k in d:
            if k not in {"data_type", "year", "population", "commercial_units"}:
                return u.inv(tid, "bad_value")
        v1 = u.str_id(d["data_type"])
        v2 = u.int_in(d["year"], 2000, 2100)
        v3 = u.int_in(d["population"], 0, 10000000)
        if v1 is None or v2 is None or v3 is None:
            return u.inv(tid, "bad_range")
        if "commercial_units" in d and d["commercial_units"] is not None:
            v4 = u.int_in(d["commercial_units"], 0, 10000)
            if v4 is None:
                return u.inv(tid, "bad_range")
        else:
            v4 = None
        denom = v2 - 1999
        idx = u.div_he(v3 * 100, denom) if v2 > 2000 else 0
        return {"task_id": tid, "status": "valid", "data_type": v1, "year": v2, "population": v3,
                "density_index": idx, "commercial_units": v4}

    def check_field_surveys(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        need = ("survey_date", "problem_count", "resolution_rate")
        lack = [f for f in need if f not in d]
        if lack:
            return u.need(tid, lack)
        for k in d:
            if k not in {"survey_date", "problem_count", "resolution_rate", "map_references"}:
                return u.inv(tid, "bad_value")
        d1 = u.parse_date(d["survey_date"])
        c1 = u.int_in(d["problem_count"], 1, 500)
        r1 = u.int_in(d["resolution_rate"], 0, 10000)
        if d1 is None or c1 is None or r1 is None:
            return u.inv(tid, "bad_range")
        if "map_references" in d and d["map_references"] is not None:
            m1 = u.str_id(d["map_references"])
            if m1 is None:
                return u.inv(tid, "bad_range")
        else:
            m1 = None
        e1 = u.div_he(r1 * 100, c1) if c1 > 0 else 0
        return {"task_id": tid, "status": "valid", "survey_date": d1.isoformat(), "problem_count": c1,
                "resolution_rate": r1, "efficiency": e1, "map_references": m1}

    def check_env_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        req = ("report_id", "assessment_date", "score")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in {"report_id", "assessment_date", "score", "recommendations"}:
                return u.inv(tid, "bad_value")
        r1 = u.str_id(d["report_id"])
        d1 = u.parse_date(d["assessment_date"])
        s1 = u.int_in(d["score"], 0, 1000)
        if r1 is None or d1 is None or s1 is None:
            return u.inv(tid, "bad_range")
        if "recommendations" in d and d["recommendations"] is not None:
            r2 = u.str_id(d["recommendations"])
            if r2 is None:
                return u.inv(tid, "bad_range")
        else:
            r2 = None
        g1 = "pass" if s1 >= 700 else "fail" if s1 <= 300 else "review"
        return {"task_id": tid, "status": "valid", "report_id": r1, "assessment_date": d1.isoformat(),
                "score": s1, "grade": g1, "recommendations": r2}

    def check_monitor_progress(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        need = ("program_id", "start_date", "completion_pct")
        lack = [f for f in need if f not in d]
        if lack:
            return u.need(tid, lack)
        for k in d:
            if k not in {"program_id", "start_date", "completion_pct", "budget_used"}:
                return u.inv(tid, "bad_value")
        p1 = u.str_id(d["program_id"])
        d1 = u.parse_date(d["start_date"])
        c1 = u.int_in(d["completion_pct"], 0, 10000)
        if p1 is None or d1 is None or c1 is None:
            return u.inv(tid, "bad_range")
        if "budget_used" in d and d["budget_used"] is not None:
            b1 = u.int_in(d["budget_used"], 0, 1000000)
            if b1 is None:
                return u.inv(tid, "bad_range")
        else:
            b1 = None
        as_of = datetime.date(2026, 12, 31)
        if d1 >= as_of:
            p2 = 0
        else:
            span = (as_of - d1).days
            p2 = u.div_he(c1 * 100, span) if span > 0 else 0
        return {"task_id": tid, "status": "valid", "program_id": p1, "start_date": d1.isoformat(),
                "completion_pct": c1, "daily_pace": p2, "budget_used": b1}

    def check_project_objectives(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        req = ("project_code", "quarter", "target_met")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in {"project_code", "quarter", "target_met", "milestones"}:
                return u.inv(tid, "bad_value")
        c1 = u.str_id(d["project_code"])
        q1 = u.str_id(d["quarter"])
        t1 = u.int_in(d["target_met"], 0, 100)
        if c1 is None or q1 is None or t1 is None:
            return u.inv(tid, "bad_range")
        if "milestones" in d and d["milestones"] is not None:
            m1 = u.str_id(d["milestones"])
            if m1 is None:
                return u.inv(tid, "bad_range")
        else:
            m1 = None
        p1 = "exceeded" if t1 >= 90 else "met" if t1 >= 70 else "below"
        return {"task_id": tid, "status": "valid", "project_code": c1, "quarter": q1, "target_met": t1,
                "performance": p1, "milestones": m1}

    CHECK_FNS = {
        "onet-1364-collect-data-relating-commercial-residential": check_collect_data,
        "onet-1365-conduct-field-surveys-study-maps": check_field_surveys,
        "onet-1366-prepare-review-update-environmental-investigation": check_env_reports,
        "onet-1370-monitor-progress-environmental-improvement-program": check_monitor_progress,
        "onet-1373-develop-proposed-project-objectives-targets": check_project_objectives
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_hazardous_waste(tid, d, u):
        code_val = u.str_id(d.get("waste_code"), 12)
        if code_val is None:
            return u.inv(tid, "bad_value")
        qty_val = d.get("quantity_kg")
        qty_int = u.int_in(qty_val, 1, 1000000)
        if qty_int is None:
            return u.inv(tid, "bad_range")
        date_val = d.get("disposal_date")
        date_obj = u.parse_date(date_val)
        if date_obj is None:
            return u.inv(tid, "bad_date")
        raw_t = d.get("transporter_id")
        if raw_t is None or raw_t == "":
            trans = ""
        else:
            trans = u.str_id(raw_t, 20)
            if trans is None:
                return u.inv(tid, "bad_value")
        raw_g = d.get("generator_id")
        if raw_g is None or raw_g == "":
            gen = ""
        else:
            gen = u.str_id(raw_g, 20)
            if gen is None:
                return u.inv(tid, "bad_value")
        calc = qty_int * 100
        return {"task_id": tid, "status": "valid", "manifest_id": f"MW-{code_val}-{qty_int}", "total_cents": calc, "transporter": trans, "generator": gen}

    def fn_check_natural_resources(tid, d, u):
        res = u.str_id(d.get("resource_type"), 30)
        if res is None:
            return u.inv(tid, "bad_value")
        ar = d.get("area_hectares")
        ar_int = u.int_in(ar, 1, 1000000)
        if ar_int is None:
            return u.inv(tid, "bad_range")
        yr = d.get("plan_years")
        yr_int = u.int_in(yr, 1, 50)
        if yr_int is None:
            return u.inv(tid, "bad_range")
        bud = d.get("budget_cents", 0)
        bud_int = u.int_in(bud, 0, 10**9)
        if bud_int is None:
            return u.inv(tid, "bad_value")
        raw_g = d.get("conservation_goal")
        if raw_g is None or raw_g == "":
            goal_val = ""
        else:
            goal_val = u.str_id(raw_g, 40)
            if goal_val is None:
                return u.inv(tid, "bad_value")
        ann = u.div_he(ar_int * 100, yr_int)
        return {"task_id": tid, "status": "valid", "plan_key": f"NR-{res[:8]}", "annual_hectares": ann, "budget_cents": bud_int, "goal": goal_val}

    def fn_check_manufacturing_standards(tid, d, u):
        ot = d.get("operation_time")
        ot_int = u.int_in(ot, 1, 1440)
        if ot_int is None:
            return u.inv(tid, "bad_range")
        up = d.get("units_produced")
        up_int = u.int_in(up, 1, 100000)
        if up_int is None:
            return u.inv(tid, "bad_range")
        wr = d.get("workers")
        wr_int = u.int_in(wr, 1, 100)
        if wr_int is None:
            return u.inv(tid, "bad_range")
        sm = d.get("setup_minutes", 0)
        sm_int = u.int_in(sm, 0, 480)
        if sm_int is None:
            return u.inv(tid, "bad_value")
        et = d.get("efficiency_target", 100)
        et_int = u.int_in(et, 50, 200)
        if et_int is None:
            return u.inv(tid, "bad_value")
        rt = u.div_he(up_int * 1000, ot_int)
        pw = u.div_he(up_int, wr_int)
        return {"task_id": tid, "status": "valid", "standard_id": f"MS-{ot_int}-{up_int}", "rate_per_minute": rt, "units_per_worker": pw, "setup_minutes": sm_int, "target_percent": et_int}

    def fn_check_production_review(tid, d, u):
        sd = d.get("schedule_days")
        sd_int = u.int_in(sd, 1, 365)
        if sd_int is None:
            return u.inv(tid, "bad_range")
        oq = d.get("order_quantity")
        oq_int = u.int_in(oq, 1, 1000000)
        if oq_int is None:
            return u.inv(tid, "bad_range")
        st = d.get("spec_tolerance")
        st_int = u.int_in(st, 0, 1000)
        if st_int is None:
            return u.inv(tid, "bad_range")
        pl = d.get("priority_level", 1)
        pl_int = u.int_in(pl, 1, 5)
        if pl_int is None:
            return u.inv(tid, "bad_value")
        raw_q = d.get("quality_check")
        if raw_q is None or raw_q == "":
            qc = ""
        else:
            qc = u.str_id(raw_q, 10)
            if qc is None:
                return u.inv(tid, "bad_value")
        do = u.div_he(oq_int, sd_int)
        mv = u.div_he(oq_int * st_int, 10000)
        return {"task_id": tid, "status": "valid", "review_code": f"PR-{sd_int}-{oq_int}", "daily_output": do, "max_variance": mv, "priority": pl_int, "quality_check": qc}

    def fn_check_production_reports(tid, d, u):
        mc = d.get("material_cost")
        mc_int = u.int_in(mc, 0, 10**8)
        if mc_int is None:
            return u.inv(tid, "bad_range")
        tc = d.get("tool_count")
        tc_int = u.int_in(tc, 0, 1000)
        if tc_int is None:
            return u.inv(tid, "bad_range")
        eh = d.get("equipment_hours")
        eh_int = u.int_in(eh, 0, 10000)
        if eh_int is None:
            return u.inv(tid, "bad_range")
        raw_p = d.get("purchase_order_id")
        if raw_p is None or raw_p == "":
            po = ""
        else:
            po = u.str_id(raw_p, 15)
            if po is None:
                return u.inv(tid, "bad_value")
        rd = d.get("report_date")
        if rd is None or rd == "":
            rd_obj = None
        else:
            rd_obj = u.parse_date(rd)
            if rd_obj is None:
                return u.inv(tid, "bad_date")
        cph = u.div_he(mc_int, max(1, eh_int))
        ti = tc_int + (1 if eh_int > 0 else 0)
        rd_str = rd_obj.isoformat() if rd_obj else ""
        return {"task_id": tid, "status": "valid", "report_id": f"RP-{mc_int//1000}", "cost_per_hour": cph, "total_items": ti, "purchase_order": po, "report_date": rd_str}

    CHECK_FNS = {
        "onet-1383-prepare-hazardous-waste-manifests-land": fn_check_hazardous_waste,
        "onet-1387-develop-implement-manage-plans-programs": fn_check_natural_resources,
        "onet-1392-develop-manufacturing-methods-labor-utilization": fn_check_manufacturing_standards,
        "onet-1399-review-production-schedules-engineering-specificat": fn_check_production_review,
        "onet-1408-complete-production-reports-purchase-orders": fn_check_production_reports
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_1409(tid, d, u):
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        required = REQ_FIELDS[tid]
        absent = [r for r in required if r not in d]
        if absent:
            return u.need(tid, absent)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        fc = d["forecasts"]
        if not isinstance(fc, list) or not fc:
            return u.inv(tid, "bad_value")
        for item in fc:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_value")
            needed = {"product", "quantity", "date"}
            if not needed.issubset(item.keys()):
                return u.inv(tid, "bad_value")
            if not isinstance(item["product"], str) or not item["product"]:
                return u.inv(tid, "bad_value")
            q = u.int_in(item["quantity"], 1, 1000000)
            if q is None:
                return u.inv(tid, "bad_range")
            if u.parse_date(item["date"]) is None:
                return u.inv(tid, "bad_date")
        cap = u.int_in(d["storage_capacity"], 100, 1000000)
        if cap is None:
            return u.inv(tid, "bad_range")
        rate = u.int_in(d["handling_rate"], 10, 10000)
        if rate is None:
            return u.inv(tid, "bad_range")
        sub_list = d.get("substitutions", [])
        if not isinstance(sub_list, list):
            return u.inv(tid, "bad_value")
        for sub in sub_list:
            if not isinstance(sub, dict):
                return u.inv(tid, "bad_value")
            if "original" not in sub or "replacement" not in sub:
                return u.inv(tid, "bad_value")
        quantities = [u.int_in(f["quantity"], 1, 1000000) for f in fc]
        total = sum(quantities)
        days = u.div_he(total, rate)
        return {"task_id": tid, "status": "valid", "delivery_days": days, "storage_used": total}

    def fn_check_1413(tid, d, u):
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        req = REQ_FIELDS[tid]
        need = [r for r in req if r not in d]
        if need:
            return u.need(tid, need)
        for field in d:
            if field not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        prop = d["proposals"]
        if not isinstance(prop, list) or not prop:
            return u.inv(tid, "bad_value")
        for pr in prop:
            if not isinstance(pr, dict):
                return u.inv(tid, "bad_value")
            if "id" not in pr or "pages" not in pr:
                return u.inv(tid, "bad_value")
            if u.str_id(pr["id"]) is None:
                return u.inv(tid, "bad_value")
            if u.int_in(pr["pages"], 1, 1000) is None:
                return u.inv(tid, "bad_range")
        spec = d["specifications"]
        if not isinstance(spec, list):
            return u.inv(tid, "bad_value")
        for sp in spec:
            if not isinstance(sp, dict):
                return u.inv(tid, "bad_value")
            if "section" not in sp or "requirements" not in sp:
                return u.inv(tid, "bad_value")
        page_sum = sum(u.int_in(p["pages"], 1, 1000) for p in prop)
        return {"task_id": tid, "status": "valid", "total_pages": page_sum, "proposal_count": len(prop)}

    def fn_check_1427(tid, d, u):
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        required = REQ_FIELDS[tid]
        absent = [r for r in required if r not in d]
        if absent:
            return u.need(tid, absent)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        procs = d["procedures"]
        if not isinstance(procs, list) or not procs:
            return u.inv(tid, "bad_value")
        for p in procs:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_value")
            if "code" not in p or "frequency" not in p:
                return u.inv(tid, "bad_value")
            if not isinstance(p["code"], str) or not p["code"]:
                return u.inv(tid, "bad_value")
            if u.int_in(p["frequency"], 1, 365) is None:
                return u.inv(tid, "bad_range")
        sched = d["schedule"]
        if not isinstance(sched, list):
            return u.inv(tid, "bad_value")
        for sc in sched:
            if not isinstance(sc, dict):
                return u.inv(tid, "bad_value")
            if "date" not in sc or "procedure" not in sc:
                return u.inv(tid, "bad_value")
            if u.parse_date(sc["date"]) is None:
                return u.inv(tid, "bad_date")
        freq_sum = sum(u.int_in(p["frequency"], 1, 365) for p in procs)
        return {"task_id": tid, "status": "valid", "total_frequency": freq_sum, "procedure_count": len(procs)}

    def fn_check_1461(tid, d, u):
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        req = REQ_FIELDS[tid]
        need = [r for r in req if r not in d]
        if need:
            return u.need(tid, need)
        for field in d:
            if field not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        dims = d["dimensions"]
        if not isinstance(dims, list) or not dims:
            return u.inv(tid, "bad_value")
        for dm in dims:
            if not isinstance(dm, dict):
                return u.inv(tid, "bad_value")
            if "length" not in dm or "width" not in dm:
                return u.inv(tid, "bad_value")
            if u.int_in(dm["length"], 1, 10000) is None or u.int_in(dm["width"], 1, 10000) is None:
                return u.inv(tid, "bad_range")
        cost = u.int_in(d["material_cost"], 1, 1000000)
        if cost is None:
            return u.inv(tid, "bad_range")
        area_sum = sum(u.int_in(dm["length"], 1, 10000) * u.int_in(dm["width"], 1, 10000) for dm in dims)
        cost_total = u.div_he(area_sum * cost, 100)
        return {"task_id": tid, "status": "valid", "total_area": area_sum, "total_cost": cost_total}

    def fn_check_1463(tid, d, u):
        if type(d) != dict:
            return u.inv(tid, "bad_value")
        required = REQ_FIELDS[tid]
        absent = [r for r in required if r not in d]
        if absent:
            return u.need(tid, absent)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        factors = d["site_factors"]
        if not isinstance(factors, list) or not factors:
            return u.inv(tid, "bad_value")
        for f in factors:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_value")
            if "factor" not in f or "score" not in f:
                return u.inv(tid, "bad_value")
            if not isinstance(f["factor"], str) or not f["factor"]:
                return u.inv(tid, "bad_value")
            if u.int_in(f["score"], 1, 100) is None:
                return u.inv(tid, "bad_range")
        designs = d["designs"]
        if not isinstance(designs, list):
            return u.inv(tid, "bad_value")
        for ds in designs:
            if not isinstance(ds, dict):
                return u.inv(tid, "bad_value")
            if "type" not in ds or "complexity" not in ds:
                return u.inv(tid, "bad_value")
        score_sum = sum(u.int_in(f["score"], 1, 100) for f in factors)
        avg = u.div_he(score_sum, len(factors))
        return {"task_id": tid, "status": "valid", "total_score": score_sum, "average_score": avg}

    CHECK_FNS = {
        "onet-1409-schedule-deliveries-production-forecasts-material": fn_check_1409,
        "onet-1413-research-analyze-customer-design-proposals": fn_check_1413,
        "onet-1427-establish-coordinate-maintenance-safety-service": fn_check_1427,
        "onet-1461-calculate-dimensions-square-footage-profile": fn_check_1461,
        "onet-1463-analyze-proposed-site-factors-design": fn_check_1463
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_reports(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [nm for nm in req if d.get(nm) is None]
        if absent: return u.need(tid, absent)
        if set(d) - set(req): return u.inv(tid, "bad_input")
        parsed = (
            u.str_id(d["title"]),
            u.str_id(d["author"]),
            u.parse_date(d["date"]),
            u.int_in(d["hours"], 0, 10000),
            u.int_in(d["pages"], 0, 100000),
            u.int_in(d["tables"], 0, 10000),
            u.int_in(d["figures"], 0, 10000),
        )
        if any(x is None for x in parsed): return u.inv(tid, "bad_input")
        _, _, _, hrs, pgs, tbls, figs = parsed
        weighted = sum([pgs, tbls, tbls, figs, figs, figs])
        mins = 0
        for _ in range(hrs):
            mins += 60
        return {"task_id": tid, "status": "valid", "units": weighted, "effort_min": mins}

    def fn_check_cost_plan(tid, d, u):
        def round_he(num, den):
            q, r = divmod(num, den)
            return q + 1 if 2 * r > den or (2 * r == den and q % 2 == 1) else q
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [k for k in req if d.get(k) is None]
        if missing: return u.need(tid, missing)
        if set(d) - set(req): return u.inv(tid, "bad_input")
        area = u.int_in(d["area_m2"], 0, 1000000)
        unit = u.int_in(d["unit_cost_cents"], 0, 1000000000)
        hrs = u.int_in(d["labor_hours"], 0, 1000000)
        rate = u.int_in(d["labor_rate_cents"], 0, 1000000000)
        bps = u.int_in(d["overhead_bps"], 0, 10000)
        if any(v is None for v in (area, unit, hrs, rate, bps)): return u.inv(tid, "bad_input")
        parts = (area * unit, hrs * rate)
        ovh = round_he((parts[0] + parts[1]) * bps, 10000)
        return {"task_id": tid, "status": "valid", "material_cents": parts[0], "labor_cents": parts[1], "overhead_cents": ovh, "total_cents": sum(parts) + ovh}

    def fn_check_flow_load(tid, d, u):
        def half_even(a, b):
            q, r = divmod(a, b)
            return q + 1 if r * 2 > b or (r * 2 == b and (q & 1)) else q
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [k for k in req if d.get(k) is None]
        if lack: return u.need(tid, lack)
        if set(d) - set(req): return u.inv(tid, "bad_input")
        vals = {
            "area": u.int_in(d["area_ha"], 0, 1000000),
            "rain": u.int_in(d["rain_mm_hr"], 0, 100000),
            "runoff": u.int_in(d["runoff_bps"], 0, 10000),
            "span": u.int_in(d["len_m"], 0, 1000000),
            "grade": u.int_in(d["grade_bps"], 0, 10000),
        }
        if any(v is None for v in vals.values()): return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "flow_lps": half_even(vals["area"] * vals["rain"] * vals["runoff"], 3600),
            "rise_mm": half_even(vals["span"] * vals["grade"], 10),
        }

    def fn_check_parts_order(tid, d, u):
        def bankers(num, den):
            q, r = divmod(num, den)
            return q + 1 if 2 * r > den or (2 * r == den and q % 2 != 0) else q
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss: return u.need(tid, miss)
        if set(d) - set(req): return u.inv(tid, "bad_input")
        pid = u.str_id(d["part_id"])
        qty = u.int_in(d["qty"], 1, 1000000)
        price = u.int_in(d["unit_price_cents"], 0, 1000000000)
        setup = u.int_in(d["setup_cents"], 0, 1000000000)
        days = u.int_in(d["lead_days"], 0, 3650)
        rush_bps = u.int_in(d["rush_bps"], 0, 10000)
        if any(x is None for x in (pid, qty, price, setup, days, rush_bps)): return u.inv(tid, "bad_input")
        subtotal = setup + qty * price
        surcharge = bankers(subtotal * rush_bps, 10000)
        return {"task_id": tid, "status": "valid", "base_cents": subtotal, "rush_cents": surcharge, "total_cents": subtotal + surcharge}

    def fn_check_spec_review(tid, d, u):
        def round_even(num, den):
            q, r = divmod(num, den)
            return q + 1 if 2 * r > den or (2 * r == den and (q & 1)) else q
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [k for k in req if d.get(k) is None]
        if missing: return u.need(tid, missing)
        if set(d) - set(req): return u.inv(tid, "bad_input")
        sid = u.str_id(d["spec_id"])
        rev = u.int_in(d["revision"], 0, 10000)
        pages = u.int_in(d["pages"], 1, 100000)
        items = u.int_in(d["open_items"], 0, 10000)
        pace = u.int_in(d["review_min_per_page"], 1, 600)
        rbps = u.int_in(d["risk_bps"], 0, 10000)
        if any(v is None for v in (sid, rev, pages, items, pace, rbps)): return u.inv(tid, "bad_input")
        base_min = pages * pace
        extra_min = round_even(base_min * rbps, 10000)
        return {"task_id": tid, "status": "valid", "review_min": base_min, "risk_min": extra_min, "total_min": base_min + extra_min}

    CHECK_FNS = {
        "onet-1465-prepare-reports-document-project-data": fn_check_reports,
        "onet-1469-develop-plans-estimate-costs-installation": fn_check_cost_plan,
        "onet-147-compute-load-grade-requirements-water": fn_check_flow_load,
        "onet-1474-prepare-parts-sketches-write-orders": fn_check_parts_order,
        "onet-1477-review-project-instructions-specifications-identif": fn_check_spec_review,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Collect data relating to commercial or residential development, population": "onet-1364-collect-data-relating-commercial-residential",
  "Conduct field surveys or study maps, graphs, diagrams, or other data to identify and correct power system problems": "onet-1365-conduct-field-surveys-study-maps",
  "Prepare, review, or update environmental investigation or recommendation reports": "onet-1366-prepare-review-update-environmental-investigation",
  "Monitor progress of environmental improvement programs": "onet-1370-monitor-progress-environmental-improvement-program",
  "Develop proposed project objectives and targets and report to management on progress in attaining them": "onet-1373-develop-proposed-project-objectives-targets",
  "Prepare hazardous waste manifests or land disposal restriction notifications": "onet-1383-prepare-hazardous-waste-manifests-land",
  "Develop, implement, or manage plans or programs related to conservation or management of natural resources": "onet-1387-develop-implement-manage-plans-programs",
  "Develop manufacturing methods, labor utilization standards": "onet-1392-develop-manufacturing-methods-labor-utilization",
  "Review production schedules, engineering specifications, orders": "onet-1399-review-production-schedules-engineering-specificat",
  "Complete production reports, purchase orders, and material, tool, and equipment lists": "onet-1408-complete-production-reports-purchase-orders",
  "Schedule deliveries based on production forecasts, material substitutions, storage and handling facilities": "onet-1409-schedule-deliveries-production-forecasts-material",
  "Research and analyze customer design proposals, specifications, manuals": "onet-1413-research-analyze-customer-design-proposals",
  "Establish or coordinate the maintenance or safety procedures, service schedule": "onet-1427-establish-coordinate-maintenance-safety-service",
  "Calculate dimensions, square footage, profile and component specifications, and material quantities": "onet-1461-calculate-dimensions-square-footage-profile",
  "Analyze proposed site factors and design maps, graphs, tracings, and diagrams to illustrate findings": "onet-1463-analyze-proposed-site-factors-design",
  "Prepare reports and document project activities and data": "onet-1465-prepare-reports-document-project-data",
  "Develop plans and estimate costs for installation of systems, utilization of facilities": "onet-1469-develop-plans-estimate-costs-installation",
  "Compute load and grade requirements, water flow rates": "onet-147-compute-load-grade-requirements-water",
  "Prepare parts sketches and write work orders and purchase requests to be furnished by outside contractors": "onet-1474-prepare-parts-sketches-write-orders",
  "Review project instructions and specifications to identify, modify and plan requirements fabrication": "onet-1477-review-project-instructions-specifications-identif"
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
