#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16521-debug-robotics-programs."""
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
  "onet-16521-debug-robotics-programs": "onet-16521-debug-robotics-programs",
  "onet-16528-design-software-control-robotic-applications": "onet-16528-design-software-control-robotic-applications",
  "onet-16547-write-reports-document-wind-farm": "onet-16547-write-reports-document-wind-farm",
  "onet-16555-monitor-wind-farm-construction-compliance": "onet-16555-monitor-wind-farm-construction-compliance",
  "onet-16557-develop-specifications-wind-technology-components": "onet-16557-develop-specifications-wind-technology-components",
  "onet-16558-develop-active-control-algorithms-electronics": "onet-16558-develop-active-control-algorithms-electronics",
  "onet-16562-analyze-operation-wind-farms-wind": "onet-16562-analyze-operation-wind-farms-wind",
  "onet-16564-review-specifications-recommend-engineering-manuf": "onet-16564-review-specifications-recommend-engineering-manuf",
  "onet-16570-develop-design-specifications-functional-requirem": "onet-16570-develop-design-specifications-functional-requirem",
  "onet-16573-create-checklists-review-inspection-completed": "onet-16573-create-checklists-review-inspection-completed",
  "onet-16574-design-coordinate-design-photovoltaic-solar": "onet-16574-design-coordinate-design-photovoltaic-solar",
  "onet-16575-conduct-engineering-site-audits-collect": "onet-16575-conduct-engineering-site-audits-collect",
  "onet-16579-maintain-service-records-robotic-equipment": "onet-16579-maintain-service-records-robotic-equipment",
  "onet-16581-document-robotics-test-results": "onet-16581-document-robotics-test-results",
  "onet-16606-document-test-results-cameras-spreadsheets": "onet-16606-document-test-results-cameras-spreadsheets",
  "onet-16608-analyze-test-data-automotive-subsystems": "onet-16608-analyze-test-data-automotive-subsystems",
  "onet-16616-document-destructive-testing-methods-results": "onet-16616-document-destructive-testing-methods-results",
  "onet-16620-interpret-evaluate-test-results-accordance": "onet-16620-interpret-evaluate-test-results-accordance",
  "onet-16621-identify-defects-concrete-building-thermal": "onet-16621-identify-defects-concrete-building-thermal",
  "onet-16622-identify-defects-solid-ultrasonic-testing": "onet-16622-identify-defects-solid-ultrasonic-testing"
}
REQ_FIELDS = {
  "onet-16521-debug-robotics-programs": [
    "program_id",
    "cycle_count",
    "failed_cycles",
    "repair_minutes",
    "labor_rate_cents",
    "severity"
  ],
  "onet-16528-design-software-control-robotic-applications": [
    "project_id",
    "modules",
    "safety_level",
    "test_hours",
    "defect_count",
    "budget_cents"
  ],
  "onet-16547-write-reports-document-wind-farm": [
    "report_id",
    "turbines",
    "tests_passed",
    "tests_total",
    "voltage_kv",
    "insulation_mohm",
    "duration_minutes"
  ],
  "onet-16555-monitor-wind-farm-construction-compliance": [
    "site_id",
    "inspections",
    "violations",
    "env_score",
    "reg_score",
    "remediation_days"
  ],
  "onet-16557-develop-specifications-wind-technology-components": [
    "component_id",
    "rated_power_kw",
    "rotor_diameter_m",
    "cut_in_ms",
    "rated_ms",
    "cut_out_ms",
    "tolerance_bps"
  ],
  "onet-16558-develop-active-control-algorithms-electronics": [
    "loop_hz",
    "sensor_us",
    "compute_us",
    "actuate_us"
  ],
  "onet-16562-analyze-operation-wind-farms-wind": [
    "rated_kw",
    "hours",
    "actual_kwh",
    "downtime_hrs"
  ],
  "onet-16564-review-specifications-recommend-engineering-manuf": [
    "base_watt",
    "gain_bps",
    "unit_cost_cents",
    "delta_cost_cents"
  ],
  "onet-16570-develop-design-specifications-functional-requirem": [
    "annual_kwh",
    "sun_hrs_day",
    "derate_bps",
    "panel_watt"
  ],
  "onet-16573-create-checklists-review-inspection-completed": [
    "passed_items",
    "failed_items",
    "critical_fails",
    "min_pass_bps"
  ],
  "onet-16574-design-coordinate-design-photovoltaic-solar": [
    "module_voc_mv",
    "series_cnt",
    "parallel_cnt",
    "inv_max_mv",
    "module_watt"
  ],
  "onet-16575-conduct-engineering-site-audits-collect": [
    "roof_area_m2",
    "usable_bps",
    "load_kg_m2",
    "min_load_kg_m2",
    "panel_area_m2"
  ],
  "onet-16579-maintain-service-records-robotic-equipment": [
    "last_service_hrs",
    "curr_hrs",
    "interval_hrs",
    "fault_count"
  ],
  "onet-16581-document-robotics-test-results": [
    "trials",
    "successes",
    "mean_err_um",
    "max_err_um",
    "min_rate_bps"
  ],
  "onet-16606-document-test-results-cameras-spreadsheets": [
    "frames",
    "fps",
    "bytes_per_frame",
    "sheets",
    "rows_per_sheet"
  ],
  "onet-16608-analyze-test-data-automotive-subsystems": [
    "component_id",
    "test_date",
    "measurements"
  ],
  "onet-16616-document-destructive-testing-methods-results": [
    "method",
    "specimen_id",
    "results"
  ],
  "onet-16620-interpret-evaluate-test-results-accordance": [
    "test_id",
    "standard",
    "values"
  ],
  "onet-16621-identify-defects-concrete-building-thermal": [
    "material",
    "thermal_data",
    "threshold"
  ],
  "onet-16622-identify-defects-solid-ultrasonic-testing": [
    "material_id",
    "ultrasound_readings",
    "calibration"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16521-debug-robotics-programs": [
    "cycle_count",
    "failed_cycles",
    "labor_rate_cents",
    "program_id",
    "repair_minutes",
    "severity"
  ],
  "onet-16528-design-software-control-robotic-applications": [
    "budget_cents",
    "defect_count",
    "modules",
    "project_id",
    "safety_level",
    "test_hours"
  ],
  "onet-16547-write-reports-document-wind-farm": [
    "duration_minutes",
    "insulation_mohm",
    "report_id",
    "tests_passed",
    "tests_total",
    "turbines",
    "voltage_kv"
  ],
  "onet-16555-monitor-wind-farm-construction-compliance": [
    "env_score",
    "inspections",
    "reg_score",
    "remediation_days",
    "site_id",
    "violations"
  ],
  "onet-16557-develop-specifications-wind-technology-components": [
    "component_id",
    "cut_in_ms",
    "cut_out_ms",
    "rated_ms",
    "rated_power_kw",
    "rotor_diameter_m",
    "tolerance_bps"
  ],
  "onet-16558-develop-active-control-algorithms-electronics": [
    "actuate_us",
    "compute_us",
    "loop_hz",
    "sensor_us"
  ],
  "onet-16562-analyze-operation-wind-farms-wind": [
    "actual_kwh",
    "downtime_hrs",
    "hours",
    "rated_kw"
  ],
  "onet-16564-review-specifications-recommend-engineering-manuf": [
    "base_watt",
    "delta_cost_cents",
    "gain_bps",
    "unit_cost_cents"
  ],
  "onet-16570-develop-design-specifications-functional-requirem": [
    "annual_kwh",
    "derate_bps",
    "panel_watt",
    "sun_hrs_day"
  ],
  "onet-16573-create-checklists-review-inspection-completed": [
    "critical_fails",
    "failed_items",
    "min_pass_bps",
    "passed_items"
  ],
  "onet-16574-design-coordinate-design-photovoltaic-solar": [
    "inv_max_mv",
    "module_voc_mv",
    "module_watt",
    "parallel_cnt",
    "series_cnt"
  ],
  "onet-16575-conduct-engineering-site-audits-collect": [
    "load_kg_m2",
    "min_load_kg_m2",
    "panel_area_m2",
    "roof_area_m2",
    "usable_bps"
  ],
  "onet-16579-maintain-service-records-robotic-equipment": [
    "curr_hrs",
    "fault_count",
    "interval_hrs",
    "last_service_hrs"
  ],
  "onet-16581-document-robotics-test-results": [
    "max_err_um",
    "mean_err_um",
    "min_rate_bps",
    "successes",
    "trials"
  ],
  "onet-16606-document-test-results-cameras-spreadsheets": [
    "bytes_per_frame",
    "fps",
    "frames",
    "rows_per_sheet",
    "sheets"
  ],
  "onet-16608-analyze-test-data-automotive-subsystems": [
    "component_id",
    "measurements",
    "test_date",
    "tolerance"
  ],
  "onet-16616-document-destructive-testing-methods-results": [
    "equipment",
    "method",
    "results",
    "specimen_id"
  ],
  "onet-16620-interpret-evaluate-test-results-accordance": [
    "procedure",
    "standard",
    "test_id",
    "values"
  ],
  "onet-16621-identify-defects-concrete-building-thermal": [
    "ambient_temp",
    "material",
    "thermal_data",
    "threshold"
  ],
  "onet-16622-identify-defects-solid-ultrasonic-testing": [
    "calibration",
    "frequency",
    "material_id",
    "ultrasound_readings"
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

    def fn_check_t1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for f in ("program_id", "cycle_count", "failed_cycles", "repair_minutes", "labor_rate_cents", "severity"):
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        if u.str_id(d.get("program_id")) is None: return u.inv(tid, "bad_input")
        cyc = u.int_in(d.get("cycle_count"), 1, 10000000)
        fail = u.int_in(d.get("failed_cycles"), 0, 10000000)
        rep = u.int_in(d.get("repair_minutes"), 0, 100000)
        rate = u.int_in(d.get("labor_rate_cents"), 0, 1000000)
        sev = u.int_in(d.get("severity"), 1, 5)
        if None in (cyc, fail, rep, rate, sev) or fail > cyc: return u.inv(tid, "bad_input")
        fault = u.div_he(fail * 10000, cyc)
        return {"task_id": tid, "status": "valid", "fault_rate_bps": fault, "pass_rate_bps": 10000 - fault, "repair_cost_cents": rep * rate, "risk_score": fault * sev}

    def fn_check_t2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = [f for f in ("project_id", "modules", "safety_level", "test_hours", "defect_count", "budget_cents") if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        if u.str_id(d.get("project_id")) is None: return u.inv(tid, "bad_input")
        mod = u.int_in(d.get("modules"), 1, 1000)
        saf = u.int_in(d.get("safety_level"), 1, 5)
        hrs = u.int_in(d.get("test_hours"), 0, 100000)
        defc = u.int_in(d.get("defect_count"), 0, 100000)
        bud = u.int_in(d.get("budget_cents"), 0, 10**12)
        if None in (mod, saf, hrs, defc, bud): return u.inv(tid, "bad_input")
        req = mod * saf * 10
        cov = 10000 if hrs >= req else u.div_he(hrs * 10000, req)
        return {"task_id": tid, "status": "valid", "coverage_bps": cov, "budget_per_module_cents": u.div_he(bud, mod), "risk_penalty": defc * saf}

    def fn_check_t3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for f in ("report_id", "turbines", "tests_passed", "tests_total", "voltage_kv", "insulation_mohm", "duration_minutes"):
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        if u.str_id(d.get("report_id")) is None: return u.inv(tid, "bad_input")
        turb = u.int_in(d.get("turbines"), 1, 1000)
        ps = u.int_in(d.get("tests_passed"), 0, 100000)
        tt = u.int_in(d.get("tests_total"), 1, 100000)
        kv = u.int_in(d.get("voltage_kv"), 0, 1000)
        ins = u.int_in(d.get("insulation_mohm"), 0, 100000)
        dur = u.int_in(d.get("duration_minutes"), 0, 100000)
        if None in (turb, ps, tt, kv, ins, dur) or ps > tt: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pass_rate_bps": u.div_he(ps * 10000, tt), "insulation_margin_mohm": ins - kv * 10, "test_minutes_per_turbine": u.div_he(dur, turb)}

    def fn_check_t4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = [f for f in ("site_id", "inspections", "violations", "env_score", "reg_score", "remediation_days") if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        if u.str_id(d.get("site_id")) is None: return u.inv(tid, "bad_input")
        insp = u.int_in(d.get("inspections"), 1, 10000)
        viol = u.int_in(d.get("violations"), 0, 10000)
        env = u.int_in(d.get("env_score"), 0, 100)
        reg = u.int_in(d.get("reg_score"), 0, 100)
        rem = u.int_in(d.get("remediation_days"), 0, 10000)
        if None in (insp, viol, env, reg, rem) or viol > insp: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "comp_bps": u.div_he((env + reg) * 10000, 200), "violation_rate_bps": u.div_he(viol * 10000, insp), "remediation_cost_cents": rem * 50000}

    def fn_check_t5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for f in ("component_id", "rated_power_kw", "rotor_diameter_m", "cut_in_ms", "rated_ms", "cut_out_ms", "tolerance_bps"):
            if f not in d or d[f] is None: need.append(f)
        if need: return u.need(tid, need)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        if u.str_id(d.get("component_id")) is None: return u.inv(tid, "bad_input")
        pw = u.int_in(d.get("rated_power_kw"), 1, 100000)
        dia = u.int_in(d.get("rotor_diameter_m"), 1, 500)
        ci = u.int_in(d.get("cut_in_ms"), 1, 100)
        rm = u.int_in(d.get("rated_ms"), 1, 100)
        co = u.int_in(d.get("cut_out_ms"), 1, 100)
        tol = u.int_in(d.get("tolerance_bps"), 0, 10000)
        if None in (pw, dia, ci, rm, co, tol) or not (ci < rm < co): return u.inv(tid, "bad_input")
        area = u.div_he(dia * dia * 3927, 5000)
        return {"task_id": tid, "status": "valid", "swept_area_m2": area, "specific_power_w_m2": u.div_he(pw * 1000, area), "wind_window_bps": u.div_he((co - ci) * 10000, co), "tolerance_power_kw": u.div_he(pw * tol, 10000)}

    CHECK_FNS = {
        "onet-16521-debug-robotics-programs": fn_check_t1,
        "onet-16528-design-software-control-robotic-applications": fn_check_t2,
        "onet-16547-write-reports-document-wind-farm": fn_check_t3,
        "onet-16555-monitor-wind-farm-construction-compliance": fn_check_t4,
        "onet-16557-develop-specifications-wind-technology-components": fn_check_t5,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_ctrl(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [f for f in req if d.get(f) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        hz = u.int_in(d["loop_hz"], 1, 100000)
        s = u.int_in(d["sensor_us"], 0, 1000000)
        c = u.int_in(d["compute_us"], 0, 1000000)
        a = u.int_in(d["actuate_us"], 0, 1000000)
        if any(v is None for v in (hz, s, c, a)):
            return u.inv(tid, "bad_input")
        bud = he(1000000, hz)
        tot = sum((s, c, a))
        util = he(tot * 10000, bud) if bud > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "period_us": bud,
            "used_us": tot,
            "slack_us": bud - tot,
            "util_bps": util,
            "meets_deadline": tot <= bud,
        }

    def fn_check_wind(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if b * 2 > q or (b * 2 == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [k for k in req if d.get(k) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        kw = u.int_in(d["rated_kw"], 1, 1000000)
        h = u.int_in(d["hours"], 1, 8784)
        gen = u.int_in(d["actual_kwh"], 0, 10**12)
        out = u.int_in(d["downtime_hrs"], 0, 8784)
        if any(x is None for x in (kw, h, gen, out)) or out > h:
            return u.inv(tid, "bad_input")
        cap = kw * h
        up = h - out
        return {
            "task_id": tid,
            "status": "valid",
            "max_kwh": cap,
            "capacity_factor_bps": bankers(gen * 10000, cap),
            "availability_bps": bankers(up * 10000, h),
        }

    def fn_check_solar_spec(tid, d, u):
        def round_he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [nm for nm in req if d.get(nm) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w0 = u.int_in(d["base_watt"], 1, 10000)
        g = u.int_in(d["gain_bps"], 0, 10000)
        c0 = u.int_in(d["unit_cost_cents"], 1, 10**9)
        dc = u.int_in(d["delta_cost_cents"], -10**9, 10**9)
        if any(v is None for v in (w0, g, c0, dc)) or c0 + dc < 1:
            return u.inv(tid, "bad_input")
        w1 = round_he(w0 * (10000 + g), 10000)
        c1 = c0 + dc
        r0 = round_he(100 * c0, w0)
        r1 = round_he(100 * c1, w1)
        return {
            "task_id": tid,
            "status": "valid",
            "new_watt": w1,
            "new_cost_cents": c1,
            "old_cpw_x100": r0,
            "new_cpw_x100": r1,
            "recommended": r1 < r0,
        }

    def fn_check_pv_design(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        yr = u.int_in(d["annual_kwh"], 1, 10**9)
        sun = u.int_in(d["sun_hrs_day"], 1, 16)
        der = u.int_in(d["derate_bps"], 1000, 10000)
        mod_w = u.int_in(d["panel_watt"], 50, 2000)
        if any(v is None for v in (yr, sun, der, mod_w)):
            return u.inv(tid, "bad_input")
        denom = 365 * sun * der
        dc_w = -((-(yr * 10000000)) // denom)
        cnt = -((-dc_w) // mod_w)
        return {
            "task_id": tid,
            "status": "valid",
            "required_dc_watts": dc_w,
            "panel_count": cnt,
            "installed_dc_watts": cnt * mod_w,
        }

    def fn_check_solar_chk(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["passed_items"], 0, 10000)
        f = u.int_in(d["failed_items"], 0, 10000)
        c = u.int_in(d["critical_fails"], 0, 10000)
        lim = u.int_in(d["min_pass_bps"], 0, 10000)
        if any(x is None for x in (p, f, c, lim)) or p + f == 0 or c > f:
            return u.inv(tid, "bad_input")
        n = p + f
        rate = he(p * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "total_items": n,
            "pass_bps": rate,
            "approved": c == 0 and rate >= lim,
        }

    CHECK_FNS = {
        "onet-16558-develop-active-control-algorithms-electronics": fn_check_ctrl,
        "onet-16562-analyze-operation-wind-farms-wind": fn_check_wind,
        "onet-16564-review-specifications-recommend-engineering-manuf": fn_check_solar_spec,
        "onet-16570-develop-design-specifications-functional-requirem": fn_check_pv_design,
        "onet-16573-create-checklists-review-inspection-completed": fn_check_solar_chk,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_pv_str(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["module_voc_mv"], 1000, 200000)
        s = u.int_in(d["series_cnt"], 1, 100)
        p = u.int_in(d["parallel_cnt"], 1, 100)
        cap = u.int_in(d["inv_max_mv"], 10000, 2000000)
        w = u.int_in(d["module_watt"], 50, 2000)
        if any(x is None for x in (v, s, p, cap, w)):
            return u.inv(tid, "bad_input")
        sv = s * v
        mods = s * p
        return {
            "task_id": tid,
            "status": "valid",
            "string_voc_mv": sv,
            "total_dc_watts": mods * w,
            "voltage_safe": sv <= cap,
        }

    def fn_check_site_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        area = u.int_in(d["roof_area_m2"], 1, 1000000)
        pct = u.int_in(d["usable_bps"], 0, 10000)
        load = u.int_in(d["load_kg_m2"], 1, 10000)
        req_load = u.int_in(d["min_load_kg_m2"], 1, 10000)
        unit = u.int_in(d["panel_area_m2"], 1, 100)
        if any(v is None for v in (area, pct, load, req_load, unit)):
            return u.inv(tid, "bad_input")
        net_m2, _ = divmod(area * pct, 10000)
        cnt, _ = divmod(net_m2, unit)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_m2": net_m2,
            "max_panels": cnt,
            "struct_ok": load >= req_load,
        }

    def fn_check_rsvc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h0 = u.int_in(d["last_service_hrs"], 0, 1000000)
        h1 = u.int_in(d["curr_hrs"], 0, 1000000)
        step = u.int_in(d["interval_hrs"], 1, 100000)
        errs = u.int_in(d["fault_count"], 0, 10000)
        if any(x is None for x in (h0, h1, step, errs)) or h1 < h0:
            return u.inv(tid, "bad_input")
        used = h1 - h0
        left = step - used
        return {
            "task_id": tid,
            "status": "valid",
            "elapsed_hrs": used,
            "remaining_hrs": left,
            "service_due": used >= step or errs > 2,
        }

    def fn_check_rtest(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["trials"], 1, 1000000)
        s = u.int_in(d["successes"], 0, 1000000)
        err = u.int_in(d["mean_err_um"], 0, 1000000)
        lim = u.int_in(d["max_err_um"], 0, 1000000)
        floor = u.int_in(d["min_rate_bps"], 0, 10000)
        if any(v is None for v in (n, s, err, lim, floor)) or s > n:
            return u.inv(tid, "bad_input")
        bps = he(s * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "failures": n - s,
            "rate_bps": bps,
            "passed": bps >= floor and err <= lim,
        }

    def fn_check_media(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["frames"], 1, 10**8)
        rate = u.int_in(d["fps"], 1, 1000)
        sz = u.int_in(d["bytes_per_frame"], 1, 10**8)
        tabs = u.int_in(d["sheets"], 1, 1000)
        rows = u.int_in(d["rows_per_sheet"], 1, 10**6)
        if any(x is None for x in (n, rate, sz, tabs, rows)):
            return u.inv(tid, "bad_input")
        ms = bankers(n * 1000, rate)
        kib = -((-(n * sz)) // 1024)
        return {
            "task_id": tid,
            "status": "valid",
            "duration_ms": ms,
            "video_kib": kib,
            "total_rows": tabs * rows,
        }

    CHECK_FNS = {
        "onet-16574-design-coordinate-design-photovoltaic-solar": fn_check_pv_str,
        "onet-16575-conduct-engineering-site-audits-collect": fn_check_site_aud,
        "onet-16579-maintain-service-records-robotic-equipment": fn_check_rsvc,
        "onet-16581-document-robotics-test-results": fn_check_rtest,
        "onet-16606-document-test-results-cameras-spreadsheets": fn_check_media,
    }
    return CHECK_FNS


def _init_b3():
    import datetime

    import json

    import math

    from typing import Any, Dict, List, Tuple, Optional


    def fn_check_analyze_test_data(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        required = REQ_FIELDS[tid]
        missing = []
        for r in required:
            if r not in d:
                missing.append(r)
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        comp = d.get("component_id")
        if not isinstance(comp, str) or len(comp) > 80:
            return u.inv(tid, "bad_value")
        dt = d.get("test_date")
        if not isinstance(dt, str):
            return u.inv(tid, "bad_date")
        try:
            datetime.date.fromisoformat(dt)
        except (ValueError, TypeError):
            return u.inv(tid, "bad_date")
        mlist = d.get("measurements")
        if not isinstance(mlist, list) or not mlist:
            return u.inv(tid, "bad_shape")
        for item in mlist:
            if not isinstance(item, int) or item < -1000000 or item > 1000000:
                return u.inv(tid, "bad_value")
        tol = d.get("tolerance")
        if tol is not None:
            if not isinstance(tol, int) or tol < 0 or tol > 1000:
                return u.inv(tid, "bad_value")
        total = 0
        for v in mlist:
            total += v
        avg = total // len(mlist)
        return {"task_id": tid, "status": "valid", "component": comp, "average": avg}

    def fn_check_document_testing(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        missing = [r for r in REQ_FIELDS[tid] if r not in d]
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        m = u.str_id(d.get("method"))
        s = u.str_id(d.get("specimen_id"))
        if m is None or s is None:
            return u.inv(tid, "bad_value")
        r = d.get("results")
        if type(r) is not dict or not r:
            return u.inv(tid, "bad_shape")
        for k, v in r.items():
            if not isinstance(k, str) or not isinstance(v, int):
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "method": m, "specimen": s}

    def fn_check_interpret_results(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        missing = [r for r in REQ_FIELDS[tid] if r not in d]
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        tst = d.get("test_id")
        if not isinstance(tst, str) or len(tst) > 80:
            return u.inv(tid, "bad_value")
        st = d.get("standard")
        if not isinstance(st, str) or len(st) > 80:
            return u.inv(tid, "bad_value")
        v = d.get("values")
        if not isinstance(v, list) or len(v) != 3:
            return u.inv(tid, "bad_shape")
        for item in v:
            if not isinstance(item, int) or item < 0 or item > 10000:
                return u.inv(tid, "bad_value")
        if v[0] > v[1]:
            return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "test": tst, "standard": st}

    def fn_check_thermal_defects(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        missing = [r for r in REQ_FIELDS[tid] if r not in d]
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        m = u.str_id(d.get("material"))
        if m is None:
            return u.inv(tid, "bad_value")
        td = d.get("thermal_data")
        if type(td) is not list or not td:
            return u.inv(tid, "bad_shape")
        parsed_td = []
        for val in td:
            iv = u.int_in(val, -500, 5000)
            if iv is None:
                return u.inv(tid, "bad_value")
            parsed_td.append(iv)
        th = u.int_in(d.get("threshold"), 0, 1000)
        if th is None:
            return u.inv(tid, "bad_value")
        cnt = 0
        for v in parsed_td:
            if v > th:
                cnt += 1
        return {"task_id": tid, "status": "valid", "material": m, "defects": cnt}

    def fn_check_ultrasonic_defects(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        def he(n: int, q: int) -> int:
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        missing = [r for r in REQ_FIELDS[tid] if r not in d]
        if missing:
            return u.need(tid, missing)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        mat = u.str_id(d.get("material_id"))
        if mat is None:
            return u.inv(tid, "bad_value")
        rd = d.get("ultrasound_readings")
        if type(rd) is not list or not rd:
            return u.inv(tid, "bad_shape")
        parsed_rd = []
        for val in rd:
            iv = u.int_in(val, 0, 10000)
            if iv is None:
                return u.inv(tid, "bad_value")
            parsed_rd.append(iv)
        cal = u.int_in(d.get("calibration"), 1, 1000)
        if cal is None:
            return u.inv(tid, "bad_value")
        total = 0
        for v in parsed_rd:
            total += he(v, cal)
        avg = total // len(parsed_rd)
        return {"task_id": tid, "status": "valid", "material": mat, "average": avg}

    CHECK_FNS = {
        "onet-16608-analyze-test-data-automotive-subsystems": fn_check_analyze_test_data,
        "onet-16616-document-destructive-testing-methods-results": fn_check_document_testing,
        "onet-16620-interpret-evaluate-test-results-accordance": fn_check_interpret_results,
        "onet-16621-identify-defects-concrete-building-thermal": fn_check_thermal_defects,
        "onet-16622-identify-defects-solid-ultrasonic-testing": fn_check_ultrasonic_defects
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Debug robotics programs": "onet-16521-debug-robotics-programs",
  "Design software to control robotic systems for applications, such as military defense or manufacturing": "onet-16528-design-software-control-robotic-applications",
  "Write reports to document wind farm collector system test results": "onet-16547-write-reports-document-wind-farm",
  "Monitor wind farm construction to ensure compliance with regulatory standards or environmental requirements": "onet-16555-monitor-wind-farm-construction-compliance",
  "Develop specifications for wind technology components": "onet-16557-develop-specifications-wind-technology-components",
  "Develop active control algorithms, electronics, software, electromechanical": "onet-16558-develop-active-control-algorithms-electronics",
  "Analyze operation of wind farms or wind farm components to determine reliability, performance": "onet-16562-analyze-operation-wind-farms-wind",
  "Review specifications and recommend engineering or manufacturing changes to achieve solar design objectives": "onet-16564-review-specifications-recommend-engineering-manuf",
  "Develop design specifications and functional requirements for residential, commercial": "onet-16570-develop-design-specifications-functional-requirem",
  "Create checklists for review or inspection of completed solar installation projects": "onet-16573-create-checklists-review-inspection-completed",
  "Design or coordinate design of photovoltaic (PV) or solar thermal systems": "onet-16574-design-coordinate-design-photovoltaic-solar",
  "Conduct engineering site audits to collect structural, electrical": "onet-16575-conduct-engineering-site-audits-collect",
  "Maintain service records of robotic equipment or automated production systems": "onet-16579-maintain-service-records-robotic-equipment",
  "Document robotics test procedures and results": "onet-16581-document-robotics-test-results",
  "Document test results, using cameras, spreadsheets, documents, or other tools": "onet-16606-document-test-results-cameras-spreadsheets",
  "Analyze test data for automotive systems, subsystems, or component parts": "onet-16608-analyze-test-data-automotive-subsystems",
  "Document non-destructive testing methods, processes, or results": "onet-16616-document-destructive-testing-methods-results",
  "Interpret or evaluate test results in accordance with applicable codes, standards, specifications, or procedures": "onet-16620-interpret-evaluate-test-results-accordance",
  "Identify defects in concrete or other building materials, using thermal or infrared testing": "onet-16621-identify-defects-concrete-building-thermal",
  "Identify defects in solid materials, using ultrasonic testing techniques": "onet-16622-identify-defects-solid-ultrasonic-testing"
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
