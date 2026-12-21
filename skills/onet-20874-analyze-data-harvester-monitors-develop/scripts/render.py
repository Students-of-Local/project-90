#!/usr/bin/env python3
"""Deterministic renderer for onet-20874-analyze-data-harvester-monitors-develop."""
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
  "onet-20874-analyze-data-harvester-monitors-develop": "onet-20874-analyze-data-harvester-monitors-develop",
  "onet-20875-analyze-geospatial-data-agricultural-implications": "onet-20875-analyze-geospatial-data-agricultural-implications",
  "onet-20876-prepare-reports-graphical-tabular-form": "onet-20876-prepare-reports-graphical-tabular-form",
  "onet-20955-monitor-analyze-data-experiments": "onet-20955-monitor-analyze-data-experiments",
  "onet-20956-prepare-technical-reports-findings-recommendation": "onet-20956-prepare-technical-reports-findings-recommendation",
  "onet-20976-interpret-data-traffic-modeling-software": "onet-20976-interpret-data-traffic-modeling-software",
  "onet-20978-evaluate-transportation-project-needs-costs": "onet-20978-evaluate-transportation-project-needs-costs",
  "onet-20979-prepare-documents-obtain-planned-project": "onet-20979-prepare-documents-obtain-planned-project",
  "onet-21055-write-reports-proposals-photonics-research": "onet-21055-write-reports-proposals-photonics-research",
  "onet-21056-document-photonics-component-design-objectives": "onet-21056-document-photonics-component-design-objectives",
  "onet-21104-develop-computer-programs-collect-meteorological": "onet-21104-develop-computer-programs-collect-meteorological",
  "onet-21142-analyze-incident-data-identify-trends": "onet-21142-analyze-incident-data-identify-trends",
  "onet-21176-review-environmental-historical-technical-reports": "onet-21176-review-environmental-historical-technical-reports",
  "onet-21846-design-conduct-follow-experimentation-generated": "onet-21846-design-conduct-follow-experimentation-generated",
  "onet-21851-develop-statistical-models-simulations-statistica": "onet-21851-develop-statistical-models-simulations-statistica",
  "onet-21853-maintain-databases-experiment-characteristics-res": "onet-21853-maintain-databases-experiment-characteristics-res",
  "onet-21855-prepare-project-plans-equipment-facility": "onet-21855-prepare-project-plans-equipment-facility",
  "onet-21856-prepare-technical-reports-data-summary": "onet-21856-prepare-technical-reports-data-summary",
  "onet-21866-report-review-findings-accident-investigations": "onet-21866-report-review-findings-accident-investigations",
  "onet-21870-review-plans-specifications-construction-new": "onet-21870-review-plans-specifications-construction-new"
}
REQ_FIELDS = {
  "onet-20874-analyze-data-harvester-monitors-develop": [
    "harvester_id",
    "yield_values",
    "coordinates"
  ],
  "onet-20875-analyze-geospatial-data-agricultural-implications": [
    "soil_samples",
    "elevation_data",
    "field_id"
  ],
  "onet-20876-prepare-reports-graphical-tabular-form": [
    "productivity_data",
    "report_type",
    "period"
  ],
  "onet-20955-monitor-analyze-data-experiments": [
    "experiment_id",
    "measurements",
    "control_value"
  ],
  "onet-20956-prepare-technical-reports-findings-recommendation": [
    "test_results",
    "analysis_summary",
    "recommendations"
  ],
  "onet-20976-interpret-data-traffic-modeling-software": [
    "vol_vph",
    "cap_vph",
    "lanes",
    "max_vc_bps"
  ],
  "onet-20978-evaluate-transportation-project-needs-costs": [
    "lane_km",
    "cents_per_lane_km",
    "bridge_cnt",
    "bridge_cents",
    "budget_cents"
  ],
  "onet-20979-prepare-documents-obtain-planned-project": [
    "agencies",
    "approved_agencies",
    "review_days",
    "buffer_days"
  ],
  "onet-21055-write-reports-proposals-photonics-research": [
    "grant_cents",
    "equip_cents",
    "staff_cents",
    "overhead_bps"
  ],
  "onet-21056-document-photonics-component-design-objectives": [
    "laser_mw",
    "loss_bps",
    "min_out_mw",
    "temp_c"
  ],
  "onet-21104-develop-computer-programs-collect-meteorological": [
    "stations",
    "poll_sec",
    "days",
    "bytes_per_rec"
  ],
  "onet-21142-analyze-incident-data-identify-trends": [
    "prev_incidents",
    "curr_incidents",
    "work_hours",
    "target_rate_x100"
  ],
  "onet-21176-review-environmental-historical-technical-reports": [
    "claims_total",
    "verified_claims",
    "minor_errs",
    "major_errs"
  ],
  "onet-21846-design-conduct-follow-experimentation-generated": [
    "factors",
    "levels",
    "replicates",
    "min_per_run"
  ],
  "onet-21851-develop-statistical-models-simulations-statistica": [
    "trials",
    "hits",
    "cost_per_1k_cents",
    "min_hit_bps"
  ],
  "onet-21853-maintain-databases-experiment-characteristics-res": [
    "existing_rows",
    "new_rows",
    "dup_rows",
    "max_rows"
  ],
  "onet-21855-prepare-project-plans-equipment-facility": [
    "tasks_cnt",
    "days_per_task",
    "parallel_crews",
    "target_days"
  ],
  "onet-21856-prepare-technical-reports-data-summary": [
    "tables_cnt",
    "figures_cnt",
    "words_cnt",
    "max_words"
  ],
  "onet-21866-report-review-findings-accident-investigations": [
    "findings_cnt",
    "closed_cnt",
    "high_sev_open",
    "due_days"
  ],
  "onet-21870-review-plans-specifications-construction-new": [
    "design_load_kn",
    "rated_load_kn",
    "min_sf_x100"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-20874-analyze-data-harvester-monitors-develop": [
    "coordinates",
    "crop_type",
    "date",
    "harvester_id",
    "yield_values"
  ],
  "onet-20875-analyze-geospatial-data-agricultural-implications": [
    "elevation_data",
    "field_id",
    "ph_levels",
    "slope_data",
    "soil_samples"
  ],
  "onet-20876-prepare-reports-graphical-tabular-form": [
    "period",
    "productivity_data",
    "profit_margin",
    "report_type",
    "visual_format"
  ],
  "onet-20955-monitor-analyze-data-experiments": [
    "control_value",
    "experiment_id",
    "humidity",
    "measurements",
    "temperature"
  ],
  "onet-20956-prepare-technical-reports-findings-recommendation": [
    "analysis_summary",
    "confidence_score",
    "implementation_cost",
    "recommendations",
    "test_results"
  ],
  "onet-20976-interpret-data-traffic-modeling-software": [
    "cap_vph",
    "lanes",
    "max_vc_bps",
    "vol_vph"
  ],
  "onet-20978-evaluate-transportation-project-needs-costs": [
    "bridge_cents",
    "bridge_cnt",
    "budget_cents",
    "cents_per_lane_km",
    "lane_km"
  ],
  "onet-20979-prepare-documents-obtain-planned-project": [
    "agencies",
    "approved_agencies",
    "buffer_days",
    "review_days"
  ],
  "onet-21055-write-reports-proposals-photonics-research": [
    "equip_cents",
    "grant_cents",
    "overhead_bps",
    "staff_cents"
  ],
  "onet-21056-document-photonics-component-design-objectives": [
    "laser_mw",
    "loss_bps",
    "min_out_mw",
    "temp_c"
  ],
  "onet-21104-develop-computer-programs-collect-meteorological": [
    "bytes_per_rec",
    "days",
    "poll_sec",
    "stations"
  ],
  "onet-21142-analyze-incident-data-identify-trends": [
    "curr_incidents",
    "prev_incidents",
    "target_rate_x100",
    "work_hours"
  ],
  "onet-21176-review-environmental-historical-technical-reports": [
    "claims_total",
    "major_errs",
    "minor_errs",
    "verified_claims"
  ],
  "onet-21846-design-conduct-follow-experimentation-generated": [
    "factors",
    "levels",
    "min_per_run",
    "replicates"
  ],
  "onet-21851-develop-statistical-models-simulations-statistica": [
    "cost_per_1k_cents",
    "hits",
    "min_hit_bps",
    "trials"
  ],
  "onet-21853-maintain-databases-experiment-characteristics-res": [
    "dup_rows",
    "existing_rows",
    "max_rows",
    "new_rows"
  ],
  "onet-21855-prepare-project-plans-equipment-facility": [
    "days_per_task",
    "parallel_crews",
    "target_days",
    "tasks_cnt"
  ],
  "onet-21856-prepare-technical-reports-data-summary": [
    "figures_cnt",
    "max_words",
    "tables_cnt",
    "words_cnt"
  ],
  "onet-21866-report-review-findings-accident-investigations": [
    "closed_cnt",
    "due_days",
    "findings_cnt",
    "high_sev_open"
  ],
  "onet-21870-review-plans-specifications-construction-new": [
    "design_load_kn",
    "min_sf_x100",
    "rated_load_kn"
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

    import json

    import math

    import statistics

    from collections import defaultdict

    from decimal import Decimal

    from typing import Any, Dict, List, Tuple, Optional


    def fn_render_analyze_harvester(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        harvester_id = u.str_id(d.get("harvester_id"))
        yield_vals = d.get("yield_values")
        coords = d.get("coordinates")
        if not harvester_id or not isinstance(yield_vals, list) or not isinstance(coords, list):
            return u.inv(tid, "bad_value")
        if len(yield_vals) < 1 or len(coords) < 1:
            return u.need(tid, ["yield_values", "coordinates"])
        valid_yields = []
        for v in yield_vals:
            yi = u.int_in(v, 0, 10000)
            if yi is None:
                return u.inv(tid, "bad_range")
            valid_yields.append(yi)
        valid_coords = []
        for c in coords:
            if not isinstance(c, list) or len(c) != 2:
                return u.inv(tid, "bad_shape")
            x = u.int_in(c[0], -180, 180)
            y = u.int_in(c[1], -90, 90)
            if x is None or y is None:
                return u.inv(tid, "bad_range")
            valid_coords.append((x, y))
        avg_yield = sum(valid_yields) // len(valid_yields)
        yield_map = {}
        for i, (x, y) in enumerate(valid_coords):
            yield_map[f"{x},{y}"] = valid_yields[i] if i < len(valid_yields) else 0
        return {"task_id": tid, "status": "valid", "average_yield": avg_yield, "yield_map": yield_map}

    def fn_render_analyze_geospatial(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        soil = d.get("soil_samples")
        elev = d.get("elevation_data")
        field = u.str_id(d.get("field_id"))
        if not isinstance(soil, list) or not isinstance(elev, list) or not field:
            return u.inv(tid, "bad_value")
        if len(soil) == 0 or len(elev) == 0:
            return u.need(tid, ["soil_samples", "elevation_data"])
        soil_vals = []
        for s in soil:
            si = u.int_in(s, 1, 100)
            if si is None:
                return u.inv(tid, "bad_range")
            soil_vals.append(si)
        elev_vals = []
        for e in elev:
            ei = u.int_in(e, 0, 5000)
            if ei is None:
                return u.inv(tid, "bad_range")
            elev_vals.append(ei)
        avg_soil = sum(soil_vals) // len(soil_vals)
        avg_elev = sum(elev_vals) // len(elev_vals)
        suitability = "high" if avg_soil > 60 and avg_elev < 2000 else "medium" if avg_soil > 40 else "low"
        return {"task_id": tid, "status": "valid", "soil_quality": avg_soil, "avg_elevation": avg_elev, "suitability": suitability}

    def fn_render_prepare_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        prod = d.get("productivity_data")
        rtype = d.get("report_type")
        period = d.get("period")
        if not isinstance(prod, list) or not isinstance(rtype, str) or not isinstance(period, str):
            return u.inv(tid, "bad_value")
        if len(prod) == 0:
            return u.need(tid, ["productivity_data"])
        prod_vals = []
        for p in prod:
            pi = u.int_in(p, 0, 1000000)
            if pi is None:
                return u.inv(tid, "bad_range")
            prod_vals.append(pi)
        if rtype not in {"graphical", "tabular"}:
            return u.inv(tid, "bad_value")
        date_obj = u.parse_date(period)
        if not date_obj:
            return u.inv(tid, "bad_date")
        total = sum(prod_vals)
        avg = total // len(prod_vals)
        max_val = max(prod_vals)
        min_val = min(prod_vals)
        return {"task_id": tid, "status": "valid", "total_productivity": total, "average": avg, "maximum": max_val, "minimum": min_val, "report_format": rtype}

    def fn_render_monitor_experiments(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        exp = u.str_id(d.get("experiment_id"))
        meas = d.get("measurements")
        ctrl = d.get("control_value")
        if not exp or not isinstance(meas, list) or not isinstance(ctrl, (int, float)):
            return u.inv(tid, "bad_value")
        if len(meas) < 2:
            return u.need(tid, ["measurements"])
        ctrl_int = u.int_in(ctrl, 0, 1000)
        if ctrl_int is None:
            return u.inv(tid, "bad_range")
        meas_vals = []
        for m in meas:
            mi = u.int_in(m, 0, 1000)
            if mi is None:
                return u.inv(tid, "bad_range")
            meas_vals.append(mi)
        avg_meas = sum(meas_vals) // len(meas_vals)
        diff = avg_meas - ctrl_int
        variance = sum((m - avg_meas) ** 2 for m in meas_vals) // len(meas_vals)
        status = "stable" if abs(diff) <= 10 else "unstable"
        return {"task_id": tid, "status": "valid", "experiment_avg": avg_meas, "control_diff": diff, "variance": variance, "experiment_status": status}

    def fn_render_technical_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        results = d.get("test_results")
        summary = d.get("analysis_summary")
        recs = d.get("recommendations")
        if not isinstance(results, list) or not isinstance(summary, str) or not isinstance(recs, list):
            return u.inv(tid, "bad_value")
        if len(results) == 0 or len(recs) == 0:
            return u.need(tid, ["test_results", "recommendations"])
        result_vals = []
        for r in results:
            ri = u.int_in(r, 0, 100)
            if ri is None:
                return u.inv(tid, "bad_range")
            result_vals.append(ri)
        avg_result = sum(result_vals) // len(result_vals)
        if not all(isinstance(r, str) for r in recs):
            return u.inv(tid, "bad_value")
        confidence = min(100, avg_result * 2)
        cost_estimate = len(recs) * 5000
        return {"task_id": tid, "status": "valid", "avg_test_score": avg_result, "recommendation_count": len(recs), "confidence": confidence, "estimated_cost": cost_estimate}

    RENDER_FNS = {
        "onet-20874-analyze-data-harvester-monitors-develop": fn_render_analyze_harvester,
        "onet-20875-analyze-geospatial-data-agricultural-implications": fn_render_analyze_geospatial,
        "onet-20876-prepare-reports-graphical-tabular-form": fn_render_prepare_reports,
        "onet-20955-monitor-analyze-data-experiments": fn_render_monitor_experiments,
        "onet-20956-prepare-technical-reports-findings-recommendation": fn_render_technical_reports
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_tgis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vol_vph"], 0, 1000000)
        c = u.int_in(d["cap_vph"], 1, 1000000)
        ln = u.int_in(d["lanes"], 1, 20)
        mv = u.int_in(d["max_vc_bps"], 1, 20000)
        if None in (v, c, ln, mv):
            return u.inv(tid, "bad_input")
        tot_cap = c * ln
        vc_bps = u.div_he(v * 10000, tot_cap)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cap_vph": tot_cap,
            "vc_bps": vc_bps,
            "congested": vc_bps > mv,
        }

    def fn_render_tcost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lk = u.int_in(d["lane_km"], 1, 100000)
        cpk = u.int_in(d["cents_per_lane_km"], 1, 10**11)
        bc = u.int_in(d["bridge_cnt"], 0, 1000)
        bct = u.int_in(d["bridge_cents"], 0, 10**12)
        bd = u.int_in(d["budget_cents"], 1, 10**15)
        if None in (lk, cpk, bc, bct, bd):
            return u.inv(tid, "bad_input")
        road = lk * cpk
        bridges = bc * bct
        tot = road + bridges
        return {
            "task_id": tid,
            "status": "valid",
            "road_cents": road,
            "bridge_cents": bridges,
            "total_cents": tot,
            "within_budget": tot <= bd,
        }

    def fn_render_pperm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ag = u.int_in(d["agencies"], 1, 100)
        ap = u.int_in(d["approved_agencies"], 0, 100)
        rd = u.int_in(d["review_days"], 1, 1000)
        bd = u.int_in(d["buffer_days"], 0, 1000)
        if None in (ag, ap, rd, bd) or ap > ag:
            return u.inv(tid, "bad_input")
        rem = ag - ap
        est_days = rem * rd + (bd if rem > 0 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_agencies": rem,
            "est_remaining_days": est_days,
            "all_approved": rem == 0,
        }

    def fn_render_pprop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gr = u.int_in(d["grant_cents"], 1, 10**14)
        eq = u.int_in(d["equip_cents"], 0, 10**14)
        st = u.int_in(d["staff_cents"], 0, 10**14)
        ob = u.int_in(d["overhead_bps"], 0, 10000)
        if None in (gr, eq, st, ob):
            return u.inv(tid, "bad_input")
        direct = eq + st
        ovh = u.div_he(st * ob, 10000)
        tot = direct + ovh
        return {
            "task_id": tid,
            "status": "valid",
            "direct_cents": direct,
            "overhead_cents": ovh,
            "total_cents": tot,
            "funded": tot <= gr,
        }

    def fn_render_pdes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lm = u.int_in(d["laser_mw"], 1, 10**7)
        lb = u.int_in(d["loss_bps"], 0, 9999)
        mo = u.int_in(d["min_out_mw"], 1, 10**7)
        tc = u.int_in(d["temp_c"], -50, 150)
        if None in (lm, lb, mo, tc):
            return u.inv(tid, "bad_input")
        out_mw = u.div_he(lm * (10000 - lb), 10000)
        temp_ok = 0 <= tc <= 70
        return {
            "task_id": tid,
            "status": "valid",
            "output_mw": out_mw,
            "power_ok": out_mw >= mo,
            "temp_ok": temp_ok,
            "spec_met": (out_mw >= mo) and temp_ok,
        }

    RENDER_FNS = {
        "onet-20976-interpret-data-traffic-modeling-software": fn_render_tgis,
        "onet-20978-evaluate-transportation-project-needs-costs": fn_render_tcost,
        "onet-20979-prepare-documents-obtain-planned-project": fn_render_pperm,
        "onet-21055-write-reports-proposals-photonics-research": fn_render_pprop,
        "onet-21056-document-photonics-component-design-objectives": fn_render_pdes,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_met(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stations"], 1, 10000)
        ps = u.int_in(d["poll_sec"], 1, 86400)
        dy = u.int_in(d["days"], 1, 3650)
        bp = u.int_in(d["bytes_per_rec"], 1, 100000)
        if None in (st, ps, dy, bp):
            return u.inv(tid, "bad_input")
        recs_day = (86400 // ps) * st
        tot_recs = recs_day * dy
        kib = (tot_recs * bp + 1023) // 1024
        return {
            "task_id": tid,
            "status": "valid",
            "records_per_day": recs_day,
            "total_records": tot_recs,
            "storage_kib": kib,
        }

    def fn_render_inc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pi = u.int_in(d["prev_incidents"], 0, 100000)
        ci = u.int_in(d["curr_incidents"], 0, 100000)
        wh = u.int_in(d["work_hours"], 1, 10**9)
        tr = u.int_in(d["target_rate_x100"], 0, 100000)
        if None in (pi, ci, wh, tr):
            return u.inv(tid, "bad_input")
        # OSHA TRIR x100 = curr_incidents * 200000 * 100 / work_hours
        trir_x100 = u.div_he(ci * 20000000, wh)
        delta = ci - pi
        return {
            "task_id": tid,
            "status": "valid",
            "delta_incidents": delta,
            "trir_x100": trir_x100,
            "improving": ci < pi,
            "meets_target": trir_x100 <= tr,
        }

    def fn_render_racc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["claims_total"], 1, 100000)
        vc = u.int_in(d["verified_claims"], 0, 100000)
        mn = u.int_in(d["minor_errs"], 0, 10000)
        mj = u.int_in(d["major_errs"], 0, 10000)
        if None in (ct, vc, mn, mj) or vc > ct:
            return u.inv(tid, "bad_input")
        ver_bps = u.div_he(vc * 10000, ct)
        penalty = mn * 2 + mj * 10
        publishable = (mj == 0) and (ver_bps >= 9500)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_claims": ct - vc,
            "verified_bps": ver_bps,
            "penalty_pts": penalty,
            "publishable": publishable,
        }

    def fn_render_exp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["factors"], 1, 8)
        lv = u.int_in(d["levels"], 2, 5)
        rp = u.int_in(d["replicates"], 1, 50)
        mr = u.int_in(d["min_per_run"], 1, 1440)
        if None in (fc, lv, rp, mr):
            return u.inv(tid, "bad_input")
        combos = lv ** fc
        runs = combos * rp
        tot_min = runs * mr
        return {
            "task_id": tid,
            "status": "valid",
            "combinations": combos,
            "total_runs": runs,
            "total_minutes": tot_min,
        }

    def fn_render_sim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trials"], 1, 10**8)
        ht = u.int_in(d["hits"], 0, 10**8)
        cpk = u.int_in(d["cost_per_1k_cents"], 0, 10**8)
        mh = u.int_in(d["min_hit_bps"], 0, 10000)
        if None in (tr, ht, cpk, mh) or ht > tr:
            return u.inv(tid, "bad_input")
        hit_bps = u.div_he(ht * 10000, tr)
        blocks = (tr + 999) // 1000
        cost_c = blocks * cpk
        return {
            "task_id": tid,
            "status": "valid",
            "hit_bps": hit_bps,
            "cost_cents": cost_c,
            "passes_threshold": hit_bps >= mh,
        }

    RENDER_FNS = {
        "onet-21104-develop-computer-programs-collect-meteorological": fn_render_met,
        "onet-21142-analyze-incident-data-identify-trends": fn_render_inc,
        "onet-21176-review-environmental-historical-technical-reports": fn_render_racc,
        "onet-21846-design-conduct-follow-experimentation-generated": fn_render_exp,
        "onet-21851-develop-statistical-models-simulations-statistica": fn_render_sim,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_edb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["existing_rows"], 0, 10**9)
        nr = u.int_in(d["new_rows"], 0, 10**9)
        dr = u.int_in(d["dup_rows"], 0, 10**9)
        mx = u.int_in(d["max_rows"], 1, 10**9)
        if None in (ex, nr, dr, mx) or dr > nr:
            return u.inv(tid, "bad_input")
        net_new = nr - dr
        final_rows = ex + net_new
        util_bps = u.div_he(final_rows * 10000, mx)
        return {
            "task_id": tid,
            "status": "valid",
            "inserted_rows": net_new,
            "final_rows": final_rows,
            "util_bps": util_bps,
            "within_cap": final_rows <= mx,
        }

    def fn_render_fplan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tasks_cnt"], 1, 10000)
        dp = u.int_in(d["days_per_task"], 1, 365)
        pc = u.int_in(d["parallel_crews"], 1, 100)
        td = u.int_in(d["target_days"], 1, 3650)
        if None in (tc, dp, pc, td):
            return u.inv(tid, "bad_input")
        crew_days = tc * dp
        sched_days = (crew_days + pc - 1) // pc
        return {
            "task_id": tid,
            "status": "valid",
            "crew_days": crew_days,
            "schedule_days": sched_days,
            "slack_days": td - sched_days,
            "on_schedule": sched_days <= td,
        }

    def fn_render_prpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tables_cnt"], 0, 500)
        fg = u.int_in(d["figures_cnt"], 0, 500)
        wc = u.int_in(d["words_cnt"], 1, 500000)
        mw = u.int_in(d["max_words"], 1, 500000)
        if None in (tb, fg, wc, mw):
            return u.inv(tid, "bad_input")
        equiv_words = wc + tb * 250 + fg * 200
        return {
            "task_id": tid,
            "status": "valid",
            "equiv_words": equiv_words,
            "over_by_words": max(0, equiv_words - mw),
            "within_limit": equiv_words <= mw,
        }

    def fn_render_ainv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["findings_cnt"], 1, 10000)
        cc = u.int_in(d["closed_cnt"], 0, 10000)
        ho = u.int_in(d["high_sev_open"], 0, 10000)
        dd = u.int_in(d["due_days"], 0, 3650)
        if None in (fc, cc, ho, dd) or cc > fc or ho > (fc - cc):
            return u.inv(tid, "bad_input")
        open_cnt = fc - cc
        close_bps = u.div_he(cc * 10000, fc)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": open_cnt,
            "closure_bps": close_bps,
            "escalate": (ho > 0) or (open_cnt > 0 and dd == 0),
        }

    def fn_render_mplan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dl = u.int_in(d["design_load_kn"], 1, 10**7)
        rl = u.int_in(d["rated_load_kn"], 1, 10**7)
        ms = u.int_in(d["min_sf_x100"], 100, 1000)
        if None in (dl, rl, ms):
            return u.inv(tid, "bad_input")
        sf_x100 = u.div_he(rl * 100, dl)
        return {
            "task_id": tid,
            "status": "valid",
            "sf_x100": sf_x100,
            "margin_kn": rl - dl,
            "safe": sf_x100 >= ms,
        }

    RENDER_FNS = {
        "onet-21853-maintain-databases-experiment-characteristics-res": fn_render_edb,
        "onet-21855-prepare-project-plans-equipment-facility": fn_render_fplan,
        "onet-21856-prepare-technical-reports-data-summary": fn_render_prpt,
        "onet-21866-report-review-findings-accident-investigations": fn_render_ainv,
        "onet-21870-review-plans-specifications-construction-new": fn_render_mplan,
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
