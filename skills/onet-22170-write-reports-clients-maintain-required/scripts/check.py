#!/usr/bin/env python3
"""Clean-room independent verifier for onet-22170-write-reports-clients-maintain-required."""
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
  "onet-22170-write-reports-clients-maintain-required": "onet-22170-write-reports-clients-maintain-required",
  "onet-22224-write-prepare-detailed-clinical-neuropsychologica": "onet-22224-write-prepare-detailed-clinical-neuropsychologica",
  "onet-22226-prepare-reports-statistics-charts-graphs": "onet-22226-prepare-reports-statistics-charts-graphs",
  "onet-22238-record-exact-locations-conditions-artifacts": "onet-22238-record-exact-locations-conditions-artifacts",
  "onet-22246-create-data-records-use-describing": "onet-22246-create-data-records-use-describing",
  "onet-22264-compile-log-record-testing-operational": "onet-22264-compile-log-record-testing-operational",
  "onet-22267-prepare-review-professional-technical-reports": "onet-22267-prepare-review-professional-technical-reports",
  "onet-22269-read-study-reports-order-compile": "onet-22269-read-study-reports-order-compile",
  "onet-22272-assemble-maintain-distribute-library-record": "onet-22272-assemble-maintain-distribute-library-record",
  "onet-22289-compile-data-used-address-environmental": "onet-22289-compile-data-used-address-environmental",
  "onet-22291-evaluate-interpret-seismic-data-aid": "onet-22291-evaluate-interpret-seismic-data-aid",
  "onet-22319-calculate-equipment-operating-factors-radiation": "onet-22319-calculate-equipment-operating-factors-radiation",
  "onet-225-create-prepare-requisition-graphic-narrative": "onet-225-create-prepare-requisition-graphic-narrative",
  "onet-3641-maintain-project-logbook-records-computer": "onet-3641-maintain-project-logbook-records-computer",
  "onet-3644-review-technical-documents-completeness-conformanc": "onet-3644-review-technical-documents-completeness-conformanc",
  "onet-3646-review-plans-schedule": "onet-3646-review-plans-schedule",
  "onet-3654-produce-environmental-assessment-reports-tabulatin": "onet-3654-produce-environmental-assessment-reports-tabulatin",
  "onet-3658-develop-plans-writing-specifications-establishing": "onet-3658-develop-plans-writing-specifications-establishing",
  "onet-5523-write-drafts-legislative-proposals-prepare": "onet-5523-write-drafts-legislative-proposals-prepare",
  "onet-5524-forecast-political-economic-social-trends": "onet-5524-forecast-political-economic-social-trends"
}
REQ_FIELDS = {
  "onet-22170-write-reports-clients-maintain-required": [
    "clients",
    "reports_sent",
    "forms_ok"
  ],
  "onet-22224-write-prepare-detailed-clinical-neuropsychologica": [
    "raw_score",
    "mean_val",
    "sd_val"
  ],
  "onet-22226-prepare-reports-statistics-charts-graphs": [
    "pop_base",
    "pop_now",
    "years"
  ],
  "onet-22238-record-exact-locations-conditions-artifacts": [
    "artifacts",
    "geotagged",
    "intact_cnt"
  ],
  "onet-22246-create-data-records-use-describing": [
    "records",
    "coded",
    "missing_key"
  ],
  "onet-22264-compile-log-record-testing-operational": [
    "runs",
    "valid_runs",
    "uptime_min",
    "sched_min"
  ],
  "onet-22267-prepare-review-professional-technical-reports": [
    "samples",
    "retested",
    "pass_cnt"
  ],
  "onet-22269-read-study-reports-order-compile": [
    "cores",
    "assay_ppm",
    "cutoff_ppm"
  ],
  "onet-22272-assemble-maintain-distribute-library-record": [
    "items",
    "cataloged",
    "checked_out"
  ],
  "onet-22289-compile-data-used-address-environmental": [
    "water_m",
    "min_water",
    "clay_cm",
    "min_clay"
  ],
  "onet-22291-evaluate-interpret-seismic-data-aid": [
    "p_ms",
    "s_ms",
    "vel_ms"
  ],
  "onet-22319-calculate-equipment-operating-factors-radiation": [
    "kv",
    "ma",
    "ms_exp",
    "max_mas_x10"
  ],
  "onet-225-create-prepare-requisition-graphic-narrative": [
    "res_ha",
    "com_ha",
    "ind_ha",
    "green_ha"
  ],
  "onet-3641-maintain-project-logbook-records-computer": [
    "entries",
    "dated",
    "backed_up"
  ],
  "onet-3644-review-technical-documents-completeness-conformanc": [
    "checks",
    "passed",
    "majors"
  ],
  "onet-3646-review-plans-schedule": [
    "task_hrs",
    "crew_hrs_day",
    "cap_days"
  ],
  "onet-3654-produce-environmental-assessment-reports-tabulatin": [
    "sites",
    "exceed_cnt",
    "tables_cnt"
  ],
  "onet-3658-develop-plans-writing-specifications-establishing": [
    "mat_cents",
    "staff_hrs",
    "rate_cents",
    "fac_cents"
  ],
  "onet-5523-write-drafts-legislative-proposals-prepare": [
    "clauses",
    "reviewed",
    "fiscal_ok"
  ],
  "onet-5524-forecast-political-economic-social-trends": [
    "base_idx",
    "delta_bps",
    "periods"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-22170-write-reports-clients-maintain-required": [
    "clients",
    "forms_ok",
    "reports_sent"
  ],
  "onet-22224-write-prepare-detailed-clinical-neuropsychologica": [
    "mean_val",
    "raw_score",
    "sd_val"
  ],
  "onet-22226-prepare-reports-statistics-charts-graphs": [
    "pop_base",
    "pop_now",
    "years"
  ],
  "onet-22238-record-exact-locations-conditions-artifacts": [
    "artifacts",
    "geotagged",
    "intact_cnt"
  ],
  "onet-22246-create-data-records-use-describing": [
    "coded",
    "missing_key",
    "records"
  ],
  "onet-22264-compile-log-record-testing-operational": [
    "runs",
    "sched_min",
    "uptime_min",
    "valid_runs"
  ],
  "onet-22267-prepare-review-professional-technical-reports": [
    "pass_cnt",
    "retested",
    "samples"
  ],
  "onet-22269-read-study-reports-order-compile": [
    "assay_ppm",
    "cores",
    "cutoff_ppm"
  ],
  "onet-22272-assemble-maintain-distribute-library-record": [
    "cataloged",
    "checked_out",
    "items"
  ],
  "onet-22289-compile-data-used-address-environmental": [
    "clay_cm",
    "min_clay",
    "min_water",
    "water_m"
  ],
  "onet-22291-evaluate-interpret-seismic-data-aid": [
    "p_ms",
    "s_ms",
    "vel_ms"
  ],
  "onet-22319-calculate-equipment-operating-factors-radiation": [
    "kv",
    "ma",
    "max_mas_x10",
    "ms_exp"
  ],
  "onet-225-create-prepare-requisition-graphic-narrative": [
    "com_ha",
    "green_ha",
    "ind_ha",
    "res_ha"
  ],
  "onet-3641-maintain-project-logbook-records-computer": [
    "backed_up",
    "dated",
    "entries"
  ],
  "onet-3644-review-technical-documents-completeness-conformanc": [
    "checks",
    "majors",
    "passed"
  ],
  "onet-3646-review-plans-schedule": [
    "cap_days",
    "crew_hrs_day",
    "task_hrs"
  ],
  "onet-3654-produce-environmental-assessment-reports-tabulatin": [
    "exceed_cnt",
    "sites",
    "tables_cnt"
  ],
  "onet-3658-develop-plans-writing-specifications-establishing": [
    "fac_cents",
    "mat_cents",
    "rate_cents",
    "staff_hrs"
  ],
  "onet-5523-write-drafts-legislative-proposals-prepare": [
    "clauses",
    "fiscal_ok",
    "reviewed"
  ],
  "onet-5524-forecast-political-economic-social-trends": [
    "base_idx",
    "delta_bps",
    "periods"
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

    def fn_check_crpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["clients"], 1, 10000)
        r = u.int_in(d["reports_sent"], 0, 10000)
        f = u.int_in(d["forms_ok"], 0, 10000)
        if any(x is None for x in (n, r, f)) or r > n or f > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_rpts": n - r,
            "pending_forms": n - f,
            "compliant": (n == r) and (n == f),
        }

    def fn_check_nrpt(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["raw_score"], 0, 500)
        m = u.int_in(d["mean_val"], 1, 500)
        s = u.int_in(d["sd_val"], 1, 100)
        if any(v is None for v in (x, m, s)):
            return u.inv(tid, "bad_input")
        z = rhe((x - m) * 100, s)
        if z <= -150:
            b = "impaired"
        elif z < -50:
            b = "low_avg"
        else:
            b = "average"
        return {
            "task_id": tid,
            "status": "valid",
            "z_x100": z,
            "band": b,
        }

    def fn_check_pstd(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["pop_base"], 1, 10**9)
        n = u.int_in(d["pop_now"], 0, 10**9)
        y = u.int_in(d["years"], 1, 100)
        if any(x is None for x in (b, n, y)):
            return u.inv(tid, "bad_input")
        diff = n - b
        return {
            "task_id": tid,
            "status": "valid",
            "net_change": diff,
            "pct_bps": rhe(diff * 10000, b),
            "avg_per_yr": rhe(diff, y),
        }

    def fn_check_alog(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["artifacts"], 1, 100000)
        g = u.int_in(d["geotagged"], 0, 100000)
        i = u.int_in(d["intact_cnt"], 0, 100000)
        if any(v is None for v in (n, g, i)) or g > n or i > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "untagged": n - g,
            "intact_bps": he(i * 10000, n),
            "fully_logged": n == g,
        }

    def fn_check_sdat(tid, d, u):
        def rhe(n, q):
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
        n = u.int_in(d["records"], 1, 10**6)
        c = u.int_in(d["coded"], 0, 10**6)
        m = u.int_in(d["missing_key"], 0, 10**6)
        if any(x is None for x in (n, c, m)) or c > n or m > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded": n - c,
            "coded_bps": rhe(c * 10000, n),
            "ready": (c == n) and (m == 0),
        }

    CHECK_FNS = {
        "onet-22170-write-reports-clients-maintain-required": fn_check_crpt,
        "onet-22224-write-prepare-detailed-clinical-neuropsychologica": fn_check_nrpt,
        "onet-22226-prepare-reports-statistics-charts-graphs": fn_check_pstd,
        "onet-22238-record-exact-locations-conditions-artifacts": fn_check_alog,
        "onet-22246-create-data-records-use-describing": fn_check_sdat,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_olog(tid, d, u):
        def rhe(n, q):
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
        r = u.int_in(d["runs"], 1, 100000)
        v = u.int_in(d["valid_runs"], 0, 100000)
        u_m = u.int_in(d["uptime_min"], 0, 10**6)
        s_m = u.int_in(d["sched_min"], 1, 10**6)
        if any(x is None for x in (r, v, u_m, s_m)) or v > r or u_m > s_m:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": rhe(v * 10000, r),
            "uptime_bps": rhe(u_m * 10000, s_m),
            "downtime_min": s_m - u_m,
        }

    def fn_check_srpt(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["samples"], 1, 100000)
        r = u.int_in(d["retested"], 0, 100000)
        p = u.int_in(d["pass_cnt"], 0, 100000)
        if any(v is None for v in (n, r, p)) or r > n or p > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": n - p,
            "retest_bps": he(r * 10000, n),
            "pass_bps": he(p * 10000, n),
        }

    def fn_check_gprp(tid, d, u):
        def rhe(n, q):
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
        n = u.int_in(d["cores"], 1, 10000)
        seq = d["assay_ppm"]
        cut = u.int_in(d["cutoff_ppm"], 1, 10**6)
        if n is None or cut is None or type(seq) is not list or len(seq) != n or n > 200:
            return u.inv(tid, "bad_input")
        s = 0
        hits = 0
        for item in seq:
            v = u.int_in(item, 0, 10**6)
            if v is None:
                return u.inv(tid, "bad_input")
            s += v
            if v >= cut:
                hits += 1
        return {
            "task_id": tid,
            "status": "valid",
            "ore_cores": hits,
            "avg_ppm": rhe(s, n),
            "viable": 2 * hits >= n,
        }

    def fn_check_lsys(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["items"], 1, 10**7)
        c = u.int_in(d["cataloged"], 0, 10**7)
        o = u.int_in(d["checked_out"], 0, 10**7)
        if any(x is None for x in (n, c, o)) or c > n or o > c:
            return u.inv(tid, "bad_input")
        rate = he(o * 10000, c) if c >= 1 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "uncataloged": n - c,
            "on_shelf": c - o,
            "circ_bps": rate,
        }

    def fn_check_lfil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["water_m"], 0, 500)
        mw = u.int_in(d["min_water"], 1, 500)
        c = u.int_in(d["clay_cm"], 0, 2000)
        mc = u.int_in(d["min_clay"], 1, 2000)
        if any(v is None for v in (w, mw, c, mc)):
            return u.inv(tid, "bad_input")
        dw = w - mw
        dc = c - mc
        return {
            "task_id": tid,
            "status": "valid",
            "water_margin": dw,
            "clay_margin": dc,
            "suitable": (dw >= 0) and (dc >= 0),
        }

    CHECK_FNS = {
        "onet-22264-compile-log-record-testing-operational": fn_check_olog,
        "onet-22267-prepare-review-professional-technical-reports": fn_check_srpt,
        "onet-22269-read-study-reports-order-compile": fn_check_gprp,
        "onet-22272-assemble-maintain-distribute-library-record": fn_check_lsys,
        "onet-22289-compile-data-used-address-environmental": fn_check_lfil,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_sei(tid, d, u):
        def rhe(n, q):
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
        p = u.int_in(d["p_ms"], 0, 10**6)
        s = u.int_in(d["s_ms"], 1, 10**6)
        v = u.int_in(d["vel_ms"], 1000, 15000)
        if any(x is None for x in (p, s, v)) or s <= p:
            return u.inv(tid, "bad_input")
        dt = s - p
        return {
            "task_id": tid,
            "status": "valid",
            "lag_ms": dt,
            "est_dist_m": rhe(dt * v, 1000),
        }

    def fn_check_rad(tid, d, u):
        def he(n, q):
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
        k = u.int_in(d["kv"], 20, 300)
        a = u.int_in(d["ma"], 1, 1000)
        t = u.int_in(d["ms_exp"], 1, 10000)
        cap = u.int_in(d["max_mas_x10"], 1, 100000)
        if any(v is None for v in (k, a, t, cap)):
            return u.inv(tid, "bad_input")
        dose = he(a * t, 100)
        pw = he(k * a, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "mas_x10": dose,
            "power_kw": pw,
            "within_cap": dose <= cap,
        }

    def fn_check_luse(tid, d, u):
        def rhe(n, q):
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
        a = u.int_in(d["res_ha"], 0, 10**6)
        b = u.int_in(d["com_ha"], 0, 10**6)
        c = u.int_in(d["ind_ha"], 0, 10**6)
        g = u.int_in(d["green_ha"], 0, 10**6)
        if any(x is None for x in (a, b, c, g)) or a + b + c + g <= 0:
            return u.inv(tid, "bad_input")
        s = a + b + c + g
        pct = rhe(g * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "total_ha": s,
            "green_bps": pct,
            "meets_green": pct >= 2000,
        }

    def fn_check_plog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["entries"], 1, 100000)
        dt = u.int_in(d["dated"], 0, 100000)
        b = d["backed_up"]
        if n is None or dt is None or dt > n or type(b) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "undated": n - dt,
            "audit_ok": (n == dt) and b,
        }

    def fn_check_dcnf(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["checks"], 1, 10000)
        ok = u.int_in(d["passed"], 0, 10000)
        m = u.int_in(d["majors"], 0, 10000)
        if any(x is None for x in (n, ok, m)) or ok > n or m > n - ok:
            return u.inv(tid, "bad_input")
        rate = he(ok * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": n - ok,
            "pass_bps": rate,
            "conforms": (m == 0) and (rate >= 9500),
        }

    CHECK_FNS = {
        "onet-22291-evaluate-interpret-seismic-data-aid": fn_check_sei,
        "onet-22319-calculate-equipment-operating-factors-radiation": fn_check_rad,
        "onet-225-create-prepare-requisition-graphic-narrative": fn_check_luse,
        "onet-3641-maintain-project-logbook-records-computer": fn_check_plog,
        "onet-3644-review-technical-documents-completeness-conformanc": fn_check_dcnf,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_wsch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["task_hrs"]
        cap_h = u.int_in(d["crew_hrs_day"], 1, 2000)
        lim_d = u.int_in(d["cap_days"], 1, 3650)
        if cap_h is None or lim_d is None or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        vals = []
        for item in seq:
            v = u.int_in(item, 1, 10000)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        s = sum(vals)
        q, rem = divmod(s, cap_h)
        nd = q + (1 if rem else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "total_hrs": s,
            "days_needed": nd,
            "fits_sched": nd <= lim_d,
        }

    def fn_check_easm(tid, d, u):
        def rhe(n, q):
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
        s = u.int_in(d["sites"], 1, 10000)
        e = u.int_in(d["exceed_cnt"], 0, 10000)
        t = u.int_in(d["tables_cnt"], 0, 1000)
        if any(x is None for x in (s, e, t)) or e > s:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_sites": s - e,
            "exceed_bps": rhe(e * 10000, s),
            "no_impact": (e == 0) and (t > 0),
        }

    def fn_check_wpln2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mat_cents"], 0, 10**11)
        h = u.int_in(d["staff_hrs"], 1, 100000)
        r = u.int_in(d["rate_cents"], 1, 10**7)
        f = u.int_in(d["fac_cents"], 0, 10**11)
        if any(v is None for v in (m, h, r, f)):
            return u.inv(tid, "bad_input")
        l_c = h * r
        return {
            "task_id": tid,
            "status": "valid",
            "labor_cents": l_c,
            "plan_total": m + f + l_c,
        }

    def fn_check_ldrf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clauses"], 1, 5000)
        r = u.int_in(d["reviewed"], 0, 5000)
        f = d["fiscal_ok"]
        if c is None or r is None or r > c or type(f) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_clauses": c - r,
            "ready_introduce": (c == r) and f,
        }

    def fn_check_tfrc(tid, d, u):
        def rhe(n, q):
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
        val = u.int_in(d["base_idx"], 100, 10**6)
        bps = u.int_in(d["delta_bps"], -3000, 3000)
        n = u.int_in(d["periods"], 1, 20)
        if any(x is None for x in (val, bps, n)):
            return u.inv(tid, "bad_input")
        out = val
        mult = 10000 + bps
        k = 0
        while k < n:
            out = rhe(out * mult, 10000)
            k += 1
        return {
            "task_id": tid,
            "status": "valid",
            "proj_idx": out,
            "net_delta": out - val,
            "rising": out > val,
        }

    CHECK_FNS = {
        "onet-3646-review-plans-schedule": fn_check_wsch,
        "onet-3654-produce-environmental-assessment-reports-tabulatin": fn_check_easm,
        "onet-3658-develop-plans-writing-specifications-establishing": fn_check_wpln2,
        "onet-5523-write-drafts-legislative-proposals-prepare": fn_check_ldrf,
        "onet-5524-forecast-political-economic-social-trends": fn_check_tfrc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Write reports on clients and maintain required paperwork": "onet-22170-write-reports-clients-maintain-required",
  "Write or prepare detailed clinical neuropsychological reports": "onet-22224-write-prepare-detailed-clinical-neuropsychologica",
  "Prepare reports, using statistics, charts, and graphs, to illustrate planning studies in areas such as population": "onet-22226-prepare-reports-statistics-charts-graphs",
  "Record the exact locations and conditions of artifacts uncovered in diggings or surveys": "onet-22238-record-exact-locations-conditions-artifacts",
  "Create data records for use in describing and analyzing social patterns and processes": "onet-22246-create-data-records-use-describing",
  "Compile, log, or record testing or operational data for review and further analysis": "onet-22264-compile-log-record-testing-operational",
  "Prepare or review professional, technical, or other reports regarding sampling, testing": "onet-22267-prepare-review-professional-technical-reports",
  "Read and study reports in order to compile information and data for geological and geophysical prospecting": "onet-22269-read-study-reports-order-compile",
  "Assemble, maintain, or distribute information for library or record systems": "onet-22272-assemble-maintain-distribute-library-record",
  "Compile data used to address environmental issues, such as the suitability of potential landfill sites": "onet-22289-compile-data-used-address-environmental",
  "Evaluate and interpret seismic data with the aid of computers": "onet-22291-evaluate-interpret-seismic-data-aid",
  "Calculate equipment operating factors": "onet-22319-calculate-equipment-operating-factors-radiation",
  "Create, prepare, or requisition graphic or narrative reports on land use data": "onet-225-create-prepare-requisition-graphic-narrative",
  "Maintain project logbook records or computer program files": "onet-3641-maintain-project-logbook-records-computer",
  "Review technical documents to ensure completeness and conformance to requirements": "onet-3644-review-technical-documents-completeness-conformanc",
  "Review work plans to schedule activities": "onet-3646-review-plans-schedule",
  "Produce environmental assessment reports, tabulating data and preparing charts, graphs, or sketches": "onet-3654-produce-environmental-assessment-reports-tabulatin",
  "Develop work plans, including writing specifications or establishing material, manpower, or facilities needs": "onet-3658-develop-plans-writing-specifications-establishing",
  "Write drafts of legislative proposals, and prepare speeches, correspondence, and policy papers for governmental use": "onet-5523-write-drafts-legislative-proposals-prepare",
  "Forecast political, economic, and social trends": "onet-5524-forecast-political-economic-social-trends"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
