#!/usr/bin/env python3
"""Deterministic renderer for onet-22063-maintain-accurate-record-batch-record."""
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
    def fn_render_batch(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        bid = u.str_id(d["batch_id"]); units = u.int_in(d["units"], 1, 1000000)
        rej = u.int_in(d["reject_units"], 0, 1000000); dt = u.parse_date(d["record_date"])
        if bid is None or units is None or rej is None or dt is None or rej > units: return u.inv(tid, "bad_input")
        acc = units - rej; y = u.div_he(acc * 10000, units)
        ok = 1 if rej * 100 <= units else 0
        return {"task_id": tid, "status": "valid", "accepted_units": acc, "yield_bps": y, "batch_ok": ok}

    def fn_render_transfer(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["process_id"]); tr = u.int_in(d["trainees"], 1, 10000)
        co = u.int_in(d["completed"], 0, 10000); mc = u.int_in(d["materials_count"], 0, 10000)
        dt = u.parse_date(d["ready_date"])
        if pid is None or tr is None or co is None or mc is None or dt is None or co > tr: return u.inv(tid, "bad_input")
        bps = u.div_he(co * 10000, tr); mok = 1 if mc >= tr else 0
        ready = 1 if bps >= 9000 and mok == 1 else 0
        return {"task_id": tid, "status": "valid", "completion_bps": bps, "materials_ok": mok, "transfer_ready": ready}

    def fn_render_cost(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        lc = u.int_in(d["labor_cents"], 0, 1000000000000); ec = u.int_in(d["equipment_cents"], 0, 1000000000000)
        sc = u.int_in(d["space_cents"], 0, 1000000000000); ob = u.int_in(d["overhead_bps"], 0, 10000)
        un = u.int_in(d["units"], 1, 1000000000)
        if lc is None or ec is None or sc is None or ob is None or un is None: return u.inv(tid, "bad_input")
        total = lc + ec + sc; oh = u.div_he(total * ob, 10000)
        grand = total + oh; unit = u.div_he(grand, un)
        return {"task_id": tid, "status": "valid", "total_cents": total, "overhead_cents": oh, "grand_cents": grand, "unit_cost_cents": unit}

    def fn_render_failure(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        fid = u.str_id(d["failure_id"]); fc = u.int_in(d["fail_count"], 1, 1000000)
        dm = u.int_in(d["downtime_minutes"], 0, 1000000000); sv = u.int_in(d["severity"], 1, 5)
        cd = u.int_in(d["corrective_done"], 0, 1)
        if fid is None or fc is None or dm is None or sv is None or cd is None: return u.inv(tid, "bad_input")
        dpo = u.div_he(dm, fc); risk = fc * sv * 1000 + dm
        act = 1 if risk >= 5000 and cd == 0 else 0
        return {"task_id": tid, "status": "valid", "downtime_per_occ": dpo, "risk_score": risk, "action_required": act}

    def fn_render_schedule(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        eid = u.str_id(d["equipment_id"]); iv = u.int_in(d["interval_days"], 1, 3650)
        hz = u.int_in(d["horizon_days"], 1, 3650); pr = u.int_in(d["priority"], 1, 5)
        li = u.parse_date(d["last_inspection"])
        if eid is None or iv is None or hz is None or pr is None or li is None: return u.inv(tid, "bad_input")
        due = hz // iv; overdue = 1 if iv > hz else 0
        score = pr * 1000 + due
        return {"task_id": tid, "status": "valid", "due_count": due, "overdue": overdue, "schedule_score": score}

    RENDER_FNS = {
        "onet-22063-maintain-accurate-record-batch-record": fn_render_batch,
        "onet-22065-prepare-capability-data-training-documentation": fn_render_transfer,
        "onet-22071-analyze-estimate-production-costs-labor": fn_render_cost,
        "onet-22075-conduct-failure-analyses-document-results": fn_render_failure,
        "onet-22083-prepare-equipment-inspection-schedules-reliabilit": fn_render_schedule,
    }
    return RENDER_FNS


def _init_b1():
    T1 = "onet-22085-prepare-specifications-designs-sketches-machines"

    T2 = "onet-22088-analyze-test-data-identify-defects"

    T3 = "onet-22100-verify-part-dimensions-clearances-precision"

    T4 = "onet-22102-write-submit-reports-about-results"

    T5 = "onet-22104-check-layers-maps-accuracy-identifying"

    def fn_render_spec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        L = u.int_in(d["length_mm"], 1, 1000000)
        W = u.int_in(d["width_mm"], 1, 1000000)
        H = u.int_in(d["height_mm"], 1, 1000000)
        T = u.int_in(d["tolerance_mm"], 0, 100000)
        if None in (L, W, H, T):
            return u.inv(tid, "bad_input")
        vol = L * W * H
        area = 2 * (L * W + L * H + W * H)
        return {"task_id": tid, "status": "valid", "volume_mm3": vol, "surface_area_mm2": area, "spec_ok": T <= min(L, W, H) // 100}

    def fn_render_test(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["sample_count"], 1, 1000000)
        k = u.int_in(d["defect_count"], 0, 1000000)
        m = u.int_in(d["max_defect_bps"], 0, 10000)
        if n is None or k is None or m is None or k > n:
            return u.inv(tid, "bad_input")
        rate = u.div_he(k * 10000, n)
        return {"task_id": tid, "status": "valid", "defect_rate_bps": rate, "calibration_required": rate > m}

    def fn_render_verify(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        meas = u.int_in(d["measured_um"], 0, 100000000)
        nom = u.int_in(d["nominal_um"], 1, 100000000)
        tp = u.int_in(d["tol_plus_um"], 0, 1000000)
        tm = u.int_in(d["tol_minus_um"], 0, 1000000)
        if None in (meas, nom, tp, tm):
            return u.inv(tid, "bad_input")
        dev = meas - nom
        return {"task_id": tid, "status": "valid", "deviation_um": dev, "within_tolerance": -tm <= dev <= tp}

    def fn_render_report(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tot = u.int_in(d["total_points"], 1, 100000)
        pas = u.int_in(d["passed_points"], 0, 100000)
        mf = u.int_in(d["max_fail_points"], 0, 100000)
        if None in (tot, pas, mf) or pas > tot or mf > tot:
            return u.inv(tid, "bad_input")
        fail = tot - pas
        rate = u.div_he(pas * 10000, tot)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": rate, "failed_points": fail, "report_required": fail > mf}

    def fn_render_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["layer_count"], 1, 100000)
        ch = u.int_in(d["checked_layers"], 0, 100000)
        ec = u.int_in(d["error_count"], 0, 100000)
        cc = u.int_in(d["corrected_count"], 0, 100000)
        if None in (lc, ch, ec, cc) or ch > lc or cc > ec:
            return u.inv(tid, "bad_input")
        rem = ec - cc
        comp = u.div_he(ch * 10000, lc)
        return {"task_id": tid, "status": "valid", "remaining_errors": rem, "completion_bps": comp, "map_ok": rem == 0 and ch == lc}

    RENDER_FNS = {T1: fn_render_spec, T2: fn_render_test, T3: fn_render_verify, T4: fn_render_report, T5: fn_render_map}
    return RENDER_FNS


def _init_b2():
    def r1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("parcel_id", "area_m2", "elev_m", "crs_code") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["parcel_id"])
        area = u.int_in(d["area_m2"], 1, 1000000000)
        elev = u.int_in(d["elev_m"], -500, 9000)
        crs = u.int_in(d["crs_code"], 2000, 9999)
        if pid is None or area is None or elev is None or crs is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "area_ha": u.div_he(area, 10000), "elev_band": elev // 100, "crs_code": crs}

    def r2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("map_id", "checked_date", "feature_count", "error_m", "limit_m") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        mid = u.str_id(d["map_id"])
        dt = u.parse_date(d["checked_date"])
        fc = u.int_in(d["feature_count"], 0, 10000000)
        err = u.int_in(d["error_m"], 0, 1000000)
        lim = u.int_in(d["limit_m"], 1, 1000000)
        if mid is None or dt is None or fc is None or err is None or lim is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "feature_count": fc, "error_bps": u.div_he(err * 10000, lim), "within_limit": err <= lim}

    def r3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("request_id", "map_scale", "sheet_count", "area_km2") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["request_id"])
        sc = u.int_in(d["map_scale"], 500, 1000000)
        sh = u.int_in(d["sheet_count"], 1, 10000)
        ar = u.int_in(d["area_km2"], 1, 1000000000)
        if rid is None or sc is None or sh is None or ar is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "density_milli": u.div_he(sh * 1000, ar), "scale_ok": sc <= 50000}

    def r4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("survey_id", "closure_mm", "allow_mm", "points") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d["survey_id"])
        cl = u.int_in(d["closure_mm"], 0, 1000000)
        al = u.int_in(d["allow_mm"], 1, 1000000)
        pt = u.int_in(d["points"], 1, 1000000)
        if sid is None or cl is None or al is None or pt is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "ratio_bps": u.div_he(cl * 10000, al), "adequate": cl <= al, "points": pt}

    def r5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("photo_id", "frame_count", "target_count", "resolution_cm") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["photo_id"])
        fr = u.int_in(d["frame_count"], 1, 1000000)
        tg = u.int_in(d["target_count"], 0, 1000000)
        rs = u.int_in(d["resolution_cm"], 1, 10000)
        if pid is None or fr is None or tg is None or rs is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "target_milli": u.div_he(tg * 1000, fr), "high_res": rs <= 50}

    RENDER_FNS = {
        "onet-22105-design-develop-databases-include-geographic": r1,
        "onet-22106-monitor-mapping-updating-maps-accuracy": r2,
        "onet-22110-identify-compile-database-create-requested": r3,
        "onet-22112-compare-survey-computations-applicable-standards": r4,
        "onet-22113-analyze-aerial-photographs-detect-interpret": r5,
    }
    return RENDER_FNS


def _init_b3():
    T1 = "onet-22227-prepare-develop-maintain-maps-databases"

    T2 = "onet-22228-prepare-maintain-update-files-records"

    T3 = "onet-22229-research-compile-analyze-organize-maps"

    T4 = "onet-22232-collect-make-judgments-observation-interviews"

    T5 = "onet-22237-compare-findings-one-site-archeological"

    R1, R2, R3, R4, R5 = "maps_db", "files_records", "research_maps", "collect_judgments", "compare_sites"

    def fn_render_maps_db(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        mc = u.int_in(d["map_count"], 1, 100000)
        lc = u.int_in(d["layer_count"], 0, 10000)
        ud = u.int_in(d["update_days"], 1, 3650)
        ec = u.int_in(d["error_count"], 0, 100000)
        ah = u.int_in(d["area_ha"], 0, 100000000)
        if None in (mc, lc, ud, ec, ah) or ec > mc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "coverage_bps": u.div_he(mc * 10000, mc + lc), "accuracy_bps": u.div_he((mc - ec) * 10000, mc), "update_bps": u.div_he((3650 - ud) * 10000, 3650)}

    def fn_render_files_records(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        rc = u.int_in(d["record_count"], 1, 1000000)
        uc = u.int_in(d["updated_count"], 0, 1000000)
        sd = u.int_in(d["stale_days"], 0, 3650)
        pc = u.int_in(d["parcel_count"], 0, 1000000)
        mc = u.int_in(d["missing_count"], 0, 1000000)
        if None in (rc, uc, sd, pc, mc) or uc > rc or mc > rc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "completeness_bps": u.div_he((rc - mc) * 10000, rc), "update_rate_bps": u.div_he(uc * 10000, rc), "freshness_bps": u.div_he((3650 - sd) * 10000, 3650)}

    def fn_render_research_maps(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        sc = u.int_in(d["source_count"], 1, 10000)
        vc = u.int_in(d["verified_count"], 0, 10000)
        rp = u.int_in(d["report_pages"], 0, 100000)
        ms = u.int_in(d["map_sheets"], 0, 100000)
        cc = u.int_in(d["conflict_count"], 0, 10000)
        if None in (sc, vc, rp, ms, cc) or vc > sc or cc > sc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "verification_bps": u.div_he(vc * 10000, sc), "pages_per_source_centi": u.div_he(rp * 100, sc), "conflict_free_bps": u.div_he((sc - cc) * 10000, sc)}

    def fn_render_collect_judgments(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        oc = u.int_in(d["observation_count"], 0, 100000)
        ic = u.int_in(d["interview_count"], 0, 100000)
        dc = u.int_in(d["document_count"], 0, 100000)
        cc = u.int_in(d["confirmed_count"], 0, 300000)
        if None in (oc, ic, dc, cc): return u.inv(tid, "bad_input")
        total = oc + ic + dc
        if total <= 0 or cc > total: return u.inv(tid, "bad_input")
        weighted = oc * 2 + ic * 3 + dc
        return {"task_id": tid, "status": "valid", "evidence_bps": u.div_he(weighted * 10000, total * 3), "confirmation_bps": u.div_he(cc * 10000, total)}

    def fn_render_compare_sites(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss: return u.need(tid, miss)
        sc = u.int_in(d["site_count"], 1, 10000)
        ac = u.int_in(d["artifact_count"], 0, 1000000)
        mc = u.int_in(d["match_count"], 0, 1000000)
        dc = u.int_in(d["diff_count"], 0, 1000000)
        ps = u.int_in(d["period_span"], 0, 10000)
        if None in (sc, ac, mc, dc, ps) or ac <= 0 or mc + dc > ac: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "match_bps": u.div_he(mc * 10000, ac), "diff_bps": u.div_he(dc * 10000, ac), "span_per_site_centi": u.div_he(ps * 100, sc)}

    RENDER_FNS = {T1: fn_render_maps_db, T2: fn_render_files_records, T3: fn_render_research_maps, T4: fn_render_collect_judgments, T5: fn_render_compare_sites}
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
