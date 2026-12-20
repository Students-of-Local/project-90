#!/usr/bin/env python3
"""Deterministic renderer for onet-16286-design-forms-receiving-processing-tracking."""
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
  "onet-16286-design-forms-receiving-processing-tracking": "onet-16286-design-forms-receiving-processing-tracking",
  "onet-17706-develop-maintain-applications-process-biologicall": "onet-17706-develop-maintain-applications-process-biologicall",
  "onet-17707-enter-retrieve-structural-databases-protein": "onet-17707-enter-retrieve-structural-databases-protein",
  "onet-17709-analyze-manipulate-bioinformatics-data-software": "onet-17709-analyze-manipulate-bioinformatics-data-software",
  "onet-17711-create-data-management-error-checking": "onet-17711-create-data-management-error-checking",
  "onet-17712-design-implement-web-tools-querying": "onet-17712-design-implement-web-tools-querying",
  "onet-17713-develop-apply-data-mining-machine": "onet-17713-develop-apply-data-mining-machine",
  "onet-17714-document-database-changes-modifications-problems": "onet-17714-document-database-changes-modifications-problems",
  "onet-17720-write-computer-programs-scripts-used": "onet-17720-write-computer-programs-scripts-used",
  "onet-17721-conduct-quality-analyses-data-inputs": "onet-17721-conduct-quality-analyses-data-inputs",
  "onet-18088-design-develop-select-test-implement": "onet-18088-design-develop-select-test-implement",
  "onet-18093-develop-implement-evaluate-health-technology": "onet-18093-develop-implement-evaluate-health-technology",
  "onet-18094-analyze-interpret-patient-nursing-data": "onet-18094-analyze-interpret-patient-nursing-data",
  "onet-18101-identify-collect-record-analyze-data": "onet-18101-identify-collect-record-analyze-data",
  "onet-18979-monitor-analyze-network-performance-reports": "onet-18979-monitor-analyze-network-performance-reports",
  "onet-18989-analyze-network-data-network-usage": "onet-18989-analyze-network-data-network-usage",
  "onet-18994-evaluate-local-area-network-lan": "onet-18994-evaluate-local-area-network-lan",
  "onet-20192-report-results-statistical-analyses-peer": "onet-20192-report-results-statistical-analyses-peer",
  "onet-20193-develop-software-applications-programming-statist": "onet-20193-develop-software-applications-programming-statist",
  "onet-21100-whether-statistical-methods-user-needs": "onet-21100-whether-statistical-methods-user-needs"
}
REQ_FIELDS = {
  "onet-16286-design-forms-receiving-processing-tracking": [
    "form_id",
    "fields",
    "rows",
    "rate_bps"
  ],
  "onet-17706-develop-maintain-applications-process-biologicall": [
    "app_id",
    "records",
    "bytes",
    "rate_bps"
  ],
  "onet-17707-enter-retrieve-structural-databases-protein": [
    "db_id",
    "entries",
    "motifs",
    "rate_bps"
  ],
  "onet-17709-analyze-manipulate-bioinformatics-data-software": [
    "run_id",
    "samples",
    "reads",
    "rate_bps"
  ],
  "onet-17711-create-data-management-error-checking": [
    "proc_id",
    "checks",
    "errors",
    "rate_bps"
  ],
  "onet-17712-design-implement-web-tools-querying": [
    "tool_id",
    "query_count",
    "avg_ms",
    "cache_hit_bps"
  ],
  "onet-17713-develop-apply-data-mining-machine": [
    "model_id",
    "correct",
    "total",
    "train_rows",
    "test_rows"
  ],
  "onet-17714-document-database-changes-modifications-problems": [
    "change_id",
    "severity",
    "affected_rows",
    "downtime_sec",
    "resolved"
  ],
  "onet-17720-write-computer-programs-scripts-used": [
    "script_id",
    "lines",
    "runtime_ms",
    "queries",
    "errors"
  ],
  "onet-17721-conduct-quality-analyses-data-inputs": [
    "analysis_id",
    "input_rows",
    "invalid_rows",
    "predicted",
    "actual"
  ],
  "onet-18088-design-develop-select-test-implement": [
    "n_items",
    "n_tests",
    "n_passed",
    "budget_cents"
  ],
  "onet-18093-develop-implement-evaluate-health-technology": [
    "patients",
    "adoption_bps",
    "cost_cents"
  ],
  "onet-18094-analyze-interpret-patient-nursing-data": [
    "n_patients",
    "n_falls",
    "n_days"
  ],
  "onet-18101-identify-collect-record-analyze-data": [
    "records",
    "complete",
    "hours"
  ],
  "onet-18979-monitor-analyze-network-performance-reports": [
    "packets",
    "dropped",
    "latency_ms_sum",
    "n_samples"
  ],
  "onet-18989-analyze-network-data-network-usage": [
    "metric",
    "capacity_gb",
    "used_gb",
    "threshold_pct"
  ],
  "onet-18994-evaluate-local-area-network-lan": [
    "link_type",
    "latency_ms",
    "jitter_ms",
    "loss_permille",
    "samples"
  ],
  "onet-20192-report-results-statistical-analyses-peer": [
    "effect_permille",
    "se_permille",
    "n",
    "alpha_permille"
  ],
  "onet-20193-develop-software-applications-programming-statist": [
    "n_predictors",
    "n_obs",
    "cv_folds",
    "runtime_ms"
  ],
  "onet-21100-whether-statistical-methods-user-needs": [
    "n_groups",
    "n_obs",
    "outcome_binary",
    "paired"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16286-design-forms-receiving-processing-tracking": [
    "fields",
    "form_id",
    "rate_bps",
    "rows"
  ],
  "onet-17706-develop-maintain-applications-process-biologicall": [
    "app_id",
    "bytes",
    "rate_bps",
    "records"
  ],
  "onet-17707-enter-retrieve-structural-databases-protein": [
    "db_id",
    "entries",
    "motifs",
    "rate_bps"
  ],
  "onet-17709-analyze-manipulate-bioinformatics-data-software": [
    "rate_bps",
    "reads",
    "run_id",
    "samples"
  ],
  "onet-17711-create-data-management-error-checking": [
    "checks",
    "errors",
    "proc_id",
    "rate_bps"
  ],
  "onet-17712-design-implement-web-tools-querying": [
    "avg_ms",
    "cache_hit_bps",
    "query_count",
    "tool_id"
  ],
  "onet-17713-develop-apply-data-mining-machine": [
    "correct",
    "model_id",
    "test_rows",
    "total",
    "train_rows"
  ],
  "onet-17714-document-database-changes-modifications-problems": [
    "affected_rows",
    "change_id",
    "downtime_sec",
    "resolved",
    "severity"
  ],
  "onet-17720-write-computer-programs-scripts-used": [
    "errors",
    "lines",
    "queries",
    "runtime_ms",
    "script_id"
  ],
  "onet-17721-conduct-quality-analyses-data-inputs": [
    "actual",
    "analysis_id",
    "input_rows",
    "invalid_rows",
    "predicted"
  ],
  "onet-18088-design-develop-select-test-implement": [
    "budget_cents",
    "n_items",
    "n_passed",
    "n_tests"
  ],
  "onet-18093-develop-implement-evaluate-health-technology": [
    "adoption_bps",
    "cost_cents",
    "patients"
  ],
  "onet-18094-analyze-interpret-patient-nursing-data": [
    "n_days",
    "n_falls",
    "n_patients"
  ],
  "onet-18101-identify-collect-record-analyze-data": [
    "complete",
    "hours",
    "records"
  ],
  "onet-18979-monitor-analyze-network-performance-reports": [
    "dropped",
    "latency_ms_sum",
    "n_samples",
    "packets"
  ],
  "onet-18989-analyze-network-data-network-usage": [
    "capacity_gb",
    "metric",
    "threshold_pct",
    "used_gb"
  ],
  "onet-18994-evaluate-local-area-network-lan": [
    "jitter_ms",
    "latency_ms",
    "link_type",
    "loss_permille",
    "samples"
  ],
  "onet-20192-report-results-statistical-analyses-peer": [
    "alpha_permille",
    "effect_permille",
    "n",
    "se_permille"
  ],
  "onet-20193-develop-software-applications-programming-statist": [
    "cv_folds",
    "n_obs",
    "n_predictors",
    "runtime_ms"
  ],
  "onet-21100-whether-statistical-methods-user-needs": [
    "n_groups",
    "n_obs",
    "outcome_binary",
    "paired"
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
    def fn_render_forms(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        fid = u.str_id(d["form_id"]); fields = u.int_in(d["fields"], 1, 10000)
        rows = u.int_in(d["rows"], 0, 1000000); rate = u.int_in(d["rate_bps"], 0, 10000)
        if fid is None or fields is None or rows is None or rate is None: return u.inv(tid, "bad_input")
        total = fields * rows
        return {"task_id": tid, "status": "valid", "form_id": fid, "fields": fields, "rows": rows, "rate_bps": rate, "total": total, "fee": u.div_he(total * rate, 10000)}

    def fn_render_apps(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        aid = u.str_id(d["app_id"]); rec = u.int_in(d["records"], 0, 10000000)
        byt = u.int_in(d["bytes"], 0, 1000000000); rate = u.int_in(d["rate_bps"], 0, 10000)
        if aid is None or rec is None or byt is None or rate is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "app_id": aid, "records": rec, "bytes": byt, "rate_bps": rate, "cost": u.div_he(byt * rate, 10000)}

    def fn_render_struct(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        dbid = u.str_id(d["db_id"]); ent = u.int_in(d["entries"], 0, 10000000)
        mot = u.int_in(d["motifs"], 0, 1000000); rate = u.int_in(d["rate_bps"], 0, 10000)
        if dbid is None or ent is None or mot is None or rate is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "db_id": dbid, "entries": ent, "motifs": mot, "rate_bps": rate, "score": u.div_he((ent + mot) * rate, 10000)}

    def fn_render_bio(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        rid = u.str_id(d["run_id"]); smp = u.int_in(d["samples"], 1, 1000000)
        reads = u.int_in(d["reads"], 0, 1000000000); rate = u.int_in(d["rate_bps"], 0, 10000)
        if rid is None or smp is None or reads is None or rate is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "run_id": rid, "samples": smp, "reads": reads, "rate_bps": rate, "depth": u.div_he(reads, smp), "fee": u.div_he(reads * rate, 10000)}

    def fn_render_mgmt(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["proc_id"]); chk = u.int_in(d["checks"], 1, 1000000)
        errs = u.int_in(d["errors"], 0, 1000000); rate = u.int_in(d["rate_bps"], 0, 10000)
        if pid is None or chk is None or errs is None or rate is None: return u.inv(tid, "bad_input")
        if errs > chk: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "proc_id": pid, "checks": chk, "errors": errs, "rate_bps": rate, "penalty": u.div_he(errs * rate, 10000)}

    RENDER_FNS = {
        "onet-16286-design-forms-receiving-processing-tracking": fn_render_forms,
        "onet-17706-develop-maintain-applications-process-biologicall": fn_render_apps,
        "onet-17707-enter-retrieve-structural-databases-protein": fn_render_struct,
        "onet-17709-analyze-manipulate-bioinformatics-data-software": fn_render_bio,
        "onet-17711-create-data-management-error-checking": fn_render_mgmt,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_web(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("tool_id", "query_count", "avg_ms", "cache_hit_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        tool_id = u.str_id(d["tool_id"])
        qc = u.int_in(d["query_count"], 0, 10**9)
        avg = u.int_in(d["avg_ms"], 0, 10**6)
        bps = u.int_in(d["cache_hit_bps"], 0, 10000)
        if tool_id is None or qc is None or avg is None or bps is None: return u.inv(tid, "bad_input")
        total = qc * avg
        saved = u.div_he(total * bps, 10000)
        return {"task_id": tid, "status": "valid", "total_ms": total, "cache_saved_ms": saved, "effective_ms": total - saved}

    def fn_render_ml(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("model_id", "correct", "total", "train_rows", "test_rows")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        mid = u.str_id(d["model_id"])
        cor = u.int_in(d["correct"], 0, 10**9)
        tot = u.int_in(d["total"], 1, 10**9)
        tr = u.int_in(d["train_rows"], 0, 10**9)
        te = u.int_in(d["test_rows"], 0, 10**9)
        if mid is None or cor is None or tot is None or tr is None or te is None: return u.inv(tid, "bad_input")
        if cor > tot: return u.inv(tid, "bad_input")
        all_rows = tr + te
        if all_rows == 0: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "accuracy_bps": u.div_he(cor * 10000, tot), "train_ratio_bps": u.div_he(tr * 10000, all_rows), "total_rows": all_rows}

    def fn_render_docs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("change_id", "severity", "affected_rows", "downtime_sec", "resolved")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        cid = u.str_id(d["change_id"])
        sev = u.int_in(d["severity"], 1, 5)
        aff = u.int_in(d["affected_rows"], 0, 10**9)
        down = u.int_in(d["downtime_sec"], 0, 10**6)
        res = d["resolved"]
        if cid is None or sev is None or aff is None or down is None or not isinstance(res, bool): return u.inv(tid, "bad_input")
        risk = sev * 100 + min(aff, 10000) // 100 + min(down, 3600) // 60
        esc = 1 if (sev >= 4 or down >= 600) else 0
        return {"task_id": tid, "status": "valid", "risk_score": risk, "escalation_flag": esc}

    def fn_render_prog(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("script_id", "lines", "runtime_ms", "queries", "errors")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        sid = u.str_id(d["script_id"])
        lines = u.int_in(d["lines"], 1, 10**6)
        rt = u.int_in(d["runtime_ms"], 0, 10**6)
        q = u.int_in(d["queries"], 1, 10**6)
        err = u.int_in(d["errors"], 0, 10**6)
        if sid is None or lines is None or rt is None or q is None or err is None: return u.inv(tid, "bad_input")
        if err > q: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "error_rate_bps": u.div_he(err * 10000, q), "ms_per_query": u.div_he(rt, q)}

    def fn_render_qual(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("analysis_id", "input_rows", "invalid_rows", "predicted", "actual")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        aid = u.str_id(d["analysis_id"])
        inp = u.int_in(d["input_rows"], 1, 10**9)
        inv = u.int_in(d["invalid_rows"], 0, 10**9)
        pred = u.int_in(d["predicted"], 0, 10**9)
        act = u.int_in(d["actual"], 0, 10**9)
        if aid is None or inp is None or inv is None or pred is None or act is None: return u.inv(tid, "bad_input")
        if inv > inp: return u.inv(tid, "bad_input")
        ir = u.div_he(inv * 10000, inp)
        gap = pred - act if pred >= act else act - pred
        return {"task_id": tid, "status": "valid", "invalid_rate_bps": ir, "quality_score_bps": 10000 - ir, "prediction_gap": gap}

    RENDER_FNS = {
        "onet-17712-design-implement-web-tools-querying": fn_render_web,
        "onet-17713-develop-apply-data-mining-machine": fn_render_ml,
        "onet-17714-document-database-changes-modifications-problems": fn_render_docs,
        "onet-17720-write-computer-programs-scripts-used": fn_render_prog,
        "onet-17721-conduct-quality-analyses-data-inputs": fn_render_qual,
    }
    return RENDER_FNS


def _init_b2():
    T1 = "onet-18088-design-develop-select-test-implement"

    T2 = "onet-18093-develop-implement-evaluate-health-technology"

    T3 = "onet-18094-analyze-interpret-patient-nursing-data"

    T4 = "onet-18101-identify-collect-record-analyze-data"

    T5 = "onet-18979-monitor-analyze-network-performance-reports"

    def r1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        n_items = u.int_in(d["n_items"], 1, 10**9)
        if n_items is None: return u.inv(tid, "bad_input")
        n_tests = u.int_in(d["n_tests"], 1, 10**9)
        if n_tests is None: return u.inv(tid, "bad_input")
        n_passed = u.int_in(d["n_passed"], 0, n_tests)
        if n_passed is None: return u.inv(tid, "bad_input")
        budget_cents = u.int_in(d["budget_cents"], 0, 10**12)
        if budget_cents is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pass_bps": u.div_he(n_passed * 10000, n_tests), "cost_per_item_cents": u.div_he(budget_cents, n_items)}

    def r2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        patients = u.int_in(d["patients"], 1, 10**9)
        if patients is None: return u.inv(tid, "bad_input")
        adoption_bps = u.int_in(d["adoption_bps"], 0, 10000)
        if adoption_bps is None: return u.inv(tid, "bad_input")
        cost_cents = u.int_in(d["cost_cents"], 0, 10**12)
        if cost_cents is None: return u.inv(tid, "bad_input")
        adopted = u.div_he(patients * adoption_bps, 10000)
        cost_per_adopted = u.div_he(cost_cents, adopted) if adopted > 0 else 0
        return {"task_id": tid, "status": "valid", "adopted": adopted, "cost_per_adopted_cents": cost_per_adopted}

    def r3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        n_patients = u.int_in(d["n_patients"], 1, 10**9)
        if n_patients is None: return u.inv(tid, "bad_input")
        n_falls = u.int_in(d["n_falls"], 0, 10**9)
        if n_falls is None: return u.inv(tid, "bad_input")
        n_days = u.int_in(d["n_days"], 1, 10**6)
        if n_days is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "falls_per_1000_patient_days": u.div_he(n_falls * 1000, n_patients * n_days)}

    def r4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        records = u.int_in(d["records"], 1, 10**9)
        if records is None: return u.inv(tid, "bad_input")
        complete = u.int_in(d["complete"], 0, records)
        if complete is None: return u.inv(tid, "bad_input")
        hours = u.int_in(d["hours"], 1, 10**6)
        if hours is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "completion_bps": u.div_he(complete * 10000, records), "records_per_hour": u.div_he(records, hours)}

    def r5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        packets = u.int_in(d["packets"], 1, 10**9)
        if packets is None: return u.inv(tid, "bad_input")
        dropped = u.int_in(d["dropped"], 0, packets)
        if dropped is None: return u.inv(tid, "bad_input")
        latency_ms_sum = u.int_in(d["latency_ms_sum"], 0, 10**12)
        if latency_ms_sum is None: return u.inv(tid, "bad_input")
        n_samples = u.int_in(d["n_samples"], 1, 10**9)
        if n_samples is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "drop_bps": u.div_he(dropped * 10000, packets), "avg_latency_ms": u.div_he(latency_ms_sum, n_samples)}

    RENDER_FNS = {T1: r1, T2: r2, T3: r3, T4: r4, T5: r5}
    return RENDER_FNS


def _init_b3():
    def fn_render_t1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("metric", "capacity_gb", "used_gb", "threshold_pct")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        metric = u.str_id(d["metric"])
        if metric not in ("usage", "disk", "server"):
            return u.inv(tid, "bad_input")
        cap = u.int_in(d["capacity_gb"], 1, 10000000)
        used = u.int_in(d["used_gb"], 0, 10000000)
        thr = u.int_in(d["threshold_pct"], 1, 100)
        if cap is None or used is None or thr is None or used > cap:
            return u.inv(tid, "bad_input")
        pct = u.div_he(used * 100, cap)
        return {"task_id": tid, "status": "valid", "metric": metric, "utilization_pct": pct,
                "headroom_gb": cap - used, "alert": pct >= thr}

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("link_type", "latency_ms", "jitter_ms", "loss_permille", "samples")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        lt = u.str_id(d["link_type"])
        if lt not in ("lan", "wan"):
            return u.inv(tid, "bad_input")
        lat = u.int_in(d["latency_ms"], 0, 60000)
        jit = u.int_in(d["jitter_ms"], 0, 60000)
        loss = u.int_in(d["loss_permille"], 0, 1000)
        smp = u.int_in(d["samples"], 1, 100000)
        if lat is None or jit is None or loss is None or smp is None:
            return u.inv(tid, "bad_input")
        eff = lat + jit
        return {"task_id": tid, "status": "valid", "link_type": lt, "effective_latency_ms": eff,
                "loss_permille": loss, "meets_sla": eff <= 150 and loss <= 10}

    def fn_render_t3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("effect_permille", "se_permille", "n", "alpha_permille")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        eff = u.int_in(d["effect_permille"], -100000, 100000)
        se = u.int_in(d["se_permille"], 1, 100000)
        n = u.int_in(d["n"], 1, 10000000)
        al = u.int_in(d["alpha_permille"], 1, 1000)
        if eff is None or se is None or n is None or al is None:
            return u.inv(tid, "bad_input")
        t = u.div_he(eff * 1000, se)
        return {"task_id": tid, "status": "valid", "t_stat_permille": t,
                "significant": abs(t) >= 1960, "n": n}

    def fn_render_t4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("n_predictors", "n_obs", "cv_folds", "runtime_ms")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        p = u.int_in(d["n_predictors"], 1, 1000)
        n = u.int_in(d["n_obs"], 1, 10000000)
        f = u.int_in(d["cv_folds"], 2, 100)
        r = u.int_in(d["runtime_ms"], 0, 100000000)
        if p is None or n is None or f is None or r is None:
            return u.inv(tid, "bad_input")
        dof = n - p - 1
        if dof < 1:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "dof": dof,
                "runtime_per_obs_us": u.div_he(r * 1000, n), "cv_folds": f}

    def fn_render_t5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("n_groups", "n_obs", "outcome_binary", "paired")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        g = u.int_in(d["n_groups"], 1, 1000)
        n = u.int_in(d["n_obs"], 1, 10000000)
        ob = d["outcome_binary"]
        pr = d["paired"]
        if g is None or n is None or type(ob) is not bool or type(pr) is not bool:
            return u.inv(tid, "bad_input")
        method = "parametric" if (n >= 30 and g <= 10) else "nonparametric"
        return {"task_id": tid, "status": "valid", "method": method, "n_obs": n, "n_groups": g}

    RENDER_FNS = {
        "onet-18989-analyze-network-data-network-usage": fn_render_t1,
        "onet-18994-evaluate-local-area-network-lan": fn_render_t2,
        "onet-20192-report-results-statistical-analyses-peer": fn_render_t3,
        "onet-20193-develop-software-applications-programming-statist": fn_render_t4,
        "onet-21100-whether-statistical-methods-user-needs": fn_render_t5,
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
