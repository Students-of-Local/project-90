#!/usr/bin/env python3
"""Clean-room independent verifier for grade-calculator."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "grade-calculator": "grade-calculator",
  "onet-10956-evaluate-grade-examinations-assignments-papers": "onet-10956-evaluate-grade-examinations-assignments-papers",
  "onet-10961-notify-instructors-errors-problems-assignments": "onet-10961-notify-instructors-errors-problems-assignments",
  "onet-10979-collect-evaluate-data-community-program": "onet-10979-collect-evaluate-data-community-program",
  "onet-10980-maintain-records-services-provided-effects": "onet-10980-maintain-records-services-provided-effects",
  "onet-10981-schedule-make-regular-visits-farmers": "onet-10981-schedule-make-regular-visits-farmers",
  "onet-10985-conduct-agricultural-research-analyze-data": "onet-10985-conduct-agricultural-research-analyze-data",
  "onet-17020-schedule-tutoring-appointments-students-parents": "onet-17020-schedule-tutoring-appointments-students-parents",
  "onet-17021-research-recommend-textbooks-software-equipment": "onet-17021-research-recommend-textbooks-software-equipment",
  "onet-17026-review-class-material-students-discussing": "onet-17026-review-class-material-students-discussing",
  "onet-17029-maintain-records-students-assessment-results": "onet-17029-maintain-records-students-assessment-results",
  "onet-19093-maintain-accurate-complete-student-records": "onet-19093-maintain-accurate-complete-student-records",
  "onet-19097-prepare-reports-students-required-administration": "onet-19097-prepare-reports-students-required-administration",
  "onet-20061-prepare-laboratory-course-syllabi-homework": "onet-20061-prepare-laboratory-course-syllabi-homework",
  "onet-20241-select-store-order-issue-inventory": "onet-20241-select-store-order-issue-inventory",
  "onet-21063-develop-write-individualized-education-programs": "onet-21063-develop-write-individualized-education-programs",
  "onet-21110-develop-department-course-schedules": "onet-21110-develop-department-course-schedules",
  "onet-21131-write-letters-recommendation-students": "onet-21131-write-letters-recommendation-students",
  "onet-22351-prepare-assignments-teacher-volunteers": "onet-22351-prepare-assignments-teacher-volunteers",
  "onet-22393-distribute-collect-tests-homework-assignments": "onet-22393-distribute-collect-tests-homework-assignments"
}
REQ_FIELDS = {
  "grade-calculator": [
    "hw_pct",
    "exm_pct",
    "hw_wt",
    "pass_pt"
  ],
  "onet-10956-evaluate-grade-examinations-assignments-papers": [
    "subs_n",
    "grd_n",
    "late_n",
    "min_bps"
  ],
  "onet-10961-notify-instructors-errors-problems-assignments": [
    "asgs_n",
    "err_n",
    "sent_n",
    "sla_hr"
  ],
  "onet-10979-collect-evaluate-data-community-program": [
    "surv_n",
    "resp_n",
    "need_n",
    "min_bps"
  ],
  "onet-10980-maintain-records-services-provided-effects": [
    "sess_n",
    "imp_n",
    "log_ok",
    "min_bps"
  ],
  "onet-10981-schedule-make-regular-visits-farmers": [
    "farms_n",
    "done_n",
    "miles_n",
    "cap_mi"
  ],
  "onet-10985-conduct-agricultural-research-analyze-data": [
    "plots_n",
    "ctrl_kg",
    "trt_kg",
    "min_bps"
  ],
  "onet-17020-schedule-tutoring-appointments-students-parents": [
    "slots_n",
    "book_n",
    "conf_n",
    "cap_n"
  ],
  "onet-17021-research-recommend-textbooks-software-equipment": [
    "items_n",
    "unit_c",
    "budg_c",
    "align_n"
  ],
  "onet-17026-review-class-material-students-discussing": [
    "probs_n",
    "solv_n",
    "mins_n",
    "min_bps"
  ],
  "onet-17029-maintain-records-students-assessment-results": [
    "stud_n",
    "prof_n",
    "fb_n",
    "min_bps"
  ],
  "onet-19093-maintain-accurate-complete-student-records": [
    "recs_n",
    "comp_n",
    "err_n",
    "max_err"
  ],
  "onet-19097-prepare-reports-students-required-administration": [
    "rpts_n",
    "on_tm",
    "late_n",
    "min_bps"
  ],
  "onet-20061-prepare-laboratory-course-syllabi-homework": [
    "labs_n",
    "kits_n",
    "std_n",
    "per_kit"
  ],
  "onet-20241-select-store-order-issue-inventory": [
    "on_hnd",
    "iss_n",
    "ord_n",
    "par_n"
  ],
  "onet-21063-develop-write-individualized-education-programs": [
    "goals_n",
    "met_n",
    "rev_d",
    "lim_d"
  ],
  "onet-21110-develop-department-course-schedules": [
    "secs_n",
    "rooms_n",
    "cfl_n",
    "cap_sec"
  ],
  "onet-21131-write-letters-recommendation-students": [
    "reqs_n",
    "sent_n",
    "due_d",
    "min_bps"
  ],
  "onet-22351-prepare-assignments-teacher-volunteers": [
    "vols_n",
    "tasks_n",
    "hrs_tot",
    "max_hr"
  ],
  "onet-22393-distribute-collect-tests-homework-assignments": [
    "dist_n",
    "coll_n",
    "abs_n",
    "min_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "grade-calculator": [
    "exm_pct",
    "hw_pct",
    "hw_wt",
    "pass_pt"
  ],
  "onet-10956-evaluate-grade-examinations-assignments-papers": [
    "grd_n",
    "late_n",
    "min_bps",
    "subs_n"
  ],
  "onet-10961-notify-instructors-errors-problems-assignments": [
    "asgs_n",
    "err_n",
    "sent_n",
    "sla_hr"
  ],
  "onet-10979-collect-evaluate-data-community-program": [
    "min_bps",
    "need_n",
    "resp_n",
    "surv_n"
  ],
  "onet-10980-maintain-records-services-provided-effects": [
    "imp_n",
    "log_ok",
    "min_bps",
    "sess_n"
  ],
  "onet-10981-schedule-make-regular-visits-farmers": [
    "cap_mi",
    "done_n",
    "farms_n",
    "miles_n"
  ],
  "onet-10985-conduct-agricultural-research-analyze-data": [
    "ctrl_kg",
    "min_bps",
    "plots_n",
    "trt_kg"
  ],
  "onet-17020-schedule-tutoring-appointments-students-parents": [
    "book_n",
    "cap_n",
    "conf_n",
    "slots_n"
  ],
  "onet-17021-research-recommend-textbooks-software-equipment": [
    "align_n",
    "budg_c",
    "items_n",
    "unit_c"
  ],
  "onet-17026-review-class-material-students-discussing": [
    "min_bps",
    "mins_n",
    "probs_n",
    "solv_n"
  ],
  "onet-17029-maintain-records-students-assessment-results": [
    "fb_n",
    "min_bps",
    "prof_n",
    "stud_n"
  ],
  "onet-19093-maintain-accurate-complete-student-records": [
    "comp_n",
    "err_n",
    "max_err",
    "recs_n"
  ],
  "onet-19097-prepare-reports-students-required-administration": [
    "late_n",
    "min_bps",
    "on_tm",
    "rpts_n"
  ],
  "onet-20061-prepare-laboratory-course-syllabi-homework": [
    "kits_n",
    "labs_n",
    "per_kit",
    "std_n"
  ],
  "onet-20241-select-store-order-issue-inventory": [
    "iss_n",
    "on_hnd",
    "ord_n",
    "par_n"
  ],
  "onet-21063-develop-write-individualized-education-programs": [
    "goals_n",
    "lim_d",
    "met_n",
    "rev_d"
  ],
  "onet-21110-develop-department-course-schedules": [
    "cap_sec",
    "cfl_n",
    "rooms_n",
    "secs_n"
  ],
  "onet-21131-write-letters-recommendation-students": [
    "due_d",
    "min_bps",
    "reqs_n",
    "sent_n"
  ],
  "onet-22351-prepare-assignments-teacher-volunteers": [
    "hrs_tot",
    "max_hr",
    "tasks_n",
    "vols_n"
  ],
  "onet-22393-distribute-collect-tests-homework-assignments": [
    "abs_n",
    "coll_n",
    "dist_n",
    "min_bps"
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

    def fn_check_grd(tid, d, u):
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
        h = u.int_in(d["hw_pct"], 0, 100)
        e = u.int_in(d["exm_pct"], 0, 100)
        w = u.int_in(d["hw_wt"], 1, 99)
        p = u.int_in(d["pass_pt"], 40, 95)
        if any(v is None for v in (h, e, w, p)):
            return u.inv(tid, "bad_input")
        rw = 100 - w
        sc = rhe(e * rw + h * w, 100)
        res = {"task_id": tid, "status": "valid"}
        res["exm_wt"] = rw
        res["final_pct"] = sc
        res["passed"] = p <= sc
        return res

    def fn_check_exg(tid, d, u):
        def rhe(n, q):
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
        s = u.int_in(d["subs_n"], 1, 10000)
        g = u.int_in(d["grd_n"], 0, 10000)
        l = u.int_in(d["late_n"], 0, 10000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (s, g, l, m)) or g > s or l > s:
            return u.inv(tid, "bad_input")
        pct = rhe(g * 10000, s)
        left = s - g
        out = {"task_id": tid, "status": "valid"}
        out["grade_bps"] = pct
        out["pend_n"] = left
        out["batch_done"] = (pct >= m) and (g == s)
        return out

    def fn_check_enf(tid, d, u):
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
        a = u.int_in(d["asgs_n"], 1, 5000)
        e = u.int_in(d["err_n"], 0, 5000)
        s = u.int_in(d["sent_n"], 0, 5000)
        h = u.int_in(d["sla_hr"], 1, 168)
        if any(v is None for v in (a, e, s, h)) or e > a or s > e:
            return u.inv(tid, "bad_input")
        gap = e - s
        rate = rhe(e * 10000, a)
        res = {"task_id": tid, "status": "valid"}
        res["unsent_n"] = gap
        res["err_bps"] = rate
        res["all_sent"] = s == e
        return res

    def fn_check_cmn(tid, d, u):
        def rhe(n, q):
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
        s = u.int_in(d["surv_n"], 1, 50000)
        r = u.int_in(d["resp_n"], 1, 50000)
        n = u.int_in(d["need_n"], 0, 50000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (s, r, n, m)) or r > s or n > r:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, s)
        nr = rhe(n * 10000, r)
        out = {"task_id": tid, "status": "valid"}
        out["resp_bps"] = rr
        out["need_bps"] = nr
        out["launch_ok"] = (rr >= m) and (nr >= 5000)
        return out

    def fn_check_svr(tid, d, u):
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
        s = u.int_in(d["sess_n"], 1, 20000)
        i = u.int_in(d["imp_n"], 0, 20000)
        l = u.int_in(d["log_ok"], 0, 20000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (s, i, l, m)) or i > s or l > s:
            return u.inv(tid, "bad_input")
        ri = rhe(i * 10000, s)
        rl = rhe(l * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["imp_bps"] = ri
        res["log_bps"] = rl
        res["eff_ok"] = (ri >= m) and (l == s)
        return res

    CHECK_FNS = {
        "grade-calculator": fn_check_grd,
        "onet-10956-evaluate-grade-examinations-assignments-papers": fn_check_exg,
        "onet-10961-notify-instructors-errors-problems-assignments": fn_check_enf,
        "onet-10979-collect-evaluate-data-community-program": fn_check_cmn,
        "onet-10980-maintain-records-services-provided-effects": fn_check_svr,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_frv(tid, d, u):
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
        f = u.int_in(d["farms_n"], 1, 5000)
        x = u.int_in(d["done_n"], 0, 5000)
        m = u.int_in(d["miles_n"], 0, 500000)
        c = u.int_in(d["cap_mi"], 1, 500000)
        if any(v is None for v in (f, x, m, c)) or x > f:
            return u.inv(tid, "bad_input")
        rate = rhe(x * 10000, f)
        gap = f - x
        res = {"task_id": tid, "status": "valid"}
        res["visit_bps"] = rate
        res["left_n"] = gap
        res["plan_ok"] = (x == f) and (m <= c)
        return res

    def fn_check_agr(tid, d, u):
        def rhe(n, q):
            neg = n < 0
            m = -n if neg else n
            a, b = divmod(m, q)
            r = a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
            return -r if neg else r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["plots_n"], 1, 5000)
        c = u.int_in(d["ctrl_kg"], 1, 10**6)
        t = u.int_in(d["trt_kg"], 1, 10**6)
        m = u.int_in(d["min_bps"], 50, 50000)
        if any(v is None for v in (p, c, t, m)):
            return u.inv(tid, "bad_input")
        df = t - c
        pct = rhe(df * 10000, c)
        out = {"task_id": tid, "status": "valid"}
        out["gain_kg"] = df
        out["gain_bps"] = pct
        out["sig_lift"] = m <= pct
        return out

    def fn_check_tut(tid, d, u):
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
        s = u.int_in(d["slots_n"], 1, 5000)
        b = u.int_in(d["book_n"], 0, 5000)
        f = u.int_in(d["conf_n"], 0, 5000)
        c = u.int_in(d["cap_n"], 1, 5000)
        if any(v is None for v in (s, b, f, c)) or b > s or f > b:
            return u.inv(tid, "bad_input")
        free = s - b
        rate = rhe(f * 10000, b) if b != 0 else 10000
        res = {"task_id": tid, "status": "valid"}
        res["open_n"] = free
        res["conf_bps"] = rate
        res["within_cap"] = c >= b
        return res

    def fn_check_txr(tid, d, u):
        def rhe(n, q):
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
        i = u.int_in(d["items_n"], 1, 2000)
        c = u.int_in(d["unit_c"], 100, 10**6)
        b = u.int_in(d["budg_c"], 100, 10**9)
        a = u.int_in(d["align_n"], 0, 2000)
        if any(v is None for v in (i, c, b, a)) or a > i:
            return u.inv(tid, "bad_input")
        cost = c * i
        pct = rhe(a * 10000, i)
        out = {"task_id": tid, "status": "valid"}
        out["tot_c"] = cost
        out["align_bps"] = pct
        out["rec_ok"] = (cost <= b) and (a == i)
        return out

    def fn_check_clr(tid, d, u):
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
        p = u.int_in(d["probs_n"], 1, 2000)
        s = u.int_in(d["solv_n"], 0, 2000)
        t = u.int_in(d["mins_n"], 1, 1440)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (p, s, t, m)) or s > p:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, p)
        sec = rhe(t * 60, p)
        res = {"task_id": tid, "status": "valid"}
        res["solv_bps"] = rate
        res["sec_prob"] = sec
        res["rev_pass"] = m <= rate
        return res

    CHECK_FNS = {
        "onet-10981-schedule-make-regular-visits-farmers": fn_check_frv,
        "onet-10985-conduct-agricultural-research-analyze-data": fn_check_agr,
        "onet-17020-schedule-tutoring-appointments-students-parents": fn_check_tut,
        "onet-17021-research-recommend-textbooks-software-equipment": fn_check_txr,
        "onet-17026-review-class-material-students-discussing": fn_check_clr,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_asm(tid, d, u):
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
        s = u.int_in(d["stud_n"], 1, 20000)
        p = u.int_in(d["prof_n"], 0, 20000)
        f = u.int_in(d["fb_n"], 0, 20000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (s, p, f, m)) or p > s or f > s:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, s)
        rf = rhe(f * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["prof_bps"] = rp
        res["fb_bps"] = rf
        res["goal_met"] = (rp >= m) and (f == s)
        return res

    def fn_check_stu(tid, d, u):
        def rhe(n, q):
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
        r = u.int_in(d["recs_n"], 1, 50000)
        c = u.int_in(d["comp_n"], 0, 50000)
        e = u.int_in(d["err_n"], 0, 50000)
        m = u.int_in(d["max_err"], 0, 5000)
        if any(v is None for v in (r, c, e, m)) or c > r or e > r:
            return u.inv(tid, "bad_input")
        pct = rhe(c * 10000, r)
        gap = r - c
        out = {"task_id": tid, "status": "valid"}
        out["comp_bps"] = pct
        out["incomp_n"] = gap
        out["audit_ok"] = (c == r) and (e <= m)
        return out

    def fn_check_adr(tid, d, u):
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
        r = u.int_in(d["rpts_n"], 1, 5000)
        o = u.int_in(d["on_tm"], 0, 5000)
        l = u.int_in(d["late_n"], 0, 5000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (r, o, l, m)) or o + l > r:
            return u.inv(tid, "bad_input")
        rate = rhe(o * 10000, r)
        rem = r - (o + l)
        res = {"task_id": tid, "status": "valid"}
        res["ontime_bps"] = rate
        res["open_rpts"] = rem
        res["sla_met"] = (m <= rate) and (rem == 0)
        return res

    def fn_check_lbm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["labs_n"], 1, 200)
        k = u.int_in(d["kits_n"], 0, 5000)
        s = u.int_in(d["std_n"], 1, 5000)
        p = u.int_in(d["per_kit"], 1, 20)
        if any(v is None for v in (l, k, s, p)):
            return u.inv(tid, "bad_input")
        q, rem = divmod(s, p)
        per = q + (1 if rem else 0)
        req_k = l * per
        gap = req_k - k if req_k > k else 0
        out = {"task_id": tid, "status": "valid"}
        out["req_kits"] = req_k
        out["short_kits"] = gap
        out["lab_ready"] = k >= req_k
        return out

    def fn_check_cli(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["on_hnd"], 0, 50000)
        i = u.int_in(d["iss_n"], 0, 50000)
        o = u.int_in(d["ord_n"], 0, 50000)
        p = u.int_in(d["par_n"], 1, 50000)
        if any(v is None for v in (h, i, o, p)) or i > h:
            return u.inv(tid, "bad_input")
        bal = (h + o) - i
        gap = p - bal if p > bal else 0
        res = {"task_id": tid, "status": "valid"}
        res["proj_qty"] = bal
        res["order_qty"] = gap
        res["reorder"] = bal < p
        return res

    CHECK_FNS = {
        "onet-17029-maintain-records-students-assessment-results": fn_check_asm,
        "onet-19093-maintain-accurate-complete-student-records": fn_check_stu,
        "onet-19097-prepare-reports-students-required-administration": fn_check_adr,
        "onet-20061-prepare-laboratory-course-syllabi-homework": fn_check_lbm,
        "onet-20241-select-store-order-issue-inventory": fn_check_cli,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_iep(tid, d, u):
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
        g = u.int_in(d["goals_n"], 1, 500)
        m = u.int_in(d["met_n"], 0, 500)
        r = u.int_in(d["rev_d"], 0, 1000)
        l = u.int_in(d["lim_d"], 30, 730)
        if any(v is None for v in (g, m, r, l)) or m > g:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, g)
        rem = l - r
        res = {"task_id": tid, "status": "valid"}
        res["met_bps"] = rate
        res["days_left"] = rem
        res["in_comp"] = r <= l
        return res

    def fn_check_dps(tid, d, u):
        def rhe(n, q):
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
        s = u.int_in(d["secs_n"], 1, 2000)
        r = u.int_in(d["rooms_n"], 1, 1000)
        f = u.int_in(d["cfl_n"], 0, 2000)
        c = u.int_in(d["cap_sec"], 1, 50)
        if any(v is None for v in (s, r, f, c)) or f > s:
            return u.inv(tid, "bad_input")
        tot = c * r
        pct = rhe(s * 10000, tot)
        out = {"task_id": tid, "status": "valid"}
        out["cap_tot"] = tot
        out["util_bps"] = pct
        out["sched_ok"] = (f == 0) and (tot >= s)
        return out

    def fn_check_rcl(tid, d, u):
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
        r = u.int_in(d["reqs_n"], 1, 2000)
        s = u.int_in(d["sent_n"], 0, 2000)
        x = u.int_in(d["due_d"], 0, 365)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (r, s, x, m)) or s > r:
            return u.inv(tid, "bad_input")
        left = r - s
        rate = rhe(s * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["rem_ltrs"] = left
        res["sent_bps"] = rate
        res["on_track"] = (rate >= m) or (x >= 7)
        return res

    def fn_check_vol(tid, d, u):
        def rhe(n, q):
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
        v = u.int_in(d["vols_n"], 1, 1000)
        t = u.int_in(d["tasks_n"], 1, 10000)
        h = u.int_in(d["hrs_tot"], 1, 50000)
        m = u.int_in(d["max_hr"], 1, 200)
        if any(x is None for x in (v, t, h, m)):
            return u.inv(tid, "bad_input")
        rh = rhe(h * 10, v)
        rt = rhe(t * 10, v)
        out = {"task_id": tid, "status": "valid"}
        out["hrs_x10"] = rh
        out["tsk_x10"] = rt
        out["load_ok"] = m * 10 >= rh
        return out

    def fn_check_hwc(tid, d, u):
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
        x = u.int_in(d["dist_n"], 1, 10000)
        c = u.int_in(d["coll_n"], 0, 10000)
        a = u.int_in(d["abs_n"], 0, 10000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (x, c, a, m)) or c + a > x or x == a:
            return u.inv(tid, "bad_input")
        due = x - a
        rate = rhe(c * 10000, due)
        res = {"task_id": tid, "status": "valid"}
        res["exp_n"] = due
        res["coll_bps"] = rate
        res["all_in"] = (c == due) and (rate >= m)
        return res

    CHECK_FNS = {
        "onet-21063-develop-write-individualized-education-programs": fn_check_iep,
        "onet-21110-develop-department-course-schedules": fn_check_dps,
        "onet-21131-write-letters-recommendation-students": fn_check_rcl,
        "onet-22351-prepare-assignments-teacher-volunteers": fn_check_vol,
        "onet-22393-distribute-collect-tests-homework-assignments": fn_check_hwc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Weighted scores to exact course grade JSON": "grade-calculator",
  "Evaluate and grade examinations, assignments, or papers, and record grades": "onet-10956-evaluate-grade-examinations-assignments-papers",
  "Notify instructors of errors or problems with assignments": "onet-10961-notify-instructors-errors-problems-assignments",
  "Collect and evaluate data to determine community program needs": "onet-10979-collect-evaluate-data-community-program",
  "Maintain records of services provided and the effects of advice given": "onet-10980-maintain-records-services-provided-effects",
  "Schedule and make regular visits to farmers": "onet-10981-schedule-make-regular-visits-farmers",
  "Conduct agricultural research, analyze data, and prepare research reports": "onet-10985-conduct-agricultural-research-analyze-data",
  "Schedule tutoring appointments with students or their parents": "onet-17020-schedule-tutoring-appointments-students-parents",
  "Research or recommend textbooks, software, equipment, or other learning materials to complement tutoring": "onet-17021-research-recommend-textbooks-software-equipment",
  "Review class material with students by discussing text, working solutions to problems": "onet-17026-review-class-material-students-discussing",
  "Maintain records of students' assessment results, progress, feedback, or school performance": "onet-17029-maintain-records-students-assessment-results",
  "Maintain accurate and complete student records as required by laws, district policies": "onet-19093-maintain-accurate-complete-student-records",
  "Prepare reports on students and activities as required by administration": "onet-19097-prepare-reports-students-required-administration",
  "Prepare materials for laboratory activities and course materials": "onet-20061-prepare-laboratory-course-syllabi-homework",
  "Select, store, order, issue, inventory, and maintain classroom equipment, materials, and supplies": "onet-20241-select-store-order-issue-inventory",
  "Develop or write Individualized Education Programs (IEPs) for students": "onet-21063-develop-write-individualized-education-programs",
  "Develop department and course schedules": "onet-21110-develop-department-course-schedules",
  "Write letters of recommendation for students": "onet-21131-write-letters-recommendation-students",
  "Prepare assignments for teacher assistants or volunteers": "onet-22351-prepare-assignments-teacher-volunteers",
  "Distribute or collect tests or homework assignments": "onet-22393-distribute-collect-tests-homework-assignments"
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
