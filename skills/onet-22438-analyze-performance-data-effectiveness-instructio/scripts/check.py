#!/usr/bin/env python3
"""Clean-room independent verifier for onet-22438-analyze-performance-data-effectiveness-instructio."""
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
  "onet-22438-analyze-performance-data-effectiveness-instructio": "onet-22438-analyze-performance-data-effectiveness-instructio",
  "onet-22445-develop-master-course-documentation-manuals": "onet-22445-develop-master-course-documentation-manuals",
  "onet-5731-evaluate-grade-students-performed-design": "onet-5731-evaluate-grade-students-performed-design",
  "onet-5886-prepare-submit-required-reports-instruction": "onet-5886-prepare-submit-required-reports-instruction",
  "onet-6188-compile-bibliographies-specialized-outside-reading": "onet-6188-compile-bibliographies-specialized-outside-reading",
  "onet-6216-compile-administer-grade-examinations-assign": "onet-6216-compile-administer-grade-examinations-assign",
  "onet-6311-evaluate-grade-students-class-assignments": "onet-6311-evaluate-grade-students-class-assignments",
  "onet-6335-prepare-course-syllabi-homework-assignments": "onet-6335-prepare-course-syllabi-homework-assignments",
  "onet-6337-maintain-student-attendance-records-grades": "onet-6337-maintain-student-attendance-records-grades",
  "onet-6449-prepare-reports-maintain-records-student": "onet-6449-prepare-reports-maintain-records-student",
  "onet-6457-develop-teaching-aids-instructional-software": "onet-6457-develop-teaching-aids-instructional-software",
  "onet-6509-prepare-implement-remedial-programs-students": "onet-6509-prepare-implement-remedial-programs-students",
  "onet-6542-assign-grade-class-homework": "onet-6542-assign-grade-class-homework",
  "onet-6576-prepare-administer-grade-tests-assignments": "onet-6576-prepare-administer-grade-tests-assignments",
  "onet-6784-maintain-accurate-complete-student-records": "onet-6784-maintain-accurate-complete-student-records",
  "onet-6867-interpret-enforce-provisions-state-education": "onet-6867-interpret-enforce-provisions-state-education",
  "onet-6873-prepare-grant-proposals-budgets-program": "onet-6873-prepare-grant-proposals-budgets-program",
  "onet-6875-update-content-educational-programs-students": "onet-6875-update-content-educational-programs-students",
  "onet-6878-prepare-approve-manuals-guidelines-reports": "onet-6878-prepare-approve-manuals-guidelines-reports",
  "onet-8675-prepare-instructional-program-objectives-outlines": "onet-8675-prepare-instructional-program-objectives-outlines"
}
REQ_FIELDS = {
  "onet-22438-analyze-performance-data-effectiveness-instructio": [
    "pre_sc",
    "post_sc",
    "coht_n",
    "min_lft"
  ],
  "onet-22445-develop-master-course-documentation-manuals": [
    "mods_n",
    "std_ok",
    "rev_n",
    "min_bps"
  ],
  "onet-5731-evaluate-grade-students-performed-design": [
    "crit_n",
    "pts_got",
    "pts_max",
    "pass_bp"
  ],
  "onet-5886-prepare-submit-required-reports-instruction": [
    "req_n",
    "sub_n",
    "app_n",
    "min_bps"
  ],
  "onet-6188-compile-bibliographies-specialized-outside-reading": [
    "src_n",
    "peer_n",
    "rec_n",
    "min_src"
  ],
  "onet-6216-compile-administer-grade-examinations-assign": [
    "exms_n",
    "seat_n",
    "grd_n",
    "del_n"
  ],
  "onet-6311-evaluate-grade-students-class-assignments": [
    "pprs_n",
    "avg_pt",
    "pass_n",
    "min_bps"
  ],
  "onet-6335-prepare-course-syllabi-homework-assignments": [
    "wks_n",
    "hw_n",
    "hnd_n",
    "min_wk"
  ],
  "onet-6337-maintain-student-attendance-records-grades": [
    "days_n",
    "pres_n",
    "exc_n",
    "min_bps"
  ],
  "onet-6449-prepare-reports-maintain-records-student": [
    "trns_n",
    "cert_n",
    "hrs_n",
    "min_hr"
  ],
  "onet-6457-develop-teaching-aids-instructional-software": [
    "aids_n",
    "a11y_ok",
    "unit_n",
    "min_bps"
  ],
  "onet-6509-prepare-implement-remedial-programs-students": [
    "enr_n",
    "exit_n",
    "wks_n",
    "min_bps"
  ],
  "onet-6542-assign-grade-class-homework": [
    "asg_n",
    "turn_n",
    "grd_n",
    "min_bps"
  ],
  "onet-6576-prepare-administer-grade-tests-assignments": [
    "tst_n",
    "mean_sc",
    "targ_sc",
    "retest"
  ],
  "onet-6784-maintain-accurate-complete-student-records": [
    "kids_n",
    "imm_ok",
    "rpt_ok",
    "min_bps"
  ],
  "onet-6867-interpret-enforce-provisions-state-education": [
    "rules_n",
    "comp_n",
    "cit_n",
    "max_cit"
  ],
  "onet-6873-prepare-grant-proposals-budgets-program": [
    "ask_c",
    "mat_c",
    "cap_c",
    "idc_bps"
  ],
  "onet-6875-update-content-educational-programs-students": [
    "mods_n",
    "upd_n",
    "obs_n",
    "min_bps"
  ],
  "onet-6878-prepare-approve-manuals-guidelines-reports": [
    "docs_n",
    "rev_n",
    "app_n",
    "min_bps"
  ],
  "onet-8675-prepare-instructional-program-objectives-outlines": [
    "objs_n",
    "map_n",
    "lsn_n",
    "min_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-22438-analyze-performance-data-effectiveness-instructio": [
    "coht_n",
    "min_lft",
    "post_sc",
    "pre_sc"
  ],
  "onet-22445-develop-master-course-documentation-manuals": [
    "min_bps",
    "mods_n",
    "rev_n",
    "std_ok"
  ],
  "onet-5731-evaluate-grade-students-performed-design": [
    "crit_n",
    "pass_bp",
    "pts_got",
    "pts_max"
  ],
  "onet-5886-prepare-submit-required-reports-instruction": [
    "app_n",
    "min_bps",
    "req_n",
    "sub_n"
  ],
  "onet-6188-compile-bibliographies-specialized-outside-reading": [
    "min_src",
    "peer_n",
    "rec_n",
    "src_n"
  ],
  "onet-6216-compile-administer-grade-examinations-assign": [
    "del_n",
    "exms_n",
    "grd_n",
    "seat_n"
  ],
  "onet-6311-evaluate-grade-students-class-assignments": [
    "avg_pt",
    "min_bps",
    "pass_n",
    "pprs_n"
  ],
  "onet-6335-prepare-course-syllabi-homework-assignments": [
    "hnd_n",
    "hw_n",
    "min_wk",
    "wks_n"
  ],
  "onet-6337-maintain-student-attendance-records-grades": [
    "days_n",
    "exc_n",
    "min_bps",
    "pres_n"
  ],
  "onet-6449-prepare-reports-maintain-records-student": [
    "cert_n",
    "hrs_n",
    "min_hr",
    "trns_n"
  ],
  "onet-6457-develop-teaching-aids-instructional-software": [
    "a11y_ok",
    "aids_n",
    "min_bps",
    "unit_n"
  ],
  "onet-6509-prepare-implement-remedial-programs-students": [
    "enr_n",
    "exit_n",
    "min_bps",
    "wks_n"
  ],
  "onet-6542-assign-grade-class-homework": [
    "asg_n",
    "grd_n",
    "min_bps",
    "turn_n"
  ],
  "onet-6576-prepare-administer-grade-tests-assignments": [
    "mean_sc",
    "retest",
    "targ_sc",
    "tst_n"
  ],
  "onet-6784-maintain-accurate-complete-student-records": [
    "imm_ok",
    "kids_n",
    "min_bps",
    "rpt_ok"
  ],
  "onet-6867-interpret-enforce-provisions-state-education": [
    "cit_n",
    "comp_n",
    "max_cit",
    "rules_n"
  ],
  "onet-6873-prepare-grant-proposals-budgets-program": [
    "ask_c",
    "cap_c",
    "idc_bps",
    "mat_c"
  ],
  "onet-6875-update-content-educational-programs-students": [
    "min_bps",
    "mods_n",
    "obs_n",
    "upd_n"
  ],
  "onet-6878-prepare-approve-manuals-guidelines-reports": [
    "app_n",
    "docs_n",
    "min_bps",
    "rev_n"
  ],
  "onet-8675-prepare-instructional-program-objectives-outlines": [
    "lsn_n",
    "map_n",
    "min_bps",
    "objs_n"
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

    def fn_check_prf(tid, d, u):
        def rhe(n, q):
            neg = n < 0
            m = -n if neg else n
            a, b = divmod(m, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r if neg else r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["pre_sc"], 1, 1000)
        b = u.int_in(d["post_sc"], 0, 1000)
        c = u.int_in(d["coht_n"], 1, 50000)
        m = u.int_in(d["min_lft"], 100, 10000)
        if any(v is None for v in (a, b, c, m)):
            return u.inv(tid, "bad_input")
        df = b - a
        rate = rhe(df * 10000, a)
        res = {"task_id": tid, "status": "valid"}
        res["gain_pts"] = df
        res["lift_bps"] = rate
        res["eff_met"] = m <= rate
        return res

    def fn_check_mst(tid, d, u):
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
        x = u.int_in(d["mods_n"], 1, 2000)
        s = u.int_in(d["std_ok"], 0, 2000)
        r = u.int_in(d["rev_n"], 0, 2000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (x, s, r, m)) or s > x or r > x:
            return u.inv(tid, "bad_input")
        pct = rhe(s * 10000, x)
        rem = x - s
        out = {"task_id": tid, "status": "valid"}
        out["std_bps"] = pct
        out["gap_mods"] = rem
        out["accred_ok"] = (pct >= m) and (r == x)
        return out

    def fn_check_dsn(tid, d, u):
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
        c = u.int_in(d["crit_n"], 1, 500)
        g = u.int_in(d["pts_got"], 0, 50000)
        m = u.int_in(d["pts_max"], 1, 50000)
        p = u.int_in(d["pass_bp"], 100, 10000)
        if any(v is None for v in (c, g, m, p)) or g > m:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, m)
        per = rhe(g * 10, c)
        res = {"task_id": tid, "status": "valid"}
        res["score_bps"] = rate
        res["avg_x10"] = per
        res["studio_ok"] = p <= rate
        return res

    def fn_check_inr(tid, d, u):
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
        r = u.int_in(d["req_n"], 1, 5000)
        s = u.int_in(d["sub_n"], 0, 5000)
        a = u.int_in(d["app_n"], 0, 5000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (r, s, a, m)) or s > r or a > s:
            return u.inv(tid, "bad_input")
        pct = rhe(a * 10000, r)
        rem = r - a
        out = {"task_id": tid, "status": "valid"}
        out["app_bps"] = pct
        out["pend_n"] = rem
        out["all_clear"] = (pct >= m) and (a == r)
        return out

    def fn_check_rdb(tid, d, u):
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
        s = u.int_in(d["src_n"], 1, 5000)
        p = u.int_in(d["peer_n"], 0, 5000)
        r = u.int_in(d["rec_n"], 0, 5000)
        m = u.int_in(d["min_src"], 1, 5000)
        if any(v is None for v in (s, p, r, m)) or p > s or r > s:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, s)
        rr = rhe(r * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["peer_bps"] = rp
        res["rec_bps"] = rr
        res["list_ok"] = (s >= m) and (rp >= 6000)
        return res

    CHECK_FNS = {
        "onet-22438-analyze-performance-data-effectiveness-instructio": fn_check_prf,
        "onet-22445-develop-master-course-documentation-manuals": fn_check_mst,
        "onet-5731-evaluate-grade-students-performed-design": fn_check_dsn,
        "onet-5886-prepare-submit-required-reports-instruction": fn_check_inr,
        "onet-6188-compile-bibliographies-specialized-outside-reading": fn_check_rdb,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_exa(tid, d, u):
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
        e = u.int_in(d["exms_n"], 1, 5000)
        s = u.int_in(d["seat_n"], 1, 50000)
        g = u.int_in(d["grd_n"], 0, 50000)
        x = u.int_in(d["del_n"], 0, 5000)
        if any(v is None for v in (e, s, g, x)) or g > s or x > e:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, s)
        gap = s - g
        res = {"task_id": tid, "status": "valid"}
        res["grade_bps"] = rate
        res["left_n"] = gap
        res["all_grd"] = g == s
        return res

    def fn_check_asg(tid, d, u):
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
        n = u.int_in(d["pprs_n"], 1, 10000)
        a = u.int_in(d["avg_pt"], 0, 100)
        p = u.int_in(d["pass_n"], 0, 10000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (n, a, p, m)) or p > n:
            return u.inv(tid, "bad_input")
        pct = rhe(p * 10000, n)
        bad = n - p
        out = {"task_id": tid, "status": "valid"}
        out["pass_bps"] = pct
        out["fail_n"] = bad
        out["class_ok"] = (pct >= m) and (a >= 70)
        return out

    def fn_check_syl(tid, d, u):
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
        w = u.int_in(d["wks_n"], 1, 52)
        h = u.int_in(d["hw_n"], 0, 500)
        n = u.int_in(d["hnd_n"], 0, 500)
        m = u.int_in(d["min_wk"], 1, 52)
        if any(v is None for v in (w, h, n, m)):
            return u.inv(tid, "bad_input")
        sm = n + h
        rt = rhe(sm * 10, w)
        res = {"task_id": tid, "status": "valid"}
        res["tot_items"] = sm
        res["per_wk_x10"] = rt
        res["syl_ok"] = (w >= m) and (h >= w)
        return res

    def fn_check_att(tid, d, u):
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
        n = u.int_in(d["days_n"], 1, 365)
        p = u.int_in(d["pres_n"], 0, 365)
        e = u.int_in(d["exc_n"], 0, 365)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (n, p, e, m)) or p + e > n:
            return u.inv(tid, "bad_input")
        bad = n - (p + e)
        pct = rhe(p * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["unexc_n"] = bad
        out["att_bps"] = pct
        out["att_ok"] = m <= pct
        return out

    def fn_check_trn(tid, d, u):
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
        t = u.int_in(d["trns_n"], 1, 5000)
        c = u.int_in(d["cert_n"], 0, 5000)
        h = u.int_in(d["hrs_n"], 1, 500000)
        m = u.int_in(d["min_hr"], 1, 1000)
        if any(v is None for v in (t, c, h, m)) or c > t:
            return u.inv(tid, "bad_input")
        rc = rhe(c * 10000, t)
        rh = rhe(h * 10, t)
        res = {"task_id": tid, "status": "valid"}
        res["cert_bps"] = rc
        res["hrs_x10"] = rh
        res["trn_ok"] = (rh >= m * 10) and (c == t)
        return res

    CHECK_FNS = {
        "onet-6216-compile-administer-grade-examinations-assign": fn_check_exa,
        "onet-6311-evaluate-grade-students-class-assignments": fn_check_asg,
        "onet-6335-prepare-course-syllabi-homework-assignments": fn_check_syl,
        "onet-6337-maintain-student-attendance-records-grades": fn_check_att,
        "onet-6449-prepare-reports-maintain-records-student": fn_check_trn,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_aid(tid, d, u):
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
        a = u.int_in(d["aids_n"], 1, 5000)
        c = u.int_in(d["a11y_ok"], 0, 5000)
        n = u.int_in(d["unit_n"], 1, 500)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (a, c, n, m)) or c > a:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, a)
        avg = rhe(a * 10, n)
        res = {"task_id": tid, "status": "valid"}
        res["a11y_bps"] = rate
        res["per_unit"] = avg
        res["aid_ok"] = m <= rate
        return res

    def fn_check_rem(tid, d, u):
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
        e = u.int_in(d["enr_n"], 1, 5000)
        x = u.int_in(d["exit_n"], 0, 5000)
        w = u.int_in(d["wks_n"], 1, 52)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (e, x, w, m)) or x > e:
            return u.inv(tid, "bad_input")
        pct = rhe(x * 10000, e)
        rem = e - x
        out = {"task_id": tid, "status": "valid"}
        out["exit_bps"] = pct
        out["stay_n"] = rem
        out["prog_ok"] = m <= pct
        return out

    def fn_check_chw(tid, d, u):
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
        a = u.int_in(d["asg_n"], 1, 10000)
        t = u.int_in(d["turn_n"], 0, 10000)
        g = u.int_in(d["grd_n"], 0, 10000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (a, t, g, m)) or t > a or g > t:
            return u.inv(tid, "bad_input")
        rate = rhe(t * 10000, a)
        rem = t - g
        res = {"task_id": tid, "status": "valid"}
        res["turn_bps"] = rate
        res["ungrd_n"] = rem
        res["hw_ok"] = (rate >= m) and (g == t)
        return res

    def fn_check_tsp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["tst_n"], 1, 500)
        s = u.int_in(d["mean_sc"], 0, 100)
        t = u.int_in(d["targ_sc"], 50, 100)
        r = u.int_in(d["retest"], 0, 5000)
        if any(v is None for v in (n, s, t, r)):
            return u.inv(tid, "bad_input")
        gap = s - t
        out = {"task_id": tid, "status": "valid"}
        out["delta_sc"] = gap
        out["retest_n"] = r
        out["on_targ"] = (s >= t) and (r == 0)
        return out

    def fn_check_chd(tid, d, u):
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
        k = u.int_in(d["kids_n"], 1, 10000)
        i = u.int_in(d["imm_ok"], 0, 10000)
        r = u.int_in(d["rpt_ok"], 0, 10000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (k, i, r, m)) or i > k or r > k:
            return u.inv(tid, "bad_input")
        ri = rhe(i * 10000, k)
        rr = rhe(r * 10000, k)
        res = {"task_id": tid, "status": "valid"}
        res["imm_bps"] = ri
        res["rpt_bps"] = rr
        res["rec_ok"] = (ri >= m) and (rr >= m)
        return res

    CHECK_FNS = {
        "onet-6457-develop-teaching-aids-instructional-software": fn_check_aid,
        "onet-6509-prepare-implement-remedial-programs-students": fn_check_rem,
        "onet-6542-assign-grade-class-homework": fn_check_chw,
        "onet-6576-prepare-administer-grade-tests-assignments": fn_check_tsp,
        "onet-6784-maintain-accurate-complete-student-records": fn_check_chd,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_edc(tid, d, u):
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
        r = u.int_in(d["rules_n"], 1, 5000)
        c = u.int_in(d["comp_n"], 0, 5000)
        x = u.int_in(d["cit_n"], 0, 5000)
        m = u.int_in(d["max_cit"], 0, 500)
        if any(v is None for v in (r, c, x, m)) or c > r:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, r)
        rem = r - c
        res = {"task_id": tid, "status": "valid"}
        res["comp_bps"] = rate
        res["gap_n"] = rem
        res["code_ok"] = (c == r) and (x <= m)
        return res

    def fn_check_grt(tid, d, u):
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
        a = u.int_in(d["ask_c"], 1000, 10**9)
        m = u.int_in(d["mat_c"], 0, 10**9)
        c = u.int_in(d["cap_c"], 1000, 10**9)
        b = u.int_in(d["idc_bps"], 0, 6000)
        if any(v is None for v in (a, m, c, b)):
            return u.inv(tid, "bad_input")
        oh = rhe(b * a, 10000)
        sm = m + oh + a
        out = {"task_id": tid, "status": "valid"}
        out["idc_c"] = oh
        out["tot_proj_c"] = sm
        out["within_cap"] = c >= (a + oh)
        return out

    def fn_check_cur(tid, d, u):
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
        n = u.int_in(d["mods_n"], 1, 5000)
        x = u.int_in(d["upd_n"], 0, 5000)
        o = u.int_in(d["obs_n"], 0, 5000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (n, x, o, m)) or x + o > n:
            return u.inv(tid, "bad_input")
        rate = rhe(x * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["upd_bps"] = rate
        res["obs_left"] = o
        res["cur_ok"] = (rate >= m) and (o == 0)
        return res

    def fn_check_gdl(tid, d, u):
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
        n = u.int_in(d["docs_n"], 1, 5000)
        r = u.int_in(d["rev_n"], 0, 5000)
        a = u.int_in(d["app_n"], 0, 5000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (n, r, a, m)) or r > n or a > r:
            return u.inv(tid, "bad_input")
        pct = rhe(a * 10000, n)
        left = n - a
        out = {"task_id": tid, "status": "valid"}
        out["app_bps"] = pct
        out["unapp_n"] = left
        out["pub_ready"] = (pct >= m) and (a == n)
        return out

    def fn_check_lsn(tid, d, u):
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
        o = u.int_in(d["objs_n"], 1, 5000)
        p = u.int_in(d["map_n"], 0, 5000)
        l = u.int_in(d["lsn_n"], 1, 1000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (o, p, l, m)) or p > o:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, o)
        avg = rhe(o * 10, l)
        res = {"task_id": tid, "status": "valid"}
        res["map_bps"] = rate
        res["obj_lsn_x10"] = avg
        res["aligned"] = m <= rate
        return res

    CHECK_FNS = {
        "onet-6867-interpret-enforce-provisions-state-education": fn_check_edc,
        "onet-6873-prepare-grant-proposals-budgets-program": fn_check_grt,
        "onet-6875-update-content-educational-programs-students": fn_check_cur,
        "onet-6878-prepare-approve-manuals-guidelines-reports": fn_check_gdl,
        "onet-8675-prepare-instructional-program-objectives-outlines": fn_check_lsn,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Analyze performance data to determine effectiveness of instructional systems, courses, or instructional materials": "onet-22438-analyze-performance-data-effectiveness-instructio",
  "Develop master course documentation or manuals according to applicable accreditation, certification": "onet-22445-develop-master-course-documentation-manuals",
  "Evaluate and grade students' work, including work performed in design studios": "onet-5731-evaluate-grade-students-performed-design",
  "Prepare and submit required reports related to instruction": "onet-5886-prepare-submit-required-reports-instruction",
  "Compile bibliographies of specialized materials for outside reading assignments": "onet-6188-compile-bibliographies-specialized-outside-reading",
  "Compile, administer, and grade examinations, or assign this work to others": "onet-6216-compile-administer-grade-examinations-assign",
  "Evaluate and grade students' class work, assignments, and papers": "onet-6311-evaluate-grade-students-class-assignments",
  "Prepare course materials, such as syllabi, homework assignments, and handouts": "onet-6335-prepare-course-syllabi-homework-assignments",
  "Maintain student attendance records, grades, and other required records": "onet-6337-maintain-student-attendance-records-grades",
  "Prepare reports and maintain records, such as student grades, attendance rolls, and training activity details": "onet-6449-prepare-reports-maintain-records-student",
  "Develop teaching aids, such as instructional software, multimedia visual aids, or study materials": "onet-6457-develop-teaching-aids-instructional-software",
  "Prepare and implement remedial programs for students requiring extra help": "onet-6509-prepare-implement-remedial-programs-students",
  "Assign and grade class work and homework": "onet-6542-assign-grade-class-homework",
  "Prepare, administer, and grade tests and assignments to evaluate students' progress": "onet-6576-prepare-administer-grade-tests-assignments",
  "Maintain accurate and complete student records, and prepare reports on children and activities": "onet-6784-maintain-accurate-complete-student-records",
  "Interpret and enforce provisions of state education codes and rules and regulations of state education boards": "onet-6867-interpret-enforce-provisions-state-education",
  "Prepare grant proposals, budgets, and program policies and goals or assist in their preparation": "onet-6873-prepare-grant-proposals-budgets-program",
  "Update the content of educational programs to ensure that students are being trained": "onet-6875-update-content-educational-programs-students",
  "Prepare or approve manuals, guidelines": "onet-6878-prepare-approve-manuals-guidelines-reports",
  "Prepare instructional program objectives, outlines, and lesson plans": "onet-8675-prepare-instructional-program-objectives-outlines"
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
