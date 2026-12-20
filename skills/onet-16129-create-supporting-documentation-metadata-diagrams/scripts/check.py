#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16129-create-supporting-documentation-metadata-diagrams."""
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
  "onet-16129-create-supporting-documentation-metadata-diagrams": "onet-16129-create-supporting-documentation-metadata-diagrams",
  "onet-16130-create-plans-test-files-scripts": "onet-16130-create-plans-test-files-scripts",
  "onet-16131-create-implement-metadata-frameworks": "onet-16131-create-implement-metadata-frameworks",
  "onet-16132-develop-data-warehouse-process-models": "onet-16132-develop-data-warehouse-process-models",
  "onet-16133-design-implement-operate-comprehensive-data": "onet-16133-design-implement-operate-comprehensive-data",
  "onet-16139-maintain-update-business-intelligence-tools": "onet-16139-maintain-update-business-intelligence-tools",
  "onet-16144-create-business-intelligence-tools-design": "onet-16144-create-business-intelligence-tools-design",
  "onet-16146-collect-business-intelligence-data-available": "onet-16146-collect-business-intelligence-data-available",
  "onet-16150-generate-standard-custom-reports-summarizing": "onet-16150-generate-standard-custom-reports-summarizing",
  "onet-16227-implement-scanning-automated-data-entry": "onet-16227-implement-scanning-automated-data-entry",
  "onet-16252-prepare-tables-graphs-present-clinical": "onet-16252-prepare-tables-graphs-present-clinical",
  "onet-16257-develop-implement-data-analysis-algorithms": "onet-16257-develop-implement-data-analysis-algorithms",
  "onet-16259-design-maintain-databases-biological-data": "onet-16259-design-maintain-databases-biological-data",
  "onet-16260-collect-data-surveys-experimentation": "onet-16260-collect-data-surveys-experimentation",
  "onet-16261-analyze-archival-data-birth-death": "onet-16261-analyze-archival-data-birth-death",
  "onet-16262-review-clinical-medical-research-protocols": "onet-16262-review-clinical-medical-research-protocols",
  "onet-16265-analyze-clinical-survey-data-statistical": "onet-16265-analyze-clinical-survey-data-statistical",
  "onet-16268-prepare-formatting-data-sets-requested": "onet-16268-prepare-formatting-data-sets-requested",
  "onet-16270-develop-technical-specifications-data-management": "onet-16270-develop-technical-specifications-data-management",
  "onet-16271-develop-select-software-programs-various": "onet-16271-develop-select-software-programs-various"
}
REQ_FIELDS = {
  "onet-16129-create-supporting-documentation-metadata-diagrams": [
    "doc_id",
    "title",
    "diagram_count",
    "page_count",
    "review_date",
    "owner"
  ],
  "onet-16130-create-plans-test-files-scripts": [
    "plan_id",
    "suite",
    "unit_cases",
    "integration_cases",
    "coverage_bps",
    "owner"
  ],
  "onet-16131-create-implement-metadata-frameworks": [
    "framework_id",
    "name",
    "entity_count",
    "attribute_count",
    "version",
    "owner"
  ],
  "onet-16132-develop-data-warehouse-process-models": [
    "model_id",
    "source_system",
    "extract_rows",
    "load_rows",
    "transform_rules",
    "owner"
  ],
  "onet-16133-design-implement-operate-comprehensive-data": [
    "system_id",
    "name",
    "query_count",
    "storage_gb",
    "budget_cents",
    "owner"
  ],
  "onet-16139-maintain-update-business-intelligence-tools": [
    "tool_id",
    "version",
    "downtime_min",
    "records_updated",
    "validation_errors"
  ],
  "onet-16144-create-business-intelligence-tools-design": [
    "design_id",
    "tables",
    "fields",
    "rows",
    "storage_kb"
  ],
  "onet-16146-collect-business-intelligence-data-available": [
    "source_id",
    "reports_collected",
    "reports_accepted",
    "public_records",
    "field_records"
  ],
  "onet-16150-generate-standard-custom-reports-summarizing": [
    "report_id",
    "revenue_cents",
    "expense_cents",
    "period_days",
    "executive_count"
  ],
  "onet-16227-implement-scanning-automated-data-entry": [
    "batch_id",
    "pages_scanned",
    "pages_ocr",
    "pages_rejected",
    "dpi"
  ],
  "onet-16252-prepare-tables-graphs-present-clinical": [
    "table_id",
    "n_rows",
    "n_cols",
    "n_groups",
    "total_records"
  ],
  "onet-16257-develop-implement-data-analysis-algorithms": [
    "algo_id",
    "n_samples",
    "n_features",
    "iterations",
    "ops_per_iter"
  ],
  "onet-16259-design-maintain-databases-biological-data": [
    "db_id",
    "n_tables",
    "n_records",
    "record_bytes",
    "index_count"
  ],
  "onet-16260-collect-data-surveys-experimentation": [
    "survey_id",
    "n_invited",
    "n_responded",
    "n_completed",
    "target_bps"
  ],
  "onet-16261-analyze-archival-data-birth-death": [
    "record_id",
    "birth_date",
    "death_date",
    "n_records",
    "n_deaths"
  ],
  "onet-16262-review-clinical-medical-research-protocols": [
    "n",
    "k"
  ],
  "onet-16265-analyze-clinical-survey-data-statistical": [
    "n",
    "total"
  ],
  "onet-16268-prepare-formatting-data-sets-requested": [
    "n",
    "width"
  ],
  "onet-16270-develop-technical-specifications-data-management": [
    "n",
    "k"
  ],
  "onet-16271-develop-select-software-programs-various": [
    "n",
    "k"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16129-create-supporting-documentation-metadata-diagrams": [
    "diagram_count",
    "doc_id",
    "owner",
    "page_count",
    "review_date",
    "title"
  ],
  "onet-16130-create-plans-test-files-scripts": [
    "coverage_bps",
    "integration_cases",
    "owner",
    "plan_id",
    "suite",
    "unit_cases"
  ],
  "onet-16131-create-implement-metadata-frameworks": [
    "attribute_count",
    "entity_count",
    "framework_id",
    "name",
    "owner",
    "version"
  ],
  "onet-16132-develop-data-warehouse-process-models": [
    "extract_rows",
    "load_rows",
    "model_id",
    "owner",
    "source_system",
    "transform_rules"
  ],
  "onet-16133-design-implement-operate-comprehensive-data": [
    "budget_cents",
    "name",
    "owner",
    "query_count",
    "storage_gb",
    "system_id"
  ],
  "onet-16139-maintain-update-business-intelligence-tools": [
    "downtime_min",
    "records_updated",
    "tool_id",
    "validation_errors",
    "version"
  ],
  "onet-16144-create-business-intelligence-tools-design": [
    "design_id",
    "fields",
    "rows",
    "storage_kb",
    "tables"
  ],
  "onet-16146-collect-business-intelligence-data-available": [
    "field_records",
    "public_records",
    "reports_accepted",
    "reports_collected",
    "source_id"
  ],
  "onet-16150-generate-standard-custom-reports-summarizing": [
    "executive_count",
    "expense_cents",
    "period_days",
    "report_id",
    "revenue_cents"
  ],
  "onet-16227-implement-scanning-automated-data-entry": [
    "batch_id",
    "dpi",
    "pages_ocr",
    "pages_rejected",
    "pages_scanned"
  ],
  "onet-16252-prepare-tables-graphs-present-clinical": [
    "n_cols",
    "n_groups",
    "n_rows",
    "table_id",
    "total_records"
  ],
  "onet-16257-develop-implement-data-analysis-algorithms": [
    "algo_id",
    "iterations",
    "n_features",
    "n_samples",
    "ops_per_iter"
  ],
  "onet-16259-design-maintain-databases-biological-data": [
    "db_id",
    "index_count",
    "n_records",
    "n_tables",
    "record_bytes"
  ],
  "onet-16260-collect-data-surveys-experimentation": [
    "n_completed",
    "n_invited",
    "n_responded",
    "survey_id",
    "target_bps"
  ],
  "onet-16261-analyze-archival-data-birth-death": [
    "birth_date",
    "death_date",
    "n_deaths",
    "n_records",
    "record_id"
  ],
  "onet-16262-review-clinical-medical-research-protocols": [
    "alpha_bps",
    "k",
    "n"
  ],
  "onet-16265-analyze-clinical-survey-data-statistical": [
    "n",
    "total",
    "total_sq"
  ],
  "onet-16268-prepare-formatting-data-sets-requested": [
    "n",
    "pad",
    "width"
  ],
  "onet-16270-develop-technical-specifications-data-management": [
    "k",
    "min_batch",
    "n"
  ],
  "onet-16271-develop-select-software-programs-various": [
    "budget_cents",
    "k",
    "n"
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
    T1="onet-16129-create-supporting-documentation-metadata-diagrams"

    T2="onet-16130-create-plans-test-files-scripts"

    T3="onet-16131-create-implement-metadata-frameworks"

    T4="onet-16132-develop-data-warehouse-process-models"

    T5="onet-16133-design-implement-operate-comprehensive-data"

    def c1(tid,d,u):
        if type(d) is not dict: return u.inv(tid,"bad_input")
        keys=("doc_id","title","diagram_count","page_count","review_date","owner")
        absent=[]
        for k in keys:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid,absent)
        vals=[u.str_id(d["doc_id"],80),u.str_id(d["title"],200),u.int_in(d["diagram_count"],0,10000),u.int_in(d["page_count"],1,100000),u.parse_date(d["review_date"]),u.str_id(d["owner"],80)]
        if any(v is None for v in vals): return u.inv(tid,"bad_input")
        return {"task_id":tid,"status":"valid","diagram_density_bps":u.div_he(vals[2]*10000,vals[3])}

    def c2(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        need=[]
        for k in ("plan_id","suite","unit_cases","integration_cases","coverage_bps","owner"):
            if d.get(k) is None: need.append(k)
        if need: return u.need(tid,need)
        p=u.str_id(d["plan_id"],80); s=u.str_id(d["suite"],80)
        a=u.int_in(d["unit_cases"],0,1000000); b=u.int_in(d["integration_cases"],0,1000000)
        c=u.int_in(d["coverage_bps"],0,10000); o=u.str_id(d["owner"],80)
        if None in (p,s,a,b,c,o): return u.inv(tid,"bad_input")
        t=a+b
        return {"task_id":tid,"status":"valid","total_cases":t,"integration_share_bps":u.div_he(b*10000,t) if t>0 else 0}

    def c3(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        req=("framework_id","name","entity_count","attribute_count","version","owner")
        miss=[k for k in req if d.get(k) is None]
        if miss: return u.need(tid,miss)
        f=u.str_id(d["framework_id"],80); n=u.str_id(d["name"],200)
        e=u.int_in(d["entity_count"],1,1000000); a=u.int_in(d["attribute_count"],0,10000000)
        v=u.int_in(d["version"],1,100000); o=u.str_id(d["owner"],80)
        if f is None or n is None or e is None or a is None or v is None or o is None: return u.inv(tid,"bad_input")
        return {"task_id":tid,"status":"valid","avg_attributes_per_entity_bps":u.div_he(a*10000,e)}

    def c4(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        req=("model_id","source_system","extract_rows","load_rows","transform_rules","owner")
        miss=[k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid,miss)
        m=u.str_id(d["model_id"],80); s=u.str_id(d["source_system"],80)
        e=u.int_in(d["extract_rows"],0,1000000000000); l=u.int_in(d["load_rows"],0,1000000000000)
        t=u.int_in(d["transform_rules"],0,100000); o=u.str_id(d["owner"],80)
        if m is None or s is None or e is None or l is None or t is None or o is None: return u.inv(tid,"bad_input")
        a=u.div_he(l*10000,e) if e>0 else 0
        b=u.div_he(t*10000,e) if e>0 else 0
        return {"task_id":tid,"status":"valid","load_ratio_bps":a,"transform_density_bps":b}

    def c5(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        req=("system_id","name","query_count","storage_gb","budget_cents","owner")
        miss=[k for k in req if d.get(k) is None]
        if miss: return u.need(tid,miss)
        s=u.str_id(d["system_id"],80); n=u.str_id(d["name"],200)
        q=u.int_in(d["query_count"],0,1000000000000); g=u.int_in(d["storage_gb"],1,1000000000)
        b=u.int_in(d["budget_cents"],0,1000000000000000); o=u.str_id(d["owner"],80)
        if s is None or n is None or q is None or g is None or b is None or o is None: return u.inv(tid,"bad_input")
        a=u.div_he(b*1000,q) if q>0 else 0
        c=u.div_he(q*10000,g)
        return {"task_id":tid,"status":"valid","cost_per_1000_queries_cents":a,"queries_per_gb_bps":c}

    CHECK_FNS={T1:c1,T2:c2,T3:c3,T4:c4,T5:c5}
    return CHECK_FNS


def _init_b1():
    def fn_check_maint(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        for f in reversed(REQ_FIELDS[tid]):
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        if u.str_id(d["tool_id"]) is None: return u.inv(tid, "bad_input")
        vals = {}
        for f, lo, hi in (("version", 1, 100000), ("downtime_min", 0, 1440), ("records_updated", 1, 1000000000), ("validation_errors", 0, 1000000000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        if vals["validation_errors"] > vals["records_updated"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "uptime_bps": u.div_he((1440 - vals["downtime_min"]) * 10000, 1440), "success_bps": u.div_he((vals["records_updated"] - vals["validation_errors"]) * 10000, vals["records_updated"])}

    def fn_check_create(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: miss.append(f)
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        if u.str_id(d["design_id"]) is None: return u.inv(tid, "bad_input")
        tab = u.int_in(d["tables"], 1, 10000); fld = u.int_in(d["fields"], 1, 1000000)
        row = u.int_in(d["rows"], 1, 1000000000); kb = u.int_in(d["storage_kb"], 1, 1000000000)
        if tab is None or fld is None or row is None or kb is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "avg_fields_bps": u.div_he(fld * 10000, tab), "storage_per_row_bytes": u.div_he(kb * 1024, row)}

    def fn_check_collect(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        for f in reversed(REQ_FIELDS[tid]):
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        if u.str_id(d["source_id"]) is None: return u.inv(tid, "bad_input")
        col = u.int_in(d["reports_collected"], 1, 1000000); acc = u.int_in(d["reports_accepted"], 0, 1000000)
        pub = u.int_in(d["public_records"], 0, 1000000000); fld = u.int_in(d["field_records"], 0, 1000000000)
        if col is None or acc is None or pub is None or fld is None: return u.inv(tid, "bad_input")
        if acc > col or pub + fld == 0: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "acceptance_bps": u.div_he(acc * 10000, col), "field_share_bps": u.div_he(fld * 10000, pub + fld)}

    def fn_check_report(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: miss.append(f)
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        if u.str_id(d["report_id"]) is None: return u.inv(tid, "bad_input")
        rev = u.int_in(d["revenue_cents"], 1, 1000000000000); exp = u.int_in(d["expense_cents"], 0, 1000000000000)
        days = u.int_in(d["period_days"], 1, 3660); exe = u.int_in(d["executive_count"], 1, 10000)
        if rev is None or exp is None or days is None or exe is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "margin_bps": u.div_he((rev - exp) * 10000, rev), "per_day_cents": u.div_he(rev, days), "per_exec_cents": u.div_he(rev, exe)}

    def fn_check_scan(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        for f in reversed(REQ_FIELDS[tid]):
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        if u.str_id(d["batch_id"]) is None: return u.inv(tid, "bad_input")
        scn = u.int_in(d["pages_scanned"], 1, 1000000); ocr = u.int_in(d["pages_ocr"], 0, 1000000)
        rej = u.int_in(d["pages_rejected"], 0, 1000000); dpi = u.int_in(d["dpi"], 100, 1200)
        if scn is None or ocr is None or rej is None or dpi is None: return u.inv(tid, "bad_input")
        if ocr > scn or rej > scn: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "ocr_bps": u.div_he(ocr * 10000, scn), "reject_bps": u.div_he(rej * 10000, scn)}

    CHECK_FNS = {
        "onet-16139-maintain-update-business-intelligence-tools": fn_check_maint,
        "onet-16144-create-business-intelligence-tools-design": fn_check_create,
        "onet-16146-collect-business-intelligence-data-available": fn_check_collect,
        "onet-16150-generate-standard-custom-reports-summarizing": fn_check_report,
        "onet-16227-implement-scanning-automated-data-entry": fn_check_scan,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_t1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("table_id","s",0,0),("n_rows","i",1,10000),("n_cols","i",1,200),("n_groups","i",1,50),("total_records","i",0,10**9))
        absent = [n for n,_,_,_ in spec if n not in d]
        if absent: return u.need(tid, absent)
        allowed = set(n for n,_,_,_ in spec)
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for n, kind, lo, hi in spec:
            v[n] = u.str_id(d[n]) if kind == "s" else u.int_in(d[n], lo, hi)
            if v[n] is None: return u.inv(tid, "bad_input")
        g = v["n_rows"] * v["n_cols"]
        h = u.div_he(v["total_records"], v["n_groups"])
        i = u.div_he(v["total_records"] * 10000, g)
        return {"task_id":tid,"status":"valid","table_id":v["table_id"],"cells":g,"per_group":h,"density_bps":i}

    def fn_check_t2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("algo_id","s",0,0),("n_samples","i",1,10**7),("n_features","i",1,10000),("iterations","i",1,10000),("ops_per_iter","i",1,10**6))
        absent = [n for n,_,_,_ in spec if n not in d]
        if absent: return u.need(tid, absent)
        allowed = set(n for n,_,_,_ in spec)
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for n, kind, lo, hi in spec:
            v[n] = u.str_id(d[n]) if kind == "s" else u.int_in(d[n], lo, hi)
            if v[n] is None: return u.inv(tid, "bad_input")
        g = v["n_samples"] * v["n_features"] * v["iterations"] * v["ops_per_iter"]
        h = u.div_he(g, v["n_samples"])
        i = u.div_he(g, v["n_features"])
        return {"task_id":tid,"status":"valid","algo_id":v["algo_id"],"total_ops":g,"per_sample":h,"per_feature":i}

    def fn_check_t3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("db_id","s",0,0),("n_tables","i",1,10000),("n_records","i",0,10**12),("record_bytes","i",1,100000),("index_count","i",0,1000))
        absent = [n for n,_,_,_ in spec if n not in d]
        if absent: return u.need(tid, absent)
        allowed = set(n for n,_,_,_ in spec)
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for n, kind, lo, hi in spec:
            v[n] = u.str_id(d[n]) if kind == "s" else u.int_in(d[n], lo, hi)
            if v[n] is None: return u.inv(tid, "bad_input")
        g = v["n_records"] * v["record_bytes"]
        h = u.div_he(g * v["index_count"], 10)
        i = g + h
        j = u.div_he(i, 4096)
        return {"task_id":tid,"status":"valid","db_id":v["db_id"],"data_bytes":g,"index_bytes":h,"total_bytes":i,"pages":j}

    def fn_check_t4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("survey_id","s",0,0),("n_invited","i",1,10**9),("n_responded","i",0,10**9),("n_completed","i",0,10**9),("target_bps","i",0,10000))
        absent = [n for n,_,_,_ in spec if n not in d]
        if absent: return u.need(tid, absent)
        allowed = set(n for n,_,_,_ in spec)
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for n, kind, lo, hi in spec:
            v[n] = u.str_id(d[n]) if kind == "s" else u.int_in(d[n], lo, hi)
            if v[n] is None: return u.inv(tid, "bad_input")
        if v["n_responded"] > v["n_invited"] or v["n_completed"] > v["n_responded"]: return u.inv(tid, "bad_input")
        g = u.div_he(v["n_responded"] * 10000, v["n_invited"])
        h = u.div_he(v["n_completed"] * 10000, v["n_invited"])
        i = g >= v["target_bps"]
        return {"task_id":tid,"status":"valid","survey_id":v["survey_id"],"response_bps":g,"completion_bps":h,"meets_target":i}

    def fn_check_t5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        spec = (("record_id","s",0,0),("birth_date","d",0,0),("death_date","d",0,0),("n_records","i",1,10**9),("n_deaths","i",0,10**9))
        absent = [n for n,_,_,_ in spec if n not in d]
        if absent: return u.need(tid, absent)
        allowed = set(n for n,_,_,_ in spec)
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for n, kind, lo, hi in spec:
            if kind == "s": v[n] = u.str_id(d[n])
            elif kind == "d": v[n] = u.parse_date(d[n])
            else: v[n] = u.int_in(d[n], lo, hi)
            if v[n] is None: return u.inv(tid, "bad_input")
        if v["death_date"] < v["birth_date"] or v["n_deaths"] > v["n_records"]: return u.inv(tid, "bad_input")
        g = (v["death_date"] - v["birth_date"]).days
        h = u.div_he(v["n_deaths"] * 10000, v["n_records"])
        return {"task_id":tid,"status":"valid","record_id":v["record_id"],"age_days":g,"mortality_bps":h}

    CHECK_FNS = {
        "onet-16252-prepare-tables-graphs-present-clinical": fn_check_t1,
        "onet-16257-develop-implement-data-analysis-algorithms": fn_check_t2,
        "onet-16259-design-maintain-databases-biological-data": fn_check_t3,
        "onet-16260-collect-data-surveys-experimentation": fn_check_t4,
        "onet-16261-analyze-archival-data-birth-death": fn_check_t5,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_protocol(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d:
            if key not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        vals = {}
        for f, lo, hi in (("n", 1, 1000000), ("k", 1, 100), ("alpha_bps", 1, 10000)):
            if f in d:
                v = u.int_in(d[f], lo, hi)
                if v is None: return u.inv(tid, "bad_input")
                vals[f] = v
            elif f == "alpha_bps":
                vals[f] = 500
        if vals["n"] < vals["k"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "df": vals["n"] - vals["k"], "alpha_adj_bps": u.div_he(vals["alpha_bps"], vals["k"]), "per_arm": u.div_he(vals["n"], vals["k"])}

    def fn_check_survey(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = tuple(f for f in REQ_FIELDS[tid] if f not in d)
        if miss: return u.need(tid, list(miss))
        n = u.int_in(d["n"], 1, 1000000)
        total = u.int_in(d["total"], -10**12, 10**12)
        if n is None or total is None: return u.inv(tid, "bad_input")
        if "total_sq" in d:
            tsq = u.int_in(d["total_sq"], 0, 10**18)
            if tsq is None: return u.inv(tid, "bad_input")
            vnum = n * tsq - total * total
            if vnum < 0: return u.inv(tid, "bad_input")
        else:
            vnum = 0
        return {"task_id": tid, "status": "valid", "mean_bps": u.div_he(total * 10000, n), "var_num": vnum}

    def fn_check_format(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d.keys()) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        for f in REQ_FIELDS[tid]:
            if f not in d:
                return u.need(tid, [x for x in REQ_FIELDS[tid] if x not in d])
        n = u.int_in(d["n"], 1, 1000000)
        w = u.int_in(d["width"], 1, 1000)
        p = u.int_in(d.get("pad", 0), 0, 100)
        if n is None or w is None or p is None: return u.inv(tid, "bad_input")
        q, r = divmod(n, w)
        chunks = q + (1 if r else 0)
        last = r if r else w
        return {"task_id": tid, "status": "valid", "chunks": chunks, "last_len": last, "padded_len": n + p}

    def fn_check_spec(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        n = u.int_in(d["n"], 1, 1000000)
        k = u.int_in(d["k"], 1, 1000)
        mb = u.int_in(d.get("min_batch", 1), 1, 1000)
        if n is None or k is None or mb is None: return u.inv(tid, "bad_input")
        bs = max(k, mb)
        batches = (n + bs - 1) // bs
        last = n % bs
        if last == 0: last = bs
        return {"task_id": tid, "status": "valid", "batch_size": bs, "batches": batches, "last_batch": last}

    def fn_check_software(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for key in d:
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        if any(f not in d for f in req):
            return u.need(tid, [f for f in req if f not in d])
        n = u.int_in(d["n"], 1, 1000000)
        k = u.int_in(d["k"], 1, 1000)
        b = u.int_in(d.get("budget_cents", 0), 0, 10**12)
        if n is None or k is None or b is None: return u.inv(tid, "bad_input")
        cost = n * k
        return {"task_id": tid, "status": "valid", "score_bps": u.div_he(n * 10000, k), "cost_cents": cost, "remaining_cents": b - cost}

    CHECK_FNS = {
        "onet-16262-review-clinical-medical-research-protocols": fn_check_protocol,
        "onet-16265-analyze-clinical-survey-data-statistical": fn_check_survey,
        "onet-16268-prepare-formatting-data-sets-requested": fn_check_format,
        "onet-16270-develop-technical-specifications-data-management": fn_check_spec,
        "onet-16271-develop-select-software-programs-various": fn_check_software,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Create supporting documentation": "onet-16129-create-supporting-documentation-metadata-diagrams",
  "Create plans, test files, and scripts for data warehouse testing, ranging from unit to integration testing": "onet-16130-create-plans-test-files-scripts",
  "Create or implement metadata processes and frameworks": "onet-16131-create-implement-metadata-frameworks",
  "Develop data warehouse process models, including sourcing, loading, transformation, and extraction": "onet-16132-develop-data-warehouse-process-models",
  "Design, implement, or operate comprehensive data warehouse systems to balance optimization of data access": "onet-16133-design-implement-operate-comprehensive-data",
  "Maintain or update business intelligence tools, databases, dashboards, systems, or methods": "onet-16139-maintain-update-business-intelligence-tools",
  "Create business intelligence tools or systems, including design of related databases, spreadsheets, or outputs": "onet-16144-create-business-intelligence-tools-design",
  "Collect business intelligence data from available industry reports, public information, field reports": "onet-16146-collect-business-intelligence-data-available",
  "Generate standard or custom reports summarizing business, financial, or economic data for review by executives": "onet-16150-generate-standard-custom-reports-summarizing",
  "Implement scanning or other automated data entry procedures, using imaging devices and document imaging software": "onet-16227-implement-scanning-automated-data-entry",
  "Prepare tables and graphs to present clinical data or results": "onet-16252-prepare-tables-graphs-present-clinical",
  "Develop or implement data analysis algorithms": "onet-16257-develop-implement-data-analysis-algorithms",
  "Design or maintain databases of biological data": "onet-16259-design-maintain-databases-biological-data",
  "Collect data through surveys or experimentation": "onet-16260-collect-data-surveys-experimentation",
  "Analyze archival data, such as birth, death, and disease records": "onet-16261-analyze-archival-data-birth-death",
  "Review clinical or other medical research protocols and recommend appropriate statistical analyses": "onet-16262-review-clinical-medical-research-protocols",
  "Analyze clinical or survey data": "onet-16265-analyze-clinical-survey-data-statistical",
  "Prepare appropriate formatting to data sets as requested": "onet-16268-prepare-formatting-data-sets-requested",
  "Develop technical specifications for data management programming and communicate needs": "onet-16270-develop-technical-specifications-data-management",
  "Develop or select specific software programs for various research scenarios": "onet-16271-develop-select-software-programs-various"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
