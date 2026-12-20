#!/usr/bin/env python3
"""Clean-room independent verifier for onet-1482-analyze-test-results-relation-design."""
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

    def check_rel(tid, d, u):
        def he(n, q):
            b, r = divmod(n, q)
            return b + 1 if 2 * r > q or (2 * r == q and b % 2) else b
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        names = ("rated", "readings", "tol_bps"); gap = [nm for nm in names if d.get(nm) is None]
        if gap: return u.need(tid, gap)
        if set(d) - {"rated", "readings", "tol_bps"}: return u.inv(tid, "bad_input")
        spec = u.int_in(d["rated"], 1, 10**9); tol = u.int_in(d["tol_bps"], 0, 10000); seq = d["readings"]
        if spec is None or tol is None or not isinstance(seq, list) or len(seq) < 1 or len(seq) > 200: return u.inv(tid, "bad_input")
        vals = []
        for item in seq:
            v = u.int_in(item, 0, 10**9)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        avg = he(sum(vals), len(vals)); worst = max(abs(he((v - spec) * 10000, spec)) for v in vals)
        return {"task_id": tid, "status": "valid", "mean": avg, "deviation_bps": he((avg - spec) * 10000, spec), "worst_bps": worst, "within_tolerance": worst <= tol}

    def check_cap(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        names = ("load_kw", "hours", "reserve_bps", "eff_bps"); lack = [nm for nm in names if d.get(nm) is None]
        if lack: return u.need(tid, lack)
        if not set(d) <= {"load_kw", "hours", "reserve_bps", "eff_bps"}: return u.inv(tid, "bad_input")
        lkw = u.int_in(d["load_kw"], 1, 10**7); hrs = u.int_in(d["hours"], 1, 24)
        rbp = u.int_in(d["reserve_bps"], 0, 10000); ebp = u.int_in(d["eff_bps"], 1, 10000)
        if lkw is None or hrs is None or rbp is None or ebp is None: return u.inv(tid, "bad_input")
        daily = 0
        for _ in range(hrs): daily += lkw
        need = lkw * (10000 + rbp); cap = -((-need) // ebp)
        return {"task_id": tid, "status": "valid", "capacity_kw": cap, "daily_kwh": daily}

    def check_record(tid, d, u):
        def half_even(n, q):
            q0, r0 = divmod(n, q)
            return q0 + 1 if r0 * 2 > q or (r0 * 2 == q and q0 & 1) else q0
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("readings", "sample_rate_hz", "duration_ms"); absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        if set(d) - {"readings", "sample_rate_hz", "duration_ms"}: return u.inv(tid, "bad_input")
        seq = d["readings"]; rate = u.int_in(d["sample_rate_hz"], 1, 10**6); dur = u.int_in(d["duration_ms"], 1, 10**9)
        if not isinstance(seq, list) or len(seq) < 1 or len(seq) > 200 or rate is None or dur is None: return u.inv(tid, "bad_input")
        xs = []
        for pos in range(len(seq)):
            val = u.int_in(seq[pos], 0, 10**9)
            if val is None: return u.inv(tid, "bad_input")
            xs.append(val)
        cnt = len(xs); avg = half_even(sum(xs), cnt); span = max(xs) - min(xs); exp = half_even(rate * dur, 1000)
        return {"task_id": tid, "status": "valid", "count": cnt, "mean": avg, "span": span, "expected_samples": exp}

    def check_cost(tid, d, u):
        def rounded(n, q):
            a, b = divmod(n, q)
            return a + 1 if b * 2 > q or (b * 2 == q and a % 2 != 0) else a
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fields = ("fabrication_minutes", "assembly_minutes_each", "part_count", "hourly_rate_cents", "material_each_cents", "overhead_bps")
        miss = [f for f in fields if d.get(f) is None]
        if miss: return u.need(tid, miss)
        if set(d) - set(fields): return u.inv(tid, "bad_input")
        fab = u.int_in(d["fabrication_minutes"], 0, 10**7); asm = u.int_in(d["assembly_minutes_each"], 0, 10**7)
        cnt = u.int_in(d["part_count"], 1, 10**6); rate = u.int_in(d["hourly_rate_cents"], 1, 10**8)
        mat = u.int_in(d["material_each_cents"], 0, 10**12); oh = u.int_in(d["overhead_bps"], 0, 10000)
        if None in (fab, asm, cnt, rate, mat, oh): return u.inv(tid, "bad_input")
        labor = rounded((fab + asm * cnt) * rate, 60); material = mat * cnt
        overhead = rounded((labor + material) * oh, 10000)
        return {"task_id": tid, "status": "valid", "labor_cents": labor, "material_cents": material, "overhead_cents": overhead, "total_cents": labor + material + overhead}

    def check_feasible(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = ("material_qty", "unit_cost_cents", "equipment_days", "equipment_day_rate_cents", "labor_hours", "labor_rate_cents", "budget_cents")
        gap = [nm for nm in need if d.get(nm) is None]
        if gap: return u.need(tid, gap)
        if set(d).difference(need): return u.inv(tid, "bad_input")
        mq = u.int_in(d["material_qty"], 0, 10**6); uc = u.int_in(d["unit_cost_cents"], 0, 10**9)
        ed = u.int_in(d["equipment_days"], 0, 10**5); er = u.int_in(d["equipment_day_rate_cents"], 0, 10**9)
        lh = u.int_in(d["labor_hours"], 0, 10**6); lr = u.int_in(d["labor_rate_cents"], 0, 10**8)
        bud = u.int_in(d["budget_cents"], 0, 10**15)
        if mq is None or uc is None or ed is None or er is None or lh is None or lr is None or bud is None: return u.inv(tid, "bad_input")
        costs = [mq * uc, ed * er, lh * lr]; total = sum(costs)
        return {"task_id": tid, "status": "valid", "material_cents": costs[0], "equipment_cents": costs[1], "labor_cents": costs[2], "total_cents": total, "feasible": total <= bud}

    CHECK_FNS = {
        "onet-1482-analyze-test-results-relation-design": check_rel,
        "onet-1485-calculate-required-capacities-equipment-proposed": check_cap,
        "onet-1486-record-test-results-numerical-graphical": check_record,
        "onet-1488-estimate-cost-factors-labor-material": check_cost,
        "onet-151-estimate-quantities-cost-equipment-labor": check_feasible,
    }
    return CHECK_FNS


def _init_b1():
    import datetime

    import json

    import re

    from typing import Any, Dict, List, Optional, Tuple, Union


    def fn_check_env_audit(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        audit_day = u.parse_date(d.get("audit_date"))
        if audit_day is None:
            return u.inv(tid, "bad_date")
        violation_num = u.int_in(d.get("violation_count"), 0, 1000)
        if violation_num is None:
            return u.inv(tid, "bad_range")
        compliance_val = u.int_in(d.get("compliance_score"), 0, 100)
        if compliance_val is None:
            return u.inv(tid, "bad_value")
        if violation_num > 15:
            category = "critical"
        elif violation_num > 5:
            category = "serious"
        else:
            category = "minor"
        amount = violation_num * 5000
        return {"task_id": tid, "status": "valid", "category": category, "amount": amount}

    def fn_check_public_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        report_day = u.parse_date(d.get("report_date"))
        if report_day is None:
            return u.inv(tid, "bad_date")
        page_count = u.int_in(d.get("pages"), 1, 500)
        if page_count is None:
            return u.inv(tid, "bad_range")
        stakeholder_count = u.int_in(d.get("stakeholders"), 1, 50)
        if stakeholder_count is None:
            return u.inv(tid, "bad_value")
        if page_count > 150:
            scope = "extensive"
        elif page_count > 50:
            scope = "substantial"
        else:
            scope = "brief"
        total = page_count * 120 + stakeholder_count * 2500
        return {"task_id": tid, "status": "valid", "scope": scope, "total": total}

    def fn_check_data_validity(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        sample_total = u.int_in(d.get("samples"), 10, 10000)
        if sample_total is None:
            return u.inv(tid, "bad_range")
        valid_total = u.int_in(d.get("valid_count"), 0, 10000)
        if valid_total is None:
            return u.inv(tid, "bad_value")
        quality_val = u.int_in(d.get("quality_score"), 0, 100)
        if quality_val is None:
            return u.inv(tid, "bad_value")
        if sample_total == 0:
            return u.inv(tid, "bad_range")
        rate = u.div_he(valid_total * 100, sample_total)
        if rate >= 97:
            confidence = "excellent"
        elif rate >= 85:
            confidence = "good"
        else:
            confidence = "poor"
        return {"task_id": tid, "status": "valid", "rate": rate, "confidence": confidence}

    def fn_check_disease_monitor(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        monitor_day = u.parse_date(d.get("report_date"))
        if monitor_day is None:
            return u.inv(tid, "bad_date")
        case_count = u.int_in(d.get("cases"), 0, 100000)
        if case_count is None:
            return u.inv(tid, "bad_range")
        location_count = u.int_in(d.get("locations"), 1, 1000)
        if location_count is None:
            return u.inv(tid, "bad_value")
        if case_count > 5000:
            alert = "emergency"
        elif case_count > 500:
            alert = "high"
        else:
            alert = "normal"
        avg = u.div_he(case_count, location_count)
        return {"task_id": tid, "status": "valid", "alert": alert, "avg": avg}

    def fn_check_env_data(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        collect_day = u.parse_date(d.get("collection_date"))
        if collect_day is None:
            return u.inv(tid, "bad_date")
        measure_total = u.int_in(d.get("measurements"), 5, 5000)
        if measure_total is None:
            return u.inv(tid, "bad_range")
        site_total = u.int_in(d.get("sites"), 1, 200)
        if site_total is None:
            return u.inv(tid, "bad_value")
        if measure_total > 2000:
            intensity = "dense"
        elif measure_total > 300:
            intensity = "moderate"
        else:
            intensity = "light"
        avg_measure = u.div_he(measure_total, site_total)
        return {"task_id": tid, "status": "valid", "intensity": intensity, "avg_measure": avg_measure}

    CHECK_FNS = {
        "onet-1514-conduct-environmental-audits-inspections-investiga": fn_check_env_audit,
        "onet-152-prepare-present-public-reports-topics": fn_check_public_reports,
        "onet-1520-analyze-data-validity-quality-scientific": fn_check_data_validity,
        "onet-15215-monitor-report-incidents-infectious-diseases": fn_check_disease_monitor,
        "onet-15218-collect-synthesize-analyze-manage-report": fn_check_env_data
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_data_collection(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = set(d.keys())
        if not keys.issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        gaps = sorted(set(REQ_FIELDS[tid]) - keys)
        if gaps: return u.need(tid, gaps)
        budget = u.int_in(d["budget_cents"], 0, 10**12)
        if budget is None: return u.inv(tid, "bad_input")
        n = u.int_in(d["sample_size"], 1, 1000000)
        if n is None: return u.inv(tid, "bad_input")
        if u.str_id(d["method_code"]) is None: return u.inv(tid, "bad_input")
        if budget < n * 100: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "unit_cost_cents": u.div_he(budget, n)}

    def fn_check_env_permits(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        if len([k for k in d if k not in allowed]) > 0: return u.inv(tid, "bad_input")
        gaps = [f for f in REQ_FIELDS[tid] if f not in d]
        if gaps: return u.need(tid, gaps)
        got = {}
        for name, lo, hi in (("expedited", 0, 1), ("review_days", 1, 3650), ("fee_cents", 0, 10**12)):
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got[name] = v
        if u.str_id(d["permit_id"]) is None: return u.inv(tid, "bad_input")
        rate = 1000 + 500 * got["expedited"]
        if got["fee_cents"] < got["review_days"] * rate: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "daily_fee_cents": u.div_he(got["fee_cents"], got["review_days"])}

    def fn_check_geo_data(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = set(d.keys())
        if not keys.issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        gaps = sorted(set(REQ_FIELDS[tid]) - keys)
        if gaps: return u.need(tid, gaps)
        conf = u.int_in(d["confidence_bps"], 0, 10000)
        if conf is None: return u.inv(tid, "bad_input")
        depth = u.int_in(d["depth_mm"], 0, 1000000)
        if depth is None: return u.inv(tid, "bad_input")
        samples = u.int_in(d["samples"], 1, 1000000)
        if samples is None: return u.inv(tid, "bad_input")
        if u.str_id(d["dataset_id"]) is None: return u.inv(tid, "bad_input")
        if samples < 10 or conf < 5000: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "weighted_score": u.div_he(samples * conf, 10000)}

    def fn_check_charts_graphs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        if len([k for k in d if k not in allowed]) > 0: return u.inv(tid, "bad_input")
        gaps = [f for f in REQ_FIELDS[tid] if f not in d]
        if gaps: return u.need(tid, gaps)
        got = {}
        for name, lo, hi in (("label_count", 0, 1000), ("bins", 1, 1000), ("data_points", 1, 1000000)):
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got[name] = v
        if u.str_id(d["chart_type"]) is None: return u.inv(tid, "bad_input")
        if got["label_count"] > got["bins"]: return u.inv(tid, "bad_input")
        per = u.div_he(got["data_points"], got["bins"])
        if per < 1: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "points_per_bin": per}

    def fn_check_legal_docs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = set(d.keys())
        if not keys.issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        gaps = sorted(set(REQ_FIELDS[tid]) - keys)
        if gaps: return u.need(tid, gaps)
        rb = u.int_in(d["risk_bps"], 0, 10000)
        if rb is None: return u.inv(tid, "bad_input")
        rh = u.int_in(d["review_hours"], 1, 100000)
        if rh is None: return u.inv(tid, "bad_input")
        cl = u.int_in(d["clauses"], 1, 10000)
        if cl is None: return u.inv(tid, "bad_input")
        if u.str_id(d["doc_id"]) is None: return u.inv(tid, "bad_input")
        if rb > 8000: return u.inv(tid, "bad_input")
        mpc = u.div_he(rh * 60, cl)
        if mpc < 5: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "minutes_per_clause": mpc}

    CHECK_FNS = {
        "onet-1522-data-collection-methods-employed-research": fn_check_data_collection,
        "onet-15221-process-review-environmental-permits-licenses": fn_check_env_permits,
        "onet-15224-analyze-interpret-geological-data-computer": fn_check_geo_data,
        "onet-1523-prepare-charts-graphs-data-samples": fn_check_charts_graphs,
        "onet-1524-develop-technical-portions-legal-documents": fn_check_legal_docs,
    }
    return CHECK_FNS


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


    def fn_check_land_use(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        def he(n: int, q: int) -> int:
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d.get("parcel_id"))
        zone = u.str_id(d.get("zone_code"), 10)
        area = u.int_in(d.get("area_sqm"), 1, 10000000)
        score = u.int_in(d.get("productivity_score"), 0, 10000)
        if any(v is None for v in (pid, zone, area, score)):
            return u.inv(tid, "bad_value")
        for opt in ("soil_type", "water_access"):
            val = d.get(opt)
            if val is not None and type(val) is not str:
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "parcel_id": pid, "zone_code": zone, "productivity": he(area * score, 100)}

    def fn_check_test_reports(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        rid = u.str_id(d.get("report_id"))
        dt = u.parse_date(d.get("test_date"))
        param = u.str_id(d.get("parameter"), 40)
        reading = u.int_in(d.get("reading"), -1000000, 1000000)
        unit = u.str_id(d.get("unit"), 10)
        if any(v is None for v in (rid, dt, param, reading, unit)):
            return u.inv(tid, "bad_value")
        for opt in ("chart_type", "summary"):
            val = d.get(opt)
            if val is not None and type(val) is not str:
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "report_id": rid, "test_date": dt.isoformat(), "parameter": param, "value": reading, "unit": unit}

    def fn_check_stats_env(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        def he(n: int, q: int) -> int:
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        did = u.str_id(d.get("dataset_id"))
        samples = u.int_in(d.get("samples"), 2, 10000)
        mean = u.int_in(d.get("mean"), -100000, 100000)
        std = u.int_in(d.get("std_dev"), 0, 50000)
        if any(v is None for v in (did, samples, mean, std)):
            return u.inv(tid, "bad_value")
        for opt in ("min", "max", "confidence"):
            val = d.get(opt)
            if val is not None and (type(val) is not int):
                return u.inv(tid, "bad_value")
        margin = he(196 * std, 100)
        return {"task_id": tid, "status": "valid", "dataset_id": did, "samples": samples, "ci_lower": mean - margin, "ci_upper": mean + margin}

    def fn_check_permits(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d.get("permit_id"))
        issue = u.parse_date(d.get("issue_date"))
        expiry = u.parse_date(d.get("expiry_date"))
        site = u.str_id(d.get("site_code"), 20)
        if any(v is None for v in (pid, issue, expiry, site)) or expiry <= issue:
            return u.inv(tid, "bad_value")
        for opt in ("plan_type", "contact"):
            val = d.get(opt)
            if val is not None and type(val) is not str:
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "permit_id": pid, "site_code": site, "duration_days": (expiry - issue).days}

    def fn_check_monitoring(tid: str, d: Dict[str, Any], u: Helper) -> Dict[str, Any]:
        def he(n: int, q: int) -> int:
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        prog = u.str_id(d.get("program_id"))
        start = u.parse_date(d.get("start_date"))
        poll = u.str_id(d.get("pollutant"), 30)
        thresh = u.int_in(d.get("threshold"), 0, 1000000)
        interval = u.int_in(d.get("interval_hours"), 1, 8760)
        if any(v is None for v in (prog, start, poll, thresh, interval)):
            return u.inv(tid, "bad_value")
        sensor = d.get("sensor_id")
        action = d.get("action_level")
        if sensor is not None and type(sensor) is not str:
            return u.inv(tid, "bad_value")
        if action is not None and type(action) is not int:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "program_id": prog, "pollutant": poll, "threshold": thresh, "checks_per_year": he(8760, interval)}

    CHECK_FNS = {
        "onet-1528-develop-programs-designed-obtain-most": fn_check_land_use,
        "onet-1549-record-test-data-prepare-reports": fn_check_test_reports,
        "onet-1562-perform-statistical-analysis-environmental-data": fn_check_stats_env,
        "onet-1564-distribute-permits-closure-plans-cleanup": fn_check_permits,
        "onet-1570-develop-implement-programs-monitoring-environmenta": fn_check_monitoring
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Analyze test results in relation to design or rated specifications and test objectives": "onet-1482-analyze-test-results-relation-design",
  "Calculate required capacities for equipment of proposed system to obtain specified performance and submit data": "onet-1485-calculate-required-capacities-equipment-proposed",
  "Record test procedures and results, numerical and graphical data": "onet-1486-record-test-results-numerical-graphical",
  "Estimate cost factors including labor and material for purchased and fabricated parts and costs for assembly": "onet-1488-estimate-cost-factors-labor-material",
  "Estimate quantities and cost of materials, equipment, or labor to determine project feasibility": "onet-151-estimate-quantities-cost-equipment-labor",
  "Conduct environmental audits or inspections or investigations of violations": "onet-1514-conduct-environmental-audits-inspections-investiga",
  "Prepare or present public reports on topics such as bid proposals, deeds, environmental impact statements": "onet-152-prepare-present-public-reports-topics",
  "Analyze data to determine validity, quality": "onet-1520-analyze-data-validity-quality-scientific",
  "Monitor and report incidents of infectious diseases to local and state health agencies": "onet-15215-monitor-report-incidents-infectious-diseases",
  "Collect, synthesize, analyze, manage, and report environmental data": "onet-15218-collect-synthesize-analyze-manage-report",
  "Determine data collection methods to be employed in research projects or surveys": "onet-1522-data-collection-methods-employed-research",
  "Process and review environmental permits, licenses, or related materials": "onet-15221-process-review-environmental-permits-licenses",
  "Analyze and interpret geological data, using computer software": "onet-15224-analyze-interpret-geological-data-computer",
  "Prepare charts or graphs from data samples": "onet-1523-prepare-charts-graphs-data-samples",
  "Develop the technical portions of legal documents, administrative orders, or consent decrees": "onet-1524-develop-technical-portions-legal-documents",
  "Develop programs designed to obtain the most productive, non-damaging use of land": "onet-1528-develop-programs-designed-obtain-most",
  "Record test data and prepare reports, summaries, or charts that interpret test results": "onet-1549-record-test-data-prepare-reports",
  "Perform statistical analysis of environmental data": "onet-1562-perform-statistical-analysis-environmental-data",
  "Distribute permits, closure plans, or cleanup plans": "onet-1564-distribute-permits-closure-plans-cleanup",
  "Develop or implement programs for monitoring of environmental pollution or radiation": "onet-1570-develop-implement-programs-monitoring-environmenta"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
