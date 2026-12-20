#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21655-identify-evaluate-industry-trends-database."""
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
    def c1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = set(d.keys())
        if not keys.issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        missing = sorted(set(REQ_FIELDS[tid]) - keys)
        if missing: return u.need(tid, missing)
        vals = {}
        for name, lo, hi in (("year", 2000, 2100), ("sample_size", 1, 100000), ("adoption_count", 0, 100000)):
            v = u.int_in(d[name], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[name] = v
        topic = u.str_id(d["topic"])
        if topic is None or vals["adoption_count"] > vals["sample_size"]:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "topic": topic, "year": vals["year"], "adoption_rate_bps": u.div_he(vals["adoption_count"] * 10000, vals["sample_size"])}

    def c2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        rid = u.str_id(d["request_id"])
        if rid is None: return u.inv(tid, "bad_input")
        nums = []
        for f, lo, hi in (("complexity", 1, 10), ("hours_per_unit", 1, 1000), ("rate_cents", 1, 1000000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums.append(v)
        hours = nums[0] * nums[1]
        return {"task_id": tid, "status": "valid", "request_id": rid, "estimated_hours": hours, "cost_cents": hours * nums[2]}

    def c3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = sorted(set(REQ_FIELDS[tid]) - set(d))
        if missing: return u.need(tid, missing)
        name = u.str_id(d["schema_name"])
        if name is None: return u.inv(tid, "bad_input")
        tc = u.int_in(d["table_count"], 1, 1000)
        cc = u.int_in(d["column_count"], 1, 10000)
        ic = u.int_in(d["index_count"], 0, 1000)
        if tc is None or cc is None or ic is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "schema_name": name, "total_objects": tc + cc + ic, "density_bps": u.div_he(cc * 10000, tc)}

    def c4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        if any(k not in allowed for k in d): return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        mt = u.str_id(d["model_type"])
        if mt not in ("physical", "interface", "logical", "data"): return u.inv(tid, "bad_input")
        pc = u.int_in(d["page_count"], 1, 10000)
        cc = u.int_in(d["component_count"], 1, 100000)
        if pc is None or cc is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "model_type": mt, "components_per_page_bps": u.div_he(cc * 10000, pc)}

    def c5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = sorted(set(REQ_FIELDS[tid]) - set(d))
        if missing: return u.need(tid, missing)
        ln = u.str_id(d["layer_name"])
        if ln is None: return u.inv(tid, "bad_input")
        fc = u.int_in(d["feature_count"], 0, 1000000)
        area = u.int_in(d["area_sq_km"], 1, 1000000)
        res = u.int_in(d["resolution_m"], 1, 1000)
        if fc is None or area is None or res is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "layer_name": ln, "density_per_sq_km_bps": u.div_he(fc * 10000, area)}

    CHECK_FNS = {
        "onet-21655-identify-evaluate-industry-trends-database": c1,
        "onet-21656-review-project-requests-describing-database": c2,
        "onet-21660-write-code-logical-physical-database": c3,
        "onet-21691-create-web-models-prototypes-include": c4,
        "onet-21715-produce-data-layers-maps-tables": c5,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_geo_build_model(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("parcel_id", "area_sqm", "elevation_cm", "slope_bps", "crs")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        vals = {"parcel_id": u.str_id(d["parcel_id"]), "area_sqm": u.int_in(d["area_sqm"], 1, 1000000000), "elevation_cm": u.int_in(d["elevation_cm"], -100000, 1000000), "slope_bps": u.int_in(d["slope_bps"], 0, 10000)}
        c = d["crs"]
        if any(v is None for v in vals.values()) or c not in ("EPSG:4326", "EPSG:3857", "EPSG:32633"):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(vals)
        out["crs"] = c
        out["volume_m3"] = u.div_he(vals["area_sqm"] * vals["elevation_cm"], 100)
        return out

    def fn_check_gis_design_coord(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("project_id", "layers", "extent_km2", "budget_cents", "phase")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        vals = {"project_id": u.str_id(d["project_id"]), "layers": u.int_in(d["layers"], 1, 100000), "extent_km2": u.int_in(d["extent_km2"], 1, 1000000000), "budget_cents": u.int_in(d["budget_cents"], 0, 1000000000000000)}
        ph = d["phase"]
        if any(v is None for v in vals.values()) or ph not in ("design", "build", "review"):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(vals)
        out["phase"] = ph
        out["cost_per_km2_cents"] = u.div_he(vals["budget_cents"], vals["extent_km2"])
        out["layer_cost_cents"] = u.div_he(vals["budget_cents"], vals["layers"])
        return out

    def fn_check_gis_collect_integrate(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("dataset_id", "records", "sources", "crs")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        vals = {"dataset_id": u.str_id(d["dataset_id"]), "records": u.int_in(d["records"], 0, 1000000000), "sources": u.int_in(d["sources"], 1, 1000000)}
        c = d["crs"]
        if any(v is None for v in vals.values()) or c not in ("EPSG:4326", "EPSG:3857", "EPSG:32633"):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(vals)
        out["crs"] = c
        out["records_per_source_bps"] = u.div_he(vals["records"] * 10000, vals["sources"])
        return out

    def fn_check_data_convert_report(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("job_id", "rows", "bytes_in", "format", "compression_bps")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        vals = {"job_id": u.str_id(d["job_id"]), "rows": u.int_in(d["rows"], 0, 1000000000), "bytes_in": u.int_in(d["bytes_in"], 1, 1000000000000000), "compression_bps": u.int_in(d["compression_bps"], 0, 10000)}
        fm = d["format"]
        if any(v is None for v in vals.values()) or fm not in ("csv", "json", "geojson"):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(vals)
        out["format"] = fm
        out["bytes_out"] = u.div_he(vals["bytes_in"] * (10000 - vals["compression_bps"]), 10000)
        out["rows_per_byte_bps"] = u.div_he(vals["rows"] * 10000, vals["bytes_in"])
        return out

    def fn_check_gis_software_routine(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("routine_id", "endpoints", "delay_ms", "requests", "tier")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        vals = {"routine_id": u.str_id(d["routine_id"]), "endpoints": u.int_in(d["endpoints"], 1, 1000000), "delay_ms": u.int_in(d["delay_ms"], 1, 1000000000), "requests": u.int_in(d["requests"], 0, 1000000000000)}
        tr = d["tier"]
        if any(v is None for v in vals.values()) or tr not in ("edge", "core", "batch"):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(vals)
        out["tier"] = tr
        out["throughput_bps"] = u.div_he(vals["requests"] * 10000, vals["endpoints"] * vals["delay_ms"])
        return out

    CHECK_FNS = {
        "onet-21722-perform-geospatial-data-building-modeling": fn_check_geo_build_model,
        "onet-21723-design-coordinate-development-integrated-geograph": fn_check_gis_design_coord,
        "onet-21727-collect-compile-integrate-geographic-gis": fn_check_gis_collect_integrate,
        "onet-21731-create-analyze-report-convert-transfer": fn_check_data_convert_report,
        "onet-21734-develop-specialized-computer-software-routines": fn_check_gis_software_routine,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_geo_visual(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("width_px", 100, 10000), ("height_px", 100, 10000), ("dpi", 50, 1200), ("layers", 1, 50))
        missing = [k for k, _, _ in spec if k not in d]
        if missing: return u.need(tid, missing)
        vals = {}
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        w, h, dpi = vals["width_px"], vals["height_px"], vals["dpi"]
        return {"task_id": tid, "status": "valid", "print_width_mm": u.div_he(254 * w, 10 * dpi), "print_height_mm": u.div_he(254 * h, 10 * dpi), "total_pixels": h * w}

    def fn_check_geo_3d4d(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("x_m", -1000000, 1000000), ("y_m", -1000000, 1000000), ("z_m", -10000, 10000), ("time_s", 0, 1000000))
        miss = []
        for k, _, _ in spec:
            if k not in d: miss.append(k)
        if miss: return u.need(tid, miss)
        vals = []
        for k, lo, hi in spec:
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        x, y, z, t = vals
        return {"task_id": tid, "status": "valid", "dist_sq_m2": z * z + y * y + x * x, "time_min": u.div_he(t, 60)}

    def fn_check_research_design(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        names = ("sample_size", "success_count", "conf_bps", "budget_cents")
        missing = [k for k in names if k not in d]
        if missing: return u.need(tid, missing)
        n = u.int_in(d["sample_size"], 1, 1000000)
        s = u.int_in(d["success_count"], 0, 1000000)
        c = u.int_in(d["conf_bps"], 0, 10000)
        b = u.int_in(d["budget_cents"], 0, 1000000000)
        if None in (n, s, c, b): return u.inv(tid, "bad_input")
        if not (0 <= s <= n): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "success_rate_bps": u.div_he(10000 * s, n), "cost_per_sample_cents": u.div_he(b, n), "margin_bps": u.div_he(10000 - c, 2)}

    def fn_check_stakeholder_risk(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("stakeholders", "impact", "likelihood", "mitigation_cost_cents")
        missing = []
        for k in req:
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        st = u.int_in(d["stakeholders"], 1, 100000)
        im = u.int_in(d["impact"], 0, 100)
        li = u.int_in(d["likelihood"], 0, 100)
        mc = u.int_in(d["mitigation_cost_cents"], 0, 1000000000)
        if st is None or im is None or li is None or mc is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "risk_exposure": u.div_he(li * im, 100), "cost_per_stakeholder_cents": u.div_he(mc, st)}

    def fn_check_data_policy(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("records", "retention_days", "review_days", "comp_bps")
        missing = []
        for k in req:
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        r = u.int_in(d["records"], 1, 10000000)
        rd = u.int_in(d["retention_days"], 1, 3650)
        vd = u.int_in(d["review_days"], 1, 365)
        cb = u.int_in(d["comp_bps"], 0, 10000)
        if r is None or rd is None or vd is None or cb is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "review_ratio_bps": u.div_he(10000 * vd, rd), "comp_score": u.div_he(cb * r, 10000)}

    CHECK_FNS = {
        "onet-21737-create-visual-representations-geospatial-data": fn_check_geo_visual,
        "onet-21740-apply-three-dimensional-four-dimensional": fn_check_geo_3d4d,
        "onet-21741-conduct-research-data-analysis-design": fn_check_research_design,
        "onet-21745-collect-stakeholder-data-evaluate-risk": fn_check_stakeholder_risk,
        "onet-21791-develop-policies-requirements-data-collection": fn_check_data_policy,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_benefits(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("base_cents", "rate_bps", "months", "cap_cents")
        absent = [n for n in names if n not in d]
        if absent:
            absent.sort()
            return u.need(tid, absent)
        for k in d:
            if k not in names:
                return u.inv(tid, "bad_input")
        b = u.int_in(d.get("base_cents"), 0, 1000000000)
        r = u.int_in(d.get("rate_bps"), 0, 10000)
        m = u.int_in(d.get("months"), 1, 120)
        c = u.int_in(d.get("cap_cents"), 0, 1000000000)
        if b is None or r is None or m is None or c is None:
            return u.inv(tid, "bad_input")
        calc = u.div_he(b * r * m, 10000)
        capped = calc > c
        out = c if capped else calc
        return {"task_id": tid, "status": "valid", "base_cents": b, "rate_bps": r, "months": m, "cap_cents": c, "total_cents": out, "capped": capped}

    def fn_check_program(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("cost_cents", "benefit_cents", "duration_months", "threshold_bps")
        absent = [n for n in names if n not in d]
        if absent:
            absent.sort()
            return u.need(tid, absent)
        for k in d:
            if k not in names:
                return u.inv(tid, "bad_input")
        c = u.int_in(d.get("cost_cents"), 1, 1000000000)
        b = u.int_in(d.get("benefit_cents"), 0, 1000000000)
        m = u.int_in(d.get("duration_months"), 1, 120)
        t = u.int_in(d.get("threshold_bps"), 0, 10000)
        if c is None or b is None or m is None or t is None:
            return u.inv(tid, "bad_input")
        diff = b - c
        r = u.div_he(b * 10000, c)
        ok = r >= t
        return {"task_id": tid, "status": "valid", "cost_cents": c, "benefit_cents": b, "duration_months": m, "threshold_bps": t, "net_cents": diff, "ratio_bps": r, "effective": ok}

    def fn_check_survey(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("responses", "compliant", "sample_size", "target_bps")
        absent = [n for n in names if n not in d]
        if absent:
            absent.sort()
            return u.need(tid, absent)
        for k in d:
            if k not in names:
                return u.inv(tid, "bad_input")
        a = u.int_in(d.get("responses"), 0, 100000)
        b = u.int_in(d.get("compliant"), 0, 100000)
        s = u.int_in(d.get("sample_size"), 1, 100000)
        t = u.int_in(d.get("target_bps"), 0, 10000)
        if a is None or b is None or s is None or t is None:
            return u.inv(tid, "bad_input")
        if b > a or a > s:
            return u.inv(tid, "bad_input")
        rate1 = u.div_he(a * 10000, s)
        rate2 = 0
        if a > 0:
            rate2 = u.div_he(b * 10000, a)
        met = rate2 >= t
        return {"task_id": tid, "status": "valid", "responses": a, "compliant": b, "sample_size": s, "target_bps": t, "response_rate_bps": rate1, "compliant_rate_bps": rate2, "meets_target": met}

    def fn_check_curricula(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("students", "passed", "hours", "target_bps")
        absent = [n for n in names if n not in d]
        if absent:
            absent.sort()
            return u.need(tid, absent)
        for k in d:
            if k not in names:
                return u.inv(tid, "bad_input")
        s = u.int_in(d.get("students"), 1, 100000)
        p = u.int_in(d.get("passed"), 0, 100000)
        h = u.int_in(d.get("hours"), 1, 10000)
        t = u.int_in(d.get("target_bps"), 0, 10000)
        if s is None or p is None or h is None or t is None:
            return u.inv(tid, "bad_input")
        if p > s:
            return u.inv(tid, "bad_input")
        rate = u.div_he(p * 10000, s)
        per = u.div_he(h * 1000, s)
        ok = rate >= t
        return {"task_id": tid, "status": "valid", "students": s, "passed": p, "hours": h, "target_bps": t, "pass_rate_bps": rate, "hours_per_student_milli": per, "effective": ok}

    def fn_check_safeguard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("files", "backup_cents", "retention_days", "risk_bps", "max_exposure_bps")
        absent = [n for n in names if n not in d]
        if absent:
            absent.sort()
            return u.need(tid, absent)
        for k in d:
            if k not in names:
                return u.inv(tid, "bad_input")
        f = u.int_in(d.get("files"), 1, 1000000)
        b = u.int_in(d.get("backup_cents"), 0, 1000000000)
        r = u.int_in(d.get("retention_days"), 1, 3650)
        k1 = u.int_in(d.get("risk_bps"), 0, 10000)
        k2 = u.int_in(d.get("max_exposure_bps"), 0, 10000)
        if f is None or b is None or r is None or k1 is None or k2 is None:
            return u.inv(tid, "bad_input")
        exp = u.div_he(f * b * k1, 10000)
        lim = u.div_he(f * b * k2, 10000)
        within = exp <= lim
        out = exp if within else lim
        return {"task_id": tid, "status": "valid", "files": f, "backup_cents": b, "retention_days": r, "risk_bps": k1, "max_exposure_bps": k2, "exposure_cents": exp, "cap_cents": lim, "within_limit": within}

    CHECK_FNS = {
        "onet-3272-design-evaluate-modify-benefits-policies": fn_check_benefits,
        "onet-5203-review-evaluate-new-current-programs": fn_check_program,
        "onet-5207-collect-analyze-survey-data-regulatory": fn_check_survey,
        "onet-5222-evaluate-curricula-teaching-methods-programs": fn_check_curricula,
        "onet-5314-develop-plans-safeguard-computer-files": fn_check_safeguard,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Identify and evaluate industry trends in database systems to serve as a source of information and advice": "onet-21655-identify-evaluate-industry-trends-database",
  "Review project requests describing database user needs to estimate time and cost required to accomplish project": "onet-21656-review-project-requests-describing-database",
  "Write and code logical and physical database descriptions": "onet-21660-write-code-logical-physical-database",
  "Create Web models or prototypes that include physical, interface, logical, or data models": "onet-21691-create-web-models-prototypes-include",
  "Produce data layers, maps, tables, or reports": "onet-21715-produce-data-layers-maps-tables",
  "Perform geospatial data building, modeling, or analysis": "onet-21722-perform-geospatial-data-building-modeling",
  "Design or coordinate the development of integrated Geographic Information Systems (GIS) spatial or non-spatial": "onet-21723-design-coordinate-development-integrated-geograph",
  "Collect, compile, or integrate Geographic Information Systems (GIS) data": "onet-21727-collect-compile-integrate-geographic-gis",
  "Create, analyze, report, convert, or transfer data, using specialized applications program software": "onet-21731-create-analyze-report-convert-transfer",
  "Develop specialized computer software routines, internet-based Geographic Information Systems (GIS) databases": "onet-21734-develop-specialized-computer-software-routines",
  "Create visual representations of geospatial data": "onet-21737-create-visual-representations-geospatial-data",
  "Apply three-dimensional (3D) or four-dimensional (4D) technologies to geospatial data to allow": "onet-21740-apply-three-dimensional-four-dimensional",
  "Conduct research, data analysis, systems design": "onet-21741-conduct-research-data-analysis-design",
  "Collect stakeholder data to evaluate risk and to develop mitigation strategies": "onet-21745-collect-stakeholder-data-evaluate-risk",
  "Develop policies or requirements for data collection, processing, or reporting": "onet-21791-develop-policies-requirements-data-collection",
  "Design, evaluate, and modify benefits policies to ensure that programs are current, competitive": "onet-3272-design-evaluate-modify-benefits-policies",
  "Review and evaluate new and current programs to determine their efficiency, effectiveness": "onet-5203-review-evaluate-new-current-programs",
  "Collect and analyze survey data, regulatory information": "onet-5207-collect-analyze-survey-data-regulatory",
  "Evaluate curricula, teaching methods, and programs to determine their effectiveness, efficiency, and use": "onet-5222-evaluate-curricula-teaching-methods-programs",
  "Develop plans to safeguard computer files against accidental or unauthorized modification, destruction": "onet-5314-develop-plans-safeguard-computer-files"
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
