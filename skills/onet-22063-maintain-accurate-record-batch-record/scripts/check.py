#!/usr/bin/env python3
"""Clean-room independent verifier for onet-22063-maintain-accurate-record-batch-record."""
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
  "onet-22063-maintain-accurate-record-batch-record": "onet-22063-maintain-accurate-record-batch-record",
  "onet-22065-prepare-capability-data-training-documentation": "onet-22065-prepare-capability-data-training-documentation",
  "onet-22071-analyze-estimate-production-costs-labor": "onet-22071-analyze-estimate-production-costs-labor",
  "onet-22075-conduct-failure-analyses-document-results": "onet-22075-conduct-failure-analyses-document-results",
  "onet-22083-prepare-equipment-inspection-schedules-reliabilit": "onet-22083-prepare-equipment-inspection-schedules-reliabilit",
  "onet-22085-prepare-specifications-designs-sketches-machines": "onet-22085-prepare-specifications-designs-sketches-machines",
  "onet-22088-analyze-test-data-identify-defects": "onet-22088-analyze-test-data-identify-defects",
  "onet-22100-verify-part-dimensions-clearances-precision": "onet-22100-verify-part-dimensions-clearances-precision",
  "onet-22102-write-submit-reports-about-results": "onet-22102-write-submit-reports-about-results",
  "onet-22104-check-layers-maps-accuracy-identifying": "onet-22104-check-layers-maps-accuracy-identifying",
  "onet-22105-design-develop-databases-include-geographic": "onet-22105-design-develop-databases-include-geographic",
  "onet-22106-monitor-mapping-updating-maps-accuracy": "onet-22106-monitor-mapping-updating-maps-accuracy",
  "onet-22110-identify-compile-database-create-requested": "onet-22110-identify-compile-database-create-requested",
  "onet-22112-compare-survey-computations-applicable-standards": "onet-22112-compare-survey-computations-applicable-standards",
  "onet-22113-analyze-aerial-photographs-detect-interpret": "onet-22113-analyze-aerial-photographs-detect-interpret",
  "onet-22227-prepare-develop-maintain-maps-databases": "onet-22227-prepare-develop-maintain-maps-databases",
  "onet-22228-prepare-maintain-update-files-records": "onet-22228-prepare-maintain-update-files-records",
  "onet-22229-research-compile-analyze-organize-maps": "onet-22229-research-compile-analyze-organize-maps",
  "onet-22232-collect-make-judgments-observation-interviews": "onet-22232-collect-make-judgments-observation-interviews",
  "onet-22237-compare-findings-one-site-archeological": "onet-22237-compare-findings-one-site-archeological"
}
REQ_FIELDS = {
  "onet-22063-maintain-accurate-record-batch-record": [
    "batch_id",
    "units",
    "reject_units",
    "record_date"
  ],
  "onet-22065-prepare-capability-data-training-documentation": [
    "process_id",
    "trainees",
    "completed",
    "materials_count",
    "ready_date"
  ],
  "onet-22071-analyze-estimate-production-costs-labor": [
    "labor_cents",
    "equipment_cents",
    "space_cents",
    "overhead_bps",
    "units"
  ],
  "onet-22075-conduct-failure-analyses-document-results": [
    "failure_id",
    "fail_count",
    "downtime_minutes",
    "severity",
    "corrective_done"
  ],
  "onet-22083-prepare-equipment-inspection-schedules-reliabilit": [
    "equipment_id",
    "interval_days",
    "last_inspection",
    "horizon_days",
    "priority"
  ],
  "onet-22085-prepare-specifications-designs-sketches-machines": [
    "length_mm",
    "width_mm",
    "height_mm",
    "tolerance_mm"
  ],
  "onet-22088-analyze-test-data-identify-defects": [
    "sample_count",
    "defect_count",
    "max_defect_bps"
  ],
  "onet-22100-verify-part-dimensions-clearances-precision": [
    "measured_um",
    "nominal_um",
    "tol_plus_um",
    "tol_minus_um"
  ],
  "onet-22102-write-submit-reports-about-results": [
    "total_points",
    "passed_points",
    "max_fail_points"
  ],
  "onet-22104-check-layers-maps-accuracy-identifying": [
    "layer_count",
    "checked_layers",
    "error_count",
    "corrected_count"
  ],
  "onet-22105-design-develop-databases-include-geographic": [
    "parcel_id",
    "area_m2",
    "elev_m",
    "crs_code"
  ],
  "onet-22106-monitor-mapping-updating-maps-accuracy": [
    "map_id",
    "checked_date",
    "feature_count",
    "error_m",
    "limit_m"
  ],
  "onet-22110-identify-compile-database-create-requested": [
    "request_id",
    "map_scale",
    "sheet_count",
    "area_km2"
  ],
  "onet-22112-compare-survey-computations-applicable-standards": [
    "survey_id",
    "closure_mm",
    "allow_mm",
    "points"
  ],
  "onet-22113-analyze-aerial-photographs-detect-interpret": [
    "photo_id",
    "frame_count",
    "target_count",
    "resolution_cm"
  ],
  "onet-22227-prepare-develop-maintain-maps-databases": [
    "map_count",
    "layer_count",
    "update_days",
    "error_count",
    "area_ha"
  ],
  "onet-22228-prepare-maintain-update-files-records": [
    "record_count",
    "updated_count",
    "stale_days",
    "parcel_count",
    "missing_count"
  ],
  "onet-22229-research-compile-analyze-organize-maps": [
    "source_count",
    "verified_count",
    "report_pages",
    "map_sheets",
    "conflict_count"
  ],
  "onet-22232-collect-make-judgments-observation-interviews": [
    "observation_count",
    "interview_count",
    "document_count",
    "confirmed_count"
  ],
  "onet-22237-compare-findings-one-site-archeological": [
    "site_count",
    "artifact_count",
    "match_count",
    "diff_count",
    "period_span"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-22063-maintain-accurate-record-batch-record": [
    "batch_id",
    "record_date",
    "reject_units",
    "units"
  ],
  "onet-22065-prepare-capability-data-training-documentation": [
    "completed",
    "materials_count",
    "process_id",
    "ready_date",
    "trainees"
  ],
  "onet-22071-analyze-estimate-production-costs-labor": [
    "equipment_cents",
    "labor_cents",
    "overhead_bps",
    "space_cents",
    "units"
  ],
  "onet-22075-conduct-failure-analyses-document-results": [
    "corrective_done",
    "downtime_minutes",
    "fail_count",
    "failure_id",
    "severity"
  ],
  "onet-22083-prepare-equipment-inspection-schedules-reliabilit": [
    "equipment_id",
    "horizon_days",
    "interval_days",
    "last_inspection",
    "priority"
  ],
  "onet-22085-prepare-specifications-designs-sketches-machines": [
    "height_mm",
    "length_mm",
    "tolerance_mm",
    "width_mm"
  ],
  "onet-22088-analyze-test-data-identify-defects": [
    "defect_count",
    "max_defect_bps",
    "sample_count"
  ],
  "onet-22100-verify-part-dimensions-clearances-precision": [
    "measured_um",
    "nominal_um",
    "tol_minus_um",
    "tol_plus_um"
  ],
  "onet-22102-write-submit-reports-about-results": [
    "max_fail_points",
    "passed_points",
    "total_points"
  ],
  "onet-22104-check-layers-maps-accuracy-identifying": [
    "checked_layers",
    "corrected_count",
    "error_count",
    "layer_count"
  ],
  "onet-22105-design-develop-databases-include-geographic": [
    "area_m2",
    "crs_code",
    "elev_m",
    "parcel_id",
    "updated"
  ],
  "onet-22106-monitor-mapping-updating-maps-accuracy": [
    "checked_date",
    "error_m",
    "feature_count",
    "limit_m",
    "map_id"
  ],
  "onet-22110-identify-compile-database-create-requested": [
    "area_km2",
    "map_scale",
    "request_id",
    "sheet_count"
  ],
  "onet-22112-compare-survey-computations-applicable-standards": [
    "allow_mm",
    "closure_mm",
    "points",
    "survey_id"
  ],
  "onet-22113-analyze-aerial-photographs-detect-interpret": [
    "frame_count",
    "photo_id",
    "resolution_cm",
    "target_count"
  ],
  "onet-22227-prepare-develop-maintain-maps-databases": [
    "area_ha",
    "error_count",
    "layer_count",
    "map_count",
    "update_days"
  ],
  "onet-22228-prepare-maintain-update-files-records": [
    "missing_count",
    "parcel_count",
    "record_count",
    "stale_days",
    "updated_count"
  ],
  "onet-22229-research-compile-analyze-organize-maps": [
    "conflict_count",
    "map_sheets",
    "report_pages",
    "source_count",
    "verified_count"
  ],
  "onet-22232-collect-make-judgments-observation-interviews": [
    "confirmed_count",
    "document_count",
    "interview_count",
    "observation_count"
  ],
  "onet-22237-compare-findings-one-site-archeological": [
    "artifact_count",
    "diff_count",
    "match_count",
    "period_span",
    "site_count"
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
    def fn_check_batch(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if key not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for field in REQ_FIELDS[tid]:
            if field not in d or d[field] is None: missing.append(field)
        if missing: return u.need(tid, missing)
        v_bid = u.str_id(d["batch_id"]); v_units = u.int_in(d["units"], 1, 1000000)
        v_rej = u.int_in(d["reject_units"], 0, 1000000); v_dt = u.parse_date(d["record_date"])
        if v_bid is None or v_units is None or v_rej is None or v_dt is None: return u.inv(tid, "bad_input")
        if v_rej > v_units: return u.inv(tid, "bad_input")
        accepted = v_units - v_rej; yield_bps = u.div_he(accepted * 10000, v_units)
        batch_ok = 1 if v_rej * 100 <= v_units else 0
        return {"task_id": tid, "status": "valid", "accepted_units": accepted, "yield_bps": yield_bps, "batch_ok": batch_ok}

    def fn_check_transfer(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if key not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for field in REQ_FIELDS[tid]:
            if field not in d or d[field] is None: missing.append(field)
        if missing: return u.need(tid, missing)
        v_pid = u.str_id(d["process_id"]); v_tr = u.int_in(d["trainees"], 1, 10000)
        v_co = u.int_in(d["completed"], 0, 10000); v_mc = u.int_in(d["materials_count"], 0, 10000)
        v_dt = u.parse_date(d["ready_date"])
        if v_pid is None or v_tr is None or v_co is None or v_mc is None or v_dt is None: return u.inv(tid, "bad_input")
        if v_co > v_tr: return u.inv(tid, "bad_input")
        completion_bps = u.div_he(v_co * 10000, v_tr); materials_ok = 1 if v_mc >= v_tr else 0
        transfer_ready = 1 if completion_bps >= 9000 and materials_ok == 1 else 0
        return {"task_id": tid, "status": "valid", "completion_bps": completion_bps, "materials_ok": materials_ok, "transfer_ready": transfer_ready}

    def fn_check_cost(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if key not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for field in REQ_FIELDS[tid]:
            if field not in d or d[field] is None: missing.append(field)
        if missing: return u.need(tid, missing)
        v_lc = u.int_in(d["labor_cents"], 0, 1000000000000); v_ec = u.int_in(d["equipment_cents"], 0, 1000000000000)
        v_sc = u.int_in(d["space_cents"], 0, 1000000000000); v_ob = u.int_in(d["overhead_bps"], 0, 10000)
        v_un = u.int_in(d["units"], 1, 1000000000)
        if v_lc is None or v_ec is None or v_sc is None or v_ob is None or v_un is None: return u.inv(tid, "bad_input")
        total_cents = v_lc + v_ec + v_sc; overhead_cents = u.div_he(total_cents * v_ob, 10000)
        grand_cents = total_cents + overhead_cents; unit_cost_cents = u.div_he(grand_cents, v_un)
        return {"task_id": tid, "status": "valid", "total_cents": total_cents, "overhead_cents": overhead_cents, "grand_cents": grand_cents, "unit_cost_cents": unit_cost_cents}

    def fn_check_failure(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if key not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for field in REQ_FIELDS[tid]:
            if field not in d or d[field] is None: missing.append(field)
        if missing: return u.need(tid, missing)
        v_fid = u.str_id(d["failure_id"]); v_fc = u.int_in(d["fail_count"], 1, 1000000)
        v_dm = u.int_in(d["downtime_minutes"], 0, 1000000000); v_sv = u.int_in(d["severity"], 1, 5)
        v_cd = u.int_in(d["corrective_done"], 0, 1)
        if v_fid is None or v_fc is None or v_dm is None or v_sv is None or v_cd is None: return u.inv(tid, "bad_input")
        downtime_per_occ = u.div_he(v_dm, v_fc); risk_score = v_fc * v_sv * 1000 + v_dm
        action_required = 1 if risk_score >= 5000 and v_cd == 0 else 0
        return {"task_id": tid, "status": "valid", "downtime_per_occ": downtime_per_occ, "risk_score": risk_score, "action_required": action_required}

    def fn_check_schedule(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if key not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for field in REQ_FIELDS[tid]:
            if field not in d or d[field] is None: missing.append(field)
        if missing: return u.need(tid, missing)
        v_eid = u.str_id(d["equipment_id"]); v_iv = u.int_in(d["interval_days"], 1, 3650)
        v_hz = u.int_in(d["horizon_days"], 1, 3650); v_pr = u.int_in(d["priority"], 1, 5)
        v_li = u.parse_date(d["last_inspection"])
        if v_eid is None or v_iv is None or v_hz is None or v_pr is None or v_li is None: return u.inv(tid, "bad_input")
        q, r = divmod(v_hz, v_iv)
        due_count = q
        overdue = 1 if q == 0 and v_iv > v_hz else 0
        schedule_score = v_pr * 1000 + due_count
        return {"task_id": tid, "status": "valid", "due_count": due_count, "overdue": overdue, "schedule_score": schedule_score}

    CHECK_FNS = {
        "onet-22063-maintain-accurate-record-batch-record": fn_check_batch,
        "onet-22065-prepare-capability-data-training-documentation": fn_check_transfer,
        "onet-22071-analyze-estimate-production-costs-labor": fn_check_cost,
        "onet-22075-conduct-failure-analyses-document-results": fn_check_failure,
        "onet-22083-prepare-equipment-inspection-schedules-reliabilit": fn_check_schedule,
    }
    return CHECK_FNS


def _init_b1():
    T1 = "onet-22085-prepare-specifications-designs-sketches-machines"

    T2 = "onet-22088-analyze-test-data-identify-defects"

    T3 = "onet-22100-verify-part-dimensions-clearances-precision"

    T4 = "onet-22102-write-submit-reports-about-results"

    T5 = "onet-22104-check-layers-maps-accuracy-identifying"

    def fn_check_spec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        vals = []
        for f, lo, hi in (("length_mm", 1, 1000000), ("width_mm", 1, 1000000), ("height_mm", 1, 1000000), ("tolerance_mm", 0, 100000)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        a, b, c, t = vals
        return {"task_id": tid, "status": "valid", "volume_mm3": a * b * c, "surface_area_mm2": 2 * (a * b + a * c + b * c), "spec_ok": t <= min(a, b, c) // 100}

    def fn_check_test(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        vals = {}
        for f, lo, hi in (("sample_count", 1, 1000000), ("defect_count", 0, 1000000), ("max_defect_bps", 0, 10000)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[f] = v
        if vals["defect_count"] > vals["sample_count"]:
            return u.inv(tid, "bad_input")
        r = u.div_he(vals["defect_count"] * 10000, vals["sample_count"])
        return {"task_id": tid, "status": "valid", "defect_rate_bps": r, "calibration_required": r > vals["max_defect_bps"]}

    def fn_check_verify(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        m = u.int_in(d["measured_um"], 0, 100000000)
        n = u.int_in(d["nominal_um"], 1, 100000000)
        p = u.int_in(d["tol_plus_um"], 0, 1000000)
        q = u.int_in(d["tol_minus_um"], 0, 1000000)
        if m is None or n is None or p is None or q is None:
            return u.inv(tid, "bad_input")
        delta = m - n
        ok = (delta >= -q) and (delta <= p)
        return {"task_id": tid, "status": "valid", "deviation_um": delta, "within_tolerance": ok}

    def fn_check_report(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        vals = []
        for f, lo, hi in (("total_points", 1, 100000), ("passed_points", 0, 100000), ("max_fail_points", 0, 100000)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        total, passed, max_fail = vals
        if passed > total or max_fail > total:
            return u.inv(tid, "bad_input")
        failed = total - passed
        return {"task_id": tid, "status": "valid", "pass_rate_bps": u.div_he(passed * 10000, total), "failed_points": failed, "report_required": failed > max_fail}

    def fn_check_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        vals = {}
        for f, lo, hi in (("layer_count", 1, 100000), ("checked_layers", 0, 100000), ("error_count", 0, 100000), ("corrected_count", 0, 100000)):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[f] = v
        if vals["checked_layers"] > vals["layer_count"] or vals["corrected_count"] > vals["error_count"]:
            return u.inv(tid, "bad_input")
        rem = vals["error_count"] - vals["corrected_count"]
        return {"task_id": tid, "status": "valid", "remaining_errors": rem, "completion_bps": u.div_he(vals["checked_layers"] * 10000, vals["layer_count"]), "map_ok": rem == 0 and vals["checked_layers"] == vals["layer_count"]}

    CHECK_FNS = {T1: fn_check_spec, T2: fn_check_test, T3: fn_check_verify, T4: fn_check_report, T5: fn_check_map}
    return CHECK_FNS


def _init_b2():
    def c1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("parcel_id", "area_m2", "elev_m", "crs_code"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        crs = u.int_in(d["crs_code"], 2000, 9999)
        elev = u.int_in(d["elev_m"], -500, 9000)
        area = u.int_in(d["area_m2"], 1, 1000000000)
        pid = u.str_id(d["parcel_id"])
        if crs is None or elev is None or area is None or pid is None:
            return u.inv(tid, "bad_input")
        band = elev // 100
        ha = u.div_he(area, 10000)
        return {"task_id": tid, "status": "valid", "area_ha": ha, "elev_band": band, "crs_code": crs}

    def c2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("map_id", "checked_date", "feature_count", "error_m", "limit_m"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        lim = u.int_in(d["limit_m"], 1, 1000000)
        err = u.int_in(d["error_m"], 0, 1000000)
        fc = u.int_in(d["feature_count"], 0, 10000000)
        dt = u.parse_date(d["checked_date"])
        mid = u.str_id(d["map_id"])
        if lim is None or err is None or fc is None or dt is None or mid is None:
            return u.inv(tid, "bad_input")
        bps = u.div_he(err * 10000, lim)
        ok = err <= lim
        return {"task_id": tid, "status": "valid", "feature_count": fc, "error_bps": bps, "within_limit": ok}

    def c3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("request_id", "map_scale", "sheet_count", "area_km2"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        ar = u.int_in(d["area_km2"], 1, 1000000000)
        sh = u.int_in(d["sheet_count"], 1, 10000)
        sc = u.int_in(d["map_scale"], 500, 1000000)
        rid = u.str_id(d["request_id"])
        if ar is None or sh is None or sc is None or rid is None:
            return u.inv(tid, "bad_input")
        dens = u.div_he(sh * 1000, ar)
        ok = sc <= 50000
        return {"task_id": tid, "status": "valid", "density_milli": dens, "scale_ok": ok}

    def c4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("survey_id", "closure_mm", "allow_mm", "points"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        pt = u.int_in(d["points"], 1, 1000000)
        al = u.int_in(d["allow_mm"], 1, 1000000)
        cl = u.int_in(d["closure_mm"], 0, 1000000)
        sid = u.str_id(d["survey_id"])
        if pt is None or al is None or cl is None or sid is None:
            return u.inv(tid, "bad_input")
        bps = u.div_he(cl * 10000, al)
        ok = cl <= al
        return {"task_id": tid, "status": "valid", "ratio_bps": bps, "adequate": ok, "points": pt}

    def c5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("photo_id", "frame_count", "target_count", "resolution_cm"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        rs = u.int_in(d["resolution_cm"], 1, 10000)
        tg = u.int_in(d["target_count"], 0, 1000000)
        fr = u.int_in(d["frame_count"], 1, 1000000)
        pid = u.str_id(d["photo_id"])
        if rs is None or tg is None or fr is None or pid is None:
            return u.inv(tid, "bad_input")
        milli = u.div_he(tg * 1000, fr)
        ok = rs <= 50
        return {"task_id": tid, "status": "valid", "target_milli": milli, "high_res": ok}

    CHECK_FNS = {
        "onet-22105-design-develop-databases-include-geographic": c1,
        "onet-22106-monitor-mapping-updating-maps-accuracy": c2,
        "onet-22110-identify-compile-database-create-requested": c3,
        "onet-22112-compare-survey-computations-applicable-standards": c4,
        "onet-22113-analyze-aerial-photographs-detect-interpret": c5,
    }
    return CHECK_FNS


def _init_b3():
    T1 = "onet-22227-prepare-develop-maintain-maps-databases"

    T2 = "onet-22228-prepare-maintain-update-files-records"

    T3 = "onet-22229-research-compile-analyze-organize-maps"

    T4 = "onet-22232-collect-make-judgments-observation-interviews"

    T5 = "onet-22237-compare-findings-one-site-archeological"

    R1, R2, R3, R4, R5 = "maps_db", "files_records", "research_maps", "collect_judgments", "compare_sites"

    def fn_check_maps_db(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d: need.append(k)
        if need: return u.need(tid, need)
        specs = (("map_count", 1, 100000), ("layer_count", 0, 10000), ("update_days", 1, 3650), ("error_count", 0, 100000), ("area_ha", 0, 100000000))
        vals = []
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        m, l, ud, e, a = vals
        if e > m: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "coverage_bps": u.div_he(m * 10000, m + l), "accuracy_bps": u.div_he((m - e) * 10000, m), "update_bps": u.div_he((3650 - ud) * 10000, 3650)}

    def fn_check_files_records(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d: need.append(k)
        if need: return u.need(tid, need)
        specs = (("record_count", 1, 1000000), ("updated_count", 0, 1000000), ("stale_days", 0, 3650), ("parcel_count", 0, 1000000), ("missing_count", 0, 1000000))
        vals = []
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        rc, uc, sd, pc, mc = vals
        if uc > rc or mc > rc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "completeness_bps": u.div_he((rc - mc) * 10000, rc), "update_rate_bps": u.div_he(uc * 10000, rc), "freshness_bps": u.div_he((3650 - sd) * 10000, 3650)}

    def fn_check_research_maps(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d: need.append(k)
        if need: return u.need(tid, need)
        specs = (("source_count", 1, 10000), ("verified_count", 0, 10000), ("report_pages", 0, 100000), ("map_sheets", 0, 100000), ("conflict_count", 0, 10000))
        vals = []
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        sc, vc, rp, ms, cc = vals
        if vc > sc or cc > sc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "verification_bps": u.div_he(vc * 10000, sc), "pages_per_source_centi": u.div_he(rp * 100, sc), "conflict_free_bps": u.div_he((sc - cc) * 10000, sc)}

    def fn_check_collect_judgments(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d: need.append(k)
        if need: return u.need(tid, need)
        specs = (("observation_count", 0, 100000), ("interview_count", 0, 100000), ("document_count", 0, 100000), ("confirmed_count", 0, 300000))
        vals = []
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        oc, ic, dc, cc = vals
        total = oc + ic + dc
        if total <= 0 or cc > total: return u.inv(tid, "bad_input")
        weighted = oc * 2 + ic * 3 + dc
        return {"task_id": tid, "status": "valid", "evidence_bps": u.div_he(weighted * 10000, total * 3), "confirmation_bps": u.div_he(cc * 10000, total)}

    def fn_check_compare_sites(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d: need.append(k)
        if need: return u.need(tid, need)
        specs = (("site_count", 1, 10000), ("artifact_count", 0, 1000000), ("match_count", 0, 1000000), ("diff_count", 0, 1000000), ("period_span", 0, 10000))
        vals = []
        for k, lo, hi in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        sc, ac, mc, dc, ps = vals
        if ac <= 0 or mc + dc > ac: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "match_bps": u.div_he(mc * 10000, ac), "diff_bps": u.div_he(dc * 10000, ac), "span_per_site_centi": u.div_he(ps * 100, sc)}

    CHECK_FNS = {T1: fn_check_maps_db, T2: fn_check_files_records, T3: fn_check_research_maps, T4: fn_check_collect_judgments, T5: fn_check_compare_sites}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maintain accurate record or batch-record documentation of nanoproduction": "onet-22063-maintain-accurate-record-batch-record",
  "Prepare capability data, training materials, or other documentation for transfer of processes to production": "onet-22065-prepare-capability-data-training-documentation",
  "Analyze or estimate production costs, such as labor, equipment, and plant space": "onet-22071-analyze-estimate-production-costs-labor",
  "Conduct failure analyses, document results, and recommend corrective actions": "onet-22075-conduct-failure-analyses-document-results",
  "Prepare equipment inspection schedules, reliability schedules, work plans, or other records": "onet-22083-prepare-equipment-inspection-schedules-reliabilit",
  "Prepare specifications, designs, or sketches for machines, components, or systems related to the generation": "onet-22085-prepare-specifications-designs-sketches-machines",
  "Analyze test data to identify defects or determine calibration requirements": "onet-22088-analyze-test-data-identify-defects",
  "Verify part dimensions or clearances using precision measuring instruments to ensure conformance to specifications": "onet-22100-verify-part-dimensions-clearances-precision",
  "Write and submit reports about the results of calibration tests": "onet-22102-write-submit-reports-about-results",
  "Check all layers of maps to ensure accuracy, identifying and marking errors and making corrections": "onet-22104-check-layers-maps-accuracy-identifying",
  "Design or develop information databases that include geographic or topographic data": "onet-22105-design-develop-databases-include-geographic",
  "Monitor mapping work or the updating of maps to ensure accuracy, inclusion of new or changed information": "onet-22106-monitor-mapping-updating-maps-accuracy",
  "Identify and compile database information to create requested maps": "onet-22110-identify-compile-database-create-requested",
  "Compare survey computations with applicable standards to determine adequacy of data": "onet-22112-compare-survey-computations-applicable-standards",
  "Analyze aerial photographs to detect and interpret significant military, industrial, resource": "onet-22113-analyze-aerial-photographs-detect-interpret",
  "Prepare, develop and maintain maps and databases": "onet-22227-prepare-develop-maintain-maps-databases",
  "Prepare, maintain and update files and records, including land use data and statistics": "onet-22228-prepare-maintain-update-files-records",
  "Research, compile, analyze and organize information from maps, reports, investigations": "onet-22229-research-compile-analyze-organize-maps",
  "Collect information and make judgments through observation, interviews, and review of documents": "onet-22232-collect-make-judgments-observation-interviews",
  "Compare findings from one site with archeological data from other sites to find similarities or differences": "onet-22237-compare-findings-one-site-archeological"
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
