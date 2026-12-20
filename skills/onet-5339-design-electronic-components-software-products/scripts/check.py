#!/usr/bin/env python3
"""Clean-room independent verifier for onet-5339-design-electronic-components-software-products."""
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
    def fn_check_5339(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d]
        if need: return u.need(tid, need)
        pid = u.str_id(d["project_id"])
        nums = []
        for f, lo, hi in (("component_count", 1, 100000), ("unit_cost_cents", 0, 1000000000), ("design_hours", 0, 100000), ("hourly_rate_cents", 0, 10000000), ("buffer_bps", 0, 5000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums.append(v)
        if pid is None: return u.inv(tid, "bad_input")
        base = nums[0] * nums[1] + nums[2] * nums[3]
        buf = u.div_he(base * nums[4], 10000)
        return {"task_id": tid, "status": "valid", "total_cost_cents": base, "buffer_cents": buf, "grand_total_cents": base + buf}

    def fn_check_5348(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d]
        if need: return u.need(tid, need)
        did = u.str_id(d["doc_id"])
        nums = []
        for f, lo, hi in (("page_count", 1, 100000), ("redaction_count", 0, 100000), ("review_minutes_per_page", 0, 10000), ("reviewer_rate_cents", 0, 10000000), ("redaction_minutes", 0, 10000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums.append(v)
        if did is None: return u.inv(tid, "bad_input")
        mins = nums[0] * nums[2] + nums[1] * nums[4]
        pay = u.div_he(mins * nums[3], 60)
        return {"task_id": tid, "status": "valid", "total_minutes": mins, "labor_cents": pay}

    def fn_check_5352(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d]
        if need: return u.need(tid, need)
        sid = u.str_id(d["sketch_id"])
        nums = []
        for f, lo, hi in (("length_mm", 1, 1000000000), ("width_mm", 1, 1000000000), ("scale_denominator", 1, 10000), ("sheet_margin_mm", 0, 1000), ("copies", 1, 10000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums.append(v)
        if sid is None: return u.inv(tid, "bad_input")
        sl = u.div_he(nums[0], nums[2]); sw = u.div_he(nums[1], nums[2])
        area = (sl + 2 * nums[3]) * (sw + 2 * nums[3])
        return {"task_id": tid, "status": "valid", "scaled_length_mm": sl, "scaled_width_mm": sw, "sheet_area_mm2": area, "total_area_mm2": area * nums[4]}

    def fn_check_5354(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d]
        if need: return u.need(tid, need)
        sid = u.str_id(d["sched_id"])
        nums = []
        for f, lo, hi in (("asset_count", 1, 100000), ("interval_days", 1, 3650), ("duration_hours", 1, 1000), ("technicians", 1, 1000), ("hourly_rate_cents", 0, 10000000), ("horizon_days", 1, 36500)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums.append(v)
        if sid is None: return u.inv(tid, "bad_input")
        per = nums[5] // nums[1]; total = nums[0] * per
        pay = total * nums[2] * nums[3] * nums[4]
        return {"task_id": tid, "status": "valid", "service_count_per_asset": per, "total_service_count": total, "labor_cents": pay}

    def fn_check_5379(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d]
        if need: return u.need(tid, need)
        eid = u.str_id(d["event_id"])
        nums = []
        for f, lo, hi in (("accident_count", 0, 100000), ("severity_sum", 0, 1000000000), ("lost_days", 0, 1000000000), ("employees", 1, 1000000), ("hours_worked", 1, 1000000000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums.append(v)
        if eid is None: return u.inv(tid, "bad_input")
        er = u.div_he(nums[0] * 200000, nums[4]); sr = u.div_he(nums[2] * 200000, nums[4])
        avg = u.div_he(nums[1], nums[0]) if nums[0] else 0
        return {"task_id": tid, "status": "valid", "event_rate": er, "severity_rate": sr, "avg_severity": avg}

    CHECK_FNS = {
        "onet-5339-design-electronic-components-software-products": fn_check_5339,
        "onet-5348-prepare-documentation-containing-confidential-desc": fn_check_5348,
        "onet-5352-prepare-engineering-sketches-specifications-constr": fn_check_5352,
        "onet-5354-prepare-review-maintain-maintenance-schedules": fn_check_5354,
        "onet-5379-examine-accidents-obtain-data-use": fn_check_5379,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_t1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        vals = [u.str_id(d["case_ref"]), u.parse_date(d["report_date"]), u.int_in(d["severity"], 1, 5), u.int_in(d["hours_elapsed"], 0, 720), u.str_id(d["reporter_role"])]
        if any(v is None for v in vals): return u.inv(tid, "bad_input")
        sev = vals[2]; hrs = vals[3]
        if sev >= 4: dl = 24
        elif sev == 3: dl = 48
        else: dl = 72
        return {"task_id": tid, "status": "valid", "deadline_hours": dl, "timely": hrs <= dl, "priority_bps": 10000 - sev * 1000}

    def fn_check_t2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        vals = [u.str_id(d["student_id"]), u.parse_date(d["assessment_date"]), u.int_in(d["age_months"], 0, 216), u.int_in(d["need_score"], 0, 100), u.int_in(d["service_minutes"], 0, 600)]
        if any(v is None for v in vals): return u.inv(tid, "bad_input")
        need = vals[3]; svc = vals[4]
        rec = need * 3
        if rec > 600: rec = 600
        adq = 10000 if rec == 0 else u.div_he(svc * 10000, rec)
        return {"task_id": tid, "status": "valid", "recommended_minutes": rec, "gap_minutes": rec - svc, "adequacy_bps": adq}

    def fn_check_t3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        vals = [u.str_id(d["record_id"]), u.str_id(d["student_id"]), u.parse_date(d["record_date"]), u.int_in(d["document_count"], 0, 100), u.int_in(d["retention_years"], 1, 30)]
        if any(v is None for v in vals): return u.inv(tid, "bad_input")
        conf = d["confidential"]
        if type(conf) is not bool: return u.inv(tid, "bad_input")
        docs = vals[3]; yrs = vals[4]; dt = vals[2]
        comp = docs * 100
        if comp > 10000: comp = 10000
        return {"task_id": tid, "status": "valid", "retention_until_year": dt.year + yrs, "compliance_bps": comp, "audit_required": conf and docs > 0}

    def fn_check_t4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        vals = [u.str_id(d["program_id"]), u.int_in(d["class_size"], 1, 40), u.int_in(d["special_students"], 0, 40), u.int_in(d["staff_count"], 1, 10), u.int_in(d["budget_cents"], 0, 100000000)]
        if any(v is None for v in vals): return u.inv(tid, "bad_input")
        cs = vals[1]; ss = vals[2]; st = vals[3]; bud = vals[4]
        if ss > cs: return u.inv(tid, "bad_input")
        ratio = u.div_he(ss * 10000, cs)
        sps = u.div_he(st * 10000, cs)
        bps = u.div_he(bud, cs)
        return {"task_id": tid, "status": "valid", "ratio_bps": ratio, "staff_per_student_bps": sps, "budget_per_student_cents": bps, "adequate": ratio <= 5000 and sps >= 500}

    def fn_check_t5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        vals = [u.str_id(d["program_id"]), u.str_id(d["term"]), u.int_in(d["enrolled"], 0, 10000), u.int_in(d["completed"], 0, 10000), u.int_in(d["satisfaction_score"], 0, 100), u.int_in(d["cost_cents"], 0, 1000000000)]
        if any(v is None for v in vals): return u.inv(tid, "bad_input")
        enr = vals[2]; done = vals[3]; sat = vals[4]; cost = vals[5]
        if done > enr: return u.inv(tid, "bad_input")
        comp = 0 if enr == 0 else u.div_he(done * 10000, enr)
        cpc = 0 if done == 0 else u.div_he(cost, done)
        eff = u.div_he(comp * sat, 100)
        return {"task_id": tid, "status": "valid", "completion_bps": comp, "cost_per_completion_cents": cpc, "effectiveness_bps": eff}

    CHECK_FNS = {
        "onet-5447-report-any-pertinent-proper-authorities": fn_check_t1,
        "onet-5448-assess-individual-child-needs-limitations": fn_check_t2,
        "onet-5455-maintain-student-records-special-education": fn_check_t3,
        "onet-5458-design-classes-programs-meet-needs": fn_check_t4,
        "onet-5461-collect-analyze-data-evaluate-effectiveness": fn_check_t5,
    }
    return CHECK_FNS


def _init_b2():
    import datetime

    from typing import Any

    def fn_check_5464(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("pages", "words_per_page", "review_hours", "deadline_days")
        miss = []
        for k in keys:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        p = u.int_in(d["pages"], 1, 2000)
        w = u.int_in(d["words_per_page"], 100, 2000)
        r = u.int_in(d["review_hours"], 0, 10000)
        dl = u.int_in(d["deadline_days"], 1, 3650)
        if p is None or w is None or r is None or dl is None:
            return u.inv(tid, "bad_input")
        tw = p * w
        req_h = (tw - 1) // 500 + 1
        slack = dl * 8 - req_h
        if r < req_h or slack < 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_words": tw, "required_hours": req_h, "slack_hours": slack}

    def fn_check_5465(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("sample_size", "response_count", "strata")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        n = u.int_in(d["sample_size"], 1, 1000000)
        k = u.int_in(d["response_count"], 0, 1000000)
        s = u.int_in(d["strata"], 1, 100)
        if n is None or k is None or s is None or k > n:
            return u.inv(tid, "bad_input")
        r = u.div_he(k * 10000, n)
        p = u.div_he(k, s)
        return {"task_id": tid, "status": "valid", "response_rate_bps": r, "per_stratum": p, "adequate": r >= 5000}

    def fn_check_5467(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("participants", "questions", "minutes_per_question", "budget_cents")
        lack = []
        for nm in names:
            if nm not in d or d[nm] is None:
                lack.append(nm)
        if lack:
            return u.need(tid, lack)
        a = u.int_in(d["participants"], 1, 10000)
        b = u.int_in(d["questions"], 1, 500)
        c = u.int_in(d["minutes_per_question"], 1, 120)
        e = u.int_in(d["budget_cents"], 0, 100000000)
        if a is None or b is None or c is None or e is None:
            return u.inv(tid, "bad_input")
        mins = a * b * c
        cost = mins * 50
        return {"task_id": tid, "status": "valid", "total_minutes": mins, "cost_cents": cost, "budget_ok": cost <= e}

    def fn_check_5468(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("items", "pilot_participants", "reliability_bps", "target_bps")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        i = u.int_in(d["items"], 1, 1000)
        p = u.int_in(d["pilot_participants"], 1, 10000)
        r = u.int_in(d["reliability_bps"], 0, 10000)
        t = u.int_in(d["target_bps"], 0, 10000)
        if i is None or p is None or r is None or t is None:
            return u.inv(tid, "bad_input")
        minp = (i * 5 - 1) // 100 + 1
        return {"task_id": tid, "status": "valid", "min_pilot": minp, "pilot_ok": p >= minp, "reliability_ok": r >= t, "gap_bps": r - t}

    def fn_check_5503(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("width_px", "height_px", "dpi", "layers")
        lack = [nm for nm in names if nm not in d or d[nm] is None]
        if lack:
            return u.need(tid, lack)
        x = u.int_in(d["width_px"], 1, 20000)
        y = u.int_in(d["height_px"], 1, 20000)
        z = u.int_in(d["dpi"], 1, 2400)
        l = u.int_in(d["layers"], 1, 100)
        if x is None or y is None or z is None or l is None:
            return u.inv(tid, "bad_input")
        area = x * y
        if area > 100000000:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "print_width_tenths": u.div_he(x * 10, z), "print_height_tenths": u.div_he(y * 10, z), "pixels": area, "layers": l}

    CHECK_FNS = {
        "onet-5464-prepare-publications-reports-containing-research": fn_check_5464,
        "onet-5465-analyze-interpret-data-increase-understanding": fn_check_5465,
        "onet-5467-collect-data-about-attitudes-values": fn_check_5467,
        "onet-5468-develop-implement-evaluate-methods-data": fn_check_5468,
        "onet-5503-create-modify-maps-graphs-diagrams": fn_check_5503,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_5504(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        keys = ("report_id", "pages", "words", "figures", "review_days")
        absent = []
        for k in keys:
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        a = u.str_id(d["report_id"])
        b = u.int_in(d["pages"], 1, 500)
        c = u.int_in(d["words"], 1, 200000)
        e = u.int_in(d["figures"], 0, 200)
        f = u.int_in(d["review_days"], 0, 365)
        if a is None or b is None or c is None or e is None or f is None:
            return u.inv(tid, "bad_input")
        out = {}
        out["task_id"] = tid
        out["status"] = "valid"
        out["report_id"] = a
        out["words_per_page"] = u.div_he(c, b)
        out["figure_rate_bps"] = u.div_he(e * 10000, b)
        out["review_days"] = f
        return out

    def fn_check_5505(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("system_id", "layers", "users", "uptime_bps", "faults", "service_hours")
        missing = []
        for name in need:
            if name not in d or d[name] is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        v0 = u.str_id(d["system_id"])
        v1 = u.int_in(d["layers"], 1, 1000)
        v2 = u.int_in(d["users"], 1, 100000)
        v3 = u.int_in(d["uptime_bps"], 0, 10000)
        v4 = u.int_in(d["faults"], 0, 1000)
        v5 = u.int_in(d["service_hours"], 0, 10000)
        if None in (v0, v1, v2, v3, v4, v5):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "system_id": v0,
                "availability_bps": v3,
                "fault_rate_bps": u.div_he(v4 * 10000, v2),
                "service_per_layer_bps": u.div_he(v5 * 10000, v1)}

    def fn_check_5518(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("theory_id", "hypotheses", "tests", "confirmed", "sample_size", "effect_bps")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        a = u.str_id(d["theory_id"])
        b = u.int_in(d["hypotheses"], 1, 1000)
        c = u.int_in(d["tests"], 1, 10000)
        e = u.int_in(d["confirmed"], 0, 10000)
        f = u.int_in(d["sample_size"], 1, 1000000)
        g = u.int_in(d["effect_bps"], -10000, 10000)
        if a is None or b is None or c is None or e is None or f is None or g is None:
            return u.inv(tid, "bad_input")
        if e > c:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "theory_id": a,
                "confirmation_bps": u.div_he(e * 10000, c),
                "effect_per_test_bps": u.div_he(g, c),
                "sample_size": f}

    def fn_check_5520(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dataset_id", "records", "valid_records", "missing_records", "strata", "margin_bps")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        x0 = u.str_id(d["dataset_id"])
        x1 = u.int_in(d["records"], 1, 10000000)
        x2 = u.int_in(d["valid_records"], 0, 10000000)
        x3 = u.int_in(d["missing_records"], 0, 10000000)
        x4 = u.int_in(d["strata"], 1, 1000)
        x5 = u.int_in(d["margin_bps"], 0, 10000)
        if x0 is None or x1 is None or x2 is None or x3 is None or x4 is None or x5 is None:
            return u.inv(tid, "bad_input")
        if x2 > x1 or x3 > x1 or x2 + x3 > x1:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid", "dataset_id": x0}
        out["completeness_bps"] = u.div_he(x2 * 10000, x1)
        out["missing_bps"] = u.div_he(x3 * 10000, x1)
        out["margin_per_stratum_bps"] = u.div_he(x5, x4)
        return out

    def fn_check_5522(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        spec = (("program_id", None), ("budget_cents", (1, 10 ** 12)), ("spent_cents", (0, 10 ** 12)),
                ("beneficiaries", (0, 10 ** 9)), ("target_beneficiaries", (1, 10 ** 9)),
                ("outcome_bps", (0, 10000)))
        gaps = []
        for name, _rng in spec:
            if name not in d or d[name] is None:
                gaps.append(name)
        if gaps:
            return u.need(tid, gaps)
        vals = {}
        for name, rng in spec:
            if rng is None:
                vals[name] = u.str_id(d[name])
            else:
                vals[name] = u.int_in(d[name], rng[0], rng[1])
        for name, _rng in spec:
            if vals[name] is None:
                return u.inv(tid, "bad_input")
        if vals["spent_cents"] > vals["budget_cents"] or vals["beneficiaries"] > vals["target_beneficiaries"]:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid", "program_id": vals["program_id"]}
        res["burn_rate_bps"] = u.div_he(vals["spent_cents"] * 10000, vals["budget_cents"])
        res["reach_bps"] = u.div_he(vals["beneficiaries"] * 10000, vals["target_beneficiaries"])
        res["outcome_bps"] = vals["outcome_bps"]
        return res

    CHECK_FNS = {
        "onet-5504-write-present-reports-research-findings": fn_check_5504,
        "onet-5505-develop-operate-maintain-geographical-computer": fn_check_5505,
        "onet-5518-develop-test-theories-interviews-newspapers": fn_check_5518,
        "onet-5520-collect-analyze-interpret-data-election": fn_check_5520,
        "onet-5522-evaluate-programs-policies-make-recommendations": fn_check_5522,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Design electronic components, software, products, or systems for commercial, industrial, medical, military": "onet-5339-design-electronic-components-software-products",
  "Prepare documentation containing information such as confidential descriptions or specifications of proprietary": "onet-5348-prepare-documentation-containing-confidential-desc",
  "Prepare engineering sketches or specifications for construction, relocation, or installation of equipment": "onet-5352-prepare-engineering-sketches-specifications-constr",
  "Prepare, review, or maintain maintenance schedules, design documentation, or operational reports or charts": "onet-5354-prepare-review-maintain-maintenance-schedules",
  "Examine accidents to obtain data for use in design of preventive measures": "onet-5379-examine-accidents-obtain-data-use",
  "Report any pertinent information to the proper authorities in cases of child endangerment, neglect, or abuse": "onet-5447-report-any-pertinent-proper-authorities",
  "Assess an individual child's needs, limitations, and potential": "onet-5448-assess-individual-child-needs-limitations",
  "Maintain student records, including special education reports, confidential records, records of services provided": "onet-5455-maintain-student-records-special-education",
  "Design classes and programs to meet the needs of special students": "onet-5458-design-classes-programs-meet-needs",
  "Collect and analyze data to evaluate the effectiveness of academic programs and other services": "onet-5461-collect-analyze-data-evaluate-effectiveness",
  "Prepare publications and reports containing research findings": "onet-5464-prepare-publications-reports-containing-research",
  "Analyze and interpret data to increase the understanding of human social behavior": "onet-5465-analyze-interpret-data-increase-understanding",
  "Collect data about the attitudes, values, and behaviors of people in groups": "onet-5467-collect-data-about-attitudes-values",
  "Develop, implement, and evaluate methods of data collection, such as questionnaires or interviews": "onet-5468-develop-implement-evaluate-methods-data",
  "Create and modify maps, graphs, or diagrams": "onet-5503-create-modify-maps-graphs-diagrams",
  "Write and present reports of research findings": "onet-5504-write-present-reports-research-findings",
  "Develop, operate, and maintain geographical information computer systems": "onet-5505-develop-operate-maintain-geographical-computer",
  "Develop and test theories": "onet-5518-develop-test-theories-interviews-newspapers",
  "Collect, analyze, and interpret data": "onet-5520-collect-analyze-interpret-data-election",
  "Evaluate programs and policies, and make related recommendations to institutions and organizations": "onet-5522-evaluate-programs-policies-make-recommendations"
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
