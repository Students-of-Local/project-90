#!/usr/bin/env python3
"""Clean-room independent verifier for onet-20874-analyze-data-harvester-monitors-develop."""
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


    def fn_check_analyze_harvester(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        hid = u.str_id(d.get("harvester_id"))
        yvs = d.get("yield_values")
        crd = d.get("coordinates")
        if not hid:
            return u.inv(tid, "bad_value")
        if not isinstance(yvs, list) or not isinstance(crd, list):
            return u.inv(tid, "bad_value")
        if len(yvs) < 1 or len(crd) < 1:
            return u.need(tid, ["yield_values", "coordinates"])
        processed_yields = []
        for y in yvs:
            yi = u.int_in(y, 0, 10000)
            if yi is None:
                return u.inv(tid, "bad_range")
            processed_yields.append(yi)
        processed_coords = []
        for c in crd:
            if not isinstance(c, list) or len(c) != 2:
                return u.inv(tid, "bad_shape")
            cx = u.int_in(c[0], -180, 180)
            cy = u.int_in(c[1], -90, 90)
            if cx is None or cy is None:
                return u.inv(tid, "bad_range")
            processed_coords.append((cx, cy))
        total = 0
        for y in processed_yields:
            total += y
        mean_yield = total // len(processed_yields)
        mapping = {}
        for idx, (xc, yc) in enumerate(processed_coords):
            yval = processed_yields[idx] if idx < len(processed_yields) else 0
            mapping[f"{xc},{yc}"] = yval
        return {"task_id": tid, "status": "valid", "average_yield": mean_yield, "yield_map": mapping}

    def fn_check_analyze_geospatial(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        smp = d.get("soil_samples")
        elv = d.get("elevation_data")
        fid = u.str_id(d.get("field_id"))
        if not isinstance(smp, list) or not isinstance(elv, list):
            return u.inv(tid, "bad_value")
        if not fid:
            return u.inv(tid, "bad_value")
        if len(smp) < 1 or len(elv) < 1:
            return u.need(tid, ["soil_samples", "elevation_data"])
        soil_numbers = []
        for s in smp:
            sv = u.int_in(s, 1, 100)
            if sv is None:
                return u.inv(tid, "bad_range")
            soil_numbers.append(sv)
        elevation_numbers = []
        for e in elv:
            ev = u.int_in(e, 0, 5000)
            if ev is None:
                return u.inv(tid, "bad_range")
            elevation_numbers.append(ev)
        soil_total = 0
        for s in soil_numbers:
            soil_total += s
        soil_mean = soil_total // len(soil_numbers)
        elev_total = 0
        for e in elevation_numbers:
            elev_total += e
        elev_mean = elev_total // len(elevation_numbers)
        if soil_mean > 60 and elev_mean < 2000:
            suit = "high"
        elif soil_mean > 40:
            suit = "medium"
        else:
            suit = "low"
        return {"task_id": tid, "status": "valid", "soil_quality": soil_mean, "avg_elevation": elev_mean, "suitability": suit}

    def fn_check_prepare_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        pdata = d.get("productivity_data")
        rtype = d.get("report_type")
        prd = d.get("period")
        if not isinstance(pdata, list) or not isinstance(rtype, str) or not isinstance(prd, str):
            return u.inv(tid, "bad_value")
        if len(pdata) < 1:
            return u.need(tid, ["productivity_data"])
        numbers = []
        for item in pdata:
            val = u.int_in(item, 0, 1000000)
            if val is None:
                return u.inv(tid, "bad_range")
            numbers.append(val)
        if rtype not in {"graphical", "tabular"}:
            return u.inv(tid, "bad_value")
        dt = u.parse_date(prd)
        if dt is None:
            return u.inv(tid, "bad_date")
        sum_val = 0
        for n in numbers:
            sum_val += n
        mean_val = sum_val // len(numbers)
        high_val = numbers[0]
        low_val = numbers[0]
        for n in numbers:
            if n > high_val:
                high_val = n
            if n < low_val:
                low_val = n
        return {"task_id": tid, "status": "valid", "total_productivity": sum_val, "average": mean_val, "maximum": high_val, "minimum": low_val, "report_format": rtype}

    def fn_check_monitor_experiments(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        eid = u.str_id(d.get("experiment_id"))
        mts = d.get("measurements")
        cval = d.get("control_value")
        if not eid:
            return u.inv(tid, "bad_value")
        if not isinstance(mts, list) or not isinstance(cval, (int, float)):
            return u.inv(tid, "bad_value")
        if len(mts) < 2:
            return u.need(tid, ["measurements"])
        cint = u.int_in(cval, 0, 1000)
        if cint is None:
            return u.inv(tid, "bad_range")
        mvals = []
        for mt in mts:
            mv = u.int_in(mt, 0, 1000)
            if mv is None:
                return u.inv(tid, "bad_range")
            mvals.append(mv)
        total_m = 0
        for mv in mvals:
            total_m += mv
        mean_m = total_m // len(mvals)
        difference = mean_m - cint
        var_sum = 0
        for mv in mvals:
            var_sum += (mv - mean_m) * (mv - mean_m)
        var_val = var_sum // len(mvals)
        if abs(difference) <= 10:
            st = "stable"
        else:
            st = "unstable"
        return {"task_id": tid, "status": "valid", "experiment_avg": mean_m, "control_diff": difference, "variance": var_val, "experiment_status": st}

    def fn_check_technical_reports(tid: str, d: Dict[str, Any], u) -> Dict[str, Any]:
        tres = d.get("test_results")
        asum = d.get("analysis_summary")
        rec = d.get("recommendations")
        if not isinstance(tres, list) or not isinstance(asum, str) or not isinstance(rec, list):
            return u.inv(tid, "bad_value")
        if len(tres) < 1 or len(rec) < 1:
            return u.need(tid, ["test_results", "recommendations"])
        tvals = []
        for t in tres:
            tv = u.int_in(t, 0, 100)
            if tv is None:
                return u.inv(tid, "bad_range")
            tvals.append(tv)
        total_t = 0
        for tv in tvals:
            total_t += tv
        mean_t = total_t // len(tvals)
        if not all(isinstance(x, str) for x in rec):
            return u.inv(tid, "bad_value")
        conf = mean_t * 2
        if conf > 100:
            conf = 100
        cost = len(rec) * 5000
        return {"task_id": tid, "status": "valid", "avg_test_score": mean_t, "recommendation_count": len(rec), "confidence": conf, "estimated_cost": cost}

    CHECK_FNS = {
        "onet-20874-analyze-data-harvester-monitors-develop": fn_check_analyze_harvester,
        "onet-20875-analyze-geospatial-data-agricultural-implications": fn_check_analyze_geospatial,
        "onet-20876-prepare-reports-graphical-tabular-form": fn_check_prepare_reports,
        "onet-20955-monitor-analyze-data-experiments": fn_check_monitor_experiments,
        "onet-20956-prepare-technical-reports-findings-recommendation": fn_check_technical_reports
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_tgis(tid, d, u):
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
        vol = u.int_in(d["vol_vph"], 0, 1000000)
        cap = u.int_in(d["cap_vph"], 1, 1000000)
        lns = u.int_in(d["lanes"], 1, 20)
        lim = u.int_in(d["max_vc_bps"], 1, 20000)
        if any(x is None for x in (vol, cap, lns, lim)):
            return u.inv(tid, "bad_input")
        road_cap = cap * lns
        ratio = he(vol * 10000, road_cap)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cap_vph": road_cap,
            "vc_bps": ratio,
            "congested": ratio > lim,
        }

    def fn_check_tcost(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        km = u.int_in(d["lane_km"], 1, 100000)
        rate = u.int_in(d["cents_per_lane_km"], 1, 10**11)
        cnt = u.int_in(d["bridge_cnt"], 0, 1000)
        each = u.int_in(d["bridge_cents"], 0, 10**12)
        cap = u.int_in(d["budget_cents"], 1, 10**15)
        if any(v is None for v in (km, rate, cnt, each, cap)):
            return u.inv(tid, "bad_input")
        r_c = km * rate
        b_c = cnt * each
        grand = sum((r_c, b_c))
        return {
            "task_id": tid,
            "status": "valid",
            "road_cents": r_c,
            "bridge_cents": b_c,
            "total_cents": grand,
            "within_budget": grand <= cap,
        }

    def fn_check_pperm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tot = u.int_in(d["agencies"], 1, 100)
        done = u.int_in(d["approved_agencies"], 0, 100)
        per = u.int_in(d["review_days"], 1, 1000)
        pad = u.int_in(d["buffer_days"], 0, 1000)
        if any(x is None for x in (tot, done, per, pad)) or done > tot:
            return u.inv(tid, "bad_input")
        left = tot - done
        wait = left * per + pad if left else 0
        return {
            "task_id": tid,
            "status": "valid",
            "pending_agencies": left,
            "est_remaining_days": wait,
            "all_approved": left == 0,
        }

    def fn_check_pprop(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        cap = u.int_in(d["grant_cents"], 1, 10**14)
        eq = u.int_in(d["equip_cents"], 0, 10**14)
        st = u.int_in(d["staff_cents"], 0, 10**14)
        bps = u.int_in(d["overhead_bps"], 0, 10000)
        if any(v is None for v in (cap, eq, st, bps)):
            return u.inv(tid, "bad_input")
        dir_c = eq + st
        ind_c = bankers(st * bps, 10000)
        all_c = dir_c + ind_c
        return {
            "task_id": tid,
            "status": "valid",
            "direct_cents": dir_c,
            "overhead_cents": ind_c,
            "total_cents": all_c,
            "funded": all_c <= cap,
        }

    def fn_check_pdes(tid, d, u):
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
        pin = u.int_in(d["laser_mw"], 1, 10**7)
        loss = u.int_in(d["loss_bps"], 0, 9999)
        floor = u.int_in(d["min_out_mw"], 1, 10**7)
        deg = u.int_in(d["temp_c"], -50, 150)
        if any(v is None for v in (pin, loss, floor, deg)):
            return u.inv(tid, "bad_input")
        pout = he(pin * (10000 - loss), 10000)
        p_ok = pout >= floor
        t_ok = 0 <= deg <= 70
        return {
            "task_id": tid,
            "status": "valid",
            "output_mw": pout,
            "power_ok": p_ok,
            "temp_ok": t_ok,
            "spec_met": p_ok and t_ok,
        }

    CHECK_FNS = {
        "onet-20976-interpret-data-traffic-modeling-software": fn_check_tgis,
        "onet-20978-evaluate-transportation-project-needs-costs": fn_check_tcost,
        "onet-20979-prepare-documents-obtain-planned-project": fn_check_pperm,
        "onet-21055-write-reports-proposals-photonics-research": fn_check_pprop,
        "onet-21056-document-photonics-component-design-objectives": fn_check_pdes,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_met(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stations"], 1, 10000)
        iv = u.int_in(d["poll_sec"], 1, 86400)
        nd = u.int_in(d["days"], 1, 3650)
        sz = u.int_in(d["bytes_per_rec"], 1, 100000)
        if any(x is None for x in (s, iv, nd, sz)):
            return u.inv(tid, "bad_input")
        per_station, _ = divmod(86400, iv)
        daily = per_station * s
        tot = daily * nd
        kb = -((-(tot * sz)) // 1024)
        return {
            "task_id": tid,
            "status": "valid",
            "records_per_day": daily,
            "total_records": tot,
            "storage_kib": kb,
        }

    def fn_check_inc(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p0 = u.int_in(d["prev_incidents"], 0, 100000)
        p1 = u.int_in(d["curr_incidents"], 0, 100000)
        hrs = u.int_in(d["work_hours"], 1, 10**9)
        cap = u.int_in(d["target_rate_x100"], 0, 100000)
        if any(v is None for v in (p0, p1, hrs, cap)):
            return u.inv(tid, "bad_input")
        rate = he(p1 * 20000000, hrs)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_incidents": p1 - p0,
            "trir_x100": rate,
            "improving": p1 < p0,
            "meets_target": rate <= cap,
        }

    def fn_check_racc(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tot = u.int_in(d["claims_total"], 1, 100000)
        ok = u.int_in(d["verified_claims"], 0, 100000)
        mi = u.int_in(d["minor_errs"], 0, 10000)
        ma = u.int_in(d["major_errs"], 0, 10000)
        if any(x is None for x in (tot, ok, mi, ma)) or ok > tot:
            return u.inv(tid, "bad_input")
        bps = bankers(ok * 10000, tot)
        pts = 2 * mi + 10 * ma
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_claims": tot - ok,
            "verified_bps": bps,
            "penalty_pts": pts,
            "publishable": ma == 0 and bps >= 9500,
        }

    def fn_check_exp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["factors"], 1, 8)
        l = u.int_in(d["levels"], 2, 5)
        r = u.int_in(d["replicates"], 1, 50)
        m = u.int_in(d["min_per_run"], 1, 1440)
        if any(v is None for v in (f, l, r, m)):
            return u.inv(tid, "bad_input")
        cmb = 1
        for _ in range(f):
            cmb *= l
        n_runs = cmb * r
        return {
            "task_id": tid,
            "status": "valid",
            "combinations": cmb,
            "total_runs": n_runs,
            "total_minutes": n_runs * m,
        }

    def fn_check_sim(tid, d, u):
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
        n = u.int_in(d["trials"], 1, 10**8)
        h = u.int_in(d["hits"], 0, 10**8)
        rate = u.int_in(d["cost_per_1k_cents"], 0, 10**8)
        floor = u.int_in(d["min_hit_bps"], 0, 10000)
        if any(v is None for v in (n, h, rate, floor)) or h > n:
            return u.inv(tid, "bad_input")
        bps = he(h * 10000, n)
        k_units = -((-n) // 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "hit_bps": bps,
            "cost_cents": k_units * rate,
            "passes_threshold": bps >= floor,
        }

    CHECK_FNS = {
        "onet-21104-develop-computer-programs-collect-meteorological": fn_check_met,
        "onet-21142-analyze-incident-data-identify-trends": fn_check_inc,
        "onet-21176-review-environmental-historical-technical-reports": fn_check_racc,
        "onet-21846-design-conduct-follow-experimentation-generated": fn_check_exp,
        "onet-21851-develop-statistical-models-simulations-statistica": fn_check_sim,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_edb(tid, d, u):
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
        e = u.int_in(d["existing_rows"], 0, 10**9)
        n = u.int_in(d["new_rows"], 0, 10**9)
        dp = u.int_in(d["dup_rows"], 0, 10**9)
        cap = u.int_in(d["max_rows"], 1, 10**9)
        if any(x is None for x in (e, n, dp, cap)) or dp > n:
            return u.inv(tid, "bad_input")
        add = n - dp
        tot = e + add
        return {
            "task_id": tid,
            "status": "valid",
            "inserted_rows": add,
            "final_rows": tot,
            "util_bps": he(tot * 10000, cap),
            "within_cap": tot <= cap,
        }

    def fn_check_fplan(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tasks_cnt"], 1, 10000)
        dpt = u.int_in(d["days_per_task"], 1, 365)
        cr = u.int_in(d["parallel_crews"], 1, 100)
        goal = u.int_in(d["target_days"], 1, 3650)
        if any(v is None for v in (t, dpt, cr, goal)):
            return u.inv(tid, "bad_input")
        work = t * dpt
        dur = -((-work) // cr)
        return {
            "task_id": tid,
            "status": "valid",
            "crew_days": work,
            "schedule_days": dur,
            "slack_days": goal - dur,
            "on_schedule": dur <= goal,
        }

    def fn_check_prpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tables_cnt"], 0, 500)
        f = u.int_in(d["figures_cnt"], 0, 500)
        w = u.int_in(d["words_cnt"], 1, 500000)
        cap = u.int_in(d["max_words"], 1, 500000)
        if any(x is None for x in (t, f, w, cap)):
            return u.inv(tid, "bad_input")
        eq = sum((w, 250 * t, 200 * f))
        exc = eq - cap if eq > cap else 0
        return {
            "task_id": tid,
            "status": "valid",
            "equiv_words": eq,
            "over_by_words": exc,
            "within_limit": eq <= cap,
        }

    def fn_check_ainv(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tot = u.int_in(d["findings_cnt"], 1, 10000)
        done = u.int_in(d["closed_cnt"], 0, 10000)
        hi = u.int_in(d["high_sev_open"], 0, 10000)
        days = u.int_in(d["due_days"], 0, 3650)
        if any(v is None for v in (tot, done, hi, days)) or done > tot or hi > tot - done:
            return u.inv(tid, "bad_input")
        rem = tot - done
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": rem,
            "closure_bps": bankers(done * 10000, tot),
            "escalate": hi > 0 or (rem > 0 and days == 0),
        }

    def fn_check_mplan(tid, d, u):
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
        load = u.int_in(d["design_load_kn"], 1, 10**7)
        cap = u.int_in(d["rated_load_kn"], 1, 10**7)
        floor = u.int_in(d["min_sf_x100"], 100, 1000)
        if any(v is None for v in (load, cap, floor)):
            return u.inv(tid, "bad_input")
        sf = he(cap * 100, load)
        return {
            "task_id": tid,
            "status": "valid",
            "sf_x100": sf,
            "margin_kn": cap - load,
            "safe": sf >= floor,
        }

    CHECK_FNS = {
        "onet-21853-maintain-databases-experiment-characteristics-res": fn_check_edb,
        "onet-21855-prepare-project-plans-equipment-facility": fn_check_fplan,
        "onet-21856-prepare-technical-reports-data-summary": fn_check_prpt,
        "onet-21866-report-review-findings-accident-investigations": fn_check_ainv,
        "onet-21870-review-plans-specifications-construction-new": fn_check_mplan,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Analyze data from harvester monitors to develop yield maps": "onet-20874-analyze-data-harvester-monitors-develop",
  "Analyze geospatial data to determine agricultural implications of factors such as soil quality, terrain": "onet-20875-analyze-geospatial-data-agricultural-implications",
  "Prepare reports in graphical or tabular form, summarizing field productivity or profitability": "onet-20876-prepare-reports-graphical-tabular-form",
  "Monitor and analyze data from processes and experiments": "onet-20955-monitor-analyze-data-experiments",
  "Prepare technical reports of findings or recommendations, based on synthesized analyses of test results": "onet-20956-prepare-technical-reports-findings-recommendation",
  "Interpret data from traffic modeling software, geographic information systems, or associated databases": "onet-20976-interpret-data-traffic-modeling-software",
  "Evaluate transportation project needs or costs": "onet-20978-evaluate-transportation-project-needs-costs",
  "Prepare necessary documents to obtain planned project approvals or permits": "onet-20979-prepare-documents-obtain-planned-project",
  "Write reports or proposals related to photonics research or development projects": "onet-21055-write-reports-proposals-photonics-research",
  "Document photonics system or component design processes, including objectives, issues, or outcomes": "onet-21056-document-photonics-component-design-objectives",
  "Develop computer programs to collect meteorological data or to present meteorological information": "onet-21104-develop-computer-programs-collect-meteorological",
  "Analyze incident data to identify trends in injuries, illnesses, accidents, or other hazards": "onet-21142-analyze-incident-data-identify-trends",
  "Review environmental, historical, or technical reports and publications for accuracy": "onet-21176-review-environmental-historical-technical-reports",
  "Design or conduct follow-up experimentation, based on generated data, to meet established process objectives": "onet-21846-design-conduct-follow-experimentation-generated",
  "Develop statistical models or simulations, using statistical or modeling software": "onet-21851-develop-statistical-models-simulations-statistica",
  "Maintain databases of experiment characteristics or results": "onet-21853-maintain-databases-experiment-characteristics-res",
  "Prepare project plans for equipment or facility improvements": "onet-21855-prepare-project-plans-equipment-facility",
  "Prepare technical reports, data summary documents, or research articles for scientific publication": "onet-21856-prepare-technical-reports-data-summary",
  "Report or review findings from accident investigations, facilities inspections, or environmental testing": "onet-21866-report-review-findings-accident-investigations",
  "Review plans and specifications for construction of new machinery or equipment": "onet-21870-review-plans-specifications-construction-new"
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
