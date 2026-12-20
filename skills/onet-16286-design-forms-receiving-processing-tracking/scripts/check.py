#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16286-design-forms-receiving-processing-tracking."""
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
    def fn_check_forms(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = []
        for f in req:
            if f not in d or d[f] is None: miss.append(f)
        if miss: return u.need(tid, miss)
        v = {}
        v["form_id"] = u.str_id(d["form_id"])
        v["fields"] = u.int_in(d["fields"], 1, 10000)
        v["rows"] = u.int_in(d["rows"], 0, 1000000)
        v["rate_bps"] = u.int_in(d["rate_bps"], 0, 10000)
        for k in req:
            if v[k] is None: return u.inv(tid, "bad_input")
        total = v["fields"] * v["rows"]
        out = {"task_id": tid, "status": "valid"}
        out.update(v)
        out["total"] = total
        out["fee"] = u.div_he(total * v["rate_bps"], 10000)
        return out

    def fn_check_apps(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = []
        for f in req:
            if f not in d or d[f] is None: miss.append(f)
        if miss: return u.need(tid, miss)
        v = {}
        v["app_id"] = u.str_id(d["app_id"])
        v["records"] = u.int_in(d["records"], 0, 10000000)
        v["bytes"] = u.int_in(d["bytes"], 0, 1000000000)
        v["rate_bps"] = u.int_in(d["rate_bps"], 0, 10000)
        for k in req:
            if v[k] is None: return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(v)
        out["cost"] = u.div_he(v["bytes"] * v["rate_bps"], 10000)
        return out

    def fn_check_struct(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = []
        for f in req:
            if f not in d or d[f] is None: miss.append(f)
        if miss: return u.need(tid, miss)
        v = {}
        v["db_id"] = u.str_id(d["db_id"])
        v["entries"] = u.int_in(d["entries"], 0, 10000000)
        v["motifs"] = u.int_in(d["motifs"], 0, 1000000)
        v["rate_bps"] = u.int_in(d["rate_bps"], 0, 10000)
        for k in req:
            if v[k] is None: return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(v)
        out["score"] = u.div_he((v["entries"] + v["motifs"]) * v["rate_bps"], 10000)
        return out

    def fn_check_bio(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = []
        for f in req:
            if f not in d or d[f] is None: miss.append(f)
        if miss: return u.need(tid, miss)
        v = {}
        v["run_id"] = u.str_id(d["run_id"])
        v["samples"] = u.int_in(d["samples"], 1, 1000000)
        v["reads"] = u.int_in(d["reads"], 0, 1000000000)
        v["rate_bps"] = u.int_in(d["rate_bps"], 0, 10000)
        for k in req:
            if v[k] is None: return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(v)
        out["depth"] = u.div_he(v["reads"], v["samples"])
        out["fee"] = u.div_he(v["reads"] * v["rate_bps"], 10000)
        return out

    def fn_check_mgmt(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = []
        for f in req:
            if f not in d or d[f] is None: miss.append(f)
        if miss: return u.need(tid, miss)
        v = {}
        v["proc_id"] = u.str_id(d["proc_id"])
        v["checks"] = u.int_in(d["checks"], 1, 1000000)
        v["errors"] = u.int_in(d["errors"], 0, 1000000)
        v["rate_bps"] = u.int_in(d["rate_bps"], 0, 10000)
        for k in req:
            if v[k] is None: return u.inv(tid, "bad_input")
        if v["errors"] > v["checks"]: return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out.update(v)
        out["penalty"] = u.div_he(v["errors"] * v["rate_bps"], 10000)
        return out

    CHECK_FNS = {
        "onet-16286-design-forms-receiving-processing-tracking": fn_check_forms,
        "onet-17706-develop-maintain-applications-process-biologicall": fn_check_apps,
        "onet-17707-enter-retrieve-structural-databases-protein": fn_check_struct,
        "onet-17709-analyze-manipulate-bioinformatics-data-software": fn_check_bio,
        "onet-17711-create-data-management-error-checking": fn_check_mgmt,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_web(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = []
        for k in ("tool_id", "query_count", "avg_ms", "cache_hit_bps"):
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        vals = {}
        for k, fn, lo, hi in (("tool_id", u.str_id, None, None), ("query_count", u.int_in, 0, 10**9), ("avg_ms", u.int_in, 0, 10**6), ("cache_hit_bps", u.int_in, 0, 10000)):
            v = fn(d[k]) if k == "tool_id" else fn(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        total = vals["query_count"] * vals["avg_ms"]
        saved = u.div_he(total * vals["cache_hit_bps"], 10000)
        return {"task_id": tid, "status": "valid", "total_ms": total, "cache_saved_ms": saved, "effective_ms": total - saved}

    def fn_check_ml(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = []
        for k in ("model_id", "correct", "total", "train_rows", "test_rows"):
            if k not in d or d[k] is None: need.append(k)
        if need: return u.need(tid, need)
        mid = u.str_id(d["model_id"])
        if mid is None: return u.inv(tid, "bad_input")
        nums = {}
        for k, lo, hi in (("correct", 0, 10**9), ("total", 1, 10**9), ("train_rows", 0, 10**9), ("test_rows", 0, 10**9)):
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums[k] = v
        if nums["correct"] > nums["total"]: return u.inv(tid, "bad_input")
        denom = nums["train_rows"] + nums["test_rows"]
        if denom == 0: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "accuracy_bps": u.div_he(nums["correct"] * 10000, nums["total"]), "train_ratio_bps": u.div_he(nums["train_rows"] * 10000, denom), "total_rows": denom}

    def fn_check_docs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        for k in ("change_id", "severity", "affected_rows", "downtime_sec", "resolved"):
            if k not in d or d[k] is None: missing.append(k)
        if missing: return u.need(tid, missing)
        cid = u.str_id(d["change_id"])
        if cid is None: return u.inv(tid, "bad_input")
        sev = u.int_in(d["severity"], 1, 5)
        aff = u.int_in(d["affected_rows"], 0, 10**9)
        down = u.int_in(d["downtime_sec"], 0, 10**6)
        if sev is None or aff is None or down is None or not isinstance(d["resolved"], bool): return u.inv(tid, "bad_input")
        a = aff if aff < 10000 else 10000
        b = down if down < 3600 else 3600
        risk = sev * 100 + a // 100 + b // 60
        esc = 1 if sev >= 4 or down >= 600 else 0
        return {"task_id": tid, "status": "valid", "risk_score": risk, "escalation_flag": esc}

    def fn_check_prog(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = []
        for k in ("script_id", "lines", "runtime_ms", "queries", "errors"):
            if k not in d or d[k] is None: need.append(k)
        if need: return u.need(tid, need)
        sid = u.str_id(d["script_id"])
        if sid is None: return u.inv(tid, "bad_input")
        vals = {}
        for k, lo, hi in (("lines", 1, 10**6), ("runtime_ms", 0, 10**6), ("queries", 1, 10**6), ("errors", 0, 10**6)):
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[k] = v
        if vals["errors"] > vals["queries"]: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "error_rate_bps": u.div_he(vals["errors"] * 10000, vals["queries"]), "ms_per_query": u.div_he(vals["runtime_ms"], vals["queries"])}

    def fn_check_qual(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        for k in ("analysis_id", "input_rows", "invalid_rows", "predicted", "actual"):
            if k not in d or d[k] is None: missing.append(k)
        if missing: return u.need(tid, missing)
        aid = u.str_id(d["analysis_id"])
        if aid is None: return u.inv(tid, "bad_input")
        nums = {}
        for k, lo, hi in (("input_rows", 1, 10**9), ("invalid_rows", 0, 10**9), ("predicted", 0, 10**9), ("actual", 0, 10**9)):
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums[k] = v
        if nums["invalid_rows"] > nums["input_rows"]: return u.inv(tid, "bad_input")
        ir = u.div_he(nums["invalid_rows"] * 10000, nums["input_rows"])
        gap = nums["predicted"] - nums["actual"]
        if gap < 0: gap = -gap
        return {"task_id": tid, "status": "valid", "invalid_rate_bps": ir, "quality_score_bps": 10000 - ir, "prediction_gap": gap}

    CHECK_FNS = {
        "onet-17712-design-implement-web-tools-querying": fn_check_web,
        "onet-17713-develop-apply-data-mining-machine": fn_check_ml,
        "onet-17714-document-database-changes-modifications-problems": fn_check_docs,
        "onet-17720-write-computer-programs-scripts-used": fn_check_prog,
        "onet-17721-conduct-quality-analyses-data-inputs": fn_check_qual,
    }
    return CHECK_FNS


def _init_b2():
    T1 = "onet-18088-design-develop-select-test-implement"

    T2 = "onet-18093-develop-implement-evaluate-health-technology"

    T3 = "onet-18094-analyze-interpret-patient-nursing-data"

    T4 = "onet-18101-identify-collect-record-analyze-data"

    T5 = "onet-18979-monitor-analyze-network-performance-reports"

    def c1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for key in d.keys():
            if not isinstance(key, str) or key not in allowed: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        vals = {}
        for f, lo, hi in (("n_items", 1, 10**9), ("n_tests", 1, 10**9), ("budget_cents", 0, 10**12)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        n_passed = u.int_in(d["n_passed"], 0, vals["n_tests"])
        if n_passed is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pass_bps": u.div_he(n_passed * 10000, vals["n_tests"]), "cost_per_item_cents": u.div_he(vals["budget_cents"], vals["n_items"])}

    def c2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        p = u.int_in(d["patients"], 1, 10**9)
        a = u.int_in(d["adoption_bps"], 0, 10000)
        c = u.int_in(d["cost_cents"], 0, 10**12)
        if p is None or a is None or c is None: return u.inv(tid, "bad_input")
        ad = u.div_he(p * a, 10000)
        cpa = 0 if ad == 0 else u.div_he(c, ad)
        return {"task_id": tid, "status": "valid", "adopted": ad, "cost_per_adopted_cents": cpa}

    def c3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        vals = [u.int_in(d["n_patients"], 1, 10**9), u.int_in(d["n_falls"], 0, 10**9), u.int_in(d["n_days"], 1, 10**6)]
        if any(v is None for v in vals): return u.inv(tid, "bad_input")
        np, nf, nd = vals
        return {"task_id": tid, "status": "valid", "falls_per_1000_patient_days": u.div_he(nf * 1000, np * nd)}

    def c4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        rec = u.int_in(d["records"], 1, 10**9)
        if rec is None: return u.inv(tid, "bad_input")
        comp = u.int_in(d["complete"], 0, rec)
        if comp is None: return u.inv(tid, "bad_input")
        hrs = u.int_in(d["hours"], 1, 10**6)
        if hrs is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "completion_bps": u.div_he(comp * 10000, rec), "records_per_hour": u.div_he(rec, hrs)}

    def c5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str) or k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        pkt = u.int_in(d["packets"], 1, 10**9)
        if pkt is None: return u.inv(tid, "bad_input")
        drp = u.int_in(d["dropped"], 0, pkt)
        if drp is None: return u.inv(tid, "bad_input")
        lat = u.int_in(d["latency_ms_sum"], 0, 10**12)
        if lat is None: return u.inv(tid, "bad_input")
        ns = u.int_in(d["n_samples"], 1, 10**9)
        if ns is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "drop_bps": u.div_he(drp * 10000, pkt), "avg_latency_ms": u.div_he(lat, ns)}

    CHECK_FNS = {T1: c1, T2: c2, T3: c3, T4: c4, T5: c5}
    return CHECK_FNS


def _init_b3():
    def fn_check_t1(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("metric", "capacity_gb", "used_gb", "threshold_pct"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        m = d["metric"]
        if not isinstance(m, str) or m not in {"usage", "disk", "server"}:
            return u.inv(tid, "bad_input")
        c = u.int_in(d["capacity_gb"], 1, 10000000)
        g = u.int_in(d["used_gb"], 0, 10000000)
        t = u.int_in(d["threshold_pct"], 1, 100)
        if c is None or g is None or t is None or g > c:
            return u.inv(tid, "bad_input")
        p = u.div_he(g * 100, c)
        return {"task_id": tid, "status": "valid", "metric": m, "utilization_pct": p,
                "headroom_gb": c - g, "alert": p >= t}

    def fn_check_t2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        need = []
        for k in ("link_type", "latency_ms", "jitter_ms", "loss_permille", "samples"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        link = d["link_type"]
        if not isinstance(link, str) or link not in {"lan", "wan"}:
            return u.inv(tid, "bad_input")
        a = u.int_in(d["latency_ms"], 0, 60000)
        b = u.int_in(d["jitter_ms"], 0, 60000)
        c = u.int_in(d["loss_permille"], 0, 1000)
        e = u.int_in(d["samples"], 1, 100000)
        if a is None or b is None or c is None or e is None:
            return u.inv(tid, "bad_input")
        total = a + b
        return {"task_id": tid, "status": "valid", "link_type": link, "effective_latency_ms": total,
                "loss_permille": c, "meets_sla": total <= 150 and c <= 10}

    def fn_check_t3(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("effect_permille", "se_permille", "n", "alpha_permille"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        x = u.int_in(d["effect_permille"], -100000, 100000)
        y = u.int_in(d["se_permille"], 1, 100000)
        z = u.int_in(d["n"], 1, 10000000)
        w = u.int_in(d["alpha_permille"], 1, 1000)
        if x is None or y is None or z is None or w is None:
            return u.inv(tid, "bad_input")
        stat = u.div_he(x * 1000, y)
        return {"task_id": tid, "status": "valid", "t_stat_permille": stat,
                "significant": stat >= 1960 or stat <= -1960, "n": z}

    def fn_check_t4(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = []
        for k in ("n_predictors", "n_obs", "cv_folds", "runtime_ms"):
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        a = u.int_in(d["n_predictors"], 1, 1000)
        b = u.int_in(d["n_obs"], 1, 10000000)
        c = u.int_in(d["cv_folds"], 2, 100)
        e = u.int_in(d["runtime_ms"], 0, 100000000)
        if a is None or b is None or c is None or e is None:
            return u.inv(tid, "bad_input")
        if b - a - 1 < 1:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "dof": b - a - 1,
                "runtime_per_obs_us": u.div_he(e * 1000, b), "cv_folds": c}

    def fn_check_t5(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("n_groups", "n_obs", "outcome_binary", "paired"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        a = u.int_in(d["n_groups"], 1, 1000)
        b = u.int_in(d["n_obs"], 1, 10000000)
        c = d["outcome_binary"]
        e = d["paired"]
        if a is None or b is None or not isinstance(c, bool) or not isinstance(e, bool):
            return u.inv(tid, "bad_input")
        m = "parametric" if (b >= 30 and a <= 10) else "nonparametric"
        return {"task_id": tid, "status": "valid", "method": m, "n_obs": b, "n_groups": a}

    CHECK_FNS = {
        "onet-18989-analyze-network-data-network-usage": fn_check_t1,
        "onet-18994-evaluate-local-area-network-lan": fn_check_t2,
        "onet-20192-report-results-statistical-analyses-peer": fn_check_t3,
        "onet-20193-develop-software-applications-programming-statist": fn_check_t4,
        "onet-21100-whether-statistical-methods-user-needs": fn_check_t5,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Design forms for receiving, processing, or tracking data": "onet-16286-design-forms-receiving-processing-tracking",
  "Develop or maintain applications that process biologically based data into searchable databases": "onet-17706-develop-maintain-applications-process-biologicall",
  "Enter or retrieve information from structural databases, protein sequence motif databases, mutation databases": "onet-17707-enter-retrieve-structural-databases-protein",
  "Analyze or manipulate bioinformatics data using software packages, statistical applications": "onet-17709-analyze-manipulate-bioinformatics-data-software",
  "Create data management or error-checking procedures and user manuals": "onet-17711-create-data-management-error-checking",
  "Design or implement web-based tools for querying large-scale biological databases": "onet-17712-design-implement-web-tools-querying",
  "Develop or apply data mining and machine learning algorithms": "onet-17713-develop-apply-data-mining-machine",
  "Document all database changes, modifications, or problems": "onet-17714-document-database-changes-modifications-problems",
  "Write computer programs or scripts to be used in querying databases": "onet-17720-write-computer-programs-scripts-used",
  "Conduct quality analyses of data inputs and resulting analyses or predictions": "onet-17721-conduct-quality-analyses-data-inputs",
  "Design, develop, select, test, implement, and evaluate new or modified informatics solutions, data structures": "onet-18088-design-develop-select-test-implement",
  "Develop, implement, or evaluate health information technology applications, tools, processes": "onet-18093-develop-implement-evaluate-health-technology",
  "Analyze and interpret patient, nursing, or information systems data to improve nursing services": "onet-18094-analyze-interpret-patient-nursing-data",
  "Identify, collect, record, or analyze data relevant to the nursing care of patients": "onet-18101-identify-collect-record-analyze-data",
  "Monitor and analyze network performance and reports on data input or output to detect problems": "onet-18979-monitor-analyze-network-performance-reports",
  "Analyze network data to determine network usage, disk space availability, or server function": "onet-18989-analyze-network-data-network-usage",
  "Evaluate local area network (LAN) or wide area network (WAN) performance data": "onet-18994-evaluate-local-area-network-lan",
  "Report results of statistical analyses in peer-reviewed papers and technical manuals": "onet-20192-report-results-statistical-analyses-peer",
  "Develop software applications or programming for statistical modeling and graphic analysis": "onet-20193-develop-software-applications-programming-statist",
  "Determine whether statistical methods are appropriate, based on user needs or research questions of interest": "onet-21100-whether-statistical-methods-user-needs"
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
