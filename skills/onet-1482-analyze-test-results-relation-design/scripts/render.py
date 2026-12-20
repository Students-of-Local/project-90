#!/usr/bin/env python3
"""Deterministic renderer for onet-1482-analyze-test-results-relation-design."""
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
  "onet-1482-analyze-test-results-relation-design": "onet-1482-analyze-test-results-relation-design",
  "onet-1485-calculate-required-capacities-equipment-proposed": "onet-1485-calculate-required-capacities-equipment-proposed",
  "onet-1486-record-test-results-numerical-graphical": "onet-1486-record-test-results-numerical-graphical",
  "onet-1488-estimate-cost-factors-labor-material": "onet-1488-estimate-cost-factors-labor-material",
  "onet-151-estimate-quantities-cost-equipment-labor": "onet-151-estimate-quantities-cost-equipment-labor",
  "onet-1514-conduct-environmental-audits-inspections-investiga": "onet-1514-conduct-environmental-audits-inspections-investiga",
  "onet-152-prepare-present-public-reports-topics": "onet-152-prepare-present-public-reports-topics",
  "onet-1520-analyze-data-validity-quality-scientific": "onet-1520-analyze-data-validity-quality-scientific",
  "onet-15215-monitor-report-incidents-infectious-diseases": "onet-15215-monitor-report-incidents-infectious-diseases",
  "onet-15218-collect-synthesize-analyze-manage-report": "onet-15218-collect-synthesize-analyze-manage-report",
  "onet-1522-data-collection-methods-employed-research": "onet-1522-data-collection-methods-employed-research",
  "onet-15221-process-review-environmental-permits-licenses": "onet-15221-process-review-environmental-permits-licenses",
  "onet-15224-analyze-interpret-geological-data-computer": "onet-15224-analyze-interpret-geological-data-computer",
  "onet-1523-prepare-charts-graphs-data-samples": "onet-1523-prepare-charts-graphs-data-samples",
  "onet-1524-develop-technical-portions-legal-documents": "onet-1524-develop-technical-portions-legal-documents",
  "onet-1528-develop-programs-designed-obtain-most": "onet-1528-develop-programs-designed-obtain-most",
  "onet-1549-record-test-data-prepare-reports": "onet-1549-record-test-data-prepare-reports",
  "onet-1562-perform-statistical-analysis-environmental-data": "onet-1562-perform-statistical-analysis-environmental-data",
  "onet-1564-distribute-permits-closure-plans-cleanup": "onet-1564-distribute-permits-closure-plans-cleanup",
  "onet-1570-develop-implement-programs-monitoring-environmenta": "onet-1570-develop-implement-programs-monitoring-environmenta"
}
REQ_FIELDS = {
  "onet-1482-analyze-test-results-relation-design": [
    "rated",
    "readings",
    "tol_bps"
  ],
  "onet-1485-calculate-required-capacities-equipment-proposed": [
    "load_kw",
    "hours",
    "reserve_bps",
    "eff_bps"
  ],
  "onet-1486-record-test-results-numerical-graphical": [
    "readings",
    "sample_rate_hz",
    "duration_ms"
  ],
  "onet-1488-estimate-cost-factors-labor-material": [
    "fabrication_minutes",
    "assembly_minutes_each",
    "part_count",
    "hourly_rate_cents",
    "material_each_cents",
    "overhead_bps"
  ],
  "onet-151-estimate-quantities-cost-equipment-labor": [
    "material_qty",
    "unit_cost_cents",
    "equipment_days",
    "equipment_day_rate_cents",
    "labor_hours",
    "labor_rate_cents",
    "budget_cents"
  ],
  "onet-1514-conduct-environmental-audits-inspections-investiga": [
    "audit_date",
    "violation_count",
    "compliance_score"
  ],
  "onet-152-prepare-present-public-reports-topics": [
    "report_date",
    "pages",
    "stakeholders"
  ],
  "onet-1520-analyze-data-validity-quality-scientific": [
    "samples",
    "valid_count",
    "quality_score"
  ],
  "onet-15215-monitor-report-incidents-infectious-diseases": [
    "report_date",
    "cases",
    "locations"
  ],
  "onet-15218-collect-synthesize-analyze-manage-report": [
    "collection_date",
    "measurements",
    "sites"
  ],
  "onet-1522-data-collection-methods-employed-research": [
    "method_code",
    "sample_size",
    "budget_cents"
  ],
  "onet-15221-process-review-environmental-permits-licenses": [
    "permit_id",
    "fee_cents",
    "review_days",
    "expedited"
  ],
  "onet-15224-analyze-interpret-geological-data-computer": [
    "dataset_id",
    "samples",
    "depth_mm",
    "confidence_bps"
  ],
  "onet-1523-prepare-charts-graphs-data-samples": [
    "chart_type",
    "data_points",
    "bins",
    "label_count"
  ],
  "onet-1524-develop-technical-portions-legal-documents": [
    "doc_id",
    "clauses",
    "review_hours",
    "risk_bps"
  ],
  "onet-1528-develop-programs-designed-obtain-most": [
    "parcel_id",
    "zone_code",
    "area_sqm",
    "productivity_score"
  ],
  "onet-1549-record-test-data-prepare-reports": [
    "report_id",
    "test_date",
    "parameter",
    "reading",
    "unit"
  ],
  "onet-1562-perform-statistical-analysis-environmental-data": [
    "dataset_id",
    "samples",
    "mean",
    "std_dev"
  ],
  "onet-1564-distribute-permits-closure-plans-cleanup": [
    "permit_id",
    "issue_date",
    "expiry_date",
    "site_code"
  ],
  "onet-1570-develop-implement-programs-monitoring-environmenta": [
    "program_id",
    "start_date",
    "pollutant",
    "threshold",
    "interval_hours"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-1482-analyze-test-results-relation-design": [
    "rated",
    "readings",
    "tol_bps"
  ],
  "onet-1485-calculate-required-capacities-equipment-proposed": [
    "eff_bps",
    "hours",
    "load_kw",
    "reserve_bps"
  ],
  "onet-1486-record-test-results-numerical-graphical": [
    "duration_ms",
    "readings",
    "sample_rate_hz"
  ],
  "onet-1488-estimate-cost-factors-labor-material": [
    "assembly_minutes_each",
    "fabrication_minutes",
    "hourly_rate_cents",
    "material_each_cents",
    "overhead_bps",
    "part_count"
  ],
  "onet-151-estimate-quantities-cost-equipment-labor": [
    "budget_cents",
    "equipment_day_rate_cents",
    "equipment_days",
    "labor_hours",
    "labor_rate_cents",
    "material_qty",
    "unit_cost_cents"
  ],
  "onet-1514-conduct-environmental-audits-inspections-investiga": [
    "audit_date",
    "auditor",
    "compliance_score",
    "violation_count"
  ],
  "onet-152-prepare-present-public-reports-topics": [
    "pages",
    "report_date",
    "stakeholders",
    "topic"
  ],
  "onet-1520-analyze-data-validity-quality-scientific": [
    "method",
    "quality_score",
    "samples",
    "valid_count"
  ],
  "onet-15215-monitor-report-incidents-infectious-diseases": [
    "cases",
    "disease",
    "locations",
    "report_date"
  ],
  "onet-15218-collect-synthesize-analyze-manage-report": [
    "collection_date",
    "measurements",
    "parameter",
    "sites"
  ],
  "onet-1522-data-collection-methods-employed-research": [
    "budget_cents",
    "method_code",
    "sample_size"
  ],
  "onet-15221-process-review-environmental-permits-licenses": [
    "expedited",
    "fee_cents",
    "permit_id",
    "review_days"
  ],
  "onet-15224-analyze-interpret-geological-data-computer": [
    "confidence_bps",
    "dataset_id",
    "depth_mm",
    "samples"
  ],
  "onet-1523-prepare-charts-graphs-data-samples": [
    "bins",
    "chart_type",
    "data_points",
    "label_count"
  ],
  "onet-1524-develop-technical-portions-legal-documents": [
    "clauses",
    "doc_id",
    "review_hours",
    "risk_bps"
  ],
  "onet-1528-develop-programs-designed-obtain-most": [
    "area_sqm",
    "parcel_id",
    "productivity_score",
    "soil_type",
    "water_access",
    "zone_code"
  ],
  "onet-1549-record-test-data-prepare-reports": [
    "chart_type",
    "parameter",
    "reading",
    "report_id",
    "summary",
    "test_date",
    "unit"
  ],
  "onet-1562-perform-statistical-analysis-environmental-data": [
    "confidence",
    "dataset_id",
    "max",
    "mean",
    "min",
    "samples",
    "std_dev"
  ],
  "onet-1564-distribute-permits-closure-plans-cleanup": [
    "contact",
    "expiry_date",
    "issue_date",
    "permit_id",
    "plan_type",
    "site_code"
  ],
  "onet-1570-develop-implement-programs-monitoring-environmenta": [
    "action_level",
    "interval_hours",
    "pollutant",
    "program_id",
    "sensor_id",
    "start_date",
    "threshold"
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

    def render_rel(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("rated", "readings", "tol_bps"); miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in {"rated", "readings", "tol_bps"} for k in d): return u.inv(tid, "bad_input")
        rated = u.int_in(d["rated"], 1, 10**9); tol = u.int_in(d["tol_bps"], 0, 10000); raw = d["readings"]
        if rated is None or tol is None or not isinstance(raw, list) or not (1 <= len(raw) <= 200): return u.inv(tid, "bad_input")
        vals = []
        for x in raw:
            xi = u.int_in(x, 0, 10**9)
            if xi is None: return u.inv(tid, "bad_input")
            vals.append(xi)
        total = 0
        for x in vals: total += x
        mean = u.div_he(total, len(vals)); worst = 0
        for x in vals:
            dev = u.div_he((x - rated) * 10000, rated)
            if dev < 0: dev = -dev
            if dev > worst: worst = dev
        return {"task_id": tid, "status": "valid", "mean": mean, "deviation_bps": u.div_he((mean - rated) * 10000, rated), "worst_bps": worst, "within_tolerance": worst <= tol}

    def render_cap(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("load_kw", "hours", "reserve_bps", "eff_bps"); miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in {"load_kw", "hours", "reserve_bps", "eff_bps"} for k in d): return u.inv(tid, "bad_input")
        load = u.int_in(d["load_kw"], 1, 10**7); hrs = u.int_in(d["hours"], 1, 24)
        res = u.int_in(d["reserve_bps"], 0, 10000); eff = u.int_in(d["eff_bps"], 1, 10000)
        if load is None or hrs is None or res is None or eff is None: return u.inv(tid, "bad_input")
        num = load * (10000 + res); cap = (num + eff - 1) // eff
        return {"task_id": tid, "status": "valid", "capacity_kw": cap, "daily_kwh": load * hrs}

    def render_record(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("readings", "sample_rate_hz", "duration_ms"); miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in {"readings", "sample_rate_hz", "duration_ms"} for k in d): return u.inv(tid, "bad_input")
        raw = d["readings"]; rate = u.int_in(d["sample_rate_hz"], 1, 10**6); dur = u.int_in(d["duration_ms"], 1, 10**9)
        if rate is None or dur is None or not isinstance(raw, list) or not (1 <= len(raw) <= 200): return u.inv(tid, "bad_input")
        vals = []
        for x in raw:
            xi = u.int_in(x, 0, 10**9)
            if xi is None: return u.inv(tid, "bad_input")
            vals.append(xi)
        total = 0; lo = vals[0]; hi = vals[0]
        for x in vals:
            total += x
            if x < lo: lo = x
            if x > hi: hi = x
        return {"task_id": tid, "status": "valid", "count": len(vals), "mean": u.div_he(total, len(vals)), "span": hi - lo, "expected_samples": u.div_he(rate * dur, 1000)}

    def render_cost(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("fabrication_minutes", "assembly_minutes_each", "part_count", "hourly_rate_cents", "material_each_cents", "overhead_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in set(req) for k in d): return u.inv(tid, "bad_input")
        fab = u.int_in(d["fabrication_minutes"], 0, 10**7); asm = u.int_in(d["assembly_minutes_each"], 0, 10**7)
        cnt = u.int_in(d["part_count"], 1, 10**6); rate = u.int_in(d["hourly_rate_cents"], 1, 10**8)
        mat = u.int_in(d["material_each_cents"], 0, 10**12); oh = u.int_in(d["overhead_bps"], 0, 10000)
        if fab is None or asm is None or cnt is None or rate is None or mat is None or oh is None: return u.inv(tid, "bad_input")
        labor = u.div_he((fab + asm * cnt) * rate, 60); material = mat * cnt
        subtotal = labor + material; overhead = u.div_he(subtotal * oh, 10000)
        return {"task_id": tid, "status": "valid", "labor_cents": labor, "material_cents": material, "overhead_cents": overhead, "total_cents": subtotal + overhead}

    def render_feasible(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("material_qty", "unit_cost_cents", "equipment_days", "equipment_day_rate_cents", "labor_hours", "labor_rate_cents", "budget_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in set(req) for k in d): return u.inv(tid, "bad_input")
        mq = u.int_in(d["material_qty"], 0, 10**6); uc = u.int_in(d["unit_cost_cents"], 0, 10**9)
        ed = u.int_in(d["equipment_days"], 0, 10**5); er = u.int_in(d["equipment_day_rate_cents"], 0, 10**9)
        lh = u.int_in(d["labor_hours"], 0, 10**6); lr = u.int_in(d["labor_rate_cents"], 0, 10**8)
        bud = u.int_in(d["budget_cents"], 0, 10**15)
        if mq is None or uc is None or ed is None or er is None or lh is None or lr is None or bud is None: return u.inv(tid, "bad_input")
        material = mq * uc; equipment = ed * er; labor = lh * lr; total = material + equipment + labor
        return {"task_id": tid, "status": "valid", "material_cents": material, "equipment_cents": equipment, "labor_cents": labor, "total_cents": total, "feasible": total <= bud}

    RENDER_FNS = {
        "onet-1482-analyze-test-results-relation-design": render_rel,
        "onet-1485-calculate-required-capacities-equipment-proposed": render_cap,
        "onet-1486-record-test-results-numerical-graphical": render_record,
        "onet-1488-estimate-cost-factors-labor-material": render_cost,
        "onet-151-estimate-quantities-cost-equipment-labor": render_feasible,
    }
    return RENDER_FNS


def _init_b1():
    import datetime

    import json

    import re

    from typing import Any, Dict, List, Optional, Tuple, Union


    def fn_render_env_audit(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        date_val = u.parse_date(d.get("audit_date"))
        if date_val is None:
            return u.inv(tid, "bad_date")
        count_val = u.int_in(d.get("violation_count"), 0, 1000)
        if count_val is None:
            return u.inv(tid, "bad_range")
        score_val = u.int_in(d.get("compliance_score"), 0, 100)
        if score_val is None:
            return u.inv(tid, "bad_value")
        if count_val > 15:
            category = "critical"
        elif count_val > 5:
            category = "serious"
        else:
            category = "minor"
        amount = count_val * 5000
        return {"task_id": tid, "status": "valid", "category": category, "amount": amount}

    def fn_render_public_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        date_val = u.parse_date(d.get("report_date"))
        if date_val is None:
            return u.inv(tid, "bad_date")
        pages_val = u.int_in(d.get("pages"), 1, 500)
        if pages_val is None:
            return u.inv(tid, "bad_range")
        stakeholders_val = u.int_in(d.get("stakeholders"), 1, 50)
        if stakeholders_val is None:
            return u.inv(tid, "bad_value")
        if pages_val > 150:
            scope = "extensive"
        elif pages_val > 50:
            scope = "substantial"
        else:
            scope = "brief"
        total = pages_val * 120 + stakeholders_val * 2500
        return {"task_id": tid, "status": "valid", "scope": scope, "total": total}

    def fn_render_data_validity(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        samples_val = u.int_in(d.get("samples"), 10, 10000)
        if samples_val is None:
            return u.inv(tid, "bad_range")
        valid_val = u.int_in(d.get("valid_count"), 0, 10000)
        if valid_val is None:
            return u.inv(tid, "bad_value")
        score_val = u.int_in(d.get("quality_score"), 0, 100)
        if score_val is None:
            return u.inv(tid, "bad_value")
        if samples_val == 0:
            return u.inv(tid, "bad_range")
        rate = u.div_he(valid_val * 100, samples_val)
        if rate >= 97:
            confidence = "excellent"
        elif rate >= 85:
            confidence = "good"
        else:
            confidence = "poor"
        return {"task_id": tid, "status": "valid", "rate": rate, "confidence": confidence}

    def fn_render_disease_monitor(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        date_val = u.parse_date(d.get("report_date"))
        if date_val is None:
            return u.inv(tid, "bad_date")
        cases_val = u.int_in(d.get("cases"), 0, 100000)
        if cases_val is None:
            return u.inv(tid, "bad_range")
        locations_val = u.int_in(d.get("locations"), 1, 1000)
        if locations_val is None:
            return u.inv(tid, "bad_value")
        if cases_val > 5000:
            alert = "emergency"
        elif cases_val > 500:
            alert = "high"
        else:
            alert = "normal"
        avg = u.div_he(cases_val, locations_val)
        return {"task_id": tid, "status": "valid", "alert": alert, "avg": avg}

    def fn_render_env_data(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        date_val = u.parse_date(d.get("collection_date"))
        if date_val is None:
            return u.inv(tid, "bad_date")
        measurements_val = u.int_in(d.get("measurements"), 5, 5000)
        if measurements_val is None:
            return u.inv(tid, "bad_range")
        sites_val = u.int_in(d.get("sites"), 1, 200)
        if sites_val is None:
            return u.inv(tid, "bad_value")
        if measurements_val > 2000:
            intensity = "dense"
        elif measurements_val > 300:
            intensity = "moderate"
        else:
            intensity = "light"
        avg_measure = u.div_he(measurements_val, sites_val)
        return {"task_id": tid, "status": "valid", "intensity": intensity, "avg_measure": avg_measure}

    RENDER_FNS = {
        "onet-1514-conduct-environmental-audits-inspections-investiga": fn_render_env_audit,
        "onet-152-prepare-present-public-reports-topics": fn_render_public_reports,
        "onet-1520-analyze-data-validity-quality-scientific": fn_render_data_validity,
        "onet-15215-monitor-report-incidents-infectious-diseases": fn_render_disease_monitor,
        "onet-15218-collect-synthesize-analyze-manage-report": fn_render_env_data
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_data_collection(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        if u.str_id(d["method_code"]) is None: return u.inv(tid, "bad_input")
        ss = u.int_in(d["sample_size"], 1, 1000000)
        if ss is None: return u.inv(tid, "bad_input")
        bc = u.int_in(d["budget_cents"], 0, 10**12)
        if bc is None: return u.inv(tid, "bad_input")
        if bc < ss * 100: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "unit_cost_cents": u.div_he(bc, ss)}

    def fn_render_env_permits(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        if u.str_id(d["permit_id"]) is None: return u.inv(tid, "bad_input")
        fee = u.int_in(d["fee_cents"], 0, 10**12)
        if fee is None: return u.inv(tid, "bad_input")
        days = u.int_in(d["review_days"], 1, 3650)
        if days is None: return u.inv(tid, "bad_input")
        exp = u.int_in(d["expedited"], 0, 1)
        if exp is None: return u.inv(tid, "bad_input")
        if fee < days * (1000 + 500 * exp): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "daily_fee_cents": u.div_he(fee, days)}

    def fn_render_geo_data(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        if u.str_id(d["dataset_id"]) is None: return u.inv(tid, "bad_input")
        samples = u.int_in(d["samples"], 1, 1000000)
        if samples is None: return u.inv(tid, "bad_input")
        depth = u.int_in(d["depth_mm"], 0, 1000000)
        if depth is None: return u.inv(tid, "bad_input")
        conf = u.int_in(d["confidence_bps"], 0, 10000)
        if conf is None: return u.inv(tid, "bad_input")
        if samples < 10 or conf < 5000: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "weighted_score": u.div_he(samples * conf, 10000)}

    def fn_render_charts_graphs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        if u.str_id(d["chart_type"]) is None: return u.inv(tid, "bad_input")
        dp = u.int_in(d["data_points"], 1, 1000000)
        if dp is None: return u.inv(tid, "bad_input")
        bins = u.int_in(d["bins"], 1, 1000)
        if bins is None: return u.inv(tid, "bad_input")
        lc = u.int_in(d["label_count"], 0, 1000)
        if lc is None: return u.inv(tid, "bad_input")
        ppb = u.div_he(dp, bins)
        if ppb < 1 or lc > bins: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "points_per_bin": ppb}

    def fn_render_legal_docs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        if u.str_id(d["doc_id"]) is None: return u.inv(tid, "bad_input")
        cl = u.int_in(d["clauses"], 1, 10000)
        if cl is None: return u.inv(tid, "bad_input")
        rh = u.int_in(d["review_hours"], 1, 100000)
        if rh is None: return u.inv(tid, "bad_input")
        rb = u.int_in(d["risk_bps"], 0, 10000)
        if rb is None: return u.inv(tid, "bad_input")
        mpc = u.div_he(rh * 60, cl)
        if mpc < 5 or rb > 8000: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "minutes_per_clause": mpc}

    RENDER_FNS = {
        "onet-1522-data-collection-methods-employed-research": fn_render_data_collection,
        "onet-15221-process-review-environmental-permits-licenses": fn_render_env_permits,
        "onet-15224-analyze-interpret-geological-data-computer": fn_render_geo_data,
        "onet-1523-prepare-charts-graphs-data-samples": fn_render_charts_graphs,
        "onet-1524-develop-technical-portions-legal-documents": fn_render_legal_docs,
    }
    return RENDER_FNS


def _init_b3():
    import datetime

    import csv

    from typing import Any, Dict, List, Tuple, Optional

    class Helper:
        @staticmethod
        def int_in(v: Any, lo: int, hi: int) -> Optional[int]:
            if not isinstance(v, int) or isinstance(v, bool):
                return None
            if lo <= v <= hi:
                return v
            return None

        @staticmethod
        def str_id(v: Any, cap: int = 80) -> Optional[str]:
            if not isinstance(v, str):
                return None
            if 1 <= len(v) <= cap:
                return v
            return None

        @staticmethod
        def parse_date(v: Any) -> Optional[datetime.date]:
            if not isinstance(v, str):
                return None
            try:
                return datetime.date.fromisoformat(v)
            except (ValueError, TypeError):
                return None

        @staticmethod
        def div_he(num: int, den: int) -> int:
            if den == 0:
                return 0
            q, r = divmod(num, den)
            if r * 2 > den or (r * 2 == den and q % 2 == 1):
                return q + 1
            return q

        @staticmethod
        def csv_int(cell: str, lo: int, hi: int) -> Optional[int]:
            try:
                val = int(cell)
                if lo <= val <= hi:
                    return val
            except ValueError:
                pass
            return None

        @staticmethod
        def csv_bool(cell: str) -> Optional[bool]:
            if cell.lower() in ("true", "1", "yes"):
                return True
            if cell.lower() in ("false", "0", "no"):
                return False
            return None

        @staticmethod
        def parse_csv(raw: str, header_tuple: Tuple[str, ...], max_rows: int = 50) -> Optional[List[List[str]]]:
            lines = raw.strip().splitlines()
            if len(lines) > max_rows + 1:
                return None
            reader = csv.reader(lines)
            rows = list(reader)
            if not rows:
                return None
            if tuple(rows[0]) != header_tuple:
                return None
            return rows[1:]

        @staticmethod
        def inv(tid: str, code: str) -> Dict[str, Any]:
            return {"task_id": tid, "status": "invalid", "error": code}

        @staticmethod
        def need(tid: str, missing_list: List[str]) -> Dict[str, Any]:
            return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing_list)}


    def fn_render_land_use(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        pid = u.str_id(d.get("parcel_id"))
        zone = u.str_id(d.get("zone_code"), 10)
        area = u.int_in(d.get("area_sqm"), 1, 10000000)
        score = u.int_in(d.get("productivity_score"), 0, 10000)
        if None in (pid, zone, area, score):
            return u.inv(tid, "bad_value")
        soil = d.get("soil_type")
        water = d.get("water_access")
        if soil is not None and not isinstance(soil, str):
            return u.inv(tid, "bad_value")
        if water is not None and not isinstance(water, str):
            return u.inv(tid, "bad_value")
        prod = u.div_he(score * area, 100)
        return {"task_id": tid, "status": "valid", "parcel_id": pid, "zone_code": zone, "productivity": prod}

    def fn_render_test_reports(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        rid = u.str_id(d.get("report_id"))
        date = u.parse_date(d.get("test_date"))
        param = u.str_id(d.get("parameter"), 40)
        reading = u.int_in(d.get("reading"), -1000000, 1000000)
        unit = u.str_id(d.get("unit"), 10)
        if None in (rid, date, param, reading, unit):
            return u.inv(tid, "bad_value")
        chart = d.get("chart_type")
        summary = d.get("summary")
        if chart is not None and not isinstance(chart, str):
            return u.inv(tid, "bad_value")
        if summary is not None and not isinstance(summary, str):
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "report_id": rid, "test_date": date.isoformat(), "parameter": param, "value": reading, "unit": unit}

    def fn_render_stats_env(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        did = u.str_id(d.get("dataset_id"))
        samples = u.int_in(d.get("samples"), 2, 10000)
        mean = u.int_in(d.get("mean"), -100000, 100000)
        std = u.int_in(d.get("std_dev"), 0, 50000)
        if None in (did, samples, mean, std):
            return u.inv(tid, "bad_value")
        mn = d.get("min")
        mx = d.get("max")
        conf = d.get("confidence")
        if mn is not None and (not isinstance(mn, int) or isinstance(mn, bool)):
            return u.inv(tid, "bad_value")
        if mx is not None and (not isinstance(mx, int) or isinstance(mx, bool)):
            return u.inv(tid, "bad_value")
        if conf is not None and (not isinstance(conf, int) or isinstance(conf, bool)):
            return u.inv(tid, "bad_value")
        lower = mean - u.div_he(std * 196, 100)
        upper = mean + u.div_he(std * 196, 100)
        return {"task_id": tid, "status": "valid", "dataset_id": did, "samples": samples, "ci_lower": lower, "ci_upper": upper}

    def fn_render_permits(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        pid = u.str_id(d.get("permit_id"))
        issue = u.parse_date(d.get("issue_date"))
        expiry = u.parse_date(d.get("expiry_date"))
        site = u.str_id(d.get("site_code"), 20)
        if None in (pid, issue, expiry, site):
            return u.inv(tid, "bad_value")
        if expiry <= issue:
            return u.inv(tid, "bad_value")
        plan = d.get("plan_type")
        contact = d.get("contact")
        if plan is not None and not isinstance(plan, str):
            return u.inv(tid, "bad_value")
        if contact is not None and not isinstance(contact, str):
            return u.inv(tid, "bad_value")
        days = (expiry - issue).days
        return {"task_id": tid, "status": "valid", "permit_id": pid, "site_code": site, "duration_days": days}

    def fn_render_monitoring(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        prog = u.str_id(d.get("program_id"))
        start = u.parse_date(d.get("start_date"))
        poll = u.str_id(d.get("pollutant"), 30)
        thresh = u.int_in(d.get("threshold"), 0, 1000000)
        interval = u.int_in(d.get("interval_hours"), 1, 8760)
        if None in (prog, start, poll, thresh, interval):
            return u.inv(tid, "bad_value")
        sensor = d.get("sensor_id")
        action = d.get("action_level")
        if sensor is not None and not isinstance(sensor, str):
            return u.inv(tid, "bad_value")
        if action is not None and (not isinstance(action, int) or isinstance(action, bool)):
            return u.inv(tid, "bad_value")
        checks_per_year = u.div_he(8760, interval)
        return {"task_id": tid, "status": "valid", "program_id": prog, "pollutant": poll, "threshold": thresh, "checks_per_year": checks_per_year}

    RENDER_FNS = {
        "onet-1528-develop-programs-designed-obtain-most": fn_render_land_use,
        "onet-1549-record-test-data-prepare-reports": fn_render_test_reports,
        "onet-1562-perform-statistical-analysis-environmental-data": fn_render_stats_env,
        "onet-1564-distribute-permits-closure-plans-cleanup": fn_render_permits,
        "onet-1570-develop-implement-programs-monitoring-environmenta": fn_render_monitoring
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
