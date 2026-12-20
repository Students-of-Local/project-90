#!/usr/bin/env python3
"""Deterministic renderer for onet-16129-create-supporting-documentation-metadata-diagrams."""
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

    def r1(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        req=REQ_FIELDS[tid]
        miss=[k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid,miss)
        if u.str_id(d["doc_id"],80) is None or u.str_id(d["title"],200) is None: return u.inv(tid,"bad_input")
        dc=u.int_in(d["diagram_count"],0,10000); pc=u.int_in(d["page_count"],1,100000)
        if dc is None or pc is None: return u.inv(tid,"bad_input")
        if u.parse_date(d["review_date"]) is None or u.str_id(d["owner"],80) is None: return u.inv(tid,"bad_input")
        return {"task_id":tid,"status":"valid","diagram_density_bps":u.div_he(dc*10000,pc)}

    def r2(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        req=REQ_FIELDS[tid]
        miss=[k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid,miss)
        if u.str_id(d["plan_id"],80) is None or u.str_id(d["suite"],80) is None: return u.inv(tid,"bad_input")
        uc=u.int_in(d["unit_cases"],0,1000000); ic=u.int_in(d["integration_cases"],0,1000000)
        if uc is None or ic is None: return u.inv(tid,"bad_input")
        if u.int_in(d["coverage_bps"],0,10000) is None or u.str_id(d["owner"],80) is None: return u.inv(tid,"bad_input")
        tot=uc+ic
        return {"task_id":tid,"status":"valid","total_cases":tot,"integration_share_bps":u.div_he(ic*10000,tot) if tot>0 else 0}

    def r3(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        req=REQ_FIELDS[tid]
        miss=[k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid,miss)
        if u.str_id(d["framework_id"],80) is None or u.str_id(d["name"],200) is None: return u.inv(tid,"bad_input")
        ec=u.int_in(d["entity_count"],1,1000000); ac=u.int_in(d["attribute_count"],0,10000000)
        if ec is None or ac is None: return u.inv(tid,"bad_input")
        if u.int_in(d["version"],1,100000) is None or u.str_id(d["owner"],80) is None: return u.inv(tid,"bad_input")
        return {"task_id":tid,"status":"valid","avg_attributes_per_entity_bps":u.div_he(ac*10000,ec)}

    def r4(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        req=REQ_FIELDS[tid]
        miss=[k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid,miss)
        if u.str_id(d["model_id"],80) is None or u.str_id(d["source_system"],80) is None: return u.inv(tid,"bad_input")
        er=u.int_in(d["extract_rows"],0,1000000000000); lr=u.int_in(d["load_rows"],0,1000000000000)
        if er is None or lr is None: return u.inv(tid,"bad_input")
        tr=u.int_in(d["transform_rules"],0,100000)
        if tr is None or u.str_id(d["owner"],80) is None: return u.inv(tid,"bad_input")
        a=u.div_he(lr*10000,er) if er>0 else 0
        b=u.div_he(tr*10000,er) if er>0 else 0
        return {"task_id":tid,"status":"valid","load_ratio_bps":a,"transform_density_bps":b}

    def r5(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        req=REQ_FIELDS[tid]
        miss=[k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid,miss)
        if u.str_id(d["system_id"],80) is None or u.str_id(d["name"],200) is None: return u.inv(tid,"bad_input")
        qc=u.int_in(d["query_count"],0,1000000000000); sg=u.int_in(d["storage_gb"],1,1000000000)
        if qc is None or sg is None: return u.inv(tid,"bad_input")
        bc=u.int_in(d["budget_cents"],0,1000000000000000)
        if bc is None or u.str_id(d["owner"],80) is None: return u.inv(tid,"bad_input")
        return {"task_id":tid,"status":"valid","cost_per_1000_queries_cents":u.div_he(bc*1000,qc) if qc>0 else 0,"queries_per_gb_bps":u.div_he(qc*10000,sg)}

    RENDER_FNS={T1:r1,T2:r2,T3:r3,T4:r4,T5:r5}
    return RENDER_FNS


def _init_b1():
    def fn_render_maint(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        tool = u.str_id(d["tool_id"]); ver = u.int_in(d["version"], 1, 100000)
        down = u.int_in(d["downtime_min"], 0, 1440); rec = u.int_in(d["records_updated"], 1, 1000000000)
        err = u.int_in(d["validation_errors"], 0, 1000000000)
        if None in (tool, ver, down, rec, err) or err > rec: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "uptime_bps": u.div_he((1440 - down) * 10000, 1440), "success_bps": u.div_he((rec - err) * 10000, rec)}

    def fn_render_create(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        did = u.str_id(d["design_id"]); tab = u.int_in(d["tables"], 1, 10000)
        fld = u.int_in(d["fields"], 1, 1000000); row = u.int_in(d["rows"], 1, 1000000000)
        kb = u.int_in(d["storage_kb"], 1, 1000000000)
        if None in (did, tab, fld, row, kb): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "avg_fields_bps": u.div_he(fld * 10000, tab), "storage_per_row_bytes": u.div_he(kb * 1024, row)}

    def fn_render_collect(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        sid = u.str_id(d["source_id"]); col = u.int_in(d["reports_collected"], 1, 1000000)
        acc = u.int_in(d["reports_accepted"], 0, 1000000); pub = u.int_in(d["public_records"], 0, 1000000000)
        fld = u.int_in(d["field_records"], 0, 1000000000)
        if None in (sid, col, acc, pub, fld) or acc > col or pub + fld == 0: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "acceptance_bps": u.div_he(acc * 10000, col), "field_share_bps": u.div_he(fld * 10000, pub + fld)}

    def fn_render_report(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        rid = u.str_id(d["report_id"]); rev = u.int_in(d["revenue_cents"], 1, 1000000000000)
        exp = u.int_in(d["expense_cents"], 0, 1000000000000); days = u.int_in(d["period_days"], 1, 3660)
        exe = u.int_in(d["executive_count"], 1, 10000)
        if None in (rid, rev, exp, days, exe): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "margin_bps": u.div_he((rev - exp) * 10000, rev), "per_day_cents": u.div_he(rev, days), "per_exec_cents": u.div_he(rev, exe)}

    def fn_render_scan(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        bid = u.str_id(d["batch_id"]); scn = u.int_in(d["pages_scanned"], 1, 1000000)
        ocr = u.int_in(d["pages_ocr"], 0, 1000000); rej = u.int_in(d["pages_rejected"], 0, 1000000)
        dpi = u.int_in(d["dpi"], 100, 1200)
        if None in (bid, scn, ocr, rej, dpi) or ocr > scn or rej > scn: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "ocr_bps": u.div_he(ocr * 10000, scn), "reject_bps": u.div_he(rej * 10000, scn)}

    RENDER_FNS = {
        "onet-16139-maintain-update-business-intelligence-tools": fn_render_maint,
        "onet-16144-create-business-intelligence-tools-design": fn_render_create,
        "onet-16146-collect-business-intelligence-data-available": fn_render_collect,
        "onet-16150-generate-standard-custom-reports-summarizing": fn_render_report,
        "onet-16227-implement-scanning-automated-data-entry": fn_render_scan,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_t1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("table_id","n_rows","n_cols","n_groups","total_records")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        a = u.str_id(d["table_id"]); b = u.int_in(d["n_rows"],1,10000); c = u.int_in(d["n_cols"],1,200)
        e = u.int_in(d["n_groups"],1,50); f = u.int_in(d["total_records"],0,10**9)
        if None in (a,b,c,e,f): return u.inv(tid, "bad_input")
        g = b*c; h = u.div_he(f,e); i = u.div_he(f*10000,g)
        return {"task_id":tid,"status":"valid","table_id":a,"cells":g,"per_group":h,"density_bps":i}

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("algo_id","n_samples","n_features","iterations","ops_per_iter")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        a = u.str_id(d["algo_id"]); b = u.int_in(d["n_samples"],1,10**7); c = u.int_in(d["n_features"],1,10000)
        e = u.int_in(d["iterations"],1,10000); f = u.int_in(d["ops_per_iter"],1,10**6)
        if None in (a,b,c,e,f): return u.inv(tid, "bad_input")
        g = b*c*e*f; h = u.div_he(g,b); i = u.div_he(g,c)
        return {"task_id":tid,"status":"valid","algo_id":a,"total_ops":g,"per_sample":h,"per_feature":i}

    def fn_render_t3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("db_id","n_tables","n_records","record_bytes","index_count")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        a = u.str_id(d["db_id"]); b = u.int_in(d["n_tables"],1,10000); c = u.int_in(d["n_records"],0,10**12)
        e = u.int_in(d["record_bytes"],1,100000); f = u.int_in(d["index_count"],0,1000)
        if None in (a,b,c,e,f): return u.inv(tid, "bad_input")
        g = c*e; h = u.div_he(g*f,10); i = g+h; j = u.div_he(i,4096)
        return {"task_id":tid,"status":"valid","db_id":a,"data_bytes":g,"index_bytes":h,"total_bytes":i,"pages":j}

    def fn_render_t4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("survey_id","n_invited","n_responded","n_completed","target_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        a = u.str_id(d["survey_id"]); b = u.int_in(d["n_invited"],1,10**9); c = u.int_in(d["n_responded"],0,10**9)
        e = u.int_in(d["n_completed"],0,10**9); f = u.int_in(d["target_bps"],0,10000)
        if None in (a,b,c,e,f): return u.inv(tid, "bad_input")
        if c > b or e > c: return u.inv(tid, "bad_input")
        g = u.div_he(c*10000,b); h = u.div_he(e*10000,b); i = g >= f
        return {"task_id":tid,"status":"valid","survey_id":a,"response_bps":g,"completion_bps":h,"meets_target":i}

    def fn_render_t5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("record_id","birth_date","death_date","n_records","n_deaths")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        if any(k not in req for k in d): return u.inv(tid, "bad_input")
        a = u.str_id(d["record_id"]); b = u.parse_date(d["birth_date"]); c = u.parse_date(d["death_date"])
        e = u.int_in(d["n_records"],1,10**9); f = u.int_in(d["n_deaths"],0,10**9)
        if None in (a,b,c,e,f): return u.inv(tid, "bad_input")
        if c < b or f > e: return u.inv(tid, "bad_input")
        g = (c-b).days; h = u.div_he(f*10000,e)
        return {"task_id":tid,"status":"valid","record_id":a,"age_days":g,"mortality_bps":h}

    RENDER_FNS = {
        "onet-16252-prepare-tables-graphs-present-clinical": fn_render_t1,
        "onet-16257-develop-implement-data-analysis-algorithms": fn_render_t2,
        "onet-16259-design-maintain-databases-biological-data": fn_render_t3,
        "onet-16260-collect-data-surveys-experimentation": fn_render_t4,
        "onet-16261-analyze-archival-data-birth-death": fn_render_t5,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_protocol(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        n = u.int_in(d.get("n"), 1, 1000000)
        k = u.int_in(d.get("k"), 1, 100)
        a = u.int_in(d.get("alpha_bps", 500), 1, 10000)
        if n is None or k is None or a is None or n < k: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "df": n - k, "alpha_adj_bps": u.div_he(a, k), "per_arm": u.div_he(n, k)}

    def fn_render_survey(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        n = u.int_in(d.get("n"), 1, 1000000)
        total = u.int_in(d.get("total"), -10**12, 10**12)
        if n is None or total is None: return u.inv(tid, "bad_input")
        if "total_sq" in d:
            tsq = u.int_in(d["total_sq"], 0, 10**18)
            if tsq is None: return u.inv(tid, "bad_input")
            vnum = n * tsq - total * total
            if vnum < 0: return u.inv(tid, "bad_input")
        else:
            vnum = 0
        return {"task_id": tid, "status": "valid", "mean_bps": u.div_he(total * 10000, n), "var_num": vnum}

    def fn_render_format(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        n = u.int_in(d.get("n"), 1, 1000000)
        w = u.int_in(d.get("width"), 1, 1000)
        p = u.int_in(d.get("pad", 0), 0, 100)
        if n is None or w is None or p is None: return u.inv(tid, "bad_input")
        chunks = (n + w - 1) // w
        last = n - (chunks - 1) * w
        return {"task_id": tid, "status": "valid", "chunks": chunks, "last_len": last, "padded_len": n + p}

    def fn_render_spec(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        n = u.int_in(d.get("n"), 1, 1000000)
        k = u.int_in(d.get("k"), 1, 1000)
        mb = u.int_in(d.get("min_batch", 1), 1, 1000)
        if n is None or k is None or mb is None: return u.inv(tid, "bad_input")
        bs = k if k >= mb else mb
        batches = (n + bs - 1) // bs
        last = n - (batches - 1) * bs
        return {"task_id": tid, "status": "valid", "batch_size": bs, "batches": batches, "last_batch": last}

    def fn_render_software(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        n = u.int_in(d.get("n"), 1, 1000000)
        k = u.int_in(d.get("k"), 1, 1000)
        b = u.int_in(d.get("budget_cents", 0), 0, 10**12)
        if n is None or k is None or b is None: return u.inv(tid, "bad_input")
        cost = n * k
        return {"task_id": tid, "status": "valid", "score_bps": u.div_he(n * 10000, k), "cost_cents": cost, "remaining_cents": b - cost}

    RENDER_FNS = {
        "onet-16262-review-clinical-medical-research-protocols": fn_render_protocol,
        "onet-16265-analyze-clinical-survey-data-statistical": fn_render_survey,
        "onet-16268-prepare-formatting-data-sets-requested": fn_render_format,
        "onet-16270-develop-technical-specifications-data-management": fn_render_spec,
        "onet-16271-develop-select-software-programs-various": fn_render_software,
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
