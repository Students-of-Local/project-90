#!/usr/bin/env python3
"""Deterministic renderer for onet-16305-prepare-administrative-technical-statistical-repo."""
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

    def r1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if d.get(f) is None]
        if miss: return u.need(tid, miss)
        rid = u.str_id(d["report_id"]); ps = u.parse_date(d["period_start"]); pe = u.parse_date(d["period_end"])
        vc = u.int_in(d["vehicle_count"], 0, 10**9); cc = u.int_in(d["crash_count"], 0, 10**9); rt = d["report_type"]
        if rid is None or ps is None or pe is None or vc is None or cc is None: return u.inv(tid, "bad_input")
        if not isinstance(rt, str) or rt not in ("administrative", "technical", "statistical") or pe < ps: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "report_id": rid, "period_start": ps.isoformat(), "period_end": pe.isoformat(), "vehicle_count": vc, "crash_count": cc, "report_type": rt, "period_days": (pe - ps).days + 1, "crash_rate_bps": u.div_he(cc * 10000, vc) if vc else 0}

    def r2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if d.get(f) is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["project_id"]); mn = u.str_id(d["module_name"]); rd = u.parse_date(d["release_date"])
        loc = u.int_in(d["lines_of_code"], 0, 10**7); tc = u.int_in(d["test_count"], 0, 10**7); dc = u.int_in(d["defect_count"], 0, 10**7)
        if pid is None or mn is None or rd is None or loc is None or tc is None or dc is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "project_id": pid, "module_name": mn, "lines_of_code": loc, "test_count": tc, "defect_count": dc, "release_date": rd.isoformat(), "defect_density_bps": u.div_he(dc * 10000, loc) if loc else 0, "test_ratio_bps": u.div_he(tc * 10000, loc) if loc else 0}

    def r3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if d.get(f) is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["project_id"]); sd = u.parse_date(d["start_date"]); dd = u.int_in(d["duration_days"], 1, 3650)
        lh = u.int_in(d["labor_hours"], 0, 10**7); lr = u.int_in(d["labor_rate_cents"], 0, 10**7)
        mc = u.int_in(d["material_cost_cents"], 0, 10**9); rb = u.int_in(d["reserve_bps"], 0, 10000)
        if pid is None or sd is None or dd is None or lh is None or lr is None or mc is None or rb is None: return u.inv(tid, "bad_input")
        lc = lh * lr; sub = lc + mc; res = u.div_he(sub * rb, 10000)
        return {"task_id": tid, "status": "valid", "project_id": pid, "labor_hours": lh, "labor_rate_cents": lr, "material_cost_cents": mc, "reserve_bps": rb, "start_date": sd.isoformat(), "duration_days": dd, "labor_cost_cents": lc, "subtotal_cents": sub, "reserve_cents": res, "total_budget_cents": sub + res, "end_date": (sd + datetime.timedelta(days=dd - 1)).isoformat()}

    def r4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if d.get(f) is None]
        if miss: return u.need(tid, miss)
        eid = u.str_id(d["estimate_id"]); lm = u.int_in(d["length_meters"], 0, 10**9); cpm = u.int_in(d["cost_per_meter_cents"], 0, 10**7)
        bc = u.int_in(d["bridge_count"], 0, 1000); bcc = u.int_in(d["bridge_cost_cents"], 0, 10**9); rb = u.int_in(d["reserve_bps"], 0, 10000)
        if eid is None or lm is None or cpm is None or bc is None or bcc is None or rb is None: return u.inv(tid, "bad_input")
        rc = lm * cpm; bt = bc * bcc; sub = rc + bt; res = u.div_he(sub * rb, 10000)
        return {"task_id": tid, "status": "valid", "estimate_id": eid, "length_meters": lm, "cost_per_meter_cents": cpm, "bridge_count": bc, "bridge_cost_cents": bcc, "reserve_bps": rb, "road_cost_cents": rc, "bridge_total_cents": bt, "subtotal_cents": sub, "reserve_cents": res, "total_cost_cents": sub + res}

    def r5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if d.get(f) is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["plan_id"]); dl = u.int_in(d["design_load_kn"], 0, 10**7); sf = u.int_in(d["safety_factor_bps"], 10000, 50000)
        cap = u.int_in(d["capacity_kn"], 0, 10**9); ce = u.int_in(d["cost_estimate_cents"], 0, 10**9); ac = u.int_in(d["approved_cost_cents"], 0, 10**9)
        if pid is None or dl is None or sf is None or cap is None or ce is None or ac is None: return u.inv(tid, "bad_input")
        req = u.div_he(dl * sf, 10000)
        return {"task_id": tid, "status": "valid", "plan_id": pid, "design_load_kn": dl, "safety_factor_bps": sf, "capacity_kn": cap, "cost_estimate_cents": ce, "approved_cost_cents": ac, "required_capacity_kn": req, "capacity_ok": cap >= req, "cost_delta_bps": u.div_he((ac - ce) * 10000, ce) if ce else 0}

    RENDER_FNS = {T1: r1, T2: r2, T3: r3, T4: r4, T5: r5}
    return RENDER_FNS


def _init_b1():
    def fn_render_arch(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("app_id","standard_code","checks_total","checks_passed","exceptions","review_date")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        a = u.str_id(d["app_id"]); s = u.str_id(d["standard_code"])
        ct = u.int_in(d["checks_total"], 1, 10000); cp = u.int_in(d["checks_passed"], 0, 10000)
        ex = u.int_in(d["exceptions"], 0, 1000); rd = u.parse_date(d["review_date"])
        if None in (a, s, ct, cp, ex, rd): return u.inv(tid, "bad_input")
        if cp > ct or ex > ct: return u.inv(tid, "bad_input")
        bps = u.div_he(cp * 10000, ct)
        return {"task_id": tid, "status": "valid", "pass_bps": bps, "compliant": bps >= 9500 and ex <= 5}

    def fn_render_rfid_doc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("device_id","freq_khz","tag_count","protocol","doc_date")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        dev = u.str_id(d["device_id"]); fq = u.int_in(d["freq_khz"], 1, 100000)
        tc = u.int_in(d["tag_count"], 1, 1000000); pr = u.str_id(d["protocol"])
        dd = u.parse_date(d["doc_date"])
        if None in (dev, fq, tc, pr, dd): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_epc_bits": tc * 96}

    def fn_render_rfid_supply(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("shipment_id","tag_reads","expected_reads","analysis_date")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        sh = u.str_id(d["shipment_id"]); tr = u.int_in(d["tag_reads"], 0, 1000000)
        er = u.int_in(d["expected_reads"], 1, 1000000); ad = u.parse_date(d["analysis_date"])
        if None in (sh, tr, er, ad): return u.inv(tid, "bad_input")
        if tr > er: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "accuracy_bps": u.div_he(tr * 10000, er)}

    def fn_render_rfid_test(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("test_id","test_cases","passed_cases","failed_cases","test_date")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        ti = u.str_id(d["test_id"]); tc = u.int_in(d["test_cases"], 1, 100000)
        pc = u.int_in(d["passed_cases"], 0, 100000); fc = u.int_in(d["failed_cases"], 0, 100000)
        td = u.parse_date(d["test_date"])
        if None in (ti, tc, pc, fc, td): return u.inv(tid, "bad_input")
        if pc + fc != tc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pass_rate_bps": u.div_he(pc * 10000, tc)}

    def fn_render_client_collect(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("client_id","hardware_count","software_count","network_segments","collect_date")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        ci = u.str_id(d["client_id"]); hc = u.int_in(d["hardware_count"], 0, 100000)
        sc = u.int_in(d["software_count"], 0, 100000); ns = u.int_in(d["network_segments"], 0, 10000)
        cd = u.parse_date(d["collect_date"])
        if None in (ci, hc, sc, ns, cd): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_assets": hc + sc + ns}

    RENDER_FNS = {
        "onet-16351-verify-compliance-developed-applications-architec": fn_render_arch,
        "onet-16355-document-equipment-process-details-radio": fn_render_rfid_doc,
        "onet-16357-analyze-radio-frequency-identification-device": fn_render_rfid_supply,
        "onet-16359-test-radio-frequency-identification-device": fn_render_rfid_test,
        "onet-16371-collect-data-about-existing-client": fn_render_client_collect,
    }
    return RENDER_FNS


def _init_b2():
    T1 = "onet-16372-write-review-comment-documents-proposals"

    T2 = "onet-16374-review-health-safety-accident-worker"

    T3 = "onet-16377-estimate-time-resource-requirements-ergonomic"

    T4 = "onet-16389-develop-implement-research-methodologies-statisti"

    T5 = "onet-16393-collect-data-direct-observation-witnessing"

    def fn_render_doc(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("pages", "reviewers", "minutes_per_page", "comment_rate_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        p = u.int_in(d["pages"], 1, 10000); r = u.int_in(d["reviewers"], 1, 100)
        m = u.int_in(d["minutes_per_page"], 1, 600); c = u.int_in(d["comment_rate_bps"], 0, 10000)
        if None in (p, r, m, c): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_review_minutes": p * m * r, "total_comments": u.div_he(p * c, 10000)}

    def fn_render_safety(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("hazards", "near_misses", "days_lost", "actions_closed")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        h = u.int_in(d["hazards"], 0, 100000); n = u.int_in(d["near_misses"], 0, 100000)
        l = u.int_in(d["days_lost"], 0, 100000); a = u.int_in(d["actions_closed"], 0, 100000)
        if None in (h, n, l, a): return u.inv(tid, "bad_input")
        t = h + n
        return {"task_id": tid, "status": "valid", "risk_index": h * 100 + n * 25 + l * 10, "closure_bps": u.div_he(a * 10000, t) if t else 0}

    def fn_render_ergo(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("tasks_count", "minutes_per_task", "workers", "overhead_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        t = u.int_in(d["tasks_count"], 1, 100000); m = u.int_in(d["minutes_per_task"], 1, 10000)
        w = u.int_in(d["workers"], 1, 10000); o = u.int_in(d["overhead_bps"], 0, 10000)
        if None in (t, m, w, o): return u.inv(tid, "bad_input")
        b = t * m * w
        total = u.div_he(b * (10000 + o), 10000)
        return {"task_id": tid, "status": "valid", "base_minutes": b, "total_minutes": total, "person_hours": u.div_he(total, 60)}

    def fn_render_research(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("sample_size", "strata", "response_rate_bps", "analysis_hours_per_stratum")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        s = u.int_in(d["sample_size"], 1, 10000000); r = u.int_in(d["strata"], 1, 1000)
        p = u.int_in(d["response_rate_bps"], 0, 10000); h = u.int_in(d["analysis_hours_per_stratum"], 1, 10000)
        if None in (s, r, p, h): return u.inv(tid, "bad_input")
        e = u.div_he(s * p, 10000)
        return {"task_id": tid, "status": "valid", "effective_sample": e, "total_hours": r * h, "per_stratum": u.div_he(e, r)}

    def fn_render_observe(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("observation_minutes", "sessions", "observers", "events_observed")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        m = u.int_in(d["observation_minutes"], 1, 10000); s = u.int_in(d["sessions"], 1, 10000)
        o = u.int_in(d["observers"], 1, 1000); e = u.int_in(d["events_observed"], 0, 1000000)
        if None in (m, s, o, e): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "observer_minutes": m * s * o, "events_per_hour": u.div_he(e * 60, m * s)}

    RENDER_FNS = {T1: fn_render_doc, T2: fn_render_safety, T3: fn_render_ergo, T4: fn_render_research, T5: fn_render_observe}
    return RENDER_FNS


def _init_b3():
    def fn_render_ip(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        doc = u.str_id(d.get("doc_id")); claims = u.int_in(d.get("claims"), 1, 500)
        prior = u.int_in(d.get("prior_art"), 0, 10000); fee = u.int_in(d.get("fee_cents"), 0, 10**9)
        fdate = u.parse_date(d.get("filing_date"))
        if None in (doc, claims, prior, fee, fdate): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "doc_id": doc, "score_bps": u.div_he(claims * 1000, claims + prior + 1), "fee_cents": fee, "filing_date": str(fdate)}

    def fn_render_vendor(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        vid = u.str_id(d.get("vendor_id")); tests = u.int_in(d.get("tests"), 1, 10000)
        passed = u.int_in(d.get("passed"), 0, 10000); defects = u.int_in(d.get("defects"), 0, 10000)
        adate = u.parse_date(d.get("audit_date"))
        if None in (vid, tests, passed, defects, adate) or passed > tests: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "vendor_id": vid, "pass_bps": u.div_he(passed * 10000, tests), "defects": defects, "audit_date": str(adate)}

    def fn_render_fab(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        mid = u.str_id(d.get("method_id")); samples = u.int_in(d.get("samples"), 1, 10000)
        strength = u.int_in(d.get("strength_mpa"), 0, 100000); cost = u.int_in(d.get("cost_cents"), 0, 10**9)
        edate = u.parse_date(d.get("eval_date"))
        if None in (mid, samples, strength, cost, edate): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "method_id": mid, "avg_strength_c": u.div_he(strength * 100, samples), "cost_cents": cost, "eval_date": str(edate)}

    def fn_render_mems(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d.get("process_id")); wafers = u.int_in(d.get("wafers"), 1, 10000)
        ybps = u.int_in(d.get("yield_bps"), 0, 10000); temp = u.int_in(d.get("temp_c"), -100, 1000)
        vdate = u.parse_date(d.get("val_date"))
        if None in (pid, wafers, ybps, temp, vdate): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "process_id": pid, "good_wafers": u.div_he(wafers * ybps, 10000), "temp_c": temp, "val_date": str(vdate)}

    def fn_render_harsh(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        did = u.str_id(d.get("device_id")); cycles = u.int_in(d.get("cycles"), 1, 10**7)
        temp = u.int_in(d.get("temp_c"), -100, 1000); hum = u.int_in(d.get("humidity_bps"), 0, 10000)
        tdate = u.parse_date(d.get("test_date"))
        if None in (did, cycles, temp, hum, tdate): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "device_id": did, "life_index": u.div_he(cycles * 100, temp + 273), "humidity_bps": hum, "test_date": str(tdate)}

    RENDER_FNS = {
        "onet-16489-develop-file-intellectual-property-patent": fn_render_ip,
        "onet-16493-conduct-acceptance-tests-vendor-qualification": fn_render_vendor,
        "onet-16498-evaluate-fabrication-methods-joining-methods": fn_render_fab,
        "onet-16507-validate-fabrication-microelectromechanical-mems": fn_render_mems,
        "onet-16508-conduct-harsh-environmental-testing-accelerated": fn_render_harsh,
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
