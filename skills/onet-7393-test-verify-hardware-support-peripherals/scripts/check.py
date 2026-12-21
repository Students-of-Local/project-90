#!/usr/bin/env python3
"""Clean-room independent verifier for onet-7393-test-verify-hardware-support-peripherals."""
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
  "onet-7393-test-verify-hardware-support-peripherals": "onet-7393-test-verify-hardware-support-peripherals",
  "onet-7394-monitor-functioning-equipment-make-modifications": "onet-7394-monitor-functioning-equipment-make-modifications",
  "onet-7402-write-detailed-functional-specifications-document": "onet-7402-write-detailed-functional-specifications-document",
  "onet-7406-evaluate-factors-reporting-formats-required": "onet-7406-evaluate-factors-reporting-formats-required",
  "onet-7488-evaluate-food-processing-storage-operations": "onet-7488-evaluate-food-processing-storage-operations",
  "onet-7492-develop-food-standards-production-specifications": "onet-7492-develop-food-standards-production-specifications",
  "onet-7525-analyze-research-data-its-significance": "onet-7525-analyze-research-data-its-significance",
  "onet-7531-develop-instrumentation-software-astronomical-obse": "onet-7531-develop-instrumentation-software-astronomical-obse",
  "onet-7548-review-classify-record-survey-data": "onet-7548-review-classify-record-survey-data",
  "onet-7550-conduct-surveys-collect-data-methods": "onet-7550-conduct-surveys-collect-data-methods",
  "onet-7553-monitor-evaluate-survey-progress-performance": "onet-7553-monitor-evaluate-survey-progress-performance",
  "onet-7554-produce-documentation-questionnaire-development-pr": "onet-7554-produce-documentation-questionnaire-development-pr",
  "onet-7555-specify-details-survey-projects-sources": "onet-7555-specify-details-survey-projects-sources",
  "onet-7559-write-training-manuals-used-survey": "onet-7559-write-training-manuals-used-survey",
  "onet-7560-develop-implement-employee-selection-placement": "onet-7560-develop-implement-employee-selection-placement",
  "onet-7563-write-reports-research-findings-implications": "onet-7563-write-reports-research-findings-implications",
  "onet-7572-analyze-data-statistical-methods-applications": "onet-7572-analyze-data-statistical-methods-applications",
  "onet-7579-record-compile-test-results-prepare": "onet-7579-record-compile-test-results-prepare",
  "onet-8980-analyze-new-medical-forecast-likely": "onet-8980-analyze-new-medical-forecast-likely",
  "onet-9001-analyze-product-failure-data-laboratory": "onet-9001-analyze-product-failure-data-laboratory"
}
REQ_FIELDS = {
  "onet-7393-test-verify-hardware-support-peripherals": [
    "units",
    "passed",
    "min_bps"
  ],
  "onet-7394-monitor-functioning-equipment-make-modifications": [
    "val",
    "target",
    "tol"
  ],
  "onet-7402-write-detailed-functional-specifications-document": [
    "reqs",
    "traced",
    "signed_off"
  ],
  "onet-7406-evaluate-factors-reporting-formats-required": [
    "dev_cents",
    "ops_cents",
    "cap_cents"
  ],
  "onet-7488-evaluate-food-processing-storage-operations": [
    "temp_c_x10",
    "max_c_x10",
    "hum_pct",
    "max_hum"
  ],
  "onet-7492-develop-food-standards-production-specifications": [
    "ph_x10",
    "max_ph",
    "aw_x100",
    "max_aw"
  ],
  "onet-7525-analyze-research-data-its-significance": [
    "diff_x10",
    "se_x10",
    "crit_x10"
  ],
  "onet-7531-develop-instrumentation-software-astronomical-obse": [
    "frames",
    "exp_sec",
    "read_sec",
    "win_sec"
  ],
  "onet-7548-review-classify-record-survey-data": [
    "forms",
    "valid_cnt",
    "dup_cnt"
  ],
  "onet-7550-conduct-surveys-collect-data-methods": [
    "invited",
    "responded",
    "min_bps"
  ],
  "onet-7553-monitor-evaluate-survey-progress-performance": [
    "quota",
    "done",
    "days_left",
    "daily_rate"
  ],
  "onet-7554-produce-documentation-questionnaire-development-pr": [
    "items",
    "piloted",
    "rev_cnt"
  ],
  "onet-7555-specify-details-survey-projects-sources": [
    "pop_size",
    "sample_n",
    "cost_per_n",
    "budget"
  ],
  "onet-7559-write-training-manuals-used-survey": [
    "modules",
    "staff",
    "min_mod"
  ],
  "onet-7560-develop-implement-employee-selection-placement": [
    "applicants",
    "screened",
    "hired",
    "openings"
  ],
  "onet-7563-write-reports-research-findings-implications": [
    "claims",
    "backed",
    "peers_ok"
  ],
  "onet-7572-analyze-data-statistical-methods-applications": [
    "vals"
  ],
  "onet-7579-record-compile-test-results-prepare": [
    "runs",
    "passed",
    "charts"
  ],
  "onet-8980-analyze-new-medical-forecast-likely": [
    "cohort",
    "base_bps",
    "imp_bps"
  ],
  "onet-9001-analyze-product-failure-data-laboratory": [
    "units",
    "failures",
    "hrs_each"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-7393-test-verify-hardware-support-peripherals": [
    "min_bps",
    "passed",
    "units"
  ],
  "onet-7394-monitor-functioning-equipment-make-modifications": [
    "target",
    "tol",
    "val"
  ],
  "onet-7402-write-detailed-functional-specifications-document": [
    "reqs",
    "signed_off",
    "traced"
  ],
  "onet-7406-evaluate-factors-reporting-formats-required": [
    "cap_cents",
    "dev_cents",
    "ops_cents"
  ],
  "onet-7488-evaluate-food-processing-storage-operations": [
    "hum_pct",
    "max_c_x10",
    "max_hum",
    "temp_c_x10"
  ],
  "onet-7492-develop-food-standards-production-specifications": [
    "aw_x100",
    "max_aw",
    "max_ph",
    "ph_x10"
  ],
  "onet-7525-analyze-research-data-its-significance": [
    "crit_x10",
    "diff_x10",
    "se_x10"
  ],
  "onet-7531-develop-instrumentation-software-astronomical-obse": [
    "exp_sec",
    "frames",
    "read_sec",
    "win_sec"
  ],
  "onet-7548-review-classify-record-survey-data": [
    "dup_cnt",
    "forms",
    "valid_cnt"
  ],
  "onet-7550-conduct-surveys-collect-data-methods": [
    "invited",
    "min_bps",
    "responded"
  ],
  "onet-7553-monitor-evaluate-survey-progress-performance": [
    "daily_rate",
    "days_left",
    "done",
    "quota"
  ],
  "onet-7554-produce-documentation-questionnaire-development-pr": [
    "items",
    "piloted",
    "rev_cnt"
  ],
  "onet-7555-specify-details-survey-projects-sources": [
    "budget",
    "cost_per_n",
    "pop_size",
    "sample_n"
  ],
  "onet-7559-write-training-manuals-used-survey": [
    "min_mod",
    "modules",
    "staff"
  ],
  "onet-7560-develop-implement-employee-selection-placement": [
    "applicants",
    "hired",
    "openings",
    "screened"
  ],
  "onet-7563-write-reports-research-findings-implications": [
    "backed",
    "claims",
    "peers_ok"
  ],
  "onet-7572-analyze-data-statistical-methods-applications": [
    "vals"
  ],
  "onet-7579-record-compile-test-results-prepare": [
    "charts",
    "passed",
    "runs"
  ],
  "onet-8980-analyze-new-medical-forecast-likely": [
    "base_bps",
    "cohort",
    "imp_bps"
  ],
  "onet-9001-analyze-product-failure-data-laboratory": [
    "failures",
    "hrs_each",
    "units"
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

    def fn_check_hwv(tid, d, u):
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
        n = u.int_in(d["units"], 1, 100000)
        ok = u.int_in(d["passed"], 0, 100000)
        fl = u.int_in(d["min_bps"], 0, 10000)
        if any(x is None for x in (n, ok, fl)) or ok > n:
            return u.inv(tid, "bad_input")
        bps = rhe(ok * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": n - ok,
            "pass_bps": bps,
            "qualified": bps >= fl,
        }

    def fn_check_eqm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["val"], -10**6, 10**6)
        t = u.int_in(d["target"], -10**6, 10**6)
        tol = u.int_in(d["tol"], 0, 10**6)
        if any(x is None for x in (v, t, tol)):
            return u.inv(tid, "bad_input")
        err = v - t
        mag = -err if err < 0 else err
        return {
            "task_id": tid,
            "status": "valid",
            "drift": err,
            "abs_drift": mag,
            "needs_mod": mag > tol,
        }

    def fn_check_fspc(tid, d, u):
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
        n = u.int_in(d["reqs"], 1, 10000)
        t = u.int_in(d["traced"], 0, 10000)
        s = d["signed_off"]
        if n is None or t is None or t > n or type(s) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "untraced": n - t,
            "trace_bps": he(t * 10000, n),
            "baseline_ok": (n == t) and s,
        }

    def fn_check_rev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["dev_cents"], 0, 10**11)
        b = u.int_in(d["ops_cents"], 0, 10**11)
        c = u.int_in(d["cap_cents"], 1, 10**12)
        if any(v is None for v in (a, b, c)):
            return u.inv(tid, "bad_input")
        s = a + b
        rem = c - s
        return {
            "task_id": tid,
            "status": "valid",
            "total_cents": s,
            "headroom": rem,
            "feasible": rem >= 0,
        }

    def fn_check_fops(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["temp_c_x10"], -400, 1000)
        mt = u.int_in(d["max_c_x10"], -400, 1000)
        h = u.int_in(d["hum_pct"], 0, 100)
        mh = u.int_in(d["max_hum"], 1, 100)
        if any(x is None for x in (t, mt, h, mh)):
            return u.inv(tid, "bad_input")
        t_ok = t <= mt
        h_ok = h <= mh
        return {
            "task_id": tid,
            "status": "valid",
            "temp_ok": t_ok,
            "hum_ok": h_ok,
            "storage_safe": t_ok and h_ok,
        }

    CHECK_FNS = {
        "onet-7393-test-verify-hardware-support-peripherals": fn_check_hwv,
        "onet-7394-monitor-functioning-equipment-make-modifications": fn_check_eqm,
        "onet-7402-write-detailed-functional-specifications-document": fn_check_fspc,
        "onet-7406-evaluate-factors-reporting-formats-required": fn_check_rev,
        "onet-7488-evaluate-food-processing-storage-operations": fn_check_fops,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_fstd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["ph_x10"], 10, 140)
        cp = u.int_in(d["max_ph"], 10, 140)
        a = u.int_in(d["aw_x100"], 10, 100)
        ca = u.int_in(d["max_aw"], 10, 100)
        if any(v is None for v in (p, cp, a, ca)):
            return u.inv(tid, "bad_input")
        ok1 = p <= cp
        ok2 = a <= ca
        return {
            "task_id": tid,
            "status": "valid",
            "ph_ok": ok1,
            "aw_ok": ok2,
            "shelf_stable": ok1 and ok2,
        }

    def fn_check_rsg(tid, d, u):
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
        df = u.int_in(d["diff_x10"], -10**6, 10**6)
        se = u.int_in(d["se_x10"], 1, 10**5)
        cr = u.int_in(d["crit_x10"], 10, 100)
        if any(x is None for x in (df, se, cr)):
            return u.inv(tid, "bad_input")
        mag = -df if df < 0 else df
        ts = rhe(mag * 10, se)
        return {
            "task_id": tid,
            "status": "valid",
            "t_stat_x10": ts,
            "significant": ts >= cr,
        }

    def fn_check_asw(tid, d, u):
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
        n = u.int_in(d["frames"], 1, 10000)
        e = u.int_in(d["exp_sec"], 1, 3600)
        r = u.int_in(d["read_sec"], 0, 600)
        w = u.int_in(d["win_sec"], 60, 86400)
        if any(v is None for v in (n, e, r, w)):
            return u.inv(tid, "bad_input")
        exp_tot = n * e
        all_sec = exp_tot + n * r
        return {
            "task_id": tid,
            "status": "valid",
            "total_sec": all_sec,
            "duty_bps": he(exp_tot * 10000, all_sec),
            "fits_window": all_sec <= w,
        }

    def fn_check_scl(tid, d, u):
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
        n = u.int_in(d["forms"], 1, 10**6)
        v = u.int_in(d["valid_cnt"], 0, 10**6)
        du = u.int_in(d["dup_cnt"], 0, 10**6)
        if any(x is None for x in (n, v, du)) or v > n or du > v:
            return u.inv(tid, "bad_input")
        clean = v - du
        return {
            "task_id": tid,
            "status": "valid",
            "net_valid": clean,
            "usable_bps": rhe(clean * 10000, n),
        }

    def fn_check_sct(tid, d, u):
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
        i = u.int_in(d["invited"], 1, 10**7)
        r = u.int_in(d["responded"], 0, 10**7)
        fl = u.int_in(d["min_bps"], 0, 10000)
        if any(v is None for v in (i, r, fl)) or r > i:
            return u.inv(tid, "bad_input")
        bps = he(r * 10000, i)
        return {
            "task_id": tid,
            "status": "valid",
            "non_resp": i - r,
            "resp_bps": bps,
            "target_met": bps >= fl,
        }

    CHECK_FNS = {
        "onet-7492-develop-food-standards-production-specifications": fn_check_fstd,
        "onet-7525-analyze-research-data-its-significance": fn_check_rsg,
        "onet-7531-develop-instrumentation-software-astronomical-obse": fn_check_asw,
        "onet-7548-review-classify-record-survey-data": fn_check_scl,
        "onet-7550-conduct-surveys-collect-data-methods": fn_check_sct,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_smon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["quota"], 1, 10**6)
        c = u.int_in(d["done"], 0, 10**6)
        dy = u.int_in(d["days_left"], 0, 365)
        r = u.int_in(d["daily_rate"], 0, 10**5)
        if any(x is None for x in (q, c, dy, r)):
            return u.inv(tid, "bad_input")
        left = q - c if q > c else 0
        end_c = c + dy * r
        return {
            "task_id": tid,
            "status": "valid",
            "remaining": left,
            "proj_total": end_c,
            "on_pace": end_c >= q,
        }

    def fn_check_qdoc(tid, d, u):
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
        n = u.int_in(d["items"], 1, 5000)
        p = u.int_in(d["piloted"], 0, 5000)
        r = u.int_in(d["rev_cnt"], 0, 5000)
        if any(v is None for v in (n, p, r)) or p > n or r > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unpiloted": n - p,
            "pilot_bps": rhe(p * 10000, n),
            "field_ready": n == p,
        }

    def fn_check_sspc(tid, d, u):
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
        p = u.int_in(d["pop_size"], 1, 10**9)
        s = u.int_in(d["sample_n"], 1, 10**7)
        c = u.int_in(d["cost_per_n"], 1, 10**7)
        b = u.int_in(d["budget"], 1, 10**12)
        if any(x is None for x in (p, s, c, b)) or s > p:
            return u.inv(tid, "bad_input")
        tot = s * c
        return {
            "task_id": tid,
            "status": "valid",
            "samp_bps": he(s * 10000, p),
            "total_cost": tot,
            "in_budget": tot <= b,
        }

    def fn_check_tman(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["modules"], 1, 100)
        s = u.int_in(d["staff"], 1, 10000)
        t = u.int_in(d["min_mod"], 5, 240)
        if any(v is None for v in (m, s, t)):
            return u.inv(tid, "bad_input")
        one = m * t
        q, rem = divmod(one * s, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "min_per_staff": one,
            "total_train_hrs": q + (1 if rem else 0),
        }

    def fn_check_esel(tid, d, u):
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
        a = u.int_in(d["applicants"], 1, 10**6)
        s = u.int_in(d["screened"], 0, 10**6)
        h = u.int_in(d["hired"], 0, 10**6)
        o = u.int_in(d["openings"], 1, 10**5)
        if any(x is None for x in (a, s, h, o)) or s > a or h > s:
            return u.inv(tid, "bad_input")
        filled = o if h > o else h
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": rhe(filled * 10000, o),
            "hire_bps": rhe(h * 10000, a),
            "fully_filled": h >= o,
        }

    CHECK_FNS = {
        "onet-7553-monitor-evaluate-survey-progress-performance": fn_check_smon,
        "onet-7554-produce-documentation-questionnaire-development-pr": fn_check_qdoc,
        "onet-7555-specify-details-survey-projects-sources": fn_check_sspc,
        "onet-7559-write-training-manuals-used-survey": fn_check_tman,
        "onet-7560-develop-implement-employee-selection-placement": fn_check_esel,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_rrpt(tid, d, u):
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
        c = u.int_in(d["claims"], 1, 1000)
        s = u.int_in(d["backed"], 0, 1000)
        p = d["peers_ok"]
        if c is None or s is None or s > c or type(p) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unsupported": c - s,
            "supp_bps": rhe(s * 10000, c),
            "accepted": (c == s) and p,
        }

    def fn_check_sanl(tid, d, u):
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
        seq = d["vals"]
        if type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        arr = []
        tot = 0
        for item in seq:
            v = u.int_in(item, -10**6, 10**6)
            if v is None:
                return u.inv(tid, "bad_input")
            arr.append(v)
            tot += v
        arr.sort()
        k = len(arr)
        mid = k // 2
        md = arr[mid] if (k & 1) else rhe(arr[mid - 1] + arr[mid], 2)
        return {
            "task_id": tid,
            "status": "valid",
            "n": k,
            "mean": rhe(tot, k),
            "median": md,
            "range": arr[-1] - arr[0],
        }

    def fn_check_tcmp(tid, d, u):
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
        n = u.int_in(d["runs"], 1, 100000)
        ok = u.int_in(d["passed"], 0, 100000)
        c = u.int_in(d["charts"], 0, 1000)
        if any(v is None for v in (n, ok, c)) or ok > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "failed": n - ok,
            "pass_bps": he(ok * 10000, n),
            "report_ready": (c > 0) and (ok == n),
        }

    def fn_check_mfrc(tid, d, u):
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
        n = u.int_in(d["cohort"], 1, 10**6)
        b = u.int_in(d["base_bps"], 0, 10000)
        dl = u.int_in(d["imp_bps"], -5000, 5000)
        if any(x is None for x in (n, b, dl)):
            return u.inv(tid, "bad_input")
        nb = b + dl
        if nb < 0:
            nb = 0
        if nb > 10000:
            nb = 10000
        s0 = rhe(n * b, 10000)
        s1 = rhe(n * nb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "new_bps": nb,
            "base_success": s0,
            "proj_success": s1,
            "net_saved": s1 - s0,
        }

    def fn_check_pfai(tid, d, u):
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
        n = u.int_in(d["units"], 1, 10**6)
        f = u.int_in(d["failures"], 1, 10**6)
        h = u.int_in(d["hrs_each"], 1, 100000)
        if any(v is None for v in (n, f, h)) or f > n:
            return u.inv(tid, "bad_input")
        th = n * h
        return {
            "task_id": tid,
            "status": "valid",
            "total_hrs": th,
            "mtbf_hrs": he(th, f),
            "fail_bps": he(f * 10000, n),
        }

    CHECK_FNS = {
        "onet-7563-write-reports-research-findings-implications": fn_check_rrpt,
        "onet-7572-analyze-data-statistical-methods-applications": fn_check_sanl,
        "onet-7579-record-compile-test-results-prepare": fn_check_tcmp,
        "onet-8980-analyze-new-medical-forecast-likely": fn_check_mfrc,
        "onet-9001-analyze-product-failure-data-laboratory": fn_check_pfai,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Test and verify hardware and support peripherals to ensure that they meet specifications and requirements": "onet-7393-test-verify-hardware-support-peripherals",
  "Monitor functioning of equipment and make necessary modifications to ensure system operates in conformance": "onet-7394-monitor-functioning-equipment-make-modifications",
  "Write detailed functional specifications that document the hardware development process and support hardware": "onet-7402-write-detailed-functional-specifications-document",
  "Evaluate factors such as reporting formats required, cost constraints": "onet-7406-evaluate-factors-reporting-formats-required",
  "Evaluate food processing and storage operations and assist in the development of quality assurance programs": "onet-7488-evaluate-food-processing-storage-operations",
  "Develop food standards and production specifications, safety and sanitary regulations": "onet-7492-develop-food-standards-production-specifications",
  "Analyze research data to determine its significance, using computers": "onet-7525-analyze-research-data-its-significance",
  "Develop instrumentation and software for astronomical observation and analysis": "onet-7531-develop-instrumentation-software-astronomical-obse",
  "Review, classify, and record survey data in preparation for computer analysis": "onet-7548-review-classify-record-survey-data",
  "Conduct surveys and collect data": "onet-7550-conduct-surveys-collect-data-methods",
  "Monitor and evaluate survey progress and performance": "onet-7553-monitor-evaluate-survey-progress-performance",
  "Produce documentation of the questionnaire development process, data collection methods, sampling designs": "onet-7554-produce-documentation-questionnaire-development-pr",
  "Determine and specify details of survey projects": "onet-7555-specify-details-survey-projects-sources",
  "Write training manuals to be used by survey interviewers": "onet-7559-write-training-manuals-used-survey",
  "Develop and implement employee selection or placement programs": "onet-7560-develop-implement-employee-selection-placement",
  "Write reports on research findings and implications to contribute to general knowledge or": "onet-7563-write-reports-research-findings-implications",
  "Analyze data, using statistical methods and applications": "onet-7572-analyze-data-statistical-methods-applications",
  "Record or compile test results or prepare graphs, charts, or reports": "onet-7579-record-compile-test-results-prepare",
  "Analyze new medical procedures to forecast likely outcomes": "onet-8980-analyze-new-medical-forecast-likely",
  "Analyze product failure data and laboratory test results to determine causes of problems and develop solutions": "onet-9001-analyze-product-failure-data-laboratory"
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
