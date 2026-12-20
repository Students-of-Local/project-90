#!/usr/bin/env python3
"""Deterministic renderer for onet-16993-develop-maintain-geospatial-databases."""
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

    def fn_render_gdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ly = u.int_in(d["layers"], 1, 1000)
        fp = u.int_in(d["features_per_layer"], 1, 10**6)
        ig = u.int_in(d["invalid_geoms"], 0, 10**8)
        me = u.int_in(d["max_err_bps"], 0, 10000)
        if None in (ly, fp, ig, me) or ig > ly * fp:
            return u.inv(tid, "bad_input")
        tot = ly * fp
        err_bps = u.div_he(ig * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_features": tot,
            "err_bps": err_bps,
            "clean": err_bps <= me,
        }

    def fn_render_cproc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["records"], 1, 10**9)
        bp = u.int_in(d["bytes_per_rec"], 1, 100000)
        op = u.int_in(d["ops_per_sec"], 1, 10**8)
        bs = u.int_in(d["budget_sec"], 1, 10**6)
        if None in (rc, bp, op, bs):
            return u.inv(tid, "bad_input")
        kib = (rc * bp + 1023) // 1024
        est_sec = (rc + op - 1) // op
        return {
            "task_id": tid,
            "status": "valid",
            "size_kib": kib,
            "est_sec": est_sec,
            "within_sla": est_sec <= bs,
        }

    def fn_render_vqual(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iq = u.int_in(d["iq_pass"], 0, 10000)
        oq = u.int_in(d["oq_pass"], 0, 10000)
        pq = u.int_in(d["pq_pass"], 0, 10000)
        tt = u.int_in(d["total_tests"], 1, 30000)
        if None in (iq, oq, pq, tt) or iq + oq + pq > tt:
            return u.inv(tid, "bad_input")
        passed = iq + oq + pq
        rate = u.div_he(passed * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "passed_total": passed,
            "failed_total": tt - passed,
            "pass_bps": rate,
            "qualified": passed == tt,
        }

    def fn_render_vplan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["sops"], 1, 500)
        tc = u.int_in(d["test_cases"], 1, 10000)
        hs = u.int_in(d["hrs_per_sop"], 1, 200)
        mc = u.int_in(d["min_per_case"], 1, 240)
        if None in (sp, tc, hs, mc):
            return u.inv(tid, "bad_input")
        sop_min = sp * hs * 60
        tc_min = tc * mc
        tot_min = sop_min + tc_min
        return {
            "task_id": tid,
            "status": "valid",
            "sop_min": sop_min,
            "case_min": tc_min,
            "total_min": tot_min,
            "workdays_8h": (tot_min + 479) // 480,
        }

    def fn_render_vcrit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs"], 1, 10000)
        ok = u.int_in(d["in_spec_runs"], 0, 10000)
        ck = u.int_in(d["cpk_x100"], 0, 1000)
        mc = u.int_in(d["min_cpk_x100"], 1, 1000)
        if None in (rn, ok, ck, mc) or ok > rn:
            return u.inv(tid, "bad_input")
        yld = u.div_he(ok * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "yield_bps": yld,
            "cpk_ok": ck >= mc,
            "validated": (ok == rn) and (ck >= mc),
        }

    RENDER_FNS = {
        "onet-16993-develop-maintain-geospatial-databases": fn_render_gdb,
        "onet-174-program-use-computers-store-process": fn_render_cproc,
        "onet-18127-conduct-validation-qualification-tests-new": fn_render_vqual,
        "onet-18129-develop-validation-master-plans-process": fn_render_vplan,
        "onet-18131-analyze-validation-test-data-whether": fn_render_vcrit,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_vaud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clauses"], 1, 1000)
        ok = u.int_in(d["compliant_clauses"], 0, 1000)
        mj = u.int_in(d["major_nc"], 0, 1000)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (cl, ok, mj, mb) or ok > cl or mj > (cl - ok):
            return u.inv(tid, "bad_input")
        bps = u.div_he(ok * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "non_compliant": cl - ok,
            "compliance_bps": bps,
            "audit_pass": (mj == 0) and (bps >= mb),
        }

    def fn_render_vdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sy = u.int_in(d["systems"], 1, 10000)
        vs = u.int_in(d["validated_systems"], 0, 10000)
        ex = u.int_in(d["expired_systems"], 0, 10000)
        if None in (sy, vs, ex) or vs > sy or ex > vs:
            return u.inv(tid, "bad_input")
        active = vs - ex
        cov = u.div_he(active * 10000, sy)
        return {
            "task_id": tid,
            "status": "valid",
            "active_validated": active,
            "unvalidated": sy - active,
            "active_bps": cov,
        }

    def fn_render_dstmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["req_count"], 1, 10000)
        tc = u.int_in(d["traced_count"], 0, 10000)
        tb = u.int_in(d["open_tbds"], 0, 10000)
        if None in (rc, tc, tb) or tc > rc:
            return u.inv(tid, "bad_input")
        tr_bps = u.div_he(tc * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "untraced_count": rc - tc,
            "trace_bps": tr_bps,
            "release_ready": (tc == rc) and (tb == 0),
        }

    def fn_render_egraph(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["peak_kw"], 1, 10**7)
        av = u.int_in(d["avg_kw"], 0, 10**7)
        hr = u.int_in(d["hours"], 1, 8784)
        ck = u.int_in(d["cents_per_kwh"], 1, 10000)
        if None in (pk, av, hr, ck) or av > pk:
            return u.inv(tid, "bad_input")
        lf_bps = u.div_he(av * 10000, pk)
        kwh = av * hr
        return {
            "task_id": tid,
            "status": "valid",
            "load_factor_bps": lf_bps,
            "total_kwh": kwh,
            "energy_cost_cents": kwh * ck,
        }

    def fn_render_dcost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 10**6)
        mp = u.int_in(d["min_per_unit"], 1, 10000)
        sm = u.int_in(d["shift_min"], 60, 1440)
        hc = u.int_in(d["hourly_cents"], 1, 10**7)
        if None in (un, mp, sm, hc):
            return u.inv(tid, "bad_input")
        tot_min = un * mp
        staff = (tot_min + sm - 1) // sm
        labor_c = u.div_he(tot_min * hc, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": tot_min,
            "staff_shifts": staff,
            "labor_cents": labor_c,
        }

    RENDER_FNS = {
        "onet-18132-conduct-audits-validation-performance-qualificati": fn_render_vaud,
        "onet-18133-create-populate-maintain-databases-tracking": fn_render_vdb,
        "onet-18137-prepare-detailed-reports-design-statements": fn_render_dstmt,
        "onet-18159-analyze-interpret-create-graphical-representation": fn_render_egraph,
        "onet-18174-estimate-costs-production-times-staffing": fn_render_dcost,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_mdoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps"], 1, 1000)
        sn = u.int_in(d["safety_notes"], 0, 500)
        dr = u.int_in(d["drawings"], 0, 500)
        rv = u.int_in(d["reviewers"], 1, 50)
        if None in (st, sn, dr, rv):
            return u.inv(tid, "bad_input")
        pages = (st + 9) // 10 + dr
        review_min = (st * 2 + sn * 3 + dr * 5) * rv
        return {
            "task_id": tid,
            "status": "valid",
            "est_pages": pages,
            "review_min": review_min,
            "has_safety": sn > 0,
        }

    def fn_render_mtrend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        av = u.int_in(d["avail_bps"], 0, 10000)
        pf = u.int_in(d["perf_bps"], 0, 10000)
        ql = u.int_in(d["qual_bps"], 0, 10000)
        tg = u.int_in(d["target_oee_bps"], 0, 10000)
        if None in (av, pf, ql, tg):
            return u.inv(tid, "bad_input")
        oee = u.div_he(av * pf * ql, 100000000)
        return {
            "task_id": tid,
            "status": "valid",
            "oee_bps": oee,
            "gap_bps": oee - tg,
            "meets_target": oee >= tg,
        }

    def fn_render_sat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sw = u.int_in(d["swath_m"], 10, 10**6)
        tr = u.int_in(d["track_m"], 10, 10**6)
        px = u.int_in(d["pixel_m"], 1, 1000)
        bd = u.int_in(d["bands"], 1, 256)
        if None in (sw, tr, px, bd):
            return u.inv(tid, "bad_input")
        cols = (sw + px - 1) // px
        rows = (tr + px - 1) // px
        samples = cols * rows * bd
        return {
            "task_id": tid,
            "status": "valid",
            "cols": cols,
            "rows": rows,
            "total_samples": samples,
        }

    def fn_render_rsdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["scenes"], 1, 10**6)
        mb = u.int_in(d["mb_per_scene"], 1, 100000)
        rp = u.int_in(d["replicas"], 1, 10)
        cg = u.int_in(d["cap_gb"], 1, 10**7)
        if None in (sc, mb, rp, cg):
            return u.inv(tid, "bad_input")
        req_mb = sc * mb * rp
        req_gb = (req_mb + 999) // 1000
        return {
            "task_id": tid,
            "status": "valid",
            "total_mb": req_mb,
            "required_gb": req_gb,
            "fits_capacity": req_gb <= cg,
        }

    def fn_render_gorg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["datasets"], 1, 100000)
        wm = u.int_in(d["with_metadata"], 0, 100000)
        cv = u.int_in(d["crs_valid"], 0, 100000)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (ds, wm, cv, mb) or wm > ds or cv > ds:
            return u.inv(tid, "bad_input")
        meta_bps = u.div_he(wm * 10000, ds)
        crs_bps = u.div_he(cv * 10000, ds)
        return {
            "task_id": tid,
            "status": "valid",
            "meta_bps": meta_bps,
            "crs_bps": crs_bps,
            "compliant": (meta_bps >= mb) and (crs_bps >= mb),
        }

    RENDER_FNS = {
        "onet-18178-prepare-documentation-new-manufacturing-engineeri": fn_render_mdoc,
        "onet-18182-prepare-reports-summarizing-trends-manufacturing": fn_render_mtrend,
        "onet-18256-analyze-data-acquired-aircraft-satellites": fn_render_sat,
        "onet-18257-develop-build-databases-remote-sensing": fn_render_rsdb,
        "onet-18260-organize-maintain-geospatial-data-associated": fn_render_gorg,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_gstr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["area_km2"], 1, 10**7)
        gr = u.int_in(d["grid_km2"], 1, 10**6)
        mc = u.int_in(d["min_per_cell"], 1, 1440)
        cr = u.int_in(d["crews"], 1, 100)
        if None in (ar, gr, mc, cr):
            return u.inv(tid, "bad_input")
        cells = (ar + gr - 1) // gr
        tot_min = cells * mc
        per_crew = (tot_min + cr - 1) // cr
        return {
            "task_id": tid,
            "status": "valid",
            "grid_cells": cells,
            "total_min": tot_min,
            "min_per_crew": per_crew,
        }

    def fn_render_rsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ni = u.int_in(d["nir_val"], 0, 100000)
        rd = u.int_in(d["red_val"], 0, 100000)
        mn = u.int_in(d["min_ndvi_x1000"], -1000, 1000)
        if None in (ni, rd, mn) or ni + rd < 1:
            return u.inv(tid, "bad_input")
        ndvi = u.div_he((ni - rd) * 1000, ni + rd)
        return {
            "task_id": tid,
            "status": "valid",
            "ndvi_x1000": ndvi,
            "vegetated": ndvi >= mn,
        }

    def fn_render_rsq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["frames_total"], 1, 100000)
        cf = u.int_in(d["cloud_frames"], 0, 100000)
        df = u.int_in(d["dropped_frames"], 0, 100000)
        mb = u.int_in(d["max_bad_bps"], 0, 10000)
        if None in (ft, cf, df, mb) or cf + df > ft:
            return u.inv(tid, "bad_input")
        bad = cf + df
        usable = ft - bad
        bad_bps = u.div_he(bad * 10000, ft)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_frames": usable,
            "bad_bps": bad_bps,
            "acceptable": bad_bps <= mb,
        }

    def fn_render_crop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        by = u.int_in(d["base_yield_kg"], 1, 10**8)
        ty = u.int_in(d["treated_yield_kg"], 0, 10**8)
        cc = u.int_in(d["cost_cents"], 0, 10**12)
        pk = u.int_in(d["price_per_kg_cents"], 1, 10**7)
        if None in (by, ty, cc, pk):
            return u.inv(tid, "bad_input")
        gain_kg = ty - by
        rev_delta = gain_kg * pk
        net_c = rev_delta - cc
        return {
            "task_id": tid,
            "status": "valid",
            "gain_kg": gain_kg,
            "gain_bps": u.div_he(gain_kg * 10000, by),
            "net_cents": net_c,
            "profitable": net_c > 0,
        }

    def fn_render_gps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["errs_cm"]
        mr = u.int_in(d["cap_cm"], 1, 100000)
        if mr is None or not isinstance(raw, list) or not (1 <= len(raw) <= 200):
            return u.inv(tid, "bad_input")
        errs = []
        for x in raw:
            xi = u.int_in(x, 0, 100000)
            if xi is None:
                return u.inv(tid, "bad_input")
            errs.append(xi)
        mse = u.div_he(sum(e * e for e in errs), len(errs))
        # integer sqrt floor of mse
        rmse = int(mse ** 0.5)
        while (rmse + 1) * (rmse + 1) <= mse:
            rmse += 1
        while rmse * rmse > mse:
            rmse -= 1
        return {
            "task_id": tid,
            "status": "valid",
            "gcp_count": len(errs),
            "max_err_cm": max(errs),
            "rmse_cm": rmse,
            "within_spec": rmse <= mr,
        }

    RENDER_FNS = {
        "onet-18262-design-implement-strategies-collection-analysis": fn_render_gstr,
        "onet-18270-manage-analyze-data-obtained-remote": fn_render_rsm,
        "onet-18271-monitor-quality-remote-sensing-data": fn_render_rsq,
        "onet-18279-compare-crop-yield-maps-maps": fn_render_crop,
        "onet-18282-identify-spatial-coordinates-remote-sensing": fn_render_gps,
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
