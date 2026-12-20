#!/usr/bin/env python3
"""Deterministic renderer for onet-1270-write-update-maintain-computer-programs."""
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
  "onet-1270-write-update-maintain-computer-programs": "onet-1270-write-update-maintain-computer-programs",
  "onet-1287-maintain-records-daily-data-communication": "onet-1287-maintain-records-daily-data-communication",
  "onet-1300-test-programs-databases-correct-errors": "onet-1300-test-programs-databases-correct-errors",
  "onet-1305-specify-users-user-access-levels": "onet-1305-specify-users-user-access-levels",
  "onet-1306-develop-data-models-describing-data": "onet-1306-develop-data-models-describing-data",
  "onet-1309-review-database-management-manuals-make": "onet-1309-review-database-management-manuals-make",
  "onet-1311-select-enter-codes-monitor-database": "onet-1311-select-enter-codes-monitor-database",
  "onet-1314-review-workflow-charts-developed-programmer": "onet-1314-review-workflow-charts-developed-programmer",
  "onet-1317-perform-data-backups-disaster-recovery": "onet-1317-perform-data-backups-disaster-recovery",
  "onet-14640-develop-testing-programs-address-areas": "onet-14640-develop-testing-programs-address-areas",
  "onet-16117-review-designs-codes-test-plans": "onet-16117-review-designs-codes-test-plans",
  "onet-16119-prepare-functional-technical-documentation-data": "onet-16119-prepare-functional-technical-documentation-data",
  "onet-16120-write-new-programs-modify-existing": "onet-16120-write-new-programs-modify-existing",
  "onet-16121-verify-structure-accuracy-quality-warehouse": "onet-16121-verify-structure-accuracy-quality-warehouse",
  "onet-16122-select-methods-techniques-criteria-data": "onet-16122-select-methods-techniques-criteria-data",
  "onet-16123-perform-analysis-data-analysis-programming": "onet-16123-perform-analysis-data-analysis-programming",
  "onet-16124-map-data-source-data-warehouses": "onet-16124-map-data-source-data-warehouses",
  "onet-16126-develop-implement-data-extraction-administration": "onet-16126-develop-implement-data-extraction-administration",
  "onet-16127-develop-maintain-standards-organization-structure": "onet-16127-develop-maintain-standards-organization-structure",
  "onet-16128-design-implement-warehouse-database-structures": "onet-16128-design-implement-warehouse-database-structures"
}
REQ_FIELDS = {
  "onet-1270-write-update-maintain-computer-programs": [
    "program_id",
    "lines_changed",
    "review_hours",
    "test_hours",
    "rate_cents"
  ],
  "onet-1287-maintain-records-daily-data-communication": [
    "record_date",
    "transactions",
    "problems",
    "remedial_actions",
    "downtime_minutes"
  ],
  "onet-1300-test-programs-databases-correct-errors": [
    "test_cases",
    "passed_cases",
    "errors_found",
    "fix_hours",
    "rate_cents"
  ],
  "onet-1305-specify-users-user-access-levels": [
    "user_id",
    "segment_id",
    "access_level",
    "requested_segments",
    "approved_segments"
  ],
  "onet-1306-develop-data-models-describing-data": [
    "model_id",
    "entities",
    "attributes",
    "relationships",
    "review_hours",
    "rate_cents"
  ],
  "onet-1309-review-database-management-manuals-make": [
    "manual_id",
    "change_count",
    "risk_level",
    "approved"
  ],
  "onet-1311-select-enter-codes-monitor-database": [
    "code",
    "db_size_mb",
    "monitor_interval_sec",
    "production"
  ],
  "onet-1314-review-workflow-charts-developed-programmer": [
    "chart_id",
    "step_count",
    "reviewer",
    "approved"
  ],
  "onet-1317-perform-data-backups-disaster-recovery": [
    "backup_id",
    "data_gb",
    "retention_days",
    "offsite"
  ],
  "onet-14640-develop-testing-programs-address-areas": [
    "program_id",
    "test_cases",
    "regression",
    "impact_area"
  ],
  "onet-16117-review-designs-codes-test-plans": [
    "artifact_type",
    "lines_reviewed",
    "defects_found",
    "review_minutes"
  ],
  "onet-16119-prepare-functional-technical-documentation-data": [
    "doc_type",
    "pages",
    "tables_documented",
    "review_hours"
  ],
  "onet-16120-write-new-programs-modify-existing": [
    "change_type",
    "lines_added",
    "lines_removed",
    "dev_hours"
  ],
  "onet-16121-verify-structure-accuracy-quality-warehouse": [
    "check_type",
    "rows_checked",
    "rows_failed",
    "check_minutes"
  ],
  "onet-16122-select-methods-techniques-criteria-data": [
    "method_type",
    "sample_size",
    "population_size",
    "conf_bps"
  ],
  "onet-16123-perform-analysis-data-analysis-programming": [
    "scripts",
    "loc",
    "defects",
    "hours"
  ],
  "onet-16124-map-data-source-data-warehouses": [
    "source_rows",
    "mapped_rows",
    "target_rows",
    "warehouse"
  ],
  "onet-16126-develop-implement-data-extraction-administration": [
    "records",
    "extracted",
    "failed",
    "batches"
  ],
  "onet-16127-develop-maintain-standards-organization-structure": [
    "checks",
    "passed",
    "version",
    "reviewed"
  ],
  "onet-16128-design-implement-warehouse-database-structures": [
    "tables",
    "columns",
    "indexes",
    "partitions"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-1270-write-update-maintain-computer-programs": [
    "lines_changed",
    "program_id",
    "rate_cents",
    "review_hours",
    "test_hours"
  ],
  "onet-1287-maintain-records-daily-data-communication": [
    "downtime_minutes",
    "problems",
    "record_date",
    "remedial_actions",
    "transactions"
  ],
  "onet-1300-test-programs-databases-correct-errors": [
    "errors_found",
    "fix_hours",
    "passed_cases",
    "rate_cents",
    "test_cases"
  ],
  "onet-1305-specify-users-user-access-levels": [
    "access_level",
    "approved_segments",
    "requested_segments",
    "segment_id",
    "user_id"
  ],
  "onet-1306-develop-data-models-describing-data": [
    "attributes",
    "entities",
    "model_id",
    "rate_cents",
    "relationships",
    "review_hours"
  ],
  "onet-1309-review-database-management-manuals-make": [
    "approved",
    "change_count",
    "manual_id",
    "risk_level"
  ],
  "onet-1311-select-enter-codes-monitor-database": [
    "code",
    "db_size_mb",
    "monitor_interval_sec",
    "production"
  ],
  "onet-1314-review-workflow-charts-developed-programmer": [
    "approved",
    "chart_id",
    "reviewer",
    "step_count"
  ],
  "onet-1317-perform-data-backups-disaster-recovery": [
    "backup_id",
    "data_gb",
    "offsite",
    "retention_days"
  ],
  "onet-14640-develop-testing-programs-address-areas": [
    "impact_area",
    "program_id",
    "regression",
    "test_cases"
  ],
  "onet-16117-review-designs-codes-test-plans": [
    "artifact_type",
    "defects_found",
    "lines_reviewed",
    "review_minutes"
  ],
  "onet-16119-prepare-functional-technical-documentation-data": [
    "doc_type",
    "pages",
    "review_hours",
    "tables_documented"
  ],
  "onet-16120-write-new-programs-modify-existing": [
    "change_type",
    "dev_hours",
    "lines_added",
    "lines_removed"
  ],
  "onet-16121-verify-structure-accuracy-quality-warehouse": [
    "check_minutes",
    "check_type",
    "rows_checked",
    "rows_failed"
  ],
  "onet-16122-select-methods-techniques-criteria-data": [
    "conf_bps",
    "method_type",
    "population_size",
    "sample_size"
  ],
  "onet-16123-perform-analysis-data-analysis-programming": [
    "defects",
    "hours",
    "loc",
    "scripts"
  ],
  "onet-16124-map-data-source-data-warehouses": [
    "mapped_rows",
    "source_rows",
    "target_rows",
    "warehouse"
  ],
  "onet-16126-develop-implement-data-extraction-administration": [
    "batches",
    "extracted",
    "failed",
    "records"
  ],
  "onet-16127-develop-maintain-standards-organization-structure": [
    "checks",
    "passed",
    "reviewed",
    "version"
  ],
  "onet-16128-design-implement-warehouse-database-structures": [
    "columns",
    "indexes",
    "partitions",
    "tables"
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
    T1 = "onet-1270-write-update-maintain-computer-programs"

    T2 = "onet-1287-maintain-records-daily-data-communication"

    T3 = "onet-1300-test-programs-databases-correct-errors"

    T4 = "onet-1305-specify-users-user-access-levels"

    T5 = "onet-1306-develop-data-models-describing-data"

    def fn_render_1270(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("program_id", "lines_changed", "review_hours", "test_hours", "rate_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["program_id"])
        lc = u.int_in(d["lines_changed"], 0, 1000000)
        rh = u.int_in(d["review_hours"], 0, 10000)
        th = u.int_in(d["test_hours"], 0, 10000)
        rc = u.int_in(d["rate_cents"], 0, 1000000)
        if pid is None or lc is None or rh is None or th is None or rc is None:
            return u.inv(tid, "bad_input")
        total = rh + th
        bps = 0 if total == 0 else u.div_he(lc * 10000, total)
        return {"task_id": tid, "status": "valid", "total_hours": total,
                "cost_cents": total * rc, "lines_per_hour_bps": bps}

    def fn_render_1287(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("record_date", "transactions", "problems", "remedial_actions", "downtime_minutes")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        dt = u.parse_date(d["record_date"])
        tr = u.int_in(d["transactions"], 0, 100000)
        pr = u.int_in(d["problems"], 0, 100000)
        ra = u.int_in(d["remedial_actions"], 0, 100000)
        dm = u.int_in(d["downtime_minutes"], 0, 1440)
        if dt is None or tr is None or pr is None or ra is None or dm is None:
            return u.inv(tid, "bad_input")
        prate = 0 if tr == 0 else u.div_he(pr * 10000, tr)
        rrate = 0 if pr == 0 else u.div_he(ra * 10000, pr)
        return {"task_id": tid, "status": "valid", "problem_rate_bps": prate,
                "remediation_rate_bps": rrate, "total_events": tr + pr + ra}

    def fn_render_1300(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("test_cases", "passed_cases", "errors_found", "fix_hours", "rate_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tc = u.int_in(d["test_cases"], 0, 1000000)
        pc = u.int_in(d["passed_cases"], 0, 1000000)
        ef = u.int_in(d["errors_found"], 0, 1000000)
        fh = u.int_in(d["fix_hours"], 0, 10000)
        rc = u.int_in(d["rate_cents"], 0, 1000000)
        if tc is None or pc is None or ef is None or fh is None or rc is None:
            return u.inv(tid, "bad_input")
        if pc > tc:
            return u.inv(tid, "bad_input")
        pass_bps = 0 if tc == 0 else u.div_he(pc * 10000, tc)
        err_bps = 0 if tc == 0 else u.div_he(ef * 10000, tc)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": pass_bps,
                "errors_per_test_bps": err_bps, "fix_cost_cents": fh * rc}

    def fn_render_1305(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("user_id", "segment_id", "access_level", "requested_segments", "approved_segments")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        uid = u.str_id(d["user_id"])
        sid = u.str_id(d["segment_id"])
        lvl = u.int_in(d["access_level"], 1, 5)
        reqs = u.int_in(d["requested_segments"], 0, 1000)
        appr = u.int_in(d["approved_segments"], 0, 1000)
        if uid is None or sid is None or lvl is None or reqs is None or appr is None:
            return u.inv(tid, "bad_input")
        if appr > reqs:
            return u.inv(tid, "bad_input")
        rate = 0 if reqs == 0 else u.div_he(appr * 10000, reqs)
        return {"task_id": tid, "status": "valid", "approval_rate_bps": rate,
                "access_weight": lvl * 100, "risk_units": lvl * appr}

    def fn_render_1306(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("model_id", "entities", "attributes", "relationships", "review_hours", "rate_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        mid = u.str_id(d["model_id"])
        ent = u.int_in(d["entities"], 0, 100000)
        att = u.int_in(d["attributes"], 0, 1000000)
        rel = u.int_in(d["relationships"], 0, 1000000)
        rh = u.int_in(d["review_hours"], 0, 10000)
        rc = u.int_in(d["rate_cents"], 0, 1000000)
        if mid is None or ent is None or att is None or rel is None or rh is None or rc is None:
            return u.inv(tid, "bad_input")
        if ent == 0 and att > 0:
            return u.inv(tid, "bad_input")
        att_bps = 0 if ent == 0 else u.div_he(att * 10000, ent)
        rel_bps = 0 if ent == 0 else u.div_he(rel * 10000, ent)
        return {"task_id": tid, "status": "valid", "attributes_per_entity_bps": att_bps,
                "relationships_per_entity_bps": rel_bps, "review_cost_cents": rh * rc}

    RENDER_FNS = {T1: fn_render_1270, T2: fn_render_1287, T3: fn_render_1300,
                  T4: fn_render_1305, T5: fn_render_1306}
    return RENDER_FNS


def _init_b1():
    T1 = "onet-1309-review-database-management-manuals-make"

    T2 = "onet-1311-select-enter-codes-monitor-database"

    T3 = "onet-1314-review-workflow-charts-developed-programmer"

    T4 = "onet-1317-perform-data-backups-disaster-recovery"

    T5 = "onet-14640-develop-testing-programs-address-areas"

    def r1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("manual_id", "change_count", "risk_level", "approved")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        mid = u.str_id(d.get("manual_id"), 40); cc = u.int_in(d.get("change_count"), 1, 500)
        rl = d.get("risk_level"); ap = d.get("approved")
        if mid is None or cc is None or type(rl) is not str or rl not in ("low", "medium", "high") or type(ap) is not bool: return u.inv(tid, "bad_input")
        w = {"low": 1, "medium": 2, "high": 3}[rl]
        return {"task_id": tid, "status": "valid", "manual_id": mid, "change_count": cc, "risk_level": rl, "approved": ap, "review_bucket": u.div_he(cc * w, 10)}

    def r2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("code", "db_size_mb", "monitor_interval_sec", "production")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        code = u.str_id(d.get("code"), 20); size = u.int_in(d.get("db_size_mb"), 1, 100000)
        interval = u.int_in(d.get("monitor_interval_sec"), 1, 3600); prod = d.get("production")
        if code is None or size is None or interval is None or type(prod) is not bool: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "code": code, "db_size_mb": size, "monitor_interval_sec": interval, "production": prod, "checks_per_day": u.div_he(86400, interval)}

    def r3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("chart_id", "step_count", "reviewer", "approved")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        cid = u.str_id(d.get("chart_id"), 30); steps = u.int_in(d.get("step_count"), 1, 200)
        rev = u.str_id(d.get("reviewer"), 40); ap = d.get("approved")
        if cid is None or steps is None or rev is None or type(ap) is not bool: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "chart_id": cid, "step_count": steps, "reviewer": rev, "approved": ap, "review_minutes": u.div_he(steps * 3, 2)}

    def r4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("backup_id", "data_gb", "retention_days", "offsite")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        bid = u.str_id(d.get("backup_id"), 30); gb = u.int_in(d.get("data_gb"), 1, 100000)
        days = u.int_in(d.get("retention_days"), 1, 3650); off = d.get("offsite")
        if bid is None or gb is None or days is None or type(off) is not bool: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "backup_id": bid, "data_gb": gb, "retention_days": days, "offsite": off, "storage_cost_cents": u.div_he(gb * days * 3, 10)}

    def r5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = ("program_id", "test_cases", "regression", "impact_area")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d.get("program_id"), 30); tc = u.int_in(d.get("test_cases"), 1, 10000)
        reg = d.get("regression"); area = d.get("impact_area")
        if pid is None or tc is None or type(reg) is not bool or type(area) is not str or area not in ("database", "software", "scenario"): return u.inv(tid, "bad_input")
        w = {"database": 3, "software": 2, "scenario": 1}[area]
        return {"task_id": tid, "status": "valid", "program_id": pid, "test_cases": tc, "regression": reg, "impact_area": area, "estimated_hours": u.div_he(tc * w, 100)}

    RENDER_FNS = {T1: r1, T2: r2, T3: r3, T4: r4, T5: r5}
    return RENDER_FNS


def _init_b2():
    def fn_render_review(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        at = u.str_id(d.get("artifact_type"), 40)
        if at is None or at not in {"design", "code", "test_plan", "doc"}: return u.inv(tid, "bad_input")
        lr = u.int_in(d.get("lines_reviewed"), 1, 100000)
        df = u.int_in(d.get("defects_found"), 0, 10000)
        rm = u.int_in(d.get("review_minutes"), 1, 10000)
        if lr is None or df is None or rm is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "defect_rate_bps": u.div_he(df * 10000, lr), "lines_per_hour": u.div_he(lr * 60, rm)}

    def fn_render_doc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        dt = u.str_id(d.get("doc_type"), 40)
        if dt is None or dt not in {"technical", "data_dictionary", "mapping", "func_spec"}: return u.inv(tid, "bad_input")
        pg = u.int_in(d.get("pages"), 1, 5000)
        td = u.int_in(d.get("tables_documented"), 0, 10000)
        rh = u.int_in(d.get("review_hours"), 1, 10000)
        if pg is None or td is None or rh is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pages_per_hour": u.div_he(pg, rh), "tables_per_page_bps": u.div_he(td * 10000, pg)}

    def fn_render_prog(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        ct = u.str_id(d.get("change_type"), 40)
        if ct is None or ct not in {"new", "modify", "refactor", "bugfix"}: return u.inv(tid, "bad_input")
        la = u.int_in(d.get("lines_added"), 0, 100000)
        lr = u.int_in(d.get("lines_removed"), 0, 100000)
        dh = u.int_in(d.get("dev_hours"), 1, 10000)
        if la is None or lr is None or dh is None: return u.inv(tid, "bad_input")
        tot = la + lr
        return {"task_id": tid, "status": "valid", "net_lines": la - lr, "lines_per_hour": u.div_he(tot, dh), "churn_bps": u.div_he(lr * 10000, tot) if tot > 0 else 0}

    def fn_render_verify(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        ct = u.str_id(d.get("check_type"), 40)
        if ct is None or ct not in {"structure", "accuracy", "quality", "completeness"}: return u.inv(tid, "bad_input")
        rc = u.int_in(d.get("rows_checked"), 1, 10000000)
        rf = u.int_in(d.get("rows_failed"), 0, 10000000)
        cm = u.int_in(d.get("check_minutes"), 1, 100000)
        if rc is None or rf is None or cm is None or rf > rc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pass_rate_bps": u.div_he((rc - rf) * 10000, rc), "rows_per_minute": u.div_he(rc, cm)}

    def fn_render_select(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        mt = u.str_id(d.get("method_type"), 40)
        if mt is None or mt not in {"sampling", "profiling", "validation", "audit"}: return u.inv(tid, "bad_input")
        ss = u.int_in(d.get("sample_size"), 1, 1000000)
        ps = u.int_in(d.get("population_size"), 1, 100000000)
        cb = u.int_in(d.get("conf_bps"), 1, 10000)
        if ss is None or ps is None or cb is None or ss > ps: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "sampling_fraction_bps": u.div_he(ss * 10000, ps), "margin_bps": u.div_he(10000 - cb, 2)}

    RENDER_FNS = {
        "onet-16117-review-designs-codes-test-plans": fn_render_review,
        "onet-16119-prepare-functional-technical-documentation-data": fn_render_doc,
        "onet-16120-write-new-programs-modify-existing": fn_render_prog,
        "onet-16121-verify-structure-accuracy-quality-warehouse": fn_render_verify,
        "onet-16122-select-methods-techniques-criteria-data": fn_render_select,
    }
    return RENDER_FNS


def _init_b3():
    T1 = "onet-16123-perform-analysis-data-analysis-programming"

    T2 = "onet-16124-map-data-source-data-warehouses"

    T3 = "onet-16126-develop-implement-data-extraction-administration"

    T4 = "onet-16127-develop-maintain-standards-organization-structure"

    T5 = "onet-16128-design-implement-warehouse-database-structures"

    def fn_render_16123(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        scripts = u.int_in(d.get("scripts"), 0, 10000)
        loc = u.int_in(d.get("loc"), 0, 10000000)
        defects = u.int_in(d.get("defects"), 0, 1000000)
        hours = u.int_in(d.get("hours"), 1, 100000)
        if scripts is None or loc is None or defects is None or hours is None: return u.inv(tid, "bad_input")
        if defects > loc: return u.inv(tid, "bad_input")
        rate = u.div_he(defects * 10000, loc) if loc > 0 else 0
        lph = u.div_he(loc, hours)
        q = 10000 - rate
        if q < 0: q = 0
        if q > 10000: q = 10000
        return {"task_id": tid, "status": "valid", "defect_rate_bps": rate, "loc_per_hour": lph, "quality_score": q}

    def fn_render_16124(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        sr = u.int_in(d.get("source_rows"), 0, 1000000000)
        mr = u.int_in(d.get("mapped_rows"), 0, 1000000000)
        tr = u.int_in(d.get("target_rows"), 0, 1000000000)
        wh = u.str_id(d.get("warehouse"), 80)
        if sr is None or mr is None or tr is None or wh is None: return u.inv(tid, "bad_input")
        if mr > sr or tr > mr: return u.inv(tid, "bad_input")
        cov = u.div_he(mr * 10000, sr) if sr > 0 else 0
        ret = u.div_he(tr * 10000, mr) if mr > 0 else 0
        return {"task_id": tid, "status": "valid", "coverage_bps": cov, "retention_bps": ret, "gap_rows": sr - tr}

    def fn_render_16126(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        rec = u.int_in(d.get("records"), 0, 1000000000)
        ext = u.int_in(d.get("extracted"), 0, 1000000000)
        fail = u.int_in(d.get("failed"), 0, 1000000000)
        bat = u.int_in(d.get("batches"), 1, 100000)
        if rec is None or ext is None or fail is None or bat is None: return u.inv(tid, "bad_input")
        if ext + fail > rec: return u.inv(tid, "bad_input")
        succ = u.div_he(ext * 10000, rec) if rec > 0 else 0
        fb = u.div_he(fail * 10000, rec) if rec > 0 else 0
        return {"task_id": tid, "status": "valid", "success_bps": succ, "fail_bps": fb, "avg_batch": u.div_he(ext, bat)}

    def fn_render_16127(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        chk = u.int_in(d.get("checks"), 0, 1000000000)
        pas = u.int_in(d.get("passed"), 0, 1000000000)
        ver = u.int_in(d.get("version"), 1, 1000)
        rev = u.int_in(d.get("reviewed"), 0, 1)
        if chk is None or pas is None or ver is None or rev is None: return u.inv(tid, "bad_input")
        if pas > chk: return u.inv(tid, "bad_input")
        pb = u.div_he(pas * 10000, chk) if chk > 0 else 0
        comp = 1 if (pb >= 9500 and rev == 1) else 0
        return {"task_id": tid, "status": "valid", "pass_bps": pb, "compliant": comp, "version": ver}

    def fn_render_16128(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if not isinstance(k, str) or k not in allowed: return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        tb = u.int_in(d.get("tables"), 1, 100000)
        cl = u.int_in(d.get("columns"), 1, 10000000)
        ix = u.int_in(d.get("indexes"), 0, 1000000)
        pt = u.int_in(d.get("partitions"), 1, 10000)
        if tb is None or cl is None or ix is None or pt is None: return u.inv(tid, "bad_input")
        if ix > cl or pt > tb: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "cols_per_table": u.div_he(cl, tb), "idx_per_table": u.div_he(ix, tb), "part_bps": u.div_he(pt * 10000, tb)}

    RENDER_FNS = {T1: fn_render_16123, T2: fn_render_16124, T3: fn_render_16126, T4: fn_render_16127, T5: fn_render_16128}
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
