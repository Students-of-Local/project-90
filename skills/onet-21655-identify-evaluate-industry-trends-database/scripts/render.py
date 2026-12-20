#!/usr/bin/env python3
"""Deterministic renderer for onet-21655-identify-evaluate-industry-trends-database."""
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
  "onet-21655-identify-evaluate-industry-trends-database": "onet-21655-identify-evaluate-industry-trends-database",
  "onet-21656-review-project-requests-describing-database": "onet-21656-review-project-requests-describing-database",
  "onet-21660-write-code-logical-physical-database": "onet-21660-write-code-logical-physical-database",
  "onet-21691-create-web-models-prototypes-include": "onet-21691-create-web-models-prototypes-include",
  "onet-21715-produce-data-layers-maps-tables": "onet-21715-produce-data-layers-maps-tables",
  "onet-21722-perform-geospatial-data-building-modeling": "onet-21722-perform-geospatial-data-building-modeling",
  "onet-21723-design-coordinate-development-integrated-geograph": "onet-21723-design-coordinate-development-integrated-geograph",
  "onet-21727-collect-compile-integrate-geographic-gis": "onet-21727-collect-compile-integrate-geographic-gis",
  "onet-21731-create-analyze-report-convert-transfer": "onet-21731-create-analyze-report-convert-transfer",
  "onet-21734-develop-specialized-computer-software-routines": "onet-21734-develop-specialized-computer-software-routines",
  "onet-21737-create-visual-representations-geospatial-data": "onet-21737-create-visual-representations-geospatial-data",
  "onet-21740-apply-three-dimensional-four-dimensional": "onet-21740-apply-three-dimensional-four-dimensional",
  "onet-21741-conduct-research-data-analysis-design": "onet-21741-conduct-research-data-analysis-design",
  "onet-21745-collect-stakeholder-data-evaluate-risk": "onet-21745-collect-stakeholder-data-evaluate-risk",
  "onet-21791-develop-policies-requirements-data-collection": "onet-21791-develop-policies-requirements-data-collection",
  "onet-3272-design-evaluate-modify-benefits-policies": "onet-3272-design-evaluate-modify-benefits-policies",
  "onet-5203-review-evaluate-new-current-programs": "onet-5203-review-evaluate-new-current-programs",
  "onet-5207-collect-analyze-survey-data-regulatory": "onet-5207-collect-analyze-survey-data-regulatory",
  "onet-5222-evaluate-curricula-teaching-methods-programs": "onet-5222-evaluate-curricula-teaching-methods-programs",
  "onet-5314-develop-plans-safeguard-computer-files": "onet-5314-develop-plans-safeguard-computer-files"
}
REQ_FIELDS = {
  "onet-21655-identify-evaluate-industry-trends-database": [
    "topic",
    "year",
    "sample_size",
    "adoption_count"
  ],
  "onet-21656-review-project-requests-describing-database": [
    "request_id",
    "complexity",
    "hours_per_unit",
    "rate_cents"
  ],
  "onet-21660-write-code-logical-physical-database": [
    "schema_name",
    "table_count",
    "column_count",
    "index_count"
  ],
  "onet-21691-create-web-models-prototypes-include": [
    "model_type",
    "page_count",
    "component_count"
  ],
  "onet-21715-produce-data-layers-maps-tables": [
    "layer_name",
    "feature_count",
    "area_sq_km",
    "resolution_m"
  ],
  "onet-21722-perform-geospatial-data-building-modeling": [
    "parcel_id",
    "area_sqm",
    "elevation_cm",
    "slope_bps",
    "crs"
  ],
  "onet-21723-design-coordinate-development-integrated-geograph": [
    "project_id",
    "layers",
    "extent_km2",
    "budget_cents",
    "phase"
  ],
  "onet-21727-collect-compile-integrate-geographic-gis": [
    "dataset_id",
    "records",
    "sources",
    "crs"
  ],
  "onet-21731-create-analyze-report-convert-transfer": [
    "job_id",
    "rows",
    "bytes_in",
    "format",
    "compression_bps"
  ],
  "onet-21734-develop-specialized-computer-software-routines": [
    "routine_id",
    "endpoints",
    "delay_ms",
    "requests",
    "tier"
  ],
  "onet-21737-create-visual-representations-geospatial-data": [
    "width_px",
    "height_px",
    "dpi",
    "layers"
  ],
  "onet-21740-apply-three-dimensional-four-dimensional": [
    "x_m",
    "y_m",
    "z_m",
    "time_s"
  ],
  "onet-21741-conduct-research-data-analysis-design": [
    "sample_size",
    "success_count",
    "conf_bps",
    "budget_cents"
  ],
  "onet-21745-collect-stakeholder-data-evaluate-risk": [
    "stakeholders",
    "impact",
    "likelihood",
    "mitigation_cost_cents"
  ],
  "onet-21791-develop-policies-requirements-data-collection": [
    "records",
    "retention_days",
    "review_days",
    "comp_bps"
  ],
  "onet-3272-design-evaluate-modify-benefits-policies": [
    "base_cents",
    "rate_bps",
    "months",
    "cap_cents"
  ],
  "onet-5203-review-evaluate-new-current-programs": [
    "cost_cents",
    "benefit_cents",
    "duration_months",
    "threshold_bps"
  ],
  "onet-5207-collect-analyze-survey-data-regulatory": [
    "responses",
    "compliant",
    "sample_size",
    "target_bps"
  ],
  "onet-5222-evaluate-curricula-teaching-methods-programs": [
    "students",
    "passed",
    "hours",
    "target_bps"
  ],
  "onet-5314-develop-plans-safeguard-computer-files": [
    "files",
    "backup_cents",
    "retention_days",
    "risk_bps",
    "max_exposure_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21655-identify-evaluate-industry-trends-database": [
    "adoption_count",
    "sample_size",
    "topic",
    "year"
  ],
  "onet-21656-review-project-requests-describing-database": [
    "complexity",
    "hours_per_unit",
    "rate_cents",
    "request_id"
  ],
  "onet-21660-write-code-logical-physical-database": [
    "column_count",
    "index_count",
    "schema_name",
    "table_count"
  ],
  "onet-21691-create-web-models-prototypes-include": [
    "component_count",
    "model_type",
    "page_count"
  ],
  "onet-21715-produce-data-layers-maps-tables": [
    "area_sq_km",
    "feature_count",
    "layer_name",
    "resolution_m"
  ],
  "onet-21722-perform-geospatial-data-building-modeling": [
    "area_sqm",
    "crs",
    "elevation_cm",
    "parcel_id",
    "slope_bps"
  ],
  "onet-21723-design-coordinate-development-integrated-geograph": [
    "budget_cents",
    "extent_km2",
    "layers",
    "phase",
    "project_id"
  ],
  "onet-21727-collect-compile-integrate-geographic-gis": [
    "crs",
    "dataset_id",
    "records",
    "sources"
  ],
  "onet-21731-create-analyze-report-convert-transfer": [
    "bytes_in",
    "compression_bps",
    "format",
    "job_id",
    "rows"
  ],
  "onet-21734-develop-specialized-computer-software-routines": [
    "delay_ms",
    "endpoints",
    "requests",
    "routine_id",
    "tier"
  ],
  "onet-21737-create-visual-representations-geospatial-data": [
    "dpi",
    "height_px",
    "layers",
    "width_px"
  ],
  "onet-21740-apply-three-dimensional-four-dimensional": [
    "time_s",
    "x_m",
    "y_m",
    "z_m"
  ],
  "onet-21741-conduct-research-data-analysis-design": [
    "budget_cents",
    "conf_bps",
    "sample_size",
    "success_count"
  ],
  "onet-21745-collect-stakeholder-data-evaluate-risk": [
    "impact",
    "likelihood",
    "mitigation_cost_cents",
    "stakeholders"
  ],
  "onet-21791-develop-policies-requirements-data-collection": [
    "comp_bps",
    "records",
    "retention_days",
    "review_days"
  ],
  "onet-3272-design-evaluate-modify-benefits-policies": [
    "base_cents",
    "cap_cents",
    "months",
    "rate_bps"
  ],
  "onet-5203-review-evaluate-new-current-programs": [
    "benefit_cents",
    "cost_cents",
    "duration_months",
    "threshold_bps"
  ],
  "onet-5207-collect-analyze-survey-data-regulatory": [
    "compliant",
    "responses",
    "sample_size",
    "target_bps"
  ],
  "onet-5222-evaluate-curricula-teaching-methods-programs": [
    "hours",
    "passed",
    "students",
    "target_bps"
  ],
  "onet-5314-develop-plans-safeguard-computer-files": [
    "backup_cents",
    "files",
    "max_exposure_bps",
    "retention_days",
    "risk_bps"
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
    def r1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        topic = u.str_id(d.get("topic"))
        year = u.int_in(d.get("year"), 2000, 2100)
        sample = u.int_in(d.get("sample_size"), 1, 100000)
        adopt = u.int_in(d.get("adoption_count"), 0, 100000)
        if topic is None or year is None or sample is None or adopt is None or adopt > sample:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "topic": topic, "year": year, "adoption_rate_bps": u.div_he(adopt * 10000, sample)}

    def r2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        rid = u.str_id(d.get("request_id"))
        comp = u.int_in(d.get("complexity"), 1, 10)
        hpu = u.int_in(d.get("hours_per_unit"), 1, 1000)
        rate = u.int_in(d.get("rate_cents"), 1, 1000000)
        if rid is None or comp is None or hpu is None or rate is None:
            return u.inv(tid, "bad_input")
        hours = comp * hpu
        return {"task_id": tid, "status": "valid", "request_id": rid, "estimated_hours": hours, "cost_cents": hours * rate}

    def r3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        name = u.str_id(d.get("schema_name"))
        tc = u.int_in(d.get("table_count"), 1, 1000)
        cc = u.int_in(d.get("column_count"), 1, 10000)
        ic = u.int_in(d.get("index_count"), 0, 1000)
        if name is None or tc is None or cc is None or ic is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "schema_name": name, "total_objects": tc + cc + ic, "density_bps": u.div_he(cc * 10000, tc)}

    def r4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        mt = u.str_id(d.get("model_type"))
        pc = u.int_in(d.get("page_count"), 1, 10000)
        cc = u.int_in(d.get("component_count"), 1, 100000)
        if mt is None or pc is None or cc is None or mt not in ("physical", "interface", "logical", "data"):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "model_type": mt, "components_per_page_bps": u.div_he(cc * 10000, pc)}

    def r5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        ln = u.str_id(d.get("layer_name"))
        fc = u.int_in(d.get("feature_count"), 0, 1000000)
        area = u.int_in(d.get("area_sq_km"), 1, 1000000)
        res = u.int_in(d.get("resolution_m"), 1, 1000)
        if ln is None or fc is None or area is None or res is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "layer_name": ln, "density_per_sq_km_bps": u.div_he(fc * 10000, area)}

    RENDER_FNS = {
        "onet-21655-identify-evaluate-industry-trends-database": r1,
        "onet-21656-review-project-requests-describing-database": r2,
        "onet-21660-write-code-logical-physical-database": r3,
        "onet-21691-create-web-models-prototypes-include": r4,
        "onet-21715-produce-data-layers-maps-tables": r5,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_geo_build_model(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("parcel_id", "area_sqm", "elevation_cm", "slope_bps", "crs")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d.get("parcel_id"))
        area = u.int_in(d.get("area_sqm"), 1, 10**9)
        elev = u.int_in(d.get("elevation_cm"), -100000, 1000000)
        slope = u.int_in(d.get("slope_bps"), 0, 10000)
        crs = d.get("crs")
        if pid is None or area is None or elev is None or slope is None or crs not in ("EPSG:4326", "EPSG:3857", "EPSG:32633"):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "parcel_id": pid, "area_sqm": area, "elevation_cm": elev, "slope_bps": slope, "crs": crs, "volume_m3": u.div_he(area * elev, 100)}

    def fn_render_gis_design_coord(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("project_id", "layers", "extent_km2", "budget_cents", "phase")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d.get("project_id"))
        layers = u.int_in(d.get("layers"), 1, 100000)
        extent = u.int_in(d.get("extent_km2"), 1, 1000000000)
        budget = u.int_in(d.get("budget_cents"), 0, 10**15)
        phase = d.get("phase")
        if pid is None or layers is None or extent is None or budget is None or phase not in ("design", "build", "review"):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "project_id": pid, "layers": layers, "extent_km2": extent, "budget_cents": budget, "phase": phase, "cost_per_km2_cents": u.div_he(budget, extent), "layer_cost_cents": u.div_he(budget, layers)}

    def fn_render_gis_collect_integrate(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("dataset_id", "records", "sources", "crs")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        did = u.str_id(d.get("dataset_id"))
        rec = u.int_in(d.get("records"), 0, 10**9)
        src = u.int_in(d.get("sources"), 1, 10**6)
        crs = d.get("crs")
        if did is None or rec is None or src is None or crs not in ("EPSG:4326", "EPSG:3857", "EPSG:32633"):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "dataset_id": did, "records": rec, "sources": src, "crs": crs, "records_per_source_bps": u.div_he(rec * 10000, src)}

    def fn_render_data_convert_report(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("job_id", "rows", "bytes_in", "format", "compression_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        jid = u.str_id(d.get("job_id"))
        rows = u.int_in(d.get("rows"), 0, 10**9)
        bin_ = u.int_in(d.get("bytes_in"), 1, 10**15)
        fmt = d.get("format")
        comp = u.int_in(d.get("compression_bps"), 0, 10000)
        if jid is None or rows is None or bin_ is None or comp is None or fmt not in ("csv", "json", "geojson"):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "job_id": jid, "rows": rows, "bytes_in": bin_, "format": fmt, "compression_bps": comp, "bytes_out": u.div_he(bin_ * (10000 - comp), 10000), "rows_per_byte_bps": u.div_he(rows * 10000, bin_)}

    def fn_render_gis_software_routine(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("routine_id", "endpoints", "delay_ms", "requests", "tier")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        rid = u.str_id(d.get("routine_id"))
        ep = u.int_in(d.get("endpoints"), 1, 10**6)
        dly = u.int_in(d.get("delay_ms"), 1, 10**9)
        reqs = u.int_in(d.get("requests"), 0, 10**12)
        tier = d.get("tier")
        if rid is None or ep is None or dly is None or reqs is None or tier not in ("edge", "core", "batch"):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "routine_id": rid, "endpoints": ep, "delay_ms": dly, "requests": reqs, "tier": tier, "throughput_bps": u.div_he(reqs * 10000, ep * dly)}

    RENDER_FNS = {
        "onet-21722-perform-geospatial-data-building-modeling": fn_render_geo_build_model,
        "onet-21723-design-coordinate-development-integrated-geograph": fn_render_gis_design_coord,
        "onet-21727-collect-compile-integrate-geographic-gis": fn_render_gis_collect_integrate,
        "onet-21731-create-analyze-report-convert-transfer": fn_render_data_convert_report,
        "onet-21734-develop-specialized-computer-software-routines": fn_render_gis_software_routine,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_geo_visual(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("width_px", "height_px", "dpi", "layers")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        w = u.int_in(d["width_px"], 100, 10000)
        h = u.int_in(d["height_px"], 100, 10000)
        dpi = u.int_in(d["dpi"], 50, 1200)
        layers = u.int_in(d["layers"], 1, 50)
        if w is None or h is None or dpi is None or layers is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "print_width_mm": u.div_he(w * 254, dpi * 10), "print_height_mm": u.div_he(h * 254, dpi * 10), "total_pixels": w * h}

    def fn_render_geo_3d4d(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("x_m", "y_m", "z_m", "time_s")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        x = u.int_in(d["x_m"], -1000000, 1000000)
        y = u.int_in(d["y_m"], -1000000, 1000000)
        z = u.int_in(d["z_m"], -10000, 10000)
        t = u.int_in(d["time_s"], 0, 1000000)
        if x is None or y is None or z is None or t is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "dist_sq_m2": x * x + y * y + z * z, "time_min": u.div_he(t, 60)}

    def fn_render_research_design(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("sample_size", "success_count", "conf_bps", "budget_cents")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        n = u.int_in(d["sample_size"], 1, 1000000)
        s = u.int_in(d["success_count"], 0, 1000000)
        c = u.int_in(d["conf_bps"], 0, 10000)
        b = u.int_in(d["budget_cents"], 0, 1000000000)
        if n is None or s is None or c is None or b is None: return u.inv(tid, "bad_input")
        if s > n: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "success_rate_bps": u.div_he(s * 10000, n), "cost_per_sample_cents": u.div_he(b, n), "margin_bps": u.div_he(10000 - c, 2)}

    def fn_render_stakeholder_risk(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("stakeholders", "impact", "likelihood", "mitigation_cost_cents")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        st = u.int_in(d["stakeholders"], 1, 100000)
        im = u.int_in(d["impact"], 0, 100)
        li = u.int_in(d["likelihood"], 0, 100)
        mc = u.int_in(d["mitigation_cost_cents"], 0, 1000000000)
        if st is None or im is None or li is None or mc is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "risk_exposure": u.div_he(im * li, 100), "cost_per_stakeholder_cents": u.div_he(mc, st)}

    def fn_render_data_policy(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("records", "retention_days", "review_days", "comp_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        r = u.int_in(d["records"], 1, 10000000)
        rd = u.int_in(d["retention_days"], 1, 3650)
        vd = u.int_in(d["review_days"], 1, 365)
        cb = u.int_in(d["comp_bps"], 0, 10000)
        if r is None or rd is None or vd is None or cb is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "review_ratio_bps": u.div_he(vd * 10000, rd), "comp_score": u.div_he(r * cb, 10000)}

    RENDER_FNS = {
        "onet-21737-create-visual-representations-geospatial-data": fn_render_geo_visual,
        "onet-21740-apply-three-dimensional-four-dimensional": fn_render_geo_3d4d,
        "onet-21741-conduct-research-data-analysis-design": fn_render_research_design,
        "onet-21745-collect-stakeholder-data-evaluate-risk": fn_render_stakeholder_risk,
        "onet-21791-develop-policies-requirements-data-collection": fn_render_data_policy,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_benefits(tid, d, u):
        req = ("base_cents", "rate_bps", "months", "cap_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - set(req):
            return u.inv(tid, "bad_input")
        base = u.int_in(d["base_cents"], 0, 1000000000)
        rate = u.int_in(d["rate_bps"], 0, 10000)
        months = u.int_in(d["months"], 1, 120)
        cap = u.int_in(d["cap_cents"], 0, 1000000000)
        if base is None or rate is None or months is None or cap is None:
            return u.inv(tid, "bad_input")
        raw = u.div_he(base * rate * months, 10000)
        total = raw if raw <= cap else cap
        return {"task_id": tid, "status": "valid", "base_cents": base, "rate_bps": rate, "months": months, "cap_cents": cap, "total_cents": total, "capped": raw > cap}

    def fn_render_program(tid, d, u):
        req = ("cost_cents", "benefit_cents", "duration_months", "threshold_bps")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - set(req):
            return u.inv(tid, "bad_input")
        cost = u.int_in(d["cost_cents"], 1, 1000000000)
        ben = u.int_in(d["benefit_cents"], 0, 1000000000)
        dur = u.int_in(d["duration_months"], 1, 120)
        thr = u.int_in(d["threshold_bps"], 0, 10000)
        if cost is None or ben is None or dur is None or thr is None:
            return u.inv(tid, "bad_input")
        net = ben - cost
        ratio = u.div_he(ben * 10000, cost)
        return {"task_id": tid, "status": "valid", "cost_cents": cost, "benefit_cents": ben, "duration_months": dur, "threshold_bps": thr, "net_cents": net, "ratio_bps": ratio, "effective": ratio >= thr}

    def fn_render_survey(tid, d, u):
        req = ("responses", "compliant", "sample_size", "target_bps")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - set(req):
            return u.inv(tid, "bad_input")
        resp = u.int_in(d["responses"], 0, 100000)
        comp = u.int_in(d["compliant"], 0, 100000)
        size = u.int_in(d["sample_size"], 1, 100000)
        targ = u.int_in(d["target_bps"], 0, 10000)
        if resp is None or comp is None or size is None or targ is None:
            return u.inv(tid, "bad_input")
        if comp > resp or resp > size:
            return u.inv(tid, "bad_input")
        rr = u.div_he(resp * 10000, size)
        cr = 0 if resp == 0 else u.div_he(comp * 10000, resp)
        return {"task_id": tid, "status": "valid", "responses": resp, "compliant": comp, "sample_size": size, "target_bps": targ, "response_rate_bps": rr, "compliant_rate_bps": cr, "meets_target": cr >= targ}

    def fn_render_curricula(tid, d, u):
        req = ("students", "passed", "hours", "target_bps")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - set(req):
            return u.inv(tid, "bad_input")
        stu = u.int_in(d["students"], 1, 100000)
        pas = u.int_in(d["passed"], 0, 100000)
        hrs = u.int_in(d["hours"], 1, 10000)
        targ = u.int_in(d["target_bps"], 0, 10000)
        if stu is None or pas is None or hrs is None or targ is None:
            return u.inv(tid, "bad_input")
        if pas > stu:
            return u.inv(tid, "bad_input")
        pr = u.div_he(pas * 10000, stu)
        hps = u.div_he(hrs * 1000, stu)
        return {"task_id": tid, "status": "valid", "students": stu, "passed": pas, "hours": hrs, "target_bps": targ, "pass_rate_bps": pr, "hours_per_student_milli": hps, "effective": pr >= targ}

    def fn_render_safeguard(tid, d, u):
        req = ("files", "backup_cents", "retention_days", "risk_bps", "max_exposure_bps")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - set(req):
            return u.inv(tid, "bad_input")
        files = u.int_in(d["files"], 1, 1000000)
        backup = u.int_in(d["backup_cents"], 0, 1000000000)
        days = u.int_in(d["retention_days"], 1, 3650)
        risk = u.int_in(d["risk_bps"], 0, 10000)
        maxe = u.int_in(d["max_exposure_bps"], 0, 10000)
        if files is None or backup is None or days is None or risk is None or maxe is None:
            return u.inv(tid, "bad_input")
        exposure = u.div_he(files * backup * risk, 10000)
        cap = u.div_he(files * backup * maxe, 10000)
        return {"task_id": tid, "status": "valid", "files": files, "backup_cents": backup, "retention_days": days, "risk_bps": risk, "max_exposure_bps": maxe, "exposure_cents": exposure, "cap_cents": cap, "within_limit": exposure <= cap}

    RENDER_FNS = {
        "onet-3272-design-evaluate-modify-benefits-policies": fn_render_benefits,
        "onet-5203-review-evaluate-new-current-programs": fn_render_program,
        "onet-5207-collect-analyze-survey-data-regulatory": fn_render_survey,
        "onet-5222-evaluate-curricula-teaching-methods-programs": fn_render_curricula,
        "onet-5314-develop-plans-safeguard-computer-files": fn_render_safeguard,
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
