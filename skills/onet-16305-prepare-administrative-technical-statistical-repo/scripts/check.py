#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16305-prepare-administrative-technical-statistical-repo."""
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
  "onet-16305-prepare-administrative-technical-statistical-repo": "onet-16305-prepare-administrative-technical-statistical-repo",
  "onet-16308-develop-assist-development-transportation-compute": "onet-16308-develop-assist-development-transportation-compute",
  "onet-16309-prepare-project-budgets-schedules-specifications": "onet-16309-prepare-project-budgets-schedules-specifications",
  "onet-16318-estimate-transportation-project-costs": "onet-16318-estimate-transportation-project-costs",
  "onet-16320-check-construction-plans-design-calculations": "onet-16320-check-construction-plans-design-calculations",
  "onet-16351-verify-compliance-developed-applications-architec": "onet-16351-verify-compliance-developed-applications-architec",
  "onet-16355-document-equipment-process-details-radio": "onet-16355-document-equipment-process-details-radio",
  "onet-16357-analyze-radio-frequency-identification-device": "onet-16357-analyze-radio-frequency-identification-device",
  "onet-16359-test-radio-frequency-identification-device": "onet-16359-test-radio-frequency-identification-device",
  "onet-16371-collect-data-about-existing-client": "onet-16371-collect-data-about-existing-client",
  "onet-16372-write-review-comment-documents-proposals": "onet-16372-write-review-comment-documents-proposals",
  "onet-16374-review-health-safety-accident-worker": "onet-16374-review-health-safety-accident-worker",
  "onet-16377-estimate-time-resource-requirements-ergonomic": "onet-16377-estimate-time-resource-requirements-ergonomic",
  "onet-16389-develop-implement-research-methodologies-statisti": "onet-16389-develop-implement-research-methodologies-statisti",
  "onet-16393-collect-data-direct-observation-witnessing": "onet-16393-collect-data-direct-observation-witnessing",
  "onet-16489-develop-file-intellectual-property-patent": "onet-16489-develop-file-intellectual-property-patent",
  "onet-16493-conduct-acceptance-tests-vendor-qualification": "onet-16493-conduct-acceptance-tests-vendor-qualification",
  "onet-16498-evaluate-fabrication-methods-joining-methods": "onet-16498-evaluate-fabrication-methods-joining-methods",
  "onet-16507-validate-fabrication-microelectromechanical-mems": "onet-16507-validate-fabrication-microelectromechanical-mems",
  "onet-16508-conduct-harsh-environmental-testing-accelerated": "onet-16508-conduct-harsh-environmental-testing-accelerated"
}
REQ_FIELDS = {
  "onet-16305-prepare-administrative-technical-statistical-repo": [
    "report_id",
    "period_start",
    "period_end",
    "vehicle_count",
    "crash_count",
    "report_type"
  ],
  "onet-16308-develop-assist-development-transportation-compute": [
    "project_id",
    "module_name",
    "lines_of_code",
    "test_count",
    "defect_count",
    "release_date"
  ],
  "onet-16309-prepare-project-budgets-schedules-specifications": [
    "project_id",
    "labor_hours",
    "labor_rate_cents",
    "material_cost_cents",
    "reserve_bps",
    "start_date",
    "duration_days"
  ],
  "onet-16318-estimate-transportation-project-costs": [
    "estimate_id",
    "length_meters",
    "cost_per_meter_cents",
    "bridge_count",
    "bridge_cost_cents",
    "reserve_bps"
  ],
  "onet-16320-check-construction-plans-design-calculations": [
    "plan_id",
    "design_load_kn",
    "safety_factor_bps",
    "capacity_kn",
    "cost_estimate_cents",
    "approved_cost_cents"
  ],
  "onet-16351-verify-compliance-developed-applications-architec": [
    "app_id",
    "standard_code",
    "checks_total",
    "checks_passed",
    "exceptions",
    "review_date"
  ],
  "onet-16355-document-equipment-process-details-radio": [
    "device_id",
    "freq_khz",
    "tag_count",
    "protocol",
    "doc_date"
  ],
  "onet-16357-analyze-radio-frequency-identification-device": [
    "shipment_id",
    "tag_reads",
    "expected_reads",
    "analysis_date"
  ],
  "onet-16359-test-radio-frequency-identification-device": [
    "test_id",
    "test_cases",
    "passed_cases",
    "failed_cases",
    "test_date"
  ],
  "onet-16371-collect-data-about-existing-client": [
    "client_id",
    "hardware_count",
    "software_count",
    "network_segments",
    "collect_date"
  ],
  "onet-16372-write-review-comment-documents-proposals": [
    "pages",
    "reviewers",
    "minutes_per_page",
    "comment_rate_bps"
  ],
  "onet-16374-review-health-safety-accident-worker": [
    "hazards",
    "near_misses",
    "days_lost",
    "actions_closed"
  ],
  "onet-16377-estimate-time-resource-requirements-ergonomic": [
    "tasks_count",
    "minutes_per_task",
    "workers",
    "overhead_bps"
  ],
  "onet-16389-develop-implement-research-methodologies-statisti": [
    "sample_size",
    "strata",
    "response_rate_bps",
    "analysis_hours_per_stratum"
  ],
  "onet-16393-collect-data-direct-observation-witnessing": [
    "observation_minutes",
    "sessions",
    "observers",
    "events_observed"
  ],
  "onet-16489-develop-file-intellectual-property-patent": [
    "doc_id",
    "claims",
    "prior_art",
    "fee_cents",
    "filing_date"
  ],
  "onet-16493-conduct-acceptance-tests-vendor-qualification": [
    "vendor_id",
    "tests",
    "passed",
    "defects",
    "audit_date"
  ],
  "onet-16498-evaluate-fabrication-methods-joining-methods": [
    "method_id",
    "samples",
    "strength_mpa",
    "cost_cents",
    "eval_date"
  ],
  "onet-16507-validate-fabrication-microelectromechanical-mems": [
    "process_id",
    "wafers",
    "yield_bps",
    "temp_c",
    "val_date"
  ],
  "onet-16508-conduct-harsh-environmental-testing-accelerated": [
    "device_id",
    "cycles",
    "temp_c",
    "humidity_bps",
    "test_date"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16305-prepare-administrative-technical-statistical-repo": [
    "crash_count",
    "period_end",
    "period_start",
    "report_id",
    "report_type",
    "vehicle_count"
  ],
  "onet-16308-develop-assist-development-transportation-compute": [
    "defect_count",
    "lines_of_code",
    "module_name",
    "project_id",
    "release_date",
    "test_count"
  ],
  "onet-16309-prepare-project-budgets-schedules-specifications": [
    "duration_days",
    "labor_hours",
    "labor_rate_cents",
    "material_cost_cents",
    "project_id",
    "reserve_bps",
    "start_date"
  ],
  "onet-16318-estimate-transportation-project-costs": [
    "bridge_cost_cents",
    "bridge_count",
    "cost_per_meter_cents",
    "estimate_id",
    "length_meters",
    "reserve_bps"
  ],
  "onet-16320-check-construction-plans-design-calculations": [
    "approved_cost_cents",
    "capacity_kn",
    "cost_estimate_cents",
    "design_load_kn",
    "plan_id",
    "safety_factor_bps"
  ],
  "onet-16351-verify-compliance-developed-applications-architec": [
    "app_id",
    "checks_passed",
    "checks_total",
    "exceptions",
    "review_date",
    "standard_code"
  ],
  "onet-16355-document-equipment-process-details-radio": [
    "device_id",
    "doc_date",
    "freq_khz",
    "protocol",
    "tag_count"
  ],
  "onet-16357-analyze-radio-frequency-identification-device": [
    "analysis_date",
    "expected_reads",
    "shipment_id",
    "tag_reads"
  ],
  "onet-16359-test-radio-frequency-identification-device": [
    "failed_cases",
    "passed_cases",
    "test_cases",
    "test_date",
    "test_id"
  ],
  "onet-16371-collect-data-about-existing-client": [
    "client_id",
    "collect_date",
    "hardware_count",
    "network_segments",
    "software_count"
  ],
  "onet-16372-write-review-comment-documents-proposals": [
    "comment_rate_bps",
    "minutes_per_page",
    "pages",
    "reviewers"
  ],
  "onet-16374-review-health-safety-accident-worker": [
    "actions_closed",
    "days_lost",
    "hazards",
    "near_misses"
  ],
  "onet-16377-estimate-time-resource-requirements-ergonomic": [
    "minutes_per_task",
    "overhead_bps",
    "tasks_count",
    "workers"
  ],
  "onet-16389-develop-implement-research-methodologies-statisti": [
    "analysis_hours_per_stratum",
    "response_rate_bps",
    "sample_size",
    "strata"
  ],
  "onet-16393-collect-data-direct-observation-witnessing": [
    "events_observed",
    "observation_minutes",
    "observers",
    "sessions"
  ],
  "onet-16489-develop-file-intellectual-property-patent": [
    "claims",
    "doc_id",
    "fee_cents",
    "filing_date",
    "prior_art"
  ],
  "onet-16493-conduct-acceptance-tests-vendor-qualification": [
    "audit_date",
    "defects",
    "passed",
    "tests",
    "vendor_id"
  ],
  "onet-16498-evaluate-fabrication-methods-joining-methods": [
    "cost_cents",
    "eval_date",
    "method_id",
    "samples",
    "strength_mpa"
  ],
  "onet-16507-validate-fabrication-microelectromechanical-mems": [
    "process_id",
    "temp_c",
    "val_date",
    "wafers",
    "yield_bps"
  ],
  "onet-16508-conduct-harsh-environmental-testing-accelerated": [
    "cycles",
    "device_id",
    "humidity_bps",
    "temp_c",
    "test_date"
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

    T1 = "onet-16305-prepare-administrative-technical-statistical-repo"

    T2 = "onet-16308-develop-assist-development-transportation-compute"

    T3 = "onet-16309-prepare-project-budgets-schedules-specifications"

    T4 = "onet-16318-estimate-transportation-project-costs"

    T5 = "onet-16320-check-construction-plans-design-calculations"

    def c1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent: return u.need(tid, absent)
        checks = {"report_id": u.str_id(d["report_id"]), "period_start": u.parse_date(d["period_start"]), "period_end": u.parse_date(d["period_end"]), "vehicle_count": u.int_in(d["vehicle_count"], 0, 10**9), "crash_count": u.int_in(d["crash_count"], 0, 10**9)}
        rt = d["report_type"]
        if any(v is None for v in checks.values()): return u.inv(tid, "bad_input")
        if not isinstance(rt, str) or rt not in ("administrative", "technical", "statistical"): return u.inv(tid, "bad_input")
        if checks["period_end"] < checks["period_start"]: return u.inv(tid, "bad_input")
        vc = checks["vehicle_count"]; cc = checks["crash_count"]
        return {"task_id": tid, "status": "valid", "report_id": checks["report_id"], "period_start": checks["period_start"].isoformat(), "period_end": checks["period_end"].isoformat(), "vehicle_count": vc, "crash_count": cc, "report_type": rt, "period_days": (checks["period_end"] - checks["period_start"]).days + 1, "crash_rate_bps": 0 if vc == 0 else u.div_he(cc * 10000, vc)}

    def c2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent: return u.need(tid, absent)
        vals = [u.str_id(d["project_id"]), u.str_id(d["module_name"]), u.int_in(d["lines_of_code"], 0, 10**7), u.int_in(d["test_count"], 0, 10**7), u.int_in(d["defect_count"], 0, 10**7), u.parse_date(d["release_date"])]
        if None in vals: return u.inv(tid, "bad_input")
        pid, mn, loc, tc, dc, rd = vals
        dens = 0 if loc == 0 else u.div_he(dc * 10000, loc)
        ratio = 0 if loc == 0 else u.div_he(tc * 10000, loc)
        return {"task_id": tid, "status": "valid", "project_id": pid, "module_name": mn, "lines_of_code": loc, "test_count": tc, "defect_count": dc, "release_date": rd.isoformat(), "defect_density_bps": dens, "test_ratio_bps": ratio}

    def c3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent: return u.need(tid, absent)
        spec = [("project_id", u.str_id(d["project_id"])), ("start_date", u.parse_date(d["start_date"])), ("duration_days", u.int_in(d["duration_days"], 1, 3650)), ("labor_hours", u.int_in(d["labor_hours"], 0, 10**7)), ("labor_rate_cents", u.int_in(d["labor_rate_cents"], 0, 10**7)), ("material_cost_cents", u.int_in(d["material_cost_cents"], 0, 10**9)), ("reserve_bps", u.int_in(d["reserve_bps"], 0, 10000))]
        out = {"task_id": tid, "status": "valid"}
        for k, v in spec:
            if v is None: return u.inv(tid, "bad_input")
            out[k] = v
        labor = out["labor_rate_cents"] * out["labor_hours"]; base = out["material_cost_cents"] + labor
        hold = u.div_he(base * out["reserve_bps"], 10000)
        sd = out["start_date"]
        out["start_date"] = sd.isoformat()
        out["end_date"] = (sd + datetime.timedelta(days=out["duration_days"] - 1)).isoformat()
        out["labor_cost_cents"] = labor; out["subtotal_cents"] = base; out["reserve_cents"] = hold; out["total_budget_cents"] = base + hold
        return out

    def c4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent: return u.need(tid, absent)
        vals = [u.str_id(d["estimate_id"]), u.int_in(d["length_meters"], 0, 10**9), u.int_in(d["cost_per_meter_cents"], 0, 10**7), u.int_in(d["bridge_count"], 0, 1000), u.int_in(d["bridge_cost_cents"], 0, 10**9), u.int_in(d["reserve_bps"], 0, 10000)]
        if None in vals: return u.inv(tid, "bad_input")
        eid, lm, cpm, bc, bcc, rb = vals
        road = cpm * lm; bridges = bcc * bc; base = bridges + road; hold = u.div_he(base * rb, 10000)
        return {"task_id": tid, "status": "valid", "estimate_id": eid, "length_meters": lm, "cost_per_meter_cents": cpm, "bridge_count": bc, "bridge_cost_cents": bcc, "reserve_bps": rb, "road_cost_cents": road, "bridge_total_cents": bridges, "subtotal_cents": base, "reserve_cents": hold, "total_cost_cents": base + hold}

    def c5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if absent: return u.need(tid, absent)
        spec = [("plan_id", u.str_id(d["plan_id"])), ("design_load_kn", u.int_in(d["design_load_kn"], 0, 10**7)), ("safety_factor_bps", u.int_in(d["safety_factor_bps"], 10000, 50000)), ("capacity_kn", u.int_in(d["capacity_kn"], 0, 10**9)), ("cost_estimate_cents", u.int_in(d["cost_estimate_cents"], 0, 10**9)), ("approved_cost_cents", u.int_in(d["approved_cost_cents"], 0, 10**9))]
        out = {"task_id": tid, "status": "valid"}
        for k, v in spec:
            if v is None: return u.inv(tid, "bad_input")
            out[k] = v
        req = u.div_he(out["design_load_kn"] * out["safety_factor_bps"], 10000)
        ce = out["cost_estimate_cents"]
        out["required_capacity_kn"] = req
        out["capacity_ok"] = out["capacity_kn"] >= req
        out["cost_delta_bps"] = 0 if ce == 0 else u.div_he((out["approved_cost_cents"] - ce) * 10000, ce)
        return out

    CHECK_FNS = {T1: c1, T2: c2, T3: c3, T4: c4, T5: c5}
    return CHECK_FNS


def _init_b1():
    def fn_check_arch(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("app_id","standard_code","checks_total","checks_passed","exceptions","review_date")
        absent = []
        for k in keys:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        v1 = u.str_id(d["app_id"]); v2 = u.str_id(d["standard_code"])
        v3 = u.int_in(d["checks_total"], 1, 10000); v4 = u.int_in(d["checks_passed"], 0, 10000)
        v5 = u.int_in(d["exceptions"], 0, 1000); v6 = u.parse_date(d["review_date"])
        if v1 is None or v2 is None or v3 is None or v4 is None or v5 is None or v6 is None:
            return u.inv(tid, "bad_input")
        if v4 > v3 or v5 > v3: return u.inv(tid, "bad_input")
        rate = u.div_he(v4 * 10000, v3)
        return {"task_id": tid, "status": "valid", "pass_bps": rate, "compliant": (rate >= 9500) and (v5 <= 5)}

    def fn_check_rfid_doc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("device_id","freq_khz","tag_count","protocol","doc_date")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        x1 = u.str_id(d["device_id"]); x2 = u.int_in(d["freq_khz"], 1, 100000)
        x3 = u.int_in(d["tag_count"], 1, 1000000); x4 = u.str_id(d["protocol"])
        x5 = u.parse_date(d["doc_date"])
        if x1 is None or x2 is None or x3 is None or x4 is None or x5 is None:
            return u.inv(tid, "bad_input")
        bits = x3 * 96
        return {"task_id": tid, "status": "valid", "total_epc_bits": bits}

    def fn_check_rfid_supply(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("shipment_id","tag_reads","expected_reads","analysis_date")
        absent = []
        for k in keys:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        y1 = u.str_id(d["shipment_id"]); y2 = u.int_in(d["tag_reads"], 0, 1000000)
        y3 = u.int_in(d["expected_reads"], 1, 1000000); y4 = u.parse_date(d["analysis_date"])
        if y1 is None or y2 is None or y3 is None or y4 is None:
            return u.inv(tid, "bad_input")
        if y2 > y3: return u.inv(tid, "bad_input")
        bps = u.div_he(y2 * 10000, y3)
        return {"task_id": tid, "status": "valid", "accuracy_bps": bps}

    def fn_check_rfid_test(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("test_id","test_cases","passed_cases","failed_cases","test_date")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        z1 = u.str_id(d["test_id"]); z2 = u.int_in(d["test_cases"], 1, 100000)
        z3 = u.int_in(d["passed_cases"], 0, 100000); z4 = u.int_in(d["failed_cases"], 0, 100000)
        z5 = u.parse_date(d["test_date"])
        if z1 is None or z2 is None or z3 is None or z4 is None or z5 is None:
            return u.inv(tid, "bad_input")
        if z3 + z4 != z2: return u.inv(tid, "bad_input")
        rate = u.div_he(z3 * 10000, z2)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": rate}

    def fn_check_client_collect(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("client_id","hardware_count","software_count","network_segments","collect_date")
        absent = []
        for k in keys:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        w1 = u.str_id(d["client_id"]); w2 = u.int_in(d["hardware_count"], 0, 100000)
        w3 = u.int_in(d["software_count"], 0, 100000); w4 = u.int_in(d["network_segments"], 0, 10000)
        w5 = u.parse_date(d["collect_date"])
        if w1 is None or w2 is None or w3 is None or w4 is None or w5 is None:
            return u.inv(tid, "bad_input")
        total = w2 + w3 + w4
        return {"task_id": tid, "status": "valid", "total_assets": total}

    CHECK_FNS = {
        "onet-16351-verify-compliance-developed-applications-architec": fn_check_arch,
        "onet-16355-document-equipment-process-details-radio": fn_check_rfid_doc,
        "onet-16357-analyze-radio-frequency-identification-device": fn_check_rfid_supply,
        "onet-16359-test-radio-frequency-identification-device": fn_check_rfid_test,
        "onet-16371-collect-data-about-existing-client": fn_check_client_collect,
    }
    return CHECK_FNS


def _init_b2():
    T1 = "onet-16372-write-review-comment-documents-proposals"

    T2 = "onet-16374-review-health-safety-accident-worker"

    T3 = "onet-16377-estimate-time-resource-requirements-ergonomic"

    T4 = "onet-16389-develop-implement-research-methodologies-statisti"

    T5 = "onet-16393-collect-data-direct-observation-witnessing"

    def fn_check_doc(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("pages", 1, 10000), ("reviewers", 1, 100), ("minutes_per_page", 1, 600), ("comment_rate_bps", 0, 10000))
        names = tuple(s[0] for s in spec)
        absent = [n for n in names if n not in d]
        if absent: return u.need(tid, absent)
        if [k for k in d if k not in names]: return u.inv(tid, "bad_input")
        v = {}
        for n, lo, hi in spec:
            x = u.int_in(d[n], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[n] = x
        return {"task_id": tid, "status": "valid", "total_review_minutes": v["minutes_per_page"] * v["pages"] * v["reviewers"], "total_comments": u.div_he(v["comment_rate_bps"] * v["pages"], 10000)}

    def fn_check_safety(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("hazards", 0, 100000), ("near_misses", 0, 100000), ("days_lost", 0, 100000), ("actions_closed", 0, 100000))
        names = tuple(s[0] for s in spec)
        absent = [n for n in names if n not in d]
        if absent: return u.need(tid, absent)
        if [k for k in d if k not in names]: return u.inv(tid, "bad_input")
        v = {}
        for n, lo, hi in spec:
            x = u.int_in(d[n], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[n] = x
        t = v["hazards"] + v["near_misses"]
        return {"task_id": tid, "status": "valid", "risk_index": v["hazards"] * 100 + v["near_misses"] * 25 + v["days_lost"] * 10, "closure_bps": u.div_he(v["actions_closed"] * 10000, t) if t else 0}

    def fn_check_ergo(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("tasks_count", 1, 100000), ("minutes_per_task", 1, 10000), ("workers", 1, 10000), ("overhead_bps", 0, 10000))
        names = tuple(s[0] for s in spec)
        absent = [n for n in names if n not in d]
        if absent: return u.need(tid, absent)
        if [k for k in d if k not in names]: return u.inv(tid, "bad_input")
        v = {}
        for n, lo, hi in spec:
            x = u.int_in(d[n], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[n] = x
        b = v["tasks_count"] * v["minutes_per_task"] * v["workers"]
        total = u.div_he(b * (10000 + v["overhead_bps"]), 10000)
        return {"task_id": tid, "status": "valid", "base_minutes": b, "total_minutes": total, "person_hours": u.div_he(total, 60)}

    def fn_check_research(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("sample_size", 1, 10000000), ("strata", 1, 1000), ("response_rate_bps", 0, 10000), ("analysis_hours_per_stratum", 1, 10000))
        names = tuple(s[0] for s in spec)
        absent = [n for n in names if n not in d]
        if absent: return u.need(tid, absent)
        if [k for k in d if k not in names]: return u.inv(tid, "bad_input")
        v = {}
        for n, lo, hi in spec:
            x = u.int_in(d[n], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[n] = x
        e = u.div_he(v["sample_size"] * v["response_rate_bps"], 10000)
        return {"task_id": tid, "status": "valid", "effective_sample": e, "total_hours": v["strata"] * v["analysis_hours_per_stratum"], "per_stratum": u.div_he(e, v["strata"])}

    def fn_check_observe(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("observation_minutes", 1, 10000), ("sessions", 1, 10000), ("observers", 1, 1000), ("events_observed", 0, 1000000))
        names = tuple(s[0] for s in spec)
        absent = [n for n in names if n not in d]
        if absent: return u.need(tid, absent)
        if [k for k in d if k not in names]: return u.inv(tid, "bad_input")
        v = {}
        for n, lo, hi in spec:
            x = u.int_in(d[n], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[n] = x
        return {"task_id": tid, "status": "valid", "observer_minutes": v["observation_minutes"] * v["sessions"] * v["observers"], "events_per_hour": u.div_he(v["events_observed"] * 60, v["observation_minutes"] * v["sessions"])}

    CHECK_FNS = {T1: fn_check_doc, T2: fn_check_safety, T3: fn_check_ergo, T4: fn_check_research, T5: fn_check_observe}
    return CHECK_FNS


def _init_b3():
    def fn_check_ip(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for k in req:
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        doc = u.str_id(d["doc_id"]); claims = u.int_in(d["claims"], 1, 500)
        prior = u.int_in(d["prior_art"], 0, 10000); fee = u.int_in(d["fee_cents"], 0, 10**9)
        fdate = u.parse_date(d["filing_date"])
        if doc is None or claims is None or prior is None or fee is None or fdate is None: return u.inv(tid, "bad_input")
        den = claims + prior + 1
        return {"task_id": tid, "status": "valid", "doc_id": doc, "score_bps": u.div_he(claims * 1000, den), "fee_cents": fee, "filing_date": str(fdate)}

    def fn_check_vendor(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [k for k in req if k not in d]
        if missing: return u.need(tid, missing)
        vid = u.str_id(d["vendor_id"]); tests = u.int_in(d["tests"], 1, 10000)
        passed = u.int_in(d["passed"], 0, 10000); defects = u.int_in(d["defects"], 0, 10000)
        adate = u.parse_date(d["audit_date"])
        if vid is None or tests is None or passed is None or defects is None or adate is None: return u.inv(tid, "bad_input")
        if passed > tests: return u.inv(tid, "bad_input")
        rate = u.div_he(passed * 10000, tests)
        return {"task_id": tid, "status": "valid", "vendor_id": vid, "pass_bps": rate, "defects": defects, "audit_date": str(adate)}

    def fn_check_fab(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [k for k in req if k not in d]
        if missing: return u.need(tid, missing)
        mid = u.str_id(d["method_id"]); samples = u.int_in(d["samples"], 1, 10000)
        strength = u.int_in(d["strength_mpa"], 0, 100000); cost = u.int_in(d["cost_cents"], 0, 10**9)
        edate = u.parse_date(d["eval_date"])
        if mid is None or samples is None or strength is None or cost is None or edate is None: return u.inv(tid, "bad_input")
        avg = u.div_he(strength * 100, samples)
        return {"task_id": tid, "status": "valid", "method_id": mid, "avg_strength_c": avg, "cost_cents": cost, "eval_date": str(edate)}

    def fn_check_mems(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [k for k in req if k not in d]
        if missing: return u.need(tid, missing)
        pid = u.str_id(d["process_id"]); wafers = u.int_in(d["wafers"], 1, 10000)
        ybps = u.int_in(d["yield_bps"], 0, 10000); temp = u.int_in(d["temp_c"], -100, 1000)
        vdate = u.parse_date(d["val_date"])
        if pid is None or wafers is None or ybps is None or temp is None or vdate is None: return u.inv(tid, "bad_input")
        good = u.div_he(wafers * ybps, 10000)
        return {"task_id": tid, "status": "valid", "process_id": pid, "good_wafers": good, "temp_c": temp, "val_date": str(vdate)}

    def fn_check_harsh(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [k for k in req if k not in d]
        if missing: return u.need(tid, missing)
        did = u.str_id(d["device_id"]); cycles = u.int_in(d["cycles"], 1, 10**7)
        temp = u.int_in(d["temp_c"], -100, 1000); hum = u.int_in(d["humidity_bps"], 0, 10000)
        tdate = u.parse_date(d["test_date"])
        if did is None or cycles is None or temp is None or hum is None or tdate is None: return u.inv(tid, "bad_input")
        life = u.div_he(cycles * 100, temp + 273)
        return {"task_id": tid, "status": "valid", "device_id": did, "life_index": life, "humidity_bps": hum, "test_date": str(tdate)}

    CHECK_FNS = {
        "onet-16489-develop-file-intellectual-property-patent": fn_check_ip,
        "onet-16493-conduct-acceptance-tests-vendor-qualification": fn_check_vendor,
        "onet-16498-evaluate-fabrication-methods-joining-methods": fn_check_fab,
        "onet-16507-validate-fabrication-microelectromechanical-mems": fn_check_mems,
        "onet-16508-conduct-harsh-environmental-testing-accelerated": fn_check_harsh,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare administrative, technical, or statistical reports on traffic-operation matters": "onet-16305-prepare-administrative-technical-statistical-repo",
  "Develop or assist in the development of transportation-related computer software or computer processes": "onet-16308-develop-assist-development-transportation-compute",
  "Prepare project budgets, schedules, or specifications for labor or materials": "onet-16309-prepare-project-budgets-schedules-specifications",
  "Estimate transportation project costs": "onet-16318-estimate-transportation-project-costs",
  "Check construction plans, design calculations, or cost estimations to ensure completeness, accuracy": "onet-16320-check-construction-plans-design-calculations",
  "Verify compliance of developed applications with architectural standards and established practices": "onet-16351-verify-compliance-developed-applications-architec",
  "Document equipment or process details of radio frequency identification device (RFID) technology": "onet-16355-document-equipment-process-details-radio",
  "Analyze radio frequency identification device (RFID)-related supply chain data": "onet-16357-analyze-radio-frequency-identification-device",
  "Test radio frequency identification device (RFID) software to ensure proper functioning": "onet-16359-test-radio-frequency-identification-device",
  "Collect data about existing client hardware, software, networking": "onet-16371-collect-data-about-existing-client",
  "Write, review, or comment on documents, such as proposals, test plans, or procedures": "onet-16372-write-review-comment-documents-proposals",
  "Review health, safety, accident": "onet-16374-review-health-safety-accident-worker",
  "Estimate time or resource requirements for ergonomic or human factors research or development projects": "onet-16377-estimate-time-resource-requirements-ergonomic",
  "Develop or implement research methodologies or statistical analysis plans": "onet-16389-develop-implement-research-methodologies-statisti",
  "Collect data through direct observation of work activities or witnessing the conduct of tests": "onet-16393-collect-data-direct-observation-witnessing",
  "Develop or file intellectual property and patent disclosure or application documents related": "onet-16489-develop-file-intellectual-property-patent",
  "Conduct acceptance tests, vendor-qualification protocols, surveys, audits, corrective-action reviews": "onet-16493-conduct-acceptance-tests-vendor-qualification",
  "Evaluate materials, fabrication methods, joining methods, surface treatments": "onet-16498-evaluate-fabrication-methods-joining-methods",
  "Validate fabrication processes for microelectromechanical systems (MEMS)": "onet-16507-validate-fabrication-microelectromechanical-mems",
  "Conduct harsh environmental testing, accelerated aging, device characterization": "onet-16508-conduct-harsh-environmental-testing-accelerated"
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
