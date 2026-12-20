#!/usr/bin/env python3
"""Clean-room independent verifier for hr-soc-transit-fta-drug-pool-50."""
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
  "hr-soc-transit-fta-drug-pool-50": "hr-soc-transit-fta-drug-pool-50",
  "hr-soc-union-steward-release-time": "hr-soc-union-steward-release-time",
  "hr-soc-veteran-service-vso-cert": "hr-soc-veteran-service-vso-cert",
  "hr-soc-volunteer-gaap-value": "hr-soc-volunteer-gaap-value",
  "hr-tb-immunization-clinical": "hr-tb-immunization-clinical",
  "hr-timecard-wa-healthcare-breaks": "hr-timecard-wa-healthcare-breaks",
  "hr-wfm-bilingual-shift-coverage": "hr-wfm-bilingual-shift-coverage",
  "hr-wfm-campus-resident-duty-80h": "hr-wfm-campus-resident-duty-80h",
  "hr-wfm-evv-caregiver-gps-tie": "hr-wfm-evv-caregiver-gps-tie",
  "hr-wfm-nurse-skillmix-12h-grid": "hr-wfm-nurse-skillmix-12h-grid",
  "onet-12977-develop-direct-study-courses-religious": "onet-12977-develop-direct-study-courses-religious",
  "onet-12983-schedule-special-events-camps-conferences": "onet-12983-schedule-special-events-camps-conferences",
  "onet-1591-maintain-confidentiality-records-relating-clients": "onet-1591-maintain-confidentiality-records-relating-clients",
  "onet-1594-prepare-maintain-required-treatment-records": "onet-1594-prepare-maintain-required-treatment-records",
  "onet-1604-evaluate-effectiveness-counseling-programs-clients": "onet-1604-evaluate-effectiveness-counseling-programs-clients",
  "onet-1615-write-reports-describing-offenders-progress": "onet-1615-write-reports-describing-offenders-progress",
  "onet-1627-assess-suitability-penitentiary-inmates-release": "onet-1627-assess-suitability-penitentiary-inmates-release",
  "onet-1633-develop-prepare-packets-containing-about": "onet-1633-develop-prepare-packets-containing-about",
  "onet-19027-distribute-flyers-brochures-informational-educati": "onet-19027-distribute-flyers-brochures-informational-educati",
  "onet-19031-maintain-updated-client-records-plans": "onet-19031-maintain-updated-client-records-plans"
}
REQ_FIELDS = {
  "hr-soc-transit-fta-drug-pool-50": [
    "pool_n",
    "tested",
    "pos_n",
    "rate_pct"
  ],
  "hr-soc-union-steward-release-time": [
    "used_h",
    "bank_h",
    "stewards",
    "cap_each"
  ],
  "hr-soc-veteran-service-vso-cert": [
    "vsos",
    "accred",
    "ceu_ok",
    "lapsed"
  ],
  "hr-soc-volunteer-gaap-value": [
    "vol_hrs",
    "rate_c",
    "pro_hrs",
    "pro_c"
  ],
  "hr-tb-immunization-clinical": [
    "clin_n",
    "tb_ok",
    "vax_ok",
    "exempt"
  ],
  "hr-timecard-wa-healthcare-breaks": [
    "shifts",
    "meal_ok",
    "rest_ok",
    "missed"
  ],
  "hr-wfm-bilingual-shift-coverage": [
    "shifts",
    "cov_sh",
    "calls_n",
    "drop_n"
  ],
  "hr-wfm-campus-resident-duty-80h": [
    "wk1_h",
    "wk2_h",
    "wk3_h",
    "wk4_h"
  ],
  "hr-wfm-evv-caregiver-gps-tie": [
    "visits",
    "gps_ok",
    "man_fix",
    "max_m"
  ],
  "hr-wfm-nurse-skillmix-12h-grid": [
    "rn_n",
    "lpn_n",
    "cna_n",
    "min_rn"
  ],
  "onet-12977-develop-direct-study-courses-religious": [
    "lessons",
    "ready_l",
    "enrol",
    "cap_en"
  ],
  "onet-12983-schedule-special-events-camps-conferences": [
    "guests",
    "rooms",
    "per_rm",
    "days_n"
  ],
  "onet-1591-maintain-confidentiality-records-relating-clients": [
    "files",
    "locked",
    "breach",
    "audits"
  ],
  "onet-1594-prepare-maintain-required-treatment-records": [
    "charts",
    "signed",
    "late_n",
    "plans"
  ],
  "onet-1604-evaluate-effectiveness-counseling-programs-clients": [
    "clients",
    "impr_n",
    "drop_n",
    "sess_n"
  ],
  "onet-1615-write-reports-describing-offenders-progress": [
    "cases",
    "filed_r",
    "viol_n",
    "on_time"
  ],
  "onet-1627-assess-suitability-penitentiary-inmates-release": [
    "risk_pt",
    "max_rsk",
    "prog_ok",
    "req_prg"
  ],
  "onet-1633-develop-prepare-packets-containing-about": [
    "packets",
    "items_p",
    "checked",
    "errs"
  ],
  "onet-19027-distribute-flyers-brochures-informational-educati": [
    "printed",
    "dist_n",
    "sites",
    "left_n"
  ],
  "onet-19031-maintain-updated-client-records-plans": [
    "clients",
    "upd_n",
    "overdue",
    "revs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-soc-transit-fta-drug-pool-50": [
    "pool_n",
    "pos_n",
    "rate_pct",
    "tested"
  ],
  "hr-soc-union-steward-release-time": [
    "bank_h",
    "cap_each",
    "stewards",
    "used_h"
  ],
  "hr-soc-veteran-service-vso-cert": [
    "accred",
    "ceu_ok",
    "lapsed",
    "vsos"
  ],
  "hr-soc-volunteer-gaap-value": [
    "pro_c",
    "pro_hrs",
    "rate_c",
    "vol_hrs"
  ],
  "hr-tb-immunization-clinical": [
    "clin_n",
    "exempt",
    "tb_ok",
    "vax_ok"
  ],
  "hr-timecard-wa-healthcare-breaks": [
    "meal_ok",
    "missed",
    "rest_ok",
    "shifts"
  ],
  "hr-wfm-bilingual-shift-coverage": [
    "calls_n",
    "cov_sh",
    "drop_n",
    "shifts"
  ],
  "hr-wfm-campus-resident-duty-80h": [
    "wk1_h",
    "wk2_h",
    "wk3_h",
    "wk4_h"
  ],
  "hr-wfm-evv-caregiver-gps-tie": [
    "gps_ok",
    "man_fix",
    "max_m",
    "visits"
  ],
  "hr-wfm-nurse-skillmix-12h-grid": [
    "cna_n",
    "lpn_n",
    "min_rn",
    "rn_n"
  ],
  "onet-12977-develop-direct-study-courses-religious": [
    "cap_en",
    "enrol",
    "lessons",
    "ready_l"
  ],
  "onet-12983-schedule-special-events-camps-conferences": [
    "days_n",
    "guests",
    "per_rm",
    "rooms"
  ],
  "onet-1591-maintain-confidentiality-records-relating-clients": [
    "audits",
    "breach",
    "files",
    "locked"
  ],
  "onet-1594-prepare-maintain-required-treatment-records": [
    "charts",
    "late_n",
    "plans",
    "signed"
  ],
  "onet-1604-evaluate-effectiveness-counseling-programs-clients": [
    "clients",
    "drop_n",
    "impr_n",
    "sess_n"
  ],
  "onet-1615-write-reports-describing-offenders-progress": [
    "cases",
    "filed_r",
    "on_time",
    "viol_n"
  ],
  "onet-1627-assess-suitability-penitentiary-inmates-release": [
    "max_rsk",
    "prog_ok",
    "req_prg",
    "risk_pt"
  ],
  "onet-1633-develop-prepare-packets-containing-about": [
    "checked",
    "errs",
    "items_p",
    "packets"
  ],
  "onet-19027-distribute-flyers-brochures-informational-educati": [
    "dist_n",
    "left_n",
    "printed",
    "sites"
  ],
  "onet-19031-maintain-updated-client-records-plans": [
    "clients",
    "overdue",
    "revs",
    "upd_n"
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

    def fn_check_fta(tid, d, u):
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
        p = u.int_in(d["pool_n"], 1, 50000)
        t = u.int_in(d["tested"], 0, 50000)
        pos = u.int_in(d["pos_n"], 0, 50000)
        r = u.int_in(d["rate_pct"], 10, 100)
        if any(v is None for v in (p, t, pos, r)) or pos > t:
            return u.inv(tid, "bad_input")
        need = (r * p - 1) // 100 + 1
        res = {"task_id": tid, "status": "valid"}
        res["test_bps"] = rhe(t * 10000, p)
        res["req_tests"] = need
        res["fta_ok"] = t >= need
        return res

    def fn_check_stw(tid, d, u):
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
        uh = u.int_in(d["used_h"], 0, 50000)
        b = u.int_in(d["bank_h"], 1, 50000)
        s = u.int_in(d["stewards"], 1, 500)
        c = u.int_in(d["cap_each"], 1, 2000)
        if any(v is None for v in (uh, b, s, c)):
            return u.inv(tid, "bad_input")
        left = b - uh
        per = rhe(uh, s)
        out = {"task_id": tid, "status": "valid"}
        out["rem_hrs"] = left
        out["avg_hrs"] = per
        out["within_bank"] = (b >= uh) and (per <= c)
        return out

    def fn_check_vso(tid, d, u):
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
        v = u.int_in(d["vsos"], 1, 5000)
        a = u.int_in(d["accred"], 0, 5000)
        c = u.int_in(d["ceu_ok"], 0, 5000)
        l = u.int_in(d["lapsed"], 0, 5000)
        if any(x is None for x in (v, a, c, l)) or a + l != v or c > a:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["acc_bps"] = rhe(a * 10000, v)
        res["lapsed_n"] = l
        res["vso_ok"] = (l == 0) and (c == v)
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
        vh = u.int_in(d["vol_hrs"], 0, 500000)
        rc = u.int_in(d["rate_c"], 500, 20000)
        ph = u.int_in(d["pro_hrs"], 0, 500000)
        pc = u.int_in(d["pro_c"], 1000, 100000)
        if any(v is None for v in (vh, rc, ph, pc)):
            return u.inv(tid, "bad_input")
        bk = rhe(pc * ph, 100)
        out = {"task_id": tid, "status": "valid"}
        out["gaap_usd"] = bk
        out["note_usd"] = rhe(rc * vh, 100)
        out["bookable"] = bk >= 1
        return out

    def fn_check_tbi(tid, d, u):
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
        c = u.int_in(d["clin_n"], 1, 50000)
        t = u.int_in(d["tb_ok"], 0, 50000)
        v = u.int_in(d["vax_ok"], 0, 50000)
        e = u.int_in(d["exempt"], 0, 50000)
        if any(x is None for x in (c, t, v, e)) or t > c or v + e > c:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["tb_bps"] = rhe(t * 10000, c)
        res["vax_bps"] = rhe((e + v) * 10000, c)
        res["clin_ok"] = (t == c) and (v + e == c)
        return res

    CHECK_FNS = {
        "hr-soc-transit-fta-drug-pool-50": fn_check_fta,
        "hr-soc-union-steward-release-time": fn_check_stw,
        "hr-soc-veteran-service-vso-cert": fn_check_vso,
        "hr-soc-volunteer-gaap-value": fn_check_vol,
        "hr-tb-immunization-clinical": fn_check_tbi,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_wab(tid, d, u):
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
        s = u.int_in(d["shifts"], 1, 50000)
        m = u.int_in(d["meal_ok"], 0, 50000)
        r = u.int_in(d["rest_ok"], 0, 50000)
        ms = u.int_in(d["missed"], 0, 50000)
        if any(v is None for v in (s, m, r, ms)) or m > s or r > s:
            return u.inv(tid, "bad_input")
        mr = rhe(m * 10000, s)
        rr = rhe(r * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["meal_bps"] = mr
        res["rest_bps"] = rr
        res["wa_ok"] = (mr >= 8000) and (rr >= 8000) and (ms == 0)
        return res

    def fn_check_bil(tid, d, u):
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
        s = u.int_in(d["shifts"], 1, 5000)
        cv = u.int_in(d["cov_sh"], 0, 5000)
        cl = u.int_in(d["calls_n"], 1, 50000)
        dr = u.int_in(d["drop_n"], 0, 50000)
        if any(v is None for v in (s, cv, cl, dr)) or cv > s or dr > cl:
            return u.inv(tid, "bad_input")
        drp = rhe(dr * 10000, cl)
        out = {"task_id": tid, "status": "valid"}
        out["cov_bps"] = rhe(cv * 10000, s)
        out["drop_bps"] = drp
        out["cov_ok"] = (cv == s) and (drp <= 200)
        return out

    def fn_check_r80(tid, d, u):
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
        a = u.int_in(d["wk1_h"], 0, 140)
        b = u.int_in(d["wk2_h"], 0, 140)
        c = u.int_in(d["wk3_h"], 0, 140)
        e = u.int_in(d["wk4_h"], 0, 140)
        if any(v is None for v in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        sm = a + b + c + e
        res = {"task_id": tid, "status": "valid"}
        res["tot_4wk"] = sm
        res["avg_wk"] = rhe(sm, 4)
        res["acgme_ok"] = sm <= 320
        return res

    def fn_check_evv(tid, d, u):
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
        v = u.int_in(d["visits"], 1, 50000)
        g = u.int_in(d["gps_ok"], 0, 50000)
        m = u.int_in(d["man_fix"], 0, 50000)
        mx = u.int_in(d["max_m"], 10, 5000)
        if any(x is None for x in (v, g, m, mx)) or g + m > v:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, v)
        out = {"task_id": tid, "status": "valid"}
        out["gps_bps"] = rate
        out["unver_v"] = v - (g + m)
        out["evv_ok"] = (rate >= 8500) and (g + m == v)
        return out

    def fn_check_n12(tid, d, u):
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
        r = u.int_in(d["rn_n"], 0, 500)
        l = u.int_in(d["lpn_n"], 0, 500)
        c = u.int_in(d["cna_n"], 0, 500)
        m = u.int_in(d["min_rn"], 1, 100)
        if any(v is None for v in (r, l, c, m)) or r + l + c == 0:
            return u.inv(tid, "bad_input")
        sm = c + l + r
        rate = rhe(r * 10000, sm)
        res = {"task_id": tid, "status": "valid"}
        res["tot_staff"] = sm
        res["rn_bps"] = rate
        res["mix_ok"] = rate >= 100 * m
        return res

    CHECK_FNS = {
        "hr-timecard-wa-healthcare-breaks": fn_check_wab,
        "hr-wfm-bilingual-shift-coverage": fn_check_bil,
        "hr-wfm-campus-resident-duty-80h": fn_check_r80,
        "hr-wfm-evv-caregiver-gps-tie": fn_check_evv,
        "hr-wfm-nurse-skillmix-12h-grid": fn_check_n12,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_rel(tid, d, u):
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
        l = u.int_in(d["lessons"], 1, 500)
        r = u.int_in(d["ready_l"], 0, 500)
        e = u.int_in(d["enrol"], 0, 5000)
        c = u.int_in(d["cap_en"], 1, 5000)
        if any(v is None for v in (l, r, e, c)) or r > l:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["ready_bps"] = rhe(r * 10000, l)
        res["seats_left"] = c - e
        res["course_ok"] = (r == l) and (e <= c)
        return res

    def fn_check_evt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["guests"], 1, 50000)
        r = u.int_in(d["rooms"], 1, 5000)
        p = u.int_in(d["per_rm"], 1, 500)
        dy = u.int_in(d["days_n"], 1, 60)
        if any(v is None for v in (g, r, p, dy)):
            return u.inv(tid, "bad_input")
        tot = p * r
        rem = tot - g
        out = {"task_id": tid, "status": "valid"}
        out["cap_guests"] = tot
        out["spare_beds"] = rem
        out["fits_venue"] = tot >= g
        return out

    def fn_check_cnf(tid, d, u):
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
        f = u.int_in(d["files"], 1, 50000)
        l = u.int_in(d["locked"], 0, 50000)
        b = u.int_in(d["breach"], 0, 5000)
        a = u.int_in(d["audits"], 1, 5000)
        if any(v is None for v in (f, l, b, a)) or l > f:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["lock_bps"] = rhe(l * 10000, f)
        res["unlocked"] = f - l
        res["priv_ok"] = (l == f) and (b == 0)
        return res

    def fn_check_trt(tid, d, u):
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
        c = u.int_in(d["charts"], 1, 50000)
        s = u.int_in(d["signed"], 0, 50000)
        l = u.int_in(d["late_n"], 0, 50000)
        p = u.int_in(d["plans"], 0, 50000)
        if any(v is None for v in (c, s, l, p)) or s > c:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["sign_bps"] = rhe(s * 10000, c)
        out["unsigned"] = c - s
        out["chart_ok"] = (s == c) and (l == 0)
        return out

    def fn_check_cns(tid, d, u):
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
        c = u.int_in(d["clients"], 1, 50000)
        i = u.int_in(d["impr_n"], 0, 50000)
        dr = u.int_in(d["drop_n"], 0, 50000)
        s = u.int_in(d["sess_n"], 1, 500000)
        if any(v is None for v in (c, i, dr, s)) or i + dr > c:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["impr_bps"] = rate
        res["sess_per"] = rhe(s, c)
        res["prog_ok"] = rate >= 7000
        return res

    CHECK_FNS = {
        "onet-12977-develop-direct-study-courses-religious": fn_check_rel,
        "onet-12983-schedule-special-events-camps-conferences": fn_check_evt,
        "onet-1591-maintain-confidentiality-records-relating-clients": fn_check_cnf,
        "onet-1594-prepare-maintain-required-treatment-records": fn_check_trt,
        "onet-1604-evaluate-effectiveness-counseling-programs-clients": fn_check_cns,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_off(tid, d, u):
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
        c = u.int_in(d["cases"], 1, 5000)
        f = u.int_in(d["filed_r"], 0, 5000)
        v = u.int_in(d["viol_n"], 0, 5000)
        o = u.int_in(d["on_time"], 0, 5000)
        if any(x is None for x in (c, f, v, o)) or f > c or o > f:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["filed_bps"] = rhe(f * 10000, c)
        res["pending_r"] = c - f
        res["rep_ok"] = (f == c) and (o == c)
        return res

    def fn_check_inm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["risk_pt"], 0, 100)
        m = u.int_in(d["max_rsk"], 1, 100)
        p = u.int_in(d["prog_ok"], 0, 50)
        q = u.int_in(d["req_prg"], 1, 50)
        if any(v is None for v in (r, m, p, q)):
            return u.inv(tid, "bad_input")
        dr = m - r
        dp = p - q
        out = {"task_id": tid, "status": "valid"}
        out["risk_margin"] = dr
        out["prog_margin"] = dp
        out["elig_rel"] = (r <= m) and (p >= q)
        return out

    def fn_check_pkt(tid, d, u):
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
        p = u.int_in(d["packets"], 1, 50000)
        i = u.int_in(d["items_p"], 1, 100)
        c = u.int_in(d["checked"], 0, 50000)
        e = u.int_in(d["errs"], 0, 50000)
        if any(v is None for v in (p, i, c, e)) or c > p:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["tot_items"] = i * p
        res["chk_bps"] = rhe(c * 10000, p)
        res["pkt_ok"] = (c == p) and (e == 0)
        return res

    def fn_check_fly(tid, d, u):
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
        p = u.int_in(d["printed"], 1, 500000)
        ds = u.int_in(d["dist_n"], 0, 500000)
        s = u.int_in(d["sites"], 1, 5000)
        l = u.int_in(d["left_n"], 0, 500000)
        if any(v is None for v in (p, ds, s, l)) or ds + l != p:
            return u.inv(tid, "bad_input")
        rate = rhe(ds * 10000, p)
        out = {"task_id": tid, "status": "valid"}
        out["dist_bps"] = rate
        out["per_site"] = rhe(ds, s)
        out["goal_met"] = rate >= 9000
        return out

    def fn_check_cpl(tid, d, u):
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
        c = u.int_in(d["clients"], 1, 50000)
        up = u.int_in(d["upd_n"], 0, 50000)
        o = u.int_in(d["overdue"], 0, 50000)
        r = u.int_in(d["revs"], 0, 100000)
        if any(v is None for v in (c, up, o, r)) or up + o != c:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["upd_bps"] = rhe(up * 10000, c)
        res["overdue_n"] = o
        res["plans_ok"] = o == 0
        return res

    CHECK_FNS = {
        "onet-1615-write-reports-describing-offenders-progress": fn_check_off,
        "onet-1627-assess-suitability-penitentiary-inmates-release": fn_check_inm,
        "onet-1633-develop-prepare-packets-containing-about": fn_check_pkt,
        "onet-19027-distribute-flyers-brochures-informational-educati": fn_check_fly,
        "onet-19031-maintain-updated-client-records-plans": fn_check_cpl,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Public transit safety-sensitive roster to FTA 50% drug & 10% alcohol": "hr-soc-transit-fta-drug-pool-50",
  "Public-sector union steward timecards to CBA paid release-time cap": "hr-soc-union-steward-release-time",
  "County Veteran Service Officer (VSO) roster to VA accreditation & TRIP": "hr-soc-veteran-service-vso-cert",
  "Nonprofit volunteer time logs + Independent Sector state rates to GAAP": "hr-soc-volunteer-gaap-value",
  "Clinical/social-care new-hire health clearance log to Day-1 vaccine gate": "hr-tb-immunization-clinical",
  "WA nurse/clinic timecards + missed-break codes to RCW 49.12.480 audit": "hr-timecard-wa-healthcare-breaks",
  "Intake clinic schedule + bilingual staff tags to Spanish/ASL coverage": "hr-wfm-bilingual-shift-coverage",
  "Medical resident/intern shift logs to ACGME 80h/wk & 24+4h duty rules": "hr-wfm-campus-resident-duty-80h",
  "Home-care Electronic Visit Verification (EVV) punches to Medicaid auth": "hr-wfm-evv-caregiver-gps-tie",
  "Hospital unit census acuity + RN/LPN/CNA shifts to 12h skill-mix floor": "hr-wfm-nurse-skillmix-12h-grid",
  "Develop or direct study courses or religious education programs within congregations": "onet-12977-develop-direct-study-courses-religious",
  "Schedule special events, such as camps, conferences, meetings, seminars, or retreats": "onet-12983-schedule-special-events-camps-conferences",
  "Maintain confidentiality of records relating to clients' treatment": "onet-1591-maintain-confidentiality-records-relating-clients",
  "Prepare and maintain all required treatment records and reports": "onet-1594-prepare-maintain-required-treatment-records",
  "Evaluate the effectiveness of counseling programs on clients' progress": "onet-1604-evaluate-effectiveness-counseling-programs-clients",
  "Write reports describing offenders' progress": "onet-1615-write-reports-describing-offenders-progress",
  "Assess the suitability of penitentiary inmates": "onet-1627-assess-suitability-penitentiary-inmates-release",
  "Develop and prepare packets containing information about social service agencies, assistance organizations": "onet-1633-develop-prepare-packets-containing-about",
  "Distribute flyers, brochures": "onet-19027-distribute-flyers-brochures-informational-educati",
  "Maintain updated client records with plans, notes, appropriate forms, or related information": "onet-19031-maintain-updated-client-records-plans"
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
