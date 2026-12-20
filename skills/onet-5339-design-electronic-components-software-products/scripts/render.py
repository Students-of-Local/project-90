#!/usr/bin/env python3
"""Deterministic renderer for onet-5339-design-electronic-components-software-products."""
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
  "onet-5339-design-electronic-components-software-products": "onet-5339-design-electronic-components-software-products",
  "onet-5348-prepare-documentation-containing-confidential-desc": "onet-5348-prepare-documentation-containing-confidential-desc",
  "onet-5352-prepare-engineering-sketches-specifications-constr": "onet-5352-prepare-engineering-sketches-specifications-constr",
  "onet-5354-prepare-review-maintain-maintenance-schedules": "onet-5354-prepare-review-maintain-maintenance-schedules",
  "onet-5379-examine-accidents-obtain-data-use": "onet-5379-examine-accidents-obtain-data-use",
  "onet-5447-report-any-pertinent-proper-authorities": "onet-5447-report-any-pertinent-proper-authorities",
  "onet-5448-assess-individual-child-needs-limitations": "onet-5448-assess-individual-child-needs-limitations",
  "onet-5455-maintain-student-records-special-education": "onet-5455-maintain-student-records-special-education",
  "onet-5458-design-classes-programs-meet-needs": "onet-5458-design-classes-programs-meet-needs",
  "onet-5461-collect-analyze-data-evaluate-effectiveness": "onet-5461-collect-analyze-data-evaluate-effectiveness",
  "onet-5464-prepare-publications-reports-containing-research": "onet-5464-prepare-publications-reports-containing-research",
  "onet-5465-analyze-interpret-data-increase-understanding": "onet-5465-analyze-interpret-data-increase-understanding",
  "onet-5467-collect-data-about-attitudes-values": "onet-5467-collect-data-about-attitudes-values",
  "onet-5468-develop-implement-evaluate-methods-data": "onet-5468-develop-implement-evaluate-methods-data",
  "onet-5503-create-modify-maps-graphs-diagrams": "onet-5503-create-modify-maps-graphs-diagrams",
  "onet-5504-write-present-reports-research-findings": "onet-5504-write-present-reports-research-findings",
  "onet-5505-develop-operate-maintain-geographical-computer": "onet-5505-develop-operate-maintain-geographical-computer",
  "onet-5518-develop-test-theories-interviews-newspapers": "onet-5518-develop-test-theories-interviews-newspapers",
  "onet-5520-collect-analyze-interpret-data-election": "onet-5520-collect-analyze-interpret-data-election",
  "onet-5522-evaluate-programs-policies-make-recommendations": "onet-5522-evaluate-programs-policies-make-recommendations"
}
REQ_FIELDS = {
  "onet-5339-design-electronic-components-software-products": [
    "project_id",
    "component_count",
    "unit_cost_cents",
    "design_hours",
    "hourly_rate_cents",
    "buffer_bps"
  ],
  "onet-5348-prepare-documentation-containing-confidential-desc": [
    "doc_id",
    "page_count",
    "redaction_count",
    "review_minutes_per_page",
    "reviewer_rate_cents",
    "redaction_minutes"
  ],
  "onet-5352-prepare-engineering-sketches-specifications-constr": [
    "sketch_id",
    "length_mm",
    "width_mm",
    "scale_denominator",
    "sheet_margin_mm",
    "copies"
  ],
  "onet-5354-prepare-review-maintain-maintenance-schedules": [
    "sched_id",
    "asset_count",
    "interval_days",
    "duration_hours",
    "technicians",
    "hourly_rate_cents",
    "horizon_days"
  ],
  "onet-5379-examine-accidents-obtain-data-use": [
    "event_id",
    "accident_count",
    "severity_sum",
    "lost_days",
    "employees",
    "hours_worked"
  ],
  "onet-5447-report-any-pertinent-proper-authorities": [
    "case_ref",
    "report_date",
    "severity",
    "hours_elapsed",
    "reporter_role"
  ],
  "onet-5448-assess-individual-child-needs-limitations": [
    "student_id",
    "assessment_date",
    "age_months",
    "need_score",
    "service_minutes"
  ],
  "onet-5455-maintain-student-records-special-education": [
    "record_id",
    "student_id",
    "record_date",
    "document_count",
    "confidential",
    "retention_years"
  ],
  "onet-5458-design-classes-programs-meet-needs": [
    "program_id",
    "class_size",
    "special_students",
    "staff_count",
    "budget_cents"
  ],
  "onet-5461-collect-analyze-data-evaluate-effectiveness": [
    "program_id",
    "term",
    "enrolled",
    "completed",
    "satisfaction_score",
    "cost_cents"
  ],
  "onet-5464-prepare-publications-reports-containing-research": [
    "pages",
    "words_per_page",
    "review_hours",
    "deadline_days"
  ],
  "onet-5465-analyze-interpret-data-increase-understanding": [
    "sample_size",
    "response_count",
    "strata"
  ],
  "onet-5467-collect-data-about-attitudes-values": [
    "participants",
    "questions",
    "minutes_per_question",
    "budget_cents"
  ],
  "onet-5468-develop-implement-evaluate-methods-data": [
    "items",
    "pilot_participants",
    "reliability_bps",
    "target_bps"
  ],
  "onet-5503-create-modify-maps-graphs-diagrams": [
    "width_px",
    "height_px",
    "dpi",
    "layers"
  ],
  "onet-5504-write-present-reports-research-findings": [
    "report_id",
    "pages",
    "words",
    "figures",
    "review_days"
  ],
  "onet-5505-develop-operate-maintain-geographical-computer": [
    "system_id",
    "layers",
    "users",
    "uptime_bps",
    "faults",
    "service_hours"
  ],
  "onet-5518-develop-test-theories-interviews-newspapers": [
    "theory_id",
    "hypotheses",
    "tests",
    "confirmed",
    "sample_size",
    "effect_bps"
  ],
  "onet-5520-collect-analyze-interpret-data-election": [
    "dataset_id",
    "records",
    "valid_records",
    "missing_records",
    "strata",
    "margin_bps"
  ],
  "onet-5522-evaluate-programs-policies-make-recommendations": [
    "program_id",
    "budget_cents",
    "spent_cents",
    "beneficiaries",
    "target_beneficiaries",
    "outcome_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-5339-design-electronic-components-software-products": [
    "buffer_bps",
    "component_count",
    "design_hours",
    "hourly_rate_cents",
    "project_id",
    "unit_cost_cents"
  ],
  "onet-5348-prepare-documentation-containing-confidential-desc": [
    "doc_id",
    "page_count",
    "redaction_count",
    "redaction_minutes",
    "review_minutes_per_page",
    "reviewer_rate_cents"
  ],
  "onet-5352-prepare-engineering-sketches-specifications-constr": [
    "copies",
    "length_mm",
    "scale_denominator",
    "sheet_margin_mm",
    "sketch_id",
    "width_mm"
  ],
  "onet-5354-prepare-review-maintain-maintenance-schedules": [
    "asset_count",
    "duration_hours",
    "horizon_days",
    "hourly_rate_cents",
    "interval_days",
    "sched_id",
    "technicians"
  ],
  "onet-5379-examine-accidents-obtain-data-use": [
    "accident_count",
    "employees",
    "event_id",
    "hours_worked",
    "lost_days",
    "severity_sum"
  ],
  "onet-5447-report-any-pertinent-proper-authorities": [
    "case_ref",
    "hours_elapsed",
    "report_date",
    "reporter_role",
    "severity"
  ],
  "onet-5448-assess-individual-child-needs-limitations": [
    "age_months",
    "assessment_date",
    "need_score",
    "service_minutes",
    "student_id"
  ],
  "onet-5455-maintain-student-records-special-education": [
    "confidential",
    "document_count",
    "record_date",
    "record_id",
    "retention_years",
    "student_id"
  ],
  "onet-5458-design-classes-programs-meet-needs": [
    "budget_cents",
    "class_size",
    "program_id",
    "special_students",
    "staff_count"
  ],
  "onet-5461-collect-analyze-data-evaluate-effectiveness": [
    "completed",
    "cost_cents",
    "enrolled",
    "program_id",
    "satisfaction_score",
    "term"
  ],
  "onet-5464-prepare-publications-reports-containing-research": [
    "deadline_days",
    "pages",
    "review_hours",
    "words_per_page"
  ],
  "onet-5465-analyze-interpret-data-increase-understanding": [
    "response_count",
    "sample_size",
    "strata"
  ],
  "onet-5467-collect-data-about-attitudes-values": [
    "budget_cents",
    "minutes_per_question",
    "participants",
    "questions"
  ],
  "onet-5468-develop-implement-evaluate-methods-data": [
    "items",
    "pilot_participants",
    "reliability_bps",
    "target_bps"
  ],
  "onet-5503-create-modify-maps-graphs-diagrams": [
    "dpi",
    "height_px",
    "layers",
    "width_px"
  ],
  "onet-5504-write-present-reports-research-findings": [
    "figures",
    "pages",
    "report_id",
    "review_days",
    "words"
  ],
  "onet-5505-develop-operate-maintain-geographical-computer": [
    "faults",
    "layers",
    "service_hours",
    "system_id",
    "uptime_bps",
    "users"
  ],
  "onet-5518-develop-test-theories-interviews-newspapers": [
    "confirmed",
    "effect_bps",
    "hypotheses",
    "sample_size",
    "tests",
    "theory_id"
  ],
  "onet-5520-collect-analyze-interpret-data-election": [
    "dataset_id",
    "margin_bps",
    "missing_records",
    "records",
    "strata",
    "valid_records"
  ],
  "onet-5522-evaluate-programs-policies-make-recommendations": [
    "beneficiaries",
    "budget_cents",
    "outcome_bps",
    "program_id",
    "spent_cents",
    "target_beneficiaries"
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
    def fn_render_5339(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["project_id"]); b = u.int_in(d["component_count"], 1, 100000)
        c = u.int_in(d["unit_cost_cents"], 0, 1000000000); e = u.int_in(d["design_hours"], 0, 100000)
        f = u.int_in(d["hourly_rate_cents"], 0, 10000000); g = u.int_in(d["buffer_bps"], 0, 5000)
        if None in (a, b, c, e, f, g): return u.inv(tid, "bad_input")
        x = b * c + e * f; y = u.div_he(x * g, 10000)
        return {"task_id": tid, "status": "valid", "total_cost_cents": x, "buffer_cents": y, "grand_total_cents": x + y}

    def fn_render_5348(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["doc_id"]); b = u.int_in(d["page_count"], 1, 100000)
        c = u.int_in(d["redaction_count"], 0, 100000); e = u.int_in(d["review_minutes_per_page"], 0, 10000)
        f = u.int_in(d["reviewer_rate_cents"], 0, 10000000); g = u.int_in(d["redaction_minutes"], 0, 10000)
        if None in (a, b, c, e, f, g): return u.inv(tid, "bad_input")
        x = b * e + c * g; y = u.div_he(x * f, 60)
        return {"task_id": tid, "status": "valid", "total_minutes": x, "labor_cents": y}

    def fn_render_5352(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["sketch_id"]); b = u.int_in(d["length_mm"], 1, 1000000000)
        c = u.int_in(d["width_mm"], 1, 1000000000); e = u.int_in(d["scale_denominator"], 1, 10000)
        f = u.int_in(d["sheet_margin_mm"], 0, 1000); g = u.int_in(d["copies"], 1, 10000)
        if None in (a, b, c, e, f, g): return u.inv(tid, "bad_input")
        x = u.div_he(b, e); y = u.div_he(c, e); z = (x + 2 * f) * (y + 2 * f)
        return {"task_id": tid, "status": "valid", "scaled_length_mm": x, "scaled_width_mm": y, "sheet_area_mm2": z, "total_area_mm2": z * g}

    def fn_render_5354(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["sched_id"]); b = u.int_in(d["asset_count"], 1, 100000)
        c = u.int_in(d["interval_days"], 1, 3650); e = u.int_in(d["duration_hours"], 1, 1000)
        f = u.int_in(d["technicians"], 1, 1000); g = u.int_in(d["hourly_rate_cents"], 0, 10000000)
        h = u.int_in(d["horizon_days"], 1, 36500)
        if None in (a, b, c, e, f, g, h): return u.inv(tid, "bad_input")
        x = h // c; y = b * x; z = y * e * f * g
        return {"task_id": tid, "status": "valid", "service_count_per_asset": x, "total_service_count": y, "labor_cents": z}

    def fn_render_5379(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(not isinstance(k, str) for k in d): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["event_id"]); b = u.int_in(d["accident_count"], 0, 100000)
        c = u.int_in(d["severity_sum"], 0, 1000000000); e = u.int_in(d["lost_days"], 0, 1000000000)
        f = u.int_in(d["employees"], 1, 1000000); g = u.int_in(d["hours_worked"], 1, 1000000000)
        if None in (a, b, c, e, f, g): return u.inv(tid, "bad_input")
        x = u.div_he(b * 200000, g); y = u.div_he(e * 200000, g); z = u.div_he(c, b) if b else 0
        return {"task_id": tid, "status": "valid", "event_rate": x, "severity_rate": y, "avg_severity": z}

    RENDER_FNS = {
        "onet-5339-design-electronic-components-software-products": fn_render_5339,
        "onet-5348-prepare-documentation-containing-confidential-desc": fn_render_5348,
        "onet-5352-prepare-engineering-sketches-specifications-constr": fn_render_5352,
        "onet-5354-prepare-review-maintain-maintenance-schedules": fn_render_5354,
        "onet-5379-examine-accidents-obtain-data-use": fn_render_5379,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_t1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["case_ref"]); b = u.parse_date(d["report_date"])
        c = u.int_in(d["severity"], 1, 5); e = u.int_in(d["hours_elapsed"], 0, 720)
        f = u.str_id(d["reporter_role"])
        if a is None or b is None or c is None or e is None or f is None: return u.inv(tid, "bad_input")
        dl = 24 if c >= 4 else (48 if c == 3 else 72)
        return {"task_id": tid, "status": "valid", "deadline_hours": dl, "timely": e <= dl, "priority_bps": 10000 - c * 1000}

    def fn_render_t2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["student_id"]); b = u.parse_date(d["assessment_date"])
        c = u.int_in(d["age_months"], 0, 216); e = u.int_in(d["need_score"], 0, 100)
        f = u.int_in(d["service_minutes"], 0, 600)
        if a is None or b is None or c is None or e is None or f is None: return u.inv(tid, "bad_input")
        rec = min(600, e * 3)
        adq = 10000 if rec == 0 else u.div_he(f * 10000, rec)
        return {"task_id": tid, "status": "valid", "recommended_minutes": rec, "gap_minutes": rec - f, "adequacy_bps": adq}

    def fn_render_t3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["record_id"]); b = u.str_id(d["student_id"])
        c = u.parse_date(d["record_date"]); e = u.int_in(d["document_count"], 0, 100)
        g = d["confidential"]; h = u.int_in(d["retention_years"], 1, 30)
        if a is None or b is None or c is None or e is None or type(g) is not bool or h is None: return u.inv(tid, "bad_input")
        comp = min(10000, e * 100)
        return {"task_id": tid, "status": "valid", "retention_until_year": c.year + h, "compliance_bps": comp, "audit_required": g and e > 0}

    def fn_render_t4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["program_id"]); b = u.int_in(d["class_size"], 1, 40)
        c = u.int_in(d["special_students"], 0, 40); e = u.int_in(d["staff_count"], 1, 10)
        f = u.int_in(d["budget_cents"], 0, 100000000)
        if a is None or b is None or c is None or e is None or f is None: return u.inv(tid, "bad_input")
        if c > b: return u.inv(tid, "bad_input")
        ratio = u.div_he(c * 10000, b)
        sps = u.div_he(e * 10000, b)
        bps = u.div_he(f, b)
        return {"task_id": tid, "status": "valid", "ratio_bps": ratio, "staff_per_student_bps": sps, "budget_per_student_cents": bps, "adequate": ratio <= 5000 and sps >= 500}

    def fn_render_t5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["program_id"]); b = u.str_id(d["term"])
        c = u.int_in(d["enrolled"], 0, 10000); e = u.int_in(d["completed"], 0, 10000)
        f = u.int_in(d["satisfaction_score"], 0, 100); g = u.int_in(d["cost_cents"], 0, 1000000000)
        if a is None or b is None or c is None or e is None or f is None or g is None: return u.inv(tid, "bad_input")
        if e > c: return u.inv(tid, "bad_input")
        comp = 0 if c == 0 else u.div_he(e * 10000, c)
        cpc = 0 if e == 0 else u.div_he(g, e)
        eff = u.div_he(comp * f, 100)
        return {"task_id": tid, "status": "valid", "completion_bps": comp, "cost_per_completion_cents": cpc, "effectiveness_bps": eff}

    RENDER_FNS = {
        "onet-5447-report-any-pertinent-proper-authorities": fn_render_t1,
        "onet-5448-assess-individual-child-needs-limitations": fn_render_t2,
        "onet-5455-maintain-student-records-special-education": fn_render_t3,
        "onet-5458-design-classes-programs-meet-needs": fn_render_t4,
        "onet-5461-collect-analyze-data-evaluate-effectiveness": fn_render_t5,
    }
    return RENDER_FNS


def _init_b2():
    import datetime

    from typing import Any

    def fn_render_5464(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("pages", "words_per_page", "review_hours", "deadline_days")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        pages = u.int_in(d["pages"], 1, 2000)
        wpp = u.int_in(d["words_per_page"], 100, 2000)
        rh = u.int_in(d["review_hours"], 0, 10000)
        dd = u.int_in(d["deadline_days"], 1, 3650)
        if pages is None or wpp is None or rh is None or dd is None:
            return u.inv(tid, "bad_input")
        total_words = pages * wpp
        required_hours = (total_words + 499) // 500
        slack_hours = dd * 8 - required_hours
        if rh < required_hours or slack_hours < 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_words": total_words, "required_hours": required_hours, "slack_hours": slack_hours}

    def fn_render_5465(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sample_size", "response_count", "strata")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        ss = u.int_in(d["sample_size"], 1, 1000000)
        rc = u.int_in(d["response_count"], 0, 1000000)
        st = u.int_in(d["strata"], 1, 100)
        if ss is None or rc is None or st is None:
            return u.inv(tid, "bad_input")
        if rc > ss:
            return u.inv(tid, "bad_input")
        rate = u.div_he(rc * 10000, ss)
        per = u.div_he(rc, st)
        return {"task_id": tid, "status": "valid", "response_rate_bps": rate, "per_stratum": per, "adequate": rate >= 5000}

    def fn_render_5467(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("participants", "questions", "minutes_per_question", "budget_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        pa = u.int_in(d["participants"], 1, 10000)
        qu = u.int_in(d["questions"], 1, 500)
        mp = u.int_in(d["minutes_per_question"], 1, 120)
        bu = u.int_in(d["budget_cents"], 0, 100000000)
        if pa is None or qu is None or mp is None or bu is None:
            return u.inv(tid, "bad_input")
        tm = pa * qu * mp
        cc = tm * 50
        return {"task_id": tid, "status": "valid", "total_minutes": tm, "cost_cents": cc, "budget_ok": cc <= bu}

    def fn_render_5468(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("items", "pilot_participants", "reliability_bps", "target_bps")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        it = u.int_in(d["items"], 1, 1000)
        pp = u.int_in(d["pilot_participants"], 1, 10000)
        rb = u.int_in(d["reliability_bps"], 0, 10000)
        tb = u.int_in(d["target_bps"], 0, 10000)
        if it is None or pp is None or rb is None or tb is None:
            return u.inv(tid, "bad_input")
        mp = (it * 5 + 99) // 100
        return {"task_id": tid, "status": "valid", "min_pilot": mp, "pilot_ok": pp >= mp, "reliability_ok": rb >= tb, "gap_bps": rb - tb}

    def fn_render_5503(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("width_px", "height_px", "dpi", "layers")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        w = u.int_in(d["width_px"], 1, 20000)
        h = u.int_in(d["height_px"], 1, 20000)
        dp = u.int_in(d["dpi"], 1, 2400)
        la = u.int_in(d["layers"], 1, 100)
        if w is None or h is None or dp is None or la is None:
            return u.inv(tid, "bad_input")
        px = w * h
        if px > 100000000:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "print_width_tenths": u.div_he(w * 10, dp), "print_height_tenths": u.div_he(h * 10, dp), "pixels": px, "layers": la}

    RENDER_FNS = {
        "onet-5464-prepare-publications-reports-containing-research": fn_render_5464,
        "onet-5465-analyze-interpret-data-increase-understanding": fn_render_5465,
        "onet-5467-collect-data-about-attitudes-values": fn_render_5467,
        "onet-5468-develop-implement-evaluate-methods-data": fn_render_5468,
        "onet-5503-create-modify-maps-graphs-diagrams": fn_render_5503,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_5504(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("report_id", "pages", "words", "figures", "review_days")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["report_id"])
        pages = u.int_in(d["pages"], 1, 500)
        words = u.int_in(d["words"], 1, 200000)
        figs = u.int_in(d["figures"], 0, 200)
        days = u.int_in(d["review_days"], 0, 365)
        if rid is None or pages is None or words is None or figs is None or days is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "report_id": rid,
                "words_per_page": u.div_he(words, pages),
                "figure_rate_bps": u.div_he(figs * 10000, pages),
                "review_days": days}

    def fn_render_5505(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("system_id", "layers", "users", "uptime_bps", "faults", "service_hours")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d["system_id"])
        layers = u.int_in(d["layers"], 1, 1000)
        users = u.int_in(d["users"], 1, 100000)
        uptime = u.int_in(d["uptime_bps"], 0, 10000)
        faults = u.int_in(d["faults"], 0, 1000)
        hours = u.int_in(d["service_hours"], 0, 10000)
        if sid is None or layers is None or users is None or uptime is None or faults is None or hours is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "system_id": sid,
                "availability_bps": uptime,
                "fault_rate_bps": u.div_he(faults * 10000, users),
                "service_per_layer_bps": u.div_he(hours * 10000, layers)}

    def fn_render_5518(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("theory_id", "hypotheses", "tests", "confirmed", "sample_size", "effect_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        th = u.str_id(d["theory_id"])
        hyp = u.int_in(d["hypotheses"], 1, 1000)
        tests = u.int_in(d["tests"], 1, 10000)
        conf = u.int_in(d["confirmed"], 0, 10000)
        sample = u.int_in(d["sample_size"], 1, 1000000)
        effect = u.int_in(d["effect_bps"], -10000, 10000)
        if th is None or hyp is None or tests is None or conf is None or sample is None or effect is None:
            return u.inv(tid, "bad_input")
        if conf > tests:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "theory_id": th,
                "confirmation_bps": u.div_he(conf * 10000, tests),
                "effect_per_test_bps": u.div_he(effect, tests),
                "sample_size": sample}

    def fn_render_5520(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dataset_id", "records", "valid_records", "missing_records", "strata", "margin_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        did = u.str_id(d["dataset_id"])
        rec = u.int_in(d["records"], 1, 10000000)
        val = u.int_in(d["valid_records"], 0, 10000000)
        mis = u.int_in(d["missing_records"], 0, 10000000)
        strata = u.int_in(d["strata"], 1, 1000)
        margin = u.int_in(d["margin_bps"], 0, 10000)
        if did is None or rec is None or val is None or mis is None or strata is None or margin is None:
            return u.inv(tid, "bad_input")
        if val > rec or mis > rec or val + mis > rec:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "dataset_id": did,
                "completeness_bps": u.div_he(val * 10000, rec),
                "missing_bps": u.div_he(mis * 10000, rec),
                "margin_per_stratum_bps": u.div_he(margin, strata)}

    def fn_render_5522(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("program_id", "budget_cents", "spent_cents", "beneficiaries", "target_beneficiaries", "outcome_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["program_id"])
        budget = u.int_in(d["budget_cents"], 1, 10 ** 12)
        spent = u.int_in(d["spent_cents"], 0, 10 ** 12)
        ben = u.int_in(d["beneficiaries"], 0, 10 ** 9)
        tgt = u.int_in(d["target_beneficiaries"], 1, 10 ** 9)
        outc = u.int_in(d["outcome_bps"], 0, 10000)
        if pid is None or budget is None or spent is None or ben is None or tgt is None or outc is None:
            return u.inv(tid, "bad_input")
        if spent > budget or ben > tgt:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "program_id": pid,
                "burn_rate_bps": u.div_he(spent * 10000, budget),
                "reach_bps": u.div_he(ben * 10000, tgt),
                "outcome_bps": outc}

    RENDER_FNS = {
        "onet-5504-write-present-reports-research-findings": fn_render_5504,
        "onet-5505-develop-operate-maintain-geographical-computer": fn_render_5505,
        "onet-5518-develop-test-theories-interviews-newspapers": fn_render_5518,
        "onet-5520-collect-analyze-interpret-data-election": fn_render_5520,
        "onet-5522-evaluate-programs-policies-make-recommendations": fn_render_5522,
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
