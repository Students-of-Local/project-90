#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16993-develop-maintain-geospatial-databases."""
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
  "onet-16993-develop-maintain-geospatial-databases": "onet-16993-develop-maintain-geospatial-databases",
  "onet-174-program-use-computers-store-process": "onet-174-program-use-computers-store-process",
  "onet-18127-conduct-validation-qualification-tests-new": "onet-18127-conduct-validation-qualification-tests-new",
  "onet-18129-develop-validation-master-plans-process": "onet-18129-develop-validation-master-plans-process",
  "onet-18131-analyze-validation-test-data-whether": "onet-18131-analyze-validation-test-data-whether",
  "onet-18132-conduct-audits-validation-performance-qualificati": "onet-18132-conduct-audits-validation-performance-qualificati",
  "onet-18133-create-populate-maintain-databases-tracking": "onet-18133-create-populate-maintain-databases-tracking",
  "onet-18137-prepare-detailed-reports-design-statements": "onet-18137-prepare-detailed-reports-design-statements",
  "onet-18159-analyze-interpret-create-graphical-representation": "onet-18159-analyze-interpret-create-graphical-representation",
  "onet-18174-estimate-costs-production-times-staffing": "onet-18174-estimate-costs-production-times-staffing",
  "onet-18178-prepare-documentation-new-manufacturing-engineeri": "onet-18178-prepare-documentation-new-manufacturing-engineeri",
  "onet-18182-prepare-reports-summarizing-trends-manufacturing": "onet-18182-prepare-reports-summarizing-trends-manufacturing",
  "onet-18256-analyze-data-acquired-aircraft-satellites": "onet-18256-analyze-data-acquired-aircraft-satellites",
  "onet-18257-develop-build-databases-remote-sensing": "onet-18257-develop-build-databases-remote-sensing",
  "onet-18260-organize-maintain-geospatial-data-associated": "onet-18260-organize-maintain-geospatial-data-associated",
  "onet-18262-design-implement-strategies-collection-analysis": "onet-18262-design-implement-strategies-collection-analysis",
  "onet-18270-manage-analyze-data-obtained-remote": "onet-18270-manage-analyze-data-obtained-remote",
  "onet-18271-monitor-quality-remote-sensing-data": "onet-18271-monitor-quality-remote-sensing-data",
  "onet-18279-compare-crop-yield-maps-maps": "onet-18279-compare-crop-yield-maps-maps",
  "onet-18282-identify-spatial-coordinates-remote-sensing": "onet-18282-identify-spatial-coordinates-remote-sensing"
}
REQ_FIELDS = {
  "onet-16993-develop-maintain-geospatial-databases": [
    "layers",
    "features_per_layer",
    "invalid_geoms",
    "max_err_bps"
  ],
  "onet-174-program-use-computers-store-process": [
    "records",
    "bytes_per_rec",
    "ops_per_sec",
    "budget_sec"
  ],
  "onet-18127-conduct-validation-qualification-tests-new": [
    "iq_pass",
    "oq_pass",
    "pq_pass",
    "total_tests"
  ],
  "onet-18129-develop-validation-master-plans-process": [
    "sops",
    "test_cases",
    "hrs_per_sop",
    "min_per_case"
  ],
  "onet-18131-analyze-validation-test-data-whether": [
    "runs",
    "in_spec_runs",
    "cpk_x100",
    "min_cpk_x100"
  ],
  "onet-18132-conduct-audits-validation-performance-qualificati": [
    "clauses",
    "compliant_clauses",
    "major_nc",
    "min_bps"
  ],
  "onet-18133-create-populate-maintain-databases-tracking": [
    "systems",
    "validated_systems",
    "expired_systems"
  ],
  "onet-18137-prepare-detailed-reports-design-statements": [
    "req_count",
    "traced_count",
    "open_tbds"
  ],
  "onet-18159-analyze-interpret-create-graphical-representation": [
    "peak_kw",
    "avg_kw",
    "hours",
    "cents_per_kwh"
  ],
  "onet-18174-estimate-costs-production-times-staffing": [
    "units",
    "min_per_unit",
    "shift_min",
    "hourly_cents"
  ],
  "onet-18178-prepare-documentation-new-manufacturing-engineeri": [
    "steps",
    "safety_notes",
    "drawings",
    "reviewers"
  ],
  "onet-18182-prepare-reports-summarizing-trends-manufacturing": [
    "avail_bps",
    "perf_bps",
    "qual_bps",
    "target_oee_bps"
  ],
  "onet-18256-analyze-data-acquired-aircraft-satellites": [
    "swath_m",
    "track_m",
    "pixel_m",
    "bands"
  ],
  "onet-18257-develop-build-databases-remote-sensing": [
    "scenes",
    "mb_per_scene",
    "replicas",
    "cap_gb"
  ],
  "onet-18260-organize-maintain-geospatial-data-associated": [
    "datasets",
    "with_metadata",
    "crs_valid",
    "min_bps"
  ],
  "onet-18262-design-implement-strategies-collection-analysis": [
    "area_km2",
    "grid_km2",
    "min_per_cell",
    "crews"
  ],
  "onet-18270-manage-analyze-data-obtained-remote": [
    "nir_val",
    "red_val",
    "min_ndvi_x1000"
  ],
  "onet-18271-monitor-quality-remote-sensing-data": [
    "frames_total",
    "cloud_frames",
    "dropped_frames",
    "max_bad_bps"
  ],
  "onet-18279-compare-crop-yield-maps-maps": [
    "base_yield_kg",
    "treated_yield_kg",
    "cost_cents",
    "price_per_kg_cents"
  ],
  "onet-18282-identify-spatial-coordinates-remote-sensing": [
    "errs_cm",
    "cap_cm"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16993-develop-maintain-geospatial-databases": [
    "features_per_layer",
    "invalid_geoms",
    "layers",
    "max_err_bps"
  ],
  "onet-174-program-use-computers-store-process": [
    "budget_sec",
    "bytes_per_rec",
    "ops_per_sec",
    "records"
  ],
  "onet-18127-conduct-validation-qualification-tests-new": [
    "iq_pass",
    "oq_pass",
    "pq_pass",
    "total_tests"
  ],
  "onet-18129-develop-validation-master-plans-process": [
    "hrs_per_sop",
    "min_per_case",
    "sops",
    "test_cases"
  ],
  "onet-18131-analyze-validation-test-data-whether": [
    "cpk_x100",
    "in_spec_runs",
    "min_cpk_x100",
    "runs"
  ],
  "onet-18132-conduct-audits-validation-performance-qualificati": [
    "clauses",
    "compliant_clauses",
    "major_nc",
    "min_bps"
  ],
  "onet-18133-create-populate-maintain-databases-tracking": [
    "expired_systems",
    "systems",
    "validated_systems"
  ],
  "onet-18137-prepare-detailed-reports-design-statements": [
    "open_tbds",
    "req_count",
    "traced_count"
  ],
  "onet-18159-analyze-interpret-create-graphical-representation": [
    "avg_kw",
    "cents_per_kwh",
    "hours",
    "peak_kw"
  ],
  "onet-18174-estimate-costs-production-times-staffing": [
    "hourly_cents",
    "min_per_unit",
    "shift_min",
    "units"
  ],
  "onet-18178-prepare-documentation-new-manufacturing-engineeri": [
    "drawings",
    "reviewers",
    "safety_notes",
    "steps"
  ],
  "onet-18182-prepare-reports-summarizing-trends-manufacturing": [
    "avail_bps",
    "perf_bps",
    "qual_bps",
    "target_oee_bps"
  ],
  "onet-18256-analyze-data-acquired-aircraft-satellites": [
    "bands",
    "pixel_m",
    "swath_m",
    "track_m"
  ],
  "onet-18257-develop-build-databases-remote-sensing": [
    "cap_gb",
    "mb_per_scene",
    "replicas",
    "scenes"
  ],
  "onet-18260-organize-maintain-geospatial-data-associated": [
    "crs_valid",
    "datasets",
    "min_bps",
    "with_metadata"
  ],
  "onet-18262-design-implement-strategies-collection-analysis": [
    "area_km2",
    "crews",
    "grid_km2",
    "min_per_cell"
  ],
  "onet-18270-manage-analyze-data-obtained-remote": [
    "min_ndvi_x1000",
    "nir_val",
    "red_val"
  ],
  "onet-18271-monitor-quality-remote-sensing-data": [
    "cloud_frames",
    "dropped_frames",
    "frames_total",
    "max_bad_bps"
  ],
  "onet-18279-compare-crop-yield-maps-maps": [
    "base_yield_kg",
    "cost_cents",
    "price_per_kg_cents",
    "treated_yield_kg"
  ],
  "onet-18282-identify-spatial-coordinates-remote-sensing": [
    "cap_cm",
    "errs_cm"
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

    def fn_check_gdb(tid, d, u):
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
        l = u.int_in(d["layers"], 1, 1000)
        f = u.int_in(d["features_per_layer"], 1, 10**6)
        b = u.int_in(d["invalid_geoms"], 0, 10**8)
        cap = u.int_in(d["max_err_bps"], 0, 10000)
        if any(x is None for x in (l, f, b, cap)) or b > l * f:
            return u.inv(tid, "bad_input")
        n = l * f
        bps = he(b * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "total_features": n,
            "err_bps": bps,
            "clean": bps <= cap,
        }

    def fn_check_cproc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["records"], 1, 10**9)
        sz = u.int_in(d["bytes_per_rec"], 1, 100000)
        rate = u.int_in(d["ops_per_sec"], 1, 10**8)
        lim = u.int_in(d["budget_sec"], 1, 10**6)
        if any(v is None for v in (n, sz, rate, lim)):
            return u.inv(tid, "bad_input")
        kb = -((-(n * sz)) // 1024)
        sec = -((-n) // rate)
        return {
            "task_id": tid,
            "status": "valid",
            "size_kib": kb,
            "est_sec": sec,
            "within_sla": sec <= lim,
        }

    def fn_check_vqual(tid, d, u):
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
        i = u.int_in(d["iq_pass"], 0, 10000)
        o = u.int_in(d["oq_pass"], 0, 10000)
        p = u.int_in(d["pq_pass"], 0, 10000)
        n = u.int_in(d["total_tests"], 1, 30000)
        if any(x is None for x in (i, o, p, n)) or i + o + p > n:
            return u.inv(tid, "bad_input")
        ok = sum((i, o, p))
        return {
            "task_id": tid,
            "status": "valid",
            "passed_total": ok,
            "failed_total": n - ok,
            "pass_bps": bankers(ok * 10000, n),
            "qualified": ok == n,
        }

    def fn_check_vplan(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sops"], 1, 500)
        t = u.int_in(d["test_cases"], 1, 10000)
        h = u.int_in(d["hrs_per_sop"], 1, 200)
        m = u.int_in(d["min_per_case"], 1, 240)
        if any(v is None for v in (s, t, h, m)):
            return u.inv(tid, "bad_input")
        sm = s * h * 60
        cm = t * m
        tot = sm + cm
        return {
            "task_id": tid,
            "status": "valid",
            "sop_min": sm,
            "case_min": cm,
            "total_min": tot,
            "workdays_8h": -((-tot) // 480),
        }

    def fn_check_vcrit(tid, d, u):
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
        n = u.int_in(d["runs"], 1, 10000)
        p = u.int_in(d["in_spec_runs"], 0, 10000)
        c = u.int_in(d["cpk_x100"], 0, 1000)
        lim = u.int_in(d["min_cpk_x100"], 1, 1000)
        if any(v is None for v in (n, p, c, lim)) or p > n:
            return u.inv(tid, "bad_input")
        ok_c = c >= lim
        return {
            "task_id": tid,
            "status": "valid",
            "yield_bps": he(p * 10000, n),
            "cpk_ok": ok_c,
            "validated": p == n and ok_c,
        }

    CHECK_FNS = {
        "onet-16993-develop-maintain-geospatial-databases": fn_check_gdb,
        "onet-174-program-use-computers-store-process": fn_check_cproc,
        "onet-18127-conduct-validation-qualification-tests-new": fn_check_vqual,
        "onet-18129-develop-validation-master-plans-process": fn_check_vplan,
        "onet-18131-analyze-validation-test-data-whether": fn_check_vcrit,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_vaud(tid, d, u):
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
        tot = u.int_in(d["clauses"], 1, 1000)
        good = u.int_in(d["compliant_clauses"], 0, 1000)
        maj = u.int_in(d["major_nc"], 0, 1000)
        floor = u.int_in(d["min_bps"], 0, 10000)
        if any(x is None for x in (tot, good, maj, floor)) or good > tot or maj > tot - good:
            return u.inv(tid, "bad_input")
        rate = he(good * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "non_compliant": tot - good,
            "compliance_bps": rate,
            "audit_pass": maj == 0 and rate >= floor,
        }

    def fn_check_vdb(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["systems"], 1, 10000)
        v = u.int_in(d["validated_systems"], 0, 10000)
        e = u.int_in(d["expired_systems"], 0, 10000)
        if any(x is None for x in (s, v, e)) or v > s or e > v:
            return u.inv(tid, "bad_input")
        cur = v - e
        return {
            "task_id": tid,
            "status": "valid",
            "active_validated": cur,
            "unvalidated": s - cur,
            "active_bps": bankers(cur * 10000, s),
        }

    def fn_check_dstmt(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_count"], 1, 10000)
        t = u.int_in(d["traced_count"], 0, 10000)
        o = u.int_in(d["open_tbds"], 0, 10000)
        if any(x is None for x in (r, t, o)) or t > r:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "untraced_count": r - t,
            "trace_bps": he(t * 10000, r),
            "release_ready": t == r and o == 0,
        }

    def fn_check_egraph(tid, d, u):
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
        p = u.int_in(d["peak_kw"], 1, 10**7)
        a = u.int_in(d["avg_kw"], 0, 10**7)
        h = u.int_in(d["hours"], 1, 8784)
        c = u.int_in(d["cents_per_kwh"], 1, 10000)
        if any(v is None for v in (p, a, h, c)) or a > p:
            return u.inv(tid, "bad_input")
        tot = a * h
        return {
            "task_id": tid,
            "status": "valid",
            "load_factor_bps": bankers(a * 10000, p),
            "total_kwh": tot,
            "energy_cost_cents": tot * c,
        }

    def fn_check_dcost(tid, d, u):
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
        q = u.int_in(d["units"], 1, 10**6)
        m = u.int_in(d["min_per_unit"], 1, 10000)
        sh = u.int_in(d["shift_min"], 60, 1440)
        rate = u.int_in(d["hourly_cents"], 1, 10**7)
        if any(v is None for v in (q, m, sh, rate)):
            return u.inv(tid, "bad_input")
        mins = q * m
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": mins,
            "staff_shifts": -((-mins) // sh),
            "labor_cents": he(mins * rate, 60),
        }

    CHECK_FNS = {
        "onet-18132-conduct-audits-validation-performance-qualificati": fn_check_vaud,
        "onet-18133-create-populate-maintain-databases-tracking": fn_check_vdb,
        "onet-18137-prepare-detailed-reports-design-statements": fn_check_dstmt,
        "onet-18159-analyze-interpret-create-graphical-representation": fn_check_egraph,
        "onet-18174-estimate-costs-production-times-staffing": fn_check_dcost,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_mdoc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["steps"], 1, 1000)
        n = u.int_in(d["safety_notes"], 0, 500)
        w = u.int_in(d["drawings"], 0, 500)
        r = u.int_in(d["reviewers"], 1, 50)
        if any(x is None for x in (s, n, w, r)):
            return u.inv(tid, "bad_input")
        pgs = -((-s) // 10) + w
        per_r = 2 * s + 3 * n + 5 * w
        return {
            "task_id": tid,
            "status": "valid",
            "est_pages": pgs,
            "review_min": per_r * r,
            "has_safety": n > 0,
        }

    def fn_check_mtrend(tid, d, u):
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
        a = u.int_in(d["avail_bps"], 0, 10000)
        p = u.int_in(d["perf_bps"], 0, 10000)
        q = u.int_in(d["qual_bps"], 0, 10000)
        t = u.int_in(d["target_oee_bps"], 0, 10000)
        if any(v is None for v in (a, p, q, t)):
            return u.inv(tid, "bad_input")
        val = he(a * p * q, 100000000)
        return {
            "task_id": tid,
            "status": "valid",
            "oee_bps": val,
            "gap_bps": val - t,
            "meets_target": val >= t,
        }

    def fn_check_sat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["swath_m"], 10, 10**6)
        h = u.int_in(d["track_m"], 10, 10**6)
        g = u.int_in(d["pixel_m"], 1, 1000)
        b = u.int_in(d["bands"], 1, 256)
        if any(x is None for x in (w, h, g, b)):
            return u.inv(tid, "bad_input")
        c = -((-w) // g)
        r = -((-h) // g)
        return {
            "task_id": tid,
            "status": "valid",
            "cols": c,
            "rows": r,
            "total_samples": c * r * b,
        }

    def fn_check_rsdb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["scenes"], 1, 10**6)
        s = u.int_in(d["mb_per_scene"], 1, 100000)
        r = u.int_in(d["replicas"], 1, 10)
        cap = u.int_in(d["cap_gb"], 1, 10**7)
        if any(v is None for v in (n, s, r, cap)):
            return u.inv(tid, "bad_input")
        mb = n * s * r
        gb = -((-mb) // 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_mb": mb,
            "required_gb": gb,
            "fits_capacity": gb <= cap,
        }

    def fn_check_gorg(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["datasets"], 1, 100000)
        m = u.int_in(d["with_metadata"], 0, 100000)
        c = u.int_in(d["crs_valid"], 0, 100000)
        lim = u.int_in(d["min_bps"], 0, 10000)
        if any(v is None for v in (n, m, c, lim)) or m > n or c > n:
            return u.inv(tid, "bad_input")
        mbps = bankers(m * 10000, n)
        cbps = bankers(c * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "meta_bps": mbps,
            "crs_bps": cbps,
            "compliant": mbps >= lim and cbps >= lim,
        }

    CHECK_FNS = {
        "onet-18178-prepare-documentation-new-manufacturing-engineeri": fn_check_mdoc,
        "onet-18182-prepare-reports-summarizing-trends-manufacturing": fn_check_mtrend,
        "onet-18256-analyze-data-acquired-aircraft-satellites": fn_check_sat,
        "onet-18257-develop-build-databases-remote-sensing": fn_check_rsdb,
        "onet-18260-organize-maintain-geospatial-data-associated": fn_check_gorg,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_gstr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["area_km2"], 1, 10**7)
        g = u.int_in(d["grid_km2"], 1, 10**6)
        m = u.int_in(d["min_per_cell"], 1, 1440)
        c = u.int_in(d["crews"], 1, 100)
        if any(x is None for x in (a, g, m, c)):
            return u.inv(tid, "bad_input")
        n = -((-a) // g)
        tm = n * m
        return {
            "task_id": tid,
            "status": "valid",
            "grid_cells": n,
            "total_min": tm,
            "min_per_crew": -((-tm) // c),
        }

    def fn_check_rsm(tid, d, u):
        def round_he(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nir_val"], 0, 100000)
        r = u.int_in(d["red_val"], 0, 100000)
        lim = u.int_in(d["min_ndvi_x1000"], -1000, 1000)
        if any(v is None for v in (n, r, lim)) or n + r == 0:
            return u.inv(tid, "bad_input")
        idx = round_he((n - r) * 1000, n + r)
        return {
            "task_id": tid,
            "status": "valid",
            "ndvi_x1000": idx,
            "vegetated": idx >= lim,
        }

    def fn_check_rsq(tid, d, u):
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
        tot = u.int_in(d["frames_total"], 1, 100000)
        cld = u.int_in(d["cloud_frames"], 0, 100000)
        drp = u.int_in(d["dropped_frames"], 0, 100000)
        cap = u.int_in(d["max_bad_bps"], 0, 10000)
        if any(x is None for x in (tot, cld, drp, cap)) or cld + drp > tot:
            return u.inv(tid, "bad_input")
        loss = cld + drp
        bps = bankers(loss * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_frames": tot - loss,
            "bad_bps": bps,
            "acceptable": bps <= cap,
        }

    def fn_check_crop(tid, d, u):
        def round_he(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_yield_kg"], 1, 10**8)
        t = u.int_in(d["treated_yield_kg"], 0, 10**8)
        c = u.int_in(d["cost_cents"], 0, 10**12)
        p = u.int_in(d["price_per_kg_cents"], 1, 10**7)
        if any(v is None for v in (b, t, c, p)):
            return u.inv(tid, "bad_input")
        dk = t - b
        net = dk * p - c
        return {
            "task_id": tid,
            "status": "valid",
            "gain_kg": dk,
            "gain_bps": round_he(dk * 10000, b),
            "net_cents": net,
            "profitable": net > 0,
        }

    def fn_check_gps(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        def isqrt_i(n):
            lo, hi = 0, n
            while lo <= hi:
                mid = (lo + hi) // 2
                if mid * mid <= n:
                    lo = mid + 1
                else:
                    hi = mid - 1
            return hi
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["errs_cm"]
        cap = u.int_in(d["cap_cm"], 1, 100000)
        if cap is None or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        vals = []
        for item in seq:
            v = u.int_in(item, 0, 100000)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        sq_sum = 0
        peak = vals[0]
        for v in vals:
            sq_sum += v * v
            if v > peak:
                peak = v
        mean_sq = he(sq_sum, len(vals))
        root = isqrt_i(mean_sq)
        return {
            "task_id": tid,
            "status": "valid",
            "gcp_count": len(vals),
            "max_err_cm": peak,
            "rmse_cm": root,
            "within_spec": root <= cap,
        }

    CHECK_FNS = {
        "onet-18262-design-implement-strategies-collection-analysis": fn_check_gstr,
        "onet-18270-manage-analyze-data-obtained-remote": fn_check_rsm,
        "onet-18271-monitor-quality-remote-sensing-data": fn_check_rsq,
        "onet-18279-compare-crop-yield-maps-maps": fn_check_crop,
        "onet-18282-identify-spatial-coordinates-remote-sensing": fn_check_gps,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Develop or maintain geospatial information databases": "onet-16993-develop-maintain-geospatial-databases",
  "Program and use computers to store, process, and analyze data": "onet-174-program-use-computers-store-process",
  "Conduct validation or qualification tests of new or existing processes, equipment": "onet-18127-conduct-validation-qualification-tests-new",
  "Develop validation master plans, process flow diagrams, test cases, or standard operating procedures": "onet-18129-develop-validation-master-plans-process",
  "Analyze validation test data to determine whether systems or processes have met validation criteria or": "onet-18131-analyze-validation-test-data-whether",
  "Conduct audits of validation or performance qualification processes to ensure compliance": "onet-18132-conduct-audits-validation-performance-qualificati",
  "Create, populate, or maintain databases for tracking validation activities, test results, or validated systems": "onet-18133-create-populate-maintain-databases-tracking",
  "Prepare detailed reports or design statements": "onet-18137-prepare-detailed-reports-design-statements",
  "Analyze, interpret, or create graphical representations of energy data, using engineering software": "onet-18159-analyze-interpret-create-graphical-representation",
  "Estimate costs, production times, or staffing requirements for new designs": "onet-18174-estimate-costs-production-times-staffing",
  "Prepare documentation for new manufacturing processes or engineering procedures": "onet-18178-prepare-documentation-new-manufacturing-engineeri",
  "Prepare reports summarizing information or trends related to manufacturing performance": "onet-18182-prepare-reports-summarizing-trends-manufacturing",
  "Analyze data acquired from aircraft, satellites, or ground-based platforms": "onet-18256-analyze-data-acquired-aircraft-satellites",
  "Develop or build databases for remote sensing or related geospatial project information": "onet-18257-develop-build-databases-remote-sensing",
  "Organize and maintain geospatial data and associated documentation": "onet-18260-organize-maintain-geospatial-data-associated",
  "Design or implement strategies for collection, analysis, or display of geographic data": "onet-18262-design-implement-strategies-collection-analysis",
  "Manage or analyze data obtained from remote sensing systems to obtain meaningful results": "onet-18270-manage-analyze-data-obtained-remote",
  "Monitor quality of remote sensing data collection operations": "onet-18271-monitor-quality-remote-sensing-data",
  "Compare crop yield maps with maps of soil test data, chemical application patterns": "onet-18279-compare-crop-yield-maps-maps",
  "Identify spatial coordinates, using remote sensing and Global Positioning System (GPS) data": "onet-18282-identify-spatial-coordinates-remote-sensing"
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
