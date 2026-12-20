#!/usr/bin/env python3
"""Clean-room independent verifier for hr-403b-15yr-catchup-calc."""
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
  "hr-403b-15yr-catchup-calc": "hr-403b-15yr-catchup-calc",
  "hr-457b-double-limit-catchup": "hr-457b-double-limit-catchup",
  "hr-aca-union-multiemployer-2e": "hr-aca-union-multiemployer-2e",
  "hr-comp-hourly-step-progression": "hr-comp-hourly-step-progression",
  "hr-loop-language-interpreter": "hr-loop-language-interpreter",
  "hr-offer-cba-step-placement": "hr-offer-cba-step-placement",
  "hr-resume-public-sector-ksas": "hr-resume-public-sector-ksas",
  "hr-safety-resp-fit-test-annual": "hr-safety-resp-fit-test-annual",
  "hr-screen-civil-vet-preference": "hr-screen-civil-vet-preference",
  "hr-screen-edu-credential-tier": "hr-screen-edu-credential-tier",
  "hr-sep-union-bumping-recall-list": "hr-sep-union-bumping-recall-list",
  "hr-soc-2cfr200-grant-effort": "hr-soc-2cfr200-grant-effort",
  "hr-soc-403b-universal-avail-qa": "hr-soc-403b-universal-avail-qa",
  "hr-soc-ada-para-transit-driver": "hr-soc-ada-para-transit-driver",
  "hr-soc-americorps-segal-hours": "hr-soc-americorps-segal-hours",
  "hr-soc-camp-counselor-flsa-13a3": "hr-soc-camp-counselor-flsa-13a3",
  "hr-soc-ceus-lcsw-lpc-rn-renewal": "hr-soc-ceus-lcsw-lpc-rn-renewal",
  "hr-soc-childcare-age-ratio-grid": "hr-soc-childcare-age-ratio-grid",
  "hr-soc-civil-rule-of-three": "hr-soc-civil-rule-of-three",
  "hr-soc-clergy-housing-allowance": "hr-soc-clergy-housing-allowance"
}
REQ_FIELDS = {
  "hr-403b-15yr-catchup-calc": [
    "yrs_svc",
    "prior_cu",
    "life_cap",
    "ann_cap"
  ],
  "hr-457b-double-limit-catchup": [
    "base_lim",
    "unused_p",
    "contrib",
    "yrs_left"
  ],
  "hr-aca-union-multiemployer-2e": [
    "ft_emp",
    "covered",
    "late_pay",
    "min_pct"
  ],
  "hr-comp-hourly-step-progression": [
    "base_c",
    "step_n",
    "inc_c",
    "cap_c"
  ],
  "hr-loop-language-interpreter": [
    "reqs",
    "matched",
    "wait_m",
    "max_m"
  ],
  "hr-offer-cba-step-placement": [
    "yrs_exp",
    "yr_step",
    "max_stp",
    "base_usd"
  ],
  "hr-resume-public-sector-ksas": [
    "ksas",
    "met_k",
    "score",
    "pass_sc"
  ],
  "hr-safety-resp-fit-test-annual": [
    "staff",
    "tested",
    "overdue",
    "failed"
  ],
  "hr-screen-civil-vet-preference": [
    "exam_sc",
    "vet_pts",
    "pass_sc",
    "cap_sc"
  ],
  "hr-screen-edu-credential-tier": [
    "credits",
    "min_cr",
    "lic_ok",
    "exp_yrs"
  ],
  "hr-sep-union-bumping-recall-list": [
    "laid_off",
    "placed",
    "recall_n",
    "sen_yrs"
  ],
  "hr-soc-2cfr200-grant-effort": [
    "alloc_p",
    "cert_p",
    "grants",
    "late_n"
  ],
  "hr-soc-403b-universal-avail-qa": [
    "elig_n",
    "notified",
    "excluded",
    "bad_ex"
  ],
  "hr-soc-ada-para-transit-driver": [
    "drivers",
    "cert_n",
    "med_due",
    "lift_ok"
  ],
  "hr-soc-americorps-segal-hours": [
    "hrs_done",
    "req_hrs",
    "award_u",
    "terms"
  ],
  "hr-soc-camp-counselor-flsa-13a3": [
    "open_mo",
    "low6_rev",
    "hi6_rev",
    "hrs_wk"
  ],
  "hr-soc-ceus-lcsw-lpc-rn-renewal": [
    "done_ceu",
    "req_ceu",
    "eth_ceu",
    "min_eth"
  ],
  "hr-soc-childcare-age-ratio-grid": [
    "kids",
    "staff",
    "max_rat",
    "rooms"
  ],
  "hr-soc-civil-rule-of-three": [
    "cands",
    "top_rank",
    "min_pick",
    "vet_top"
  ],
  "hr-soc-clergy-housing-allowance": [
    "desig_u",
    "actual_u",
    "frv_u",
    "salary_u"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-403b-15yr-catchup-calc": [
    "ann_cap",
    "life_cap",
    "prior_cu",
    "yrs_svc"
  ],
  "hr-457b-double-limit-catchup": [
    "base_lim",
    "contrib",
    "unused_p",
    "yrs_left"
  ],
  "hr-aca-union-multiemployer-2e": [
    "covered",
    "ft_emp",
    "late_pay",
    "min_pct"
  ],
  "hr-comp-hourly-step-progression": [
    "base_c",
    "cap_c",
    "inc_c",
    "step_n"
  ],
  "hr-loop-language-interpreter": [
    "matched",
    "max_m",
    "reqs",
    "wait_m"
  ],
  "hr-offer-cba-step-placement": [
    "base_usd",
    "max_stp",
    "yr_step",
    "yrs_exp"
  ],
  "hr-resume-public-sector-ksas": [
    "ksas",
    "met_k",
    "pass_sc",
    "score"
  ],
  "hr-safety-resp-fit-test-annual": [
    "failed",
    "overdue",
    "staff",
    "tested"
  ],
  "hr-screen-civil-vet-preference": [
    "cap_sc",
    "exam_sc",
    "pass_sc",
    "vet_pts"
  ],
  "hr-screen-edu-credential-tier": [
    "credits",
    "exp_yrs",
    "lic_ok",
    "min_cr"
  ],
  "hr-sep-union-bumping-recall-list": [
    "laid_off",
    "placed",
    "recall_n",
    "sen_yrs"
  ],
  "hr-soc-2cfr200-grant-effort": [
    "alloc_p",
    "cert_p",
    "grants",
    "late_n"
  ],
  "hr-soc-403b-universal-avail-qa": [
    "bad_ex",
    "elig_n",
    "excluded",
    "notified"
  ],
  "hr-soc-ada-para-transit-driver": [
    "cert_n",
    "drivers",
    "lift_ok",
    "med_due"
  ],
  "hr-soc-americorps-segal-hours": [
    "award_u",
    "hrs_done",
    "req_hrs",
    "terms"
  ],
  "hr-soc-camp-counselor-flsa-13a3": [
    "hi6_rev",
    "hrs_wk",
    "low6_rev",
    "open_mo"
  ],
  "hr-soc-ceus-lcsw-lpc-rn-renewal": [
    "done_ceu",
    "eth_ceu",
    "min_eth",
    "req_ceu"
  ],
  "hr-soc-childcare-age-ratio-grid": [
    "kids",
    "max_rat",
    "rooms",
    "staff"
  ],
  "hr-soc-civil-rule-of-three": [
    "cands",
    "min_pick",
    "top_rank",
    "vet_top"
  ],
  "hr-soc-clergy-housing-allowance": [
    "actual_u",
    "desig_u",
    "frv_u",
    "salary_u"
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

    def fn_check_b403(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        y = u.int_in(d["yrs_svc"], 1, 60)
        p = u.int_in(d["prior_cu"], 0, 100000)
        l = u.int_in(d["life_cap"], 1000, 100000)
        a = u.int_in(d["ann_cap"], 500, 50000)
        if any(v is None for v in (y, p, l, a)):
            return u.inv(tid, "bad_input")
        left = l - p if l > p else 0
        grant = 0
        if y >= 15:
            grant = a if a < left else left
        res = {"task_id": tid, "status": "valid"}
        res["rem_life"] = left
        res["allow_cu"] = grant
        res["elig"] = (y >= 15) and (grant > 0)
        return res

    def fn_check_b457(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_lim"], 1000, 100000)
        up = u.int_in(d["unused_p"], 0, 200000)
        c = u.int_in(d["contrib"], 0, 200000)
        y = u.int_in(d["yrs_left"], 0, 30)
        if any(v is None for v in (b, up, c, y)):
            return u.inv(tid, "bad_input")
        cap = b
        if 1 <= y <= 3:
            cap = b + (b if b < up else up)
        ex = c - cap if c > cap else 0
        out = {"task_id": tid, "status": "valid"}
        out["max_contrib"] = cap
        out["excess"] = ex
        out["within_lim"] = c <= cap
        return out

    def fn_check_aca(tid, d, u):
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
        f = u.int_in(d["ft_emp"], 1, 50000)
        c = u.int_in(d["covered"], 0, 50000)
        l = u.int_in(d["late_pay"], 0, 5000)
        m = u.int_in(d["min_pct"], 50, 100)
        if any(v is None for v in (f, c, l, m)) or c > f:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["cov_bps"] = rate
        res["uncov_n"] = f - c
        res["safe_2e"] = (rate >= m * 100) and (l == 0)
        return res

    def fn_check_stp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_c"], 500, 50000)
        s = u.int_in(d["step_n"], 0, 30)
        i = u.int_in(d["inc_c"], 10, 5000)
        c = u.int_in(d["cap_c"], 500, 100000)
        if any(v is None for v in (b, s, i, c)):
            return u.inv(tid, "bad_input")
        tot = b + i * s
        eff = c if tot > c else tot
        out = {"task_id": tid, "status": "valid"}
        out["raw_c"] = tot
        out["rate_c"] = eff
        out["capped"] = tot > c
        return out

    def fn_check_lng(tid, d, u):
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
        r = u.int_in(d["reqs"], 1, 50000)
        m = u.int_in(d["matched"], 0, 50000)
        w = u.int_in(d["wait_m"], 0, 1000)
        mx = u.int_in(d["max_m"], 1, 1000)
        if any(v is None for v in (r, m, w, mx)) or m > r:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["match_bps"] = rhe(m * 10000, r)
        res["unmatched"] = r - m
        res["sla_ok"] = (m == r) and (w <= mx)
        return res

    CHECK_FNS = {
        "hr-403b-15yr-catchup-calc": fn_check_b403,
        "hr-457b-double-limit-catchup": fn_check_b457,
        "hr-aca-union-multiemployer-2e": fn_check_aca,
        "hr-comp-hourly-step-progression": fn_check_stp,
        "hr-loop-language-interpreter": fn_check_lng,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_cba(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        y = u.int_in(d["yrs_exp"], 0, 50)
        sp = u.int_in(d["yr_step"], 1, 10)
        mx = u.int_in(d["max_stp"], 1, 30)
        bs = u.int_in(d["base_usd"], 10000, 500000)
        if any(v is None for v in (y, sp, mx, bs)):
            return u.inv(tid, "bad_input")
        raw = 1 + (y // sp)
        pl = mx if raw > mx else raw
        res = {"task_id": tid, "status": "valid"}
        res["placed_step"] = pl
        res["at_top"] = pl == mx
        res["offer_usd"] = bs + 2000 * (pl - 1)
        return res

    def fn_check_ksa(tid, d, u):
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
        k = u.int_in(d["ksas"], 1, 100)
        m = u.int_in(d["met_k"], 0, 100)
        s = u.int_in(d["score"], 0, 100)
        p = u.int_in(d["pass_sc"], 1, 100)
        if any(v is None for v in (k, m, s, p)) or m > k:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["ksa_bps"] = rhe(m * 10000, k)
        out["margin"] = s - p
        out["qual"] = (m == k) and (s >= p)
        return out

    def fn_check_fit(tid, d, u):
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
        s = u.int_in(d["staff"], 1, 50000)
        t = u.int_in(d["tested"], 0, 50000)
        o = u.int_in(d["overdue"], 0, 50000)
        f = u.int_in(d["failed"], 0, 50000)
        if any(v is None for v in (s, t, o, f)) or t + o != s or f > t:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["test_bps"] = rhe(t * 10000, s)
        res["passed_n"] = t - f
        res["osha_ok"] = (o == 0) and (f == 0)
        return res

    def fn_check_vet(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exam_sc"], 0, 100)
        v = u.int_in(d["vet_pts"], 0, 15)
        p = u.int_in(d["pass_sc"], 1, 100)
        c = u.int_in(d["cap_sc"], 50, 120)
        if any(x is None for x in (e, v, p, c)):
            return u.inv(tid, "bad_input")
        tot = e
        if e >= p:
            tot = c if e + v > c else e + v
        out = {"task_id": tid, "status": "valid"}
        out["final_sc"] = tot
        out["pref_add"] = tot - e
        out["passed"] = e >= p
        return out

    def fn_check_edu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["credits"], 0, 300)
        m = u.int_in(d["min_cr"], 1, 300)
        l = u.int_in(d["lic_ok"], 0, 10)
        y = u.int_in(d["exp_yrs"], 0, 50)
        if any(v is None for v in (c, m, l, y)):
            return u.inv(tid, "bad_input")
        diff = c - m
        res = {"task_id": tid, "status": "valid"}
        res["credit_gap"] = diff
        res["has_lic"] = l > 0
        res["tier_ok"] = (c >= m) and (l > 0)
        return res

    CHECK_FNS = {
        "hr-offer-cba-step-placement": fn_check_cba,
        "hr-resume-public-sector-ksas": fn_check_ksa,
        "hr-safety-resp-fit-test-annual": fn_check_fit,
        "hr-screen-civil-vet-preference": fn_check_vet,
        "hr-screen-edu-credential-tier": fn_check_edu,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_bmp(tid, d, u):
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
        l = u.int_in(d["laid_off"], 1, 5000)
        p = u.int_in(d["placed"], 0, 5000)
        r = u.int_in(d["recall_n"], 0, 5000)
        s = u.int_in(d["sen_yrs"], 1, 50)
        if any(v is None for v in (l, p, r, s)) or p > l:
            return u.inv(tid, "bad_input")
        unp = l - p
        res = {"task_id": tid, "status": "valid"}
        res["place_bps"] = rhe(p * 10000, l)
        res["on_recall"] = unp
        res["list_match"] = r == unp
        return res

    def fn_check_grt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["alloc_p"], 1, 150)
        c = u.int_in(d["cert_p"], 0, 150)
        g = u.int_in(d["grants"], 1, 50)
        l = u.int_in(d["late_n"], 0, 50)
        if any(v is None for v in (a, c, g, l)):
            return u.inv(tid, "bad_input")
        dl = c - a
        ad = dl if dl >= 0 else -dl
        out = {"task_id": tid, "status": "valid"}
        out["diff_pct"] = dl
        out["over_100"] = (a > 100) or (c > 100)
        out["cfr_ok"] = (ad <= 5) and (a <= 100) and (l == 0)
        return out

    def fn_check_uav(tid, d, u):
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
        e = u.int_in(d["elig_n"], 1, 50000)
        n = u.int_in(d["notified"], 0, 50000)
        x = u.int_in(d["excluded"], 0, 50000)
        b = u.int_in(d["bad_ex"], 0, 50000)
        if any(v is None for v in (e, n, x, b)) or n > e or b > x:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["not_bps"] = rhe(n * 10000, e)
        res["unnotified"] = e - n
        res["ua_ok"] = (n == e) and (b == 0)
        return res

    def fn_check_ada(tid, d, u):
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
        dr = u.int_in(d["drivers"], 1, 5000)
        c = u.int_in(d["cert_n"], 0, 5000)
        m = u.int_in(d["med_due"], 0, 5000)
        l = u.int_in(d["lift_ok"], 0, 5000)
        if any(v is None for v in (dr, c, m, l)) or c > dr or l > dr:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["cert_bps"] = rhe(c * 10000, dr)
        out["uncert"] = dr - c
        out["fleet_ok"] = (c == dr) and (l == dr) and (m == 0)
        return out

    def fn_check_seg(tid, d, u):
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
        h = u.int_in(d["hrs_done"], 0, 5000)
        r = u.int_in(d["req_hrs"], 300, 2000)
        a = u.int_in(d["award_u"], 1000, 20000)
        t = u.int_in(d["terms"], 1, 4)
        if any(v is None for v in (h, r, a, t)):
            return u.inv(tid, "bad_input")
        left = r - h if r > h else 0
        res = {"task_id": tid, "status": "valid"}
        res["prog_bps"] = rhe(h * 10000, r)
        res["rem_hrs"] = left
        res["earned"] = h >= r
        return res

    CHECK_FNS = {
        "hr-sep-union-bumping-recall-list": fn_check_bmp,
        "hr-soc-2cfr200-grant-effort": fn_check_grt,
        "hr-soc-403b-universal-avail-qa": fn_check_uav,
        "hr-soc-ada-para-transit-driver": fn_check_ada,
        "hr-soc-americorps-segal-hours": fn_check_seg,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_cmp(tid, d, u):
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
        m = u.int_in(d["open_mo"], 1, 12)
        lo = u.int_in(d["low6_rev"], 0, 10**7)
        hi = u.int_in(d["hi6_rev"], 1, 10**7)
        hw = u.int_in(d["hrs_wk"], 1, 100)
        if any(v is None for v in (m, lo, hi, hw)) or lo > hi:
            return u.inv(tid, "bad_input")
        rate = rhe(lo * 10000, hi)
        res = {"task_id": tid, "status": "valid"}
        res["rev_bps"] = rate
        res["seas_ok"] = m <= 7
        res["ex_13a3"] = (m <= 7) or (rate <= 3333)
        return res

    def fn_check_ceu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dn = u.int_in(d["done_ceu"], 0, 500)
        rq = u.int_in(d["req_ceu"], 1, 500)
        et = u.int_in(d["eth_ceu"], 0, 200)
        me = u.int_in(d["min_eth"], 0, 200)
        if any(v is None for v in (dn, rq, et, me)) or et > dn:
            return u.inv(tid, "bad_input")
        c_gap = rq - dn if rq > dn else 0
        e_gap = me - et if me > et else 0
        out = {"task_id": tid, "status": "valid"}
        out["rem_ceu"] = c_gap
        out["rem_eth"] = e_gap
        out["renew_ok"] = (dn >= rq) and (et >= me)
        return out

    def fn_check_chd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = u.int_in(d["kids"], 1, 5000)
        s = u.int_in(d["staff"], 1, 1000)
        m = u.int_in(d["max_rat"], 1, 50)
        r = u.int_in(d["rooms"], 1, 200)
        if any(v is None for v in (k, s, m, r)):
            return u.inv(tid, "bad_input")
        lim = m * s
        need = (k - 1) // m + 1
        res = {"task_id": tid, "status": "valid"}
        res["max_kids"] = lim
        res["min_staff"] = need
        res["ratio_ok"] = s >= need
        return res

    def fn_check_r3(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cands"], 1, 5000)
        t = u.int_in(d["top_rank"], 1, 5000)
        m = u.int_in(d["min_pick"], 1, 10)
        v = u.int_in(d["vet_top"], 0, 10)
        if any(x is None for x in (c, t, m, v)) or t > c:
            return u.inv(tid, "bad_input")
        sz = c if c < m else m
        out = {"task_id": tid, "status": "valid"}
        out["pool_size"] = sz
        out["in_rule3"] = sz >= t
        out["vet_flag"] = v > 0
        return out

    def fn_check_clg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["desig_u"], 100, 500000)
        ac = u.int_in(d["actual_u"], 100, 500000)
        fv = u.int_in(d["frv_u"], 100, 500000)
        sl = u.int_in(d["salary_u"], 1000, 1000000)
        if any(v is None for v in (ds, ac, fv, sl)):
            return u.inv(tid, "bad_input")
        lo = ds
        if ac < lo:
            lo = ac
        if fv < lo:
            lo = fv
        dif = ds - lo if ds > lo else 0
        res = {"task_id": tid, "status": "valid"}
        res["excl_usd"] = lo
        res["taxable_diff"] = dif
        res["full_excl"] = dif == 0
        return res

    CHECK_FNS = {
        "hr-soc-camp-counselor-flsa-13a3": fn_check_cmp,
        "hr-soc-ceus-lcsw-lpc-rn-renewal": fn_check_ceu,
        "hr-soc-childcare-age-ratio-grid": fn_check_chd,
        "hr-soc-civil-rule-of-three": fn_check_r3,
        "hr-soc-clergy-housing-allowance": fn_check_clg,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Nonprofit/school 403(b) tenure + lifetime deferrals to §402(g)(7) cap": "hr-403b-15yr-catchup-calc",
  "Public/nonprofit 457(b) deferrals + retirement window to §457(b) cap": "hr-457b-double-limit-catchup",
  "Union multiemployer H&W trust contribution hours to 1095-C Line 16 2E": "hr-aca-union-multiemployer-2e",
  "Union/plant hourly step-rate roster + hours milestones to step-up list": "hr-comp-hourly-step-progression",
  "Public-sector interview loop + candidate language to certified linguist": "hr-loop-language-interpreter",
  "Social/education hire credentials + CBA table to initial step & lane": "hr-offer-cba-step-placement",
  "Federal/state civil-service resume to KSA competency evidence matrix": "hr-resume-public-sector-ksas",
  "Healthcare/lab N95/respirator roster to OSHA 1910.134 annual fit-test": "hr-safety-resp-fit-test-annual",
  "Civil-service exam score + DD-214 claim to 5-pt/10-pt preference rank": "hr-screen-civil-vet-preference",
  "Teacher/counselor applicant state cert codes to grade/subject match": "hr-screen-edu-credential-tier",
  "Municipal/union layoff seniority list to CBA bumping & 24-mo recall queue": "hr-sep-union-bumping-recall-list",
  "Grant-funded employee payroll + Effort Reports to 2 CFR 200 100% tie": "hr-soc-2cfr200-grant-effort",
  "501(c)(3)/school employee roster + 403(b) deferral notices to IRS §403(b)": "hr-soc-403b-universal-avail-qa",
  "Paratransit driver roster to wheelchair-securement & CPR renewal gate": "hr-soc-ada-para-transit-driver",
  "AmeriCorps/VISTA member service logs to 1700/900/450h Segal Award QA": "hr-soc-americorps-segal-hours",
  "Seasonal nonprofit camp staff season dates & receipts to FLSA §13(a)(3)": "hr-soc-camp-counselor-flsa-13a3",
  "Clinical social-worker/counselor CEU transcripts to state renewal gate": "hr-soc-ceus-lcsw-lpc-rn-renewal",
  "Early-learning classroom enrollment + teacher punches to state ratio QA": "hr-soc-childcare-age-ratio-grid",
  "Civil-service eligible list scores + interview selection to Rule-of-3": "hr-soc-civil-rule-of-three",
  "Nonprofit/church minister payroll + board designation to IRC §107 W-2": "hr-soc-clergy-housing-allowance"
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
