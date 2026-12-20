#!/usr/bin/env python3
"""Deterministic renderer for onet-16521-debug-robotics-programs."""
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

    def fn_render_t1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        pid = u.str_id(d.get("program_id"))
        cyc = u.int_in(d.get("cycle_count"), 1, 10000000)
        fail = u.int_in(d.get("failed_cycles"), 0, 10000000)
        rep = u.int_in(d.get("repair_minutes"), 0, 100000)
        rate = u.int_in(d.get("labor_rate_cents"), 0, 1000000)
        sev = u.int_in(d.get("severity"), 1, 5)
        if None in (pid, cyc, fail, rep, rate, sev) or fail > cyc: return u.inv(tid, "bad_input")
        fault = u.div_he(fail * 10000, cyc)
        return {"task_id": tid, "status": "valid", "fault_rate_bps": fault, "pass_rate_bps": 10000 - fault, "repair_cost_cents": rep * rate, "risk_score": fault * sev}

    def fn_render_t2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        pid = u.str_id(d.get("project_id"))
        mod = u.int_in(d.get("modules"), 1, 1000)
        saf = u.int_in(d.get("safety_level"), 1, 5)
        hrs = u.int_in(d.get("test_hours"), 0, 100000)
        defc = u.int_in(d.get("defect_count"), 0, 100000)
        bud = u.int_in(d.get("budget_cents"), 0, 10**12)
        if None in (pid, mod, saf, hrs, defc, bud): return u.inv(tid, "bad_input")
        req = mod * saf * 10
        cov = u.div_he(hrs * 10000, req)
        if cov > 10000: cov = 10000
        return {"task_id": tid, "status": "valid", "coverage_bps": cov, "budget_per_module_cents": u.div_he(bud, mod), "risk_penalty": defc * saf}

    def fn_render_t3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        rid = u.str_id(d.get("report_id"))
        turb = u.int_in(d.get("turbines"), 1, 1000)
        ps = u.int_in(d.get("tests_passed"), 0, 100000)
        tt = u.int_in(d.get("tests_total"), 1, 100000)
        kv = u.int_in(d.get("voltage_kv"), 0, 1000)
        ins = u.int_in(d.get("insulation_mohm"), 0, 100000)
        dur = u.int_in(d.get("duration_minutes"), 0, 100000)
        if None in (rid, turb, ps, tt, kv, ins, dur) or ps > tt: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pass_rate_bps": u.div_he(ps * 10000, tt), "insulation_margin_mohm": ins - kv * 10, "test_minutes_per_turbine": u.div_he(dur, turb)}

    def fn_render_t4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        sid = u.str_id(d.get("site_id"))
        insp = u.int_in(d.get("inspections"), 1, 10000)
        viol = u.int_in(d.get("violations"), 0, 10000)
        env = u.int_in(d.get("env_score"), 0, 100)
        reg = u.int_in(d.get("reg_score"), 0, 100)
        rem = u.int_in(d.get("remediation_days"), 0, 10000)
        if None in (sid, insp, viol, env, reg, rem) or viol > insp: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "comp_bps": u.div_he((env + reg) * 10000, 200), "violation_rate_bps": u.div_he(viol * 10000, insp), "remediation_cost_cents": rem * 50000}

    def fn_render_t5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        cid = u.str_id(d.get("component_id"))
        pw = u.int_in(d.get("rated_power_kw"), 1, 100000)
        dia = u.int_in(d.get("rotor_diameter_m"), 1, 500)
        ci = u.int_in(d.get("cut_in_ms"), 1, 100)
        rm = u.int_in(d.get("rated_ms"), 1, 100)
        co = u.int_in(d.get("cut_out_ms"), 1, 100)
        tol = u.int_in(d.get("tolerance_bps"), 0, 10000)
        if None in (cid, pw, dia, ci, rm, co, tol) or not (ci < rm < co): return u.inv(tid, "bad_input")
        area = u.div_he(dia * dia * 7854, 10000)
        return {"task_id": tid, "status": "valid", "swept_area_m2": area, "specific_power_w_m2": u.div_he(pw * 1000, area), "wind_window_bps": u.div_he((co - ci) * 10000, co), "tolerance_power_kw": u.div_he(pw * tol, 10000)}

    RENDER_FNS = {
        "onet-16521-debug-robotics-programs": fn_render_t1,
        "onet-16528-design-software-control-robotic-applications": fn_render_t2,
        "onet-16547-write-reports-document-wind-farm": fn_render_t3,
        "onet-16555-monitor-wind-farm-construction-compliance": fn_render_t4,
        "onet-16557-develop-specifications-wind-technology-components": fn_render_t5,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_ctrl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hz = u.int_in(d["loop_hz"], 1, 100000)
        su = u.int_in(d["sensor_us"], 0, 1000000)
        cu = u.int_in(d["compute_us"], 0, 1000000)
        au = u.int_in(d["actuate_us"], 0, 1000000)
        if None in (hz, su, cu, au):
            return u.inv(tid, "bad_input")
        period_us = u.div_he(1000000, hz)
        used_us = su + cu + au
        slack_us = period_us - used_us
        util_bps = u.div_he(used_us * 10000, period_us) if period_us > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "period_us": period_us,
            "used_us": used_us,
            "slack_us": slack_us,
            "util_bps": util_bps,
            "meets_deadline": used_us <= period_us,
        }

    def fn_render_wind(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rkw = u.int_in(d["rated_kw"], 1, 1000000)
        hrs = u.int_in(d["hours"], 1, 8784)
        akwh = u.int_in(d["actual_kwh"], 0, 10**12)
        down = u.int_in(d["downtime_hrs"], 0, 8784)
        if None in (rkw, hrs, akwh, down) or down > hrs:
            return u.inv(tid, "bad_input")
        max_kwh = rkw * hrs
        cf_bps = u.div_he(akwh * 10000, max_kwh)
        avail_bps = u.div_he((hrs - down) * 10000, hrs)
        return {
            "task_id": tid,
            "status": "valid",
            "max_kwh": max_kwh,
            "capacity_factor_bps": cf_bps,
            "availability_bps": avail_bps,
        }

    def fn_render_solar_spec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bw = u.int_in(d["base_watt"], 1, 10000)
        gb = u.int_in(d["gain_bps"], 0, 10000)
        uc = u.int_in(d["unit_cost_cents"], 1, 10**9)
        dc = u.int_in(d["delta_cost_cents"], -10**9, 10**9)
        if None in (bw, gb, uc, dc) or uc + dc < 1:
            return u.inv(tid, "bad_input")
        new_w = u.div_he(bw * (10000 + gb), 10000)
        new_c = uc + dc
        old_cpw = u.div_he(uc * 100, bw)
        new_cpw = u.div_he(new_c * 100, new_w)
        return {
            "task_id": tid,
            "status": "valid",
            "new_watt": new_w,
            "new_cost_cents": new_c,
            "old_cpw_x100": old_cpw,
            "new_cpw_x100": new_cpw,
            "recommended": new_cpw < old_cpw,
        }

    def fn_render_pv_design(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        akwh = u.int_in(d["annual_kwh"], 1, 10**9)
        sh = u.int_in(d["sun_hrs_day"], 1, 16)
        db = u.int_in(d["derate_bps"], 1000, 10000)
        pw = u.int_in(d["panel_watt"], 50, 2000)
        if None in (akwh, sh, db, pw):
            return u.inv(tid, "bad_input")
        # required DC watts = ceil(annual_kwh * 1000 * 10000 / (365 * sun_hrs_day * derate_bps))
        num = akwh * 10000000
        den = 365 * sh * db
        req_w = (num + den - 1) // den
        panels = (req_w + pw - 1) // pw
        return {
            "task_id": tid,
            "status": "valid",
            "required_dc_watts": req_w,
            "panel_count": panels,
            "installed_dc_watts": panels * pw,
        }

    def fn_render_solar_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ok = u.int_in(d["passed_items"], 0, 10000)
        bad = u.int_in(d["failed_items"], 0, 10000)
        crit = u.int_in(d["critical_fails"], 0, 10000)
        mbps = u.int_in(d["min_pass_bps"], 0, 10000)
        if None in (ok, bad, crit, mbps) or ok + bad < 1 or crit > bad:
            return u.inv(tid, "bad_input")
        tot = ok + bad
        pbps = u.div_he(ok * 10000, tot)
        approved = (crit == 0) and (pbps >= mbps)
        return {
            "task_id": tid,
            "status": "valid",
            "total_items": tot,
            "pass_bps": pbps,
            "approved": approved,
        }

    RENDER_FNS = {
        "onet-16558-develop-active-control-algorithms-electronics": fn_render_ctrl,
        "onet-16562-analyze-operation-wind-farms-wind": fn_render_wind,
        "onet-16564-review-specifications-recommend-engineering-manuf": fn_render_solar_spec,
        "onet-16570-develop-design-specifications-functional-requirem": fn_render_pv_design,
        "onet-16573-create-checklists-review-inspection-completed": fn_render_solar_chk,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_pv_str(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        voc = u.int_in(d["module_voc_mv"], 1000, 200000)
        ser = u.int_in(d["series_cnt"], 1, 100)
        par = u.int_in(d["parallel_cnt"], 1, 100)
        imax = u.int_in(d["inv_max_mv"], 10000, 2000000)
        mw = u.int_in(d["module_watt"], 50, 2000)
        if None in (voc, ser, par, imax, mw):
            return u.inv(tid, "bad_input")
        str_mv = voc * ser
        tot_w = ser * par * mw
        return {
            "task_id": tid,
            "status": "valid",
            "string_voc_mv": str_mv,
            "total_dc_watts": tot_w,
            "voltage_safe": str_mv <= imax,
        }

    def fn_render_site_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ra = u.int_in(d["roof_area_m2"], 1, 1000000)
        ub = u.int_in(d["usable_bps"], 0, 10000)
        ld = u.int_in(d["load_kg_m2"], 1, 10000)
        mld = u.int_in(d["min_load_kg_m2"], 1, 10000)
        pa = u.int_in(d["panel_area_m2"], 1, 100)
        if None in (ra, ub, ld, mld, pa):
            return u.inv(tid, "bad_input")
        usable = (ra * ub) // 10000
        max_panels = usable // pa
        return {
            "task_id": tid,
            "status": "valid",
            "usable_m2": usable,
            "max_panels": max_panels,
            "struct_ok": ld >= mld,
        }

    def fn_render_rsvc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        last = u.int_in(d["last_service_hrs"], 0, 1000000)
        curr = u.int_in(d["curr_hrs"], 0, 1000000)
        iv = u.int_in(d["interval_hrs"], 1, 100000)
        flt = u.int_in(d["fault_count"], 0, 10000)
        if None in (last, curr, iv, flt) or curr < last:
            return u.inv(tid, "bad_input")
        elapsed = curr - last
        rem = iv - elapsed
        due = (elapsed >= iv) or (flt >= 3)
        return {
            "task_id": tid,
            "status": "valid",
            "elapsed_hrs": elapsed,
            "remaining_hrs": rem,
            "service_due": due,
        }

    def fn_render_rtest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trials"], 1, 1000000)
        ok = u.int_in(d["successes"], 0, 1000000)
        me = u.int_in(d["mean_err_um"], 0, 1000000)
        xe = u.int_in(d["max_err_um"], 0, 1000000)
        mr = u.int_in(d["min_rate_bps"], 0, 10000)
        if None in (tr, ok, me, xe, mr) or ok > tr:
            return u.inv(tid, "bad_input")
        rate_bps = u.div_he(ok * 10000, tr)
        return {
            "task_id": tid,
            "status": "valid",
            "failures": tr - ok,
            "rate_bps": rate_bps,
            "passed": (rate_bps >= mr) and (me <= xe),
        }

    def fn_render_media(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fr = u.int_in(d["frames"], 1, 10**8)
        fps = u.int_in(d["fps"], 1, 1000)
        bpf = u.int_in(d["bytes_per_frame"], 1, 10**8)
        sh = u.int_in(d["sheets"], 1, 1000)
        rps = u.int_in(d["rows_per_sheet"], 1, 10**6)
        if None in (fr, fps, bpf, sh, rps):
            return u.inv(tid, "bad_input")
        dur_ms = u.div_he(fr * 1000, fps)
        total_kb = (fr * bpf + 1023) // 1024
        return {
            "task_id": tid,
            "status": "valid",
            "duration_ms": dur_ms,
            "video_kib": total_kb,
            "total_rows": sh * rps,
        }

    RENDER_FNS = {
        "onet-16574-design-coordinate-design-photovoltaic-solar": fn_render_pv_str,
        "onet-16575-conduct-engineering-site-audits-collect": fn_render_site_aud,
        "onet-16579-maintain-service-records-robotic-equipment": fn_render_rsvc,
        "onet-16581-document-robotics-test-results": fn_render_rtest,
        "onet-16606-document-test-results-cameras-spreadsheets": fn_render_media,
    }
    return RENDER_FNS


def _init_b3():
    import datetime

    import json

    import math

    from typing import Any, Dict, List, Tuple, Optional


    def fn_render_analyze_test_data(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not all(k in d for k in REQ_FIELDS[tid]):
            missing = [k for k in REQ_FIELDS[tid] if k not in d]
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        cid = u.str_id(d.get("component_id"))
        if cid is None:
            return u.inv(tid, "bad_value")
        date_val = u.parse_date(d.get("test_date"))
        if date_val is None:
            return u.inv(tid, "bad_date")
        meas = d.get("measurements")
        if not isinstance(meas, list) or len(meas) == 0:
            return u.inv(tid, "bad_shape")
        nums = []
        for m in meas:
            v = u.int_in(m, -1000000, 1000000)
            if v is None:
                return u.inv(tid, "bad_value")
            nums.append(v)
        tol = d.get("tolerance")
        if tol is not None:
            tval = u.int_in(tol, 0, 1000)
            if tval is None:
                return u.inv(tid, "bad_value")
        avg = sum(nums) // len(nums)
        return {"task_id": tid, "status": "valid", "component": cid, "average": avg}

    def fn_render_document_testing(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not all(k in d for k in REQ_FIELDS[tid]):
            missing = [k for k in REQ_FIELDS[tid] if k not in d]
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        method = u.str_id(d.get("method"))
        if method is None:
            return u.inv(tid, "bad_value")
        sid = u.str_id(d.get("specimen_id"))
        if sid is None:
            return u.inv(tid, "bad_value")
        res = d.get("results")
        if not isinstance(res, dict):
            return u.inv(tid, "bad_shape")
        if len(res) == 0:
            return u.inv(tid, "bad_shape")
        for k, v in res.items():
            if not isinstance(k, str) or type(v) is not int:
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "method": method, "specimen": sid}

    def fn_render_interpret_results(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not all(k in d for k in REQ_FIELDS[tid]):
            missing = [k for k in REQ_FIELDS[tid] if k not in d]
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        tid_val = d.get("test_id")
        if not isinstance(tid_val, str) or len(tid_val) > 80:
            return u.inv(tid, "bad_value")
        std = d.get("standard")
        if not isinstance(std, str) or len(std) > 80:
            return u.inv(tid, "bad_value")
        vals = d.get("values")
        if not isinstance(vals, list) or len(vals) != 3:
            return u.inv(tid, "bad_shape")
        nums = []
        for v in vals:
            iv = u.int_in(v, 0, 10000)
            if iv is None:
                return u.inv(tid, "bad_value")
            nums.append(iv)
        if nums[0] > nums[1]:
            return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "test": tid_val, "standard": std}

    def fn_render_thermal_defects(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not all(k in d for k in REQ_FIELDS[tid]):
            missing = [k for k in REQ_FIELDS[tid] if k not in d]
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        mat = u.str_id(d.get("material"))
        if mat is None:
            return u.inv(tid, "bad_value")
        therm = d.get("thermal_data")
        if not isinstance(therm, list) or len(therm) == 0:
            return u.inv(tid, "bad_shape")
        temps = []
        for t in therm:
            v = u.int_in(t, -500, 5000)
            if v is None:
                return u.inv(tid, "bad_value")
            temps.append(v)
        thr = u.int_in(d.get("threshold"), 0, 1000)
        if thr is None:
            return u.inv(tid, "bad_value")
        defects = sum(1 for t in temps if t > thr)
        return {"task_id": tid, "status": "valid", "material": mat, "defects": defects}

    def fn_render_ultrasonic_defects(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        if not all(k in d for k in REQ_FIELDS[tid]):
            missing = [k for k in REQ_FIELDS[tid] if k not in d]
            return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_value")
        mid = u.str_id(d.get("material_id"))
        if mid is None:
            return u.inv(tid, "bad_value")
        readings = d.get("ultrasound_readings")
        if not isinstance(readings, list) or len(readings) == 0:
            return u.inv(tid, "bad_shape")
        amps = []
        for r in readings:
            v = u.int_in(r, 0, 10000)
            if v is None:
                return u.inv(tid, "bad_value")
            amps.append(v)
        cal = u.int_in(d.get("calibration"), 1, 1000)
        if cal is None:
            return u.inv(tid, "bad_value")
        adjusted = [u.div_he(a, cal) for a in amps]
        avg_adj = sum(adjusted) // len(adjusted)
        return {"task_id": tid, "status": "valid", "material": mid, "average": avg_adj}

    RENDER_FNS = {
        "onet-16608-analyze-test-data-automotive-subsystems": fn_render_analyze_test_data,
        "onet-16616-document-destructive-testing-methods-results": fn_render_document_testing,
        "onet-16620-interpret-evaluate-test-results-accordance": fn_render_interpret_results,
        "onet-16621-identify-defects-concrete-building-thermal": fn_render_thermal_defects,
        "onet-16622-identify-defects-solid-ultrasonic-testing": fn_render_ultrasonic_defects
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
