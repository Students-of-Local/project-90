#!/usr/bin/env python3
"""Clean-room independent verifier for onet-1270-write-update-maintain-computer-programs."""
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

    def fn_check_1270(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("program_id", "lines_changed", "review_hours", "test_hours", "rate_cents")
        absent = []
        for k in keys:
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        a = u.int_in(d["lines_changed"], 0, 1000000)
        b = u.int_in(d["review_hours"], 0, 10000)
        c = u.int_in(d["test_hours"], 0, 10000)
        e = u.int_in(d["rate_cents"], 0, 1000000)
        f = u.str_id(d["program_id"])
        if a is None or b is None or c is None or e is None or f is None:
            return u.inv(tid, "bad_input")
        h = b + c
        rate = 0 if h == 0 else u.div_he(a * 10000, h)
        return {"task_id": tid, "status": "valid", "total_hours": h,
                "cost_cents": e * b + e * c, "lines_per_hour_bps": rate}

    def fn_check_1287(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("record_date", "transactions", "problems", "remedial_actions", "downtime_minutes")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        day = u.parse_date(d["record_date"])
        n_tr = u.int_in(d["transactions"], 0, 100000)
        n_pr = u.int_in(d["problems"], 0, 100000)
        n_ra = u.int_in(d["remedial_actions"], 0, 100000)
        n_dm = u.int_in(d["downtime_minutes"], 0, 1440)
        if day is None or n_tr is None or n_pr is None or n_ra is None or n_dm is None:
            return u.inv(tid, "bad_input")
        p_bps = 0
        if n_tr != 0:
            p_bps = u.div_he(n_pr * 10000, n_tr)
        r_bps = 0
        if n_pr != 0:
            r_bps = u.div_he(n_ra * 10000, n_pr)
        return {"task_id": tid, "status": "valid", "problem_rate_bps": p_bps,
                "remediation_rate_bps": r_bps, "total_events": n_tr + n_pr + n_ra}

    def fn_check_1300(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("test_cases", "passed_cases", "errors_found", "fix_hours", "rate_cents")
        gaps = []
        for n in names:
            if n not in d or d[n] is None:
                gaps.append(n)
        if gaps:
            return u.need(tid, gaps)
        a = u.int_in(d["test_cases"], 0, 1000000)
        b = u.int_in(d["passed_cases"], 0, 1000000)
        c = u.int_in(d["errors_found"], 0, 1000000)
        e = u.int_in(d["fix_hours"], 0, 10000)
        f = u.int_in(d["rate_cents"], 0, 1000000)
        if a is None or b is None or c is None or e is None or f is None or b > a:
            return u.inv(tid, "bad_input")
        if a == 0:
            p = 0
            q = 0
        else:
            p = u.div_he(b * 10000, a)
            q = u.div_he(c * 10000, a)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": p,
                "errors_per_test_bps": q, "fix_cost_cents": e * f}

    def fn_check_1305(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        cols = ("user_id", "segment_id", "access_level", "requested_segments", "approved_segments")
        lack = []
        for c in cols:
            if c not in d or d[c] is None:
                lack.append(c)
        if lack:
            return u.need(tid, lack)
        a = u.int_in(d["access_level"], 1, 5)
        b = u.int_in(d["requested_segments"], 0, 1000)
        c = u.int_in(d["approved_segments"], 0, 1000)
        e = u.str_id(d["user_id"])
        f = u.str_id(d["segment_id"])
        if a is None or b is None or c is None or e is None or f is None or c > b:
            return u.inv(tid, "bad_input")
        if b == 0:
            r = 0
        else:
            r = u.div_he(c * 10000, b)
        return {"task_id": tid, "status": "valid", "approval_rate_bps": r,
                "access_weight": a * 100, "risk_units": a * c}

    def fn_check_1306(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        cols = ("model_id", "entities", "attributes", "relationships", "review_hours", "rate_cents")
        lack = []
        for c in cols:
            if c not in d or d[c] is None:
                lack.append(c)
        if lack:
            return u.need(tid, lack)
        a = u.int_in(d["entities"], 0, 100000)
        b = u.int_in(d["attributes"], 0, 1000000)
        c = u.int_in(d["relationships"], 0, 1000000)
        e = u.int_in(d["review_hours"], 0, 10000)
        f = u.int_in(d["rate_cents"], 0, 1000000)
        g = u.str_id(d["model_id"])
        if a is None or b is None or c is None or e is None or f is None or g is None:
            return u.inv(tid, "bad_input")
        if a == 0 and b > 0:
            return u.inv(tid, "bad_input")
        if a == 0:
            x = 0
            y = 0
        else:
            x = u.div_he(b * 10000, a)
            y = u.div_he(c * 10000, a)
        return {"task_id": tid, "status": "valid", "attributes_per_entity_bps": x,
                "relationships_per_entity_bps": y, "review_cost_cents": e * f}

    CHECK_FNS = {T1: fn_check_1270, T2: fn_check_1287, T3: fn_check_1300,
                 T4: fn_check_1305, T5: fn_check_1306}
    return CHECK_FNS


def _init_b1():
    T1 = "onet-1309-review-database-management-manuals-make"

    T2 = "onet-1311-select-enter-codes-monitor-database"

    T3 = "onet-1314-review-workflow-charts-developed-programmer"

    T4 = "onet-1317-perform-data-backups-disaster-recovery"

    T5 = "onet-14640-develop-testing-programs-address-areas"

    def c1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = [f for f in ("manual_id", "change_count", "risk_level", "approved") if f not in d]
        if need: return u.need(tid, need)
        a = u.str_id(d["manual_id"], 40)
        if a is None: return u.inv(tid, "bad_input")
        b = u.int_in(d["change_count"], 1, 500)
        if b is None: return u.inv(tid, "bad_input")
        c = d["risk_level"]
        if type(c) is not str or c not in ("low", "medium", "high"): return u.inv(tid, "bad_input")
        e = d["approved"]
        if type(e) is not bool: return u.inv(tid, "bad_input")
        w = 1 if c == "low" else (2 if c == "medium" else 3)
        return {"task_id": tid, "status": "valid", "manual_id": a, "change_count": b, "risk_level": c, "approved": e, "review_bucket": u.div_he(b * w, 10)}

    def c2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = [f for f in ("code", "db_size_mb", "monitor_interval_sec", "production") if f not in d]
        if need: return u.need(tid, need)
        a = u.str_id(d["code"], 20)
        if a is None: return u.inv(tid, "bad_input")
        b = u.int_in(d["db_size_mb"], 1, 100000)
        if b is None: return u.inv(tid, "bad_input")
        c = u.int_in(d["monitor_interval_sec"], 1, 3600)
        if c is None: return u.inv(tid, "bad_input")
        e = d["production"]
        if type(e) is not bool: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "code": a, "db_size_mb": b, "monitor_interval_sec": c, "production": e, "checks_per_day": u.div_he(86400, c)}

    def c3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = [f for f in ("chart_id", "step_count", "reviewer", "approved") if f not in d]
        if need: return u.need(tid, need)
        a = u.str_id(d["chart_id"], 30)
        if a is None: return u.inv(tid, "bad_input")
        b = u.int_in(d["step_count"], 1, 200)
        if b is None: return u.inv(tid, "bad_input")
        c = u.str_id(d["reviewer"], 40)
        if c is None: return u.inv(tid, "bad_input")
        e = d["approved"]
        if type(e) is not bool: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "chart_id": a, "step_count": b, "reviewer": c, "approved": e, "review_minutes": u.div_he(b * 3, 2)}

    def c4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = [f for f in ("backup_id", "data_gb", "retention_days", "offsite") if f not in d]
        if need: return u.need(tid, need)
        a = u.str_id(d["backup_id"], 30)
        if a is None: return u.inv(tid, "bad_input")
        b = u.int_in(d["data_gb"], 1, 100000)
        if b is None: return u.inv(tid, "bad_input")
        c = u.int_in(d["retention_days"], 1, 3650)
        if c is None: return u.inv(tid, "bad_input")
        e = d["offsite"]
        if type(e) is not bool: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "backup_id": a, "data_gb": b, "retention_days": c, "offsite": e, "storage_cost_cents": u.div_he(b * c * 3, 10)}

    def c5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = [f for f in ("program_id", "test_cases", "regression", "impact_area") if f not in d]
        if need: return u.need(tid, need)
        a = u.str_id(d["program_id"], 30)
        if a is None: return u.inv(tid, "bad_input")
        b = u.int_in(d["test_cases"], 1, 10000)
        if b is None: return u.inv(tid, "bad_input")
        c = d["regression"]
        if type(c) is not bool: return u.inv(tid, "bad_input")
        e = d["impact_area"]
        if type(e) is not str or e not in ("database", "software", "scenario"): return u.inv(tid, "bad_input")
        w = 3 if e == "database" else (2 if e == "software" else 1)
        return {"task_id": tid, "status": "valid", "program_id": a, "test_cases": b, "regression": c, "impact_area": e, "estimated_hours": u.div_he(b * w, 100)}

    CHECK_FNS = {T1: c1, T2: c2, T3: c3, T4: c4, T5: c5}
    return CHECK_FNS


def _init_b2():
    def fn_check_review(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        kind = u.str_id(d.get("artifact_type"), 40)
        if kind is None or kind not in {"design", "code", "test_plan", "doc"}: return u.inv(tid, "bad_input")
        vals = {}
        for name, lo, hi in (("lines_reviewed", 1, 100000), ("defects_found", 0, 10000), ("review_minutes", 1, 10000)):
            v = u.int_in(d.get(name), lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[name] = v
        lr = vals["lines_reviewed"]; df = vals["defects_found"]; rm = vals["review_minutes"]
        return {"task_id": tid, "status": "valid", "defect_rate_bps": u.div_he(df * 10000, lr), "lines_per_hour": u.div_he(lr * 60, rm)}

    def fn_check_doc(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        kind = u.str_id(d.get("doc_type"), 40)
        if kind is None or kind not in {"technical", "data_dictionary", "mapping", "func_spec"}: return u.inv(tid, "bad_input")
        vals = {}
        for name, lo, hi in (("pages", 1, 5000), ("tables_documented", 0, 10000), ("review_hours", 1, 10000)):
            v = u.int_in(d.get(name), lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[name] = v
        pg = vals["pages"]; td = vals["tables_documented"]; rh = vals["review_hours"]
        return {"task_id": tid, "status": "valid", "pages_per_hour": u.div_he(pg, rh), "tables_per_page_bps": u.div_he(td * 10000, pg)}

    def fn_check_prog(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        kind = u.str_id(d.get("change_type"), 40)
        if kind is None or kind not in {"new", "modify", "refactor", "bugfix"}: return u.inv(tid, "bad_input")
        vals = {}
        for name, lo, hi in (("lines_added", 0, 100000), ("lines_removed", 0, 100000), ("dev_hours", 1, 10000)):
            v = u.int_in(d.get(name), lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[name] = v
        la = vals["lines_added"]; lr = vals["lines_removed"]; dh = vals["dev_hours"]
        tot = la + lr
        return {"task_id": tid, "status": "valid", "net_lines": la - lr, "lines_per_hour": u.div_he(tot, dh), "churn_bps": u.div_he(lr * 10000, tot) if tot > 0 else 0}

    def fn_check_verify(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        kind = u.str_id(d.get("check_type"), 40)
        if kind is None or kind not in {"structure", "accuracy", "quality", "completeness"}: return u.inv(tid, "bad_input")
        vals = {}
        for name, lo, hi in (("rows_checked", 1, 10000000), ("rows_failed", 0, 10000000), ("check_minutes", 1, 100000)):
            v = u.int_in(d.get(name), lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[name] = v
        rc = vals["rows_checked"]; rf = vals["rows_failed"]; cm = vals["check_minutes"]
        if rf > rc: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "pass_rate_bps": u.div_he((rc - rf) * 10000, rc), "rows_per_minute": u.div_he(rc, cm)}

    def fn_check_select(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d]
        if absent: return u.need(tid, absent)
        kind = u.str_id(d.get("method_type"), 40)
        if kind is None or kind not in {"sampling", "profiling", "validation", "audit"}: return u.inv(tid, "bad_input")
        vals = {}
        for name, lo, hi in (("sample_size", 1, 1000000), ("population_size", 1, 100000000), ("conf_bps", 1, 10000)):
            v = u.int_in(d.get(name), lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[name] = v
        ss = vals["sample_size"]; ps = vals["population_size"]; cb = vals["conf_bps"]
        if ss > ps: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "sampling_fraction_bps": u.div_he(ss * 10000, ps), "margin_bps": u.div_he(10000 - cb, 2)}

    CHECK_FNS = {
        "onet-16117-review-designs-codes-test-plans": fn_check_review,
        "onet-16119-prepare-functional-technical-documentation-data": fn_check_doc,
        "onet-16120-write-new-programs-modify-existing": fn_check_prog,
        "onet-16121-verify-structure-accuracy-quality-warehouse": fn_check_verify,
        "onet-16122-select-methods-techniques-criteria-data": fn_check_select,
    }
    return CHECK_FNS


def _init_b3():
    T1 = "onet-16123-perform-analysis-data-analysis-programming"

    T2 = "onet-16124-map-data-source-data-warehouses"

    T3 = "onet-16126-develop-implement-data-extraction-administration"

    T4 = "onet-16127-develop-maintain-standards-organization-structure"

    T5 = "onet-16128-design-implement-warehouse-database-structures"

    def fn_check_16123(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        vals = {}
        for f, lo, hi in (("scripts", 0, 10000), ("loc", 0, 10000000), ("defects", 0, 1000000), ("hours", 1, 100000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        if vals["defects"] > vals["loc"]: return u.inv(tid, "bad_input")
        denom = vals["loc"]
        rate = 0 if denom == 0 else u.div_he(vals["defects"] * 10000, denom)
        lph = u.div_he(vals["loc"], vals["hours"])
        q = max(0, min(10000, 10000 - rate))
        return {"task_id": tid, "status": "valid", "defect_rate_bps": rate, "loc_per_hour": lph, "quality_score": q}

    def fn_check_16124(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        sr = u.int_in(d["source_rows"], 0, 1000000000)
        mr = u.int_in(d["mapped_rows"], 0, 1000000000)
        tr = u.int_in(d["target_rows"], 0, 1000000000)
        wh = u.str_id(d["warehouse"], 80)
        if None in (sr, mr, tr, wh): return u.inv(tid, "bad_input")
        if not (mr <= sr and tr <= mr): return u.inv(tid, "bad_input")
        cov = 0 if sr == 0 else u.div_he(mr * 10000, sr)
        ret = 0 if mr == 0 else u.div_he(tr * 10000, mr)
        return {"task_id": tid, "status": "valid", "coverage_bps": cov, "retention_bps": ret, "gap_rows": sr - tr}

    def fn_check_16126(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        vals = {}
        for f, lo, hi in (("records", 0, 1000000000), ("extracted", 0, 1000000000), ("failed", 0, 1000000000), ("batches", 1, 100000)):
            v = u.int_in(d[f], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        if vals["extracted"] + vals["failed"] > vals["records"]: return u.inv(tid, "bad_input")
        rec = vals["records"]
        succ = 0 if rec == 0 else u.div_he(vals["extracted"] * 10000, rec)
        fb = 0 if rec == 0 else u.div_he(vals["failed"] * 10000, rec)
        return {"task_id": tid, "status": "valid", "success_bps": succ, "fail_bps": fb, "avg_batch": u.div_he(vals["extracted"], vals["batches"])}

    def fn_check_16127(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        chk = u.int_in(d["checks"], 0, 1000000000)
        pas = u.int_in(d["passed"], 0, 1000000000)
        ver = u.int_in(d["version"], 1, 1000)
        rev = u.int_in(d["reviewed"], 0, 1)
        if None in (chk, pas, ver, rev): return u.inv(tid, "bad_input")
        if pas > chk: return u.inv(tid, "bad_input")
        pb = 0 if chk == 0 else u.div_he(pas * 10000, chk)
        comp = 1 if (pb >= 9500 and rev == 1) else 0
        return {"task_id": tid, "status": "valid", "pass_bps": pb, "compliant": comp, "version": ver}

    def fn_check_16128(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        for key in d.keys():
            if not isinstance(key, str) or key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        tb = u.int_in(d["tables"], 1, 100000)
        cl = u.int_in(d["columns"], 1, 10000000)
        ix = u.int_in(d["indexes"], 0, 1000000)
        pt = u.int_in(d["partitions"], 1, 10000)
        if None in (tb, cl, ix, pt): return u.inv(tid, "bad_input")
        if not (ix <= cl and pt <= tb): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "cols_per_table": u.div_he(cl, tb), "idx_per_table": u.div_he(ix, tb), "part_bps": u.div_he(pt * 10000, tb)}

    CHECK_FNS = {T1: fn_check_16123, T2: fn_check_16124, T3: fn_check_16126, T4: fn_check_16127, T5: fn_check_16128}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Write, update, and maintain computer programs or software packages": "onet-1270-write-update-maintain-computer-programs",
  "Maintain records of daily data communication transactions, problems and remedial actions taken": "onet-1287-maintain-records-daily-data-communication",
  "Test programs or databases, correct errors, and make necessary modifications": "onet-1300-test-programs-databases-correct-errors",
  "Specify users and user access levels for each segment of database": "onet-1305-specify-users-user-access-levels",
  "Develop data models describing data elements and how they are used, following procedures and using pen, template": "onet-1306-develop-data-models-describing-data",
  "Review procedures in database management system manuals to make changes to database": "onet-1309-review-database-management-manuals-make",
  "Select and enter codes to monitor database performance and to create production databases": "onet-1311-select-enter-codes-monitor-database",
  "Review workflow charts developed by programmer analyst to understand tasks computer will perform": "onet-1314-review-workflow-charts-developed-programmer",
  "Perform data backups and disaster recovery operations": "onet-1317-perform-data-backups-disaster-recovery",
  "Develop testing programs that address areas such as database impacts, software scenarios, regression testing": "onet-14640-develop-testing-programs-address-areas",
  "Review designs, codes, test plans, or documentation to ensure quality": "onet-16117-review-designs-codes-test-plans",
  "Prepare functional or technical documentation for data warehouses": "onet-16119-prepare-functional-technical-documentation-data",
  "Write new programs or modify existing programs to meet customer requirements": "onet-16120-write-new-programs-modify-existing",
  "Verify the structure, accuracy, or quality of warehouse data": "onet-16121-verify-structure-accuracy-quality-warehouse",
  "Select methods, techniques, or criteria for data warehousing evaluative procedures": "onet-16122-select-methods-techniques-criteria-data",
  "Perform system analysis, data analysis or programming, using a variety of computer languages and procedures": "onet-16123-perform-analysis-data-analysis-programming",
  "Map data between source systems, data warehouses, and data marts": "onet-16124-map-data-source-data-warehouses",
  "Develop and implement data extraction procedures from other systems, such as administration, billing, or claims": "onet-16126-develop-implement-data-extraction-administration",
  "Develop or maintain standards": "onet-16127-develop-maintain-standards-organization-structure",
  "Design and implement warehouse database structures": "onet-16128-design-implement-warehouse-database-structures"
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
