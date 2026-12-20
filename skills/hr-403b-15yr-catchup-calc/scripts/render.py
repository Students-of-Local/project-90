#!/usr/bin/env python3
"""Deterministic renderer for hr-403b-15yr-catchup-calc."""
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
import sys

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

    def fn_render_b403(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ys = u.int_in(d["yrs_svc"], 1, 60)
        pc = u.int_in(d["prior_cu"], 0, 100000)
        lc = u.int_in(d["life_cap"], 1000, 100000)
        ac = u.int_in(d["ann_cap"], 500, 50000)
        if None in (ys, pc, lc, ac):
            return u.inv(tid, "bad_input")
        rem = max(0, lc - pc)
        alw = min(ac, rem) if ys >= 15 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "rem_life": rem,
            "allow_cu": alw,
            "elig": ys >= 15 and alw > 0,
        }

    def fn_render_b457(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["base_lim"], 1000, 100000)
        up = u.int_in(d["unused_p"], 0, 200000)
        ct = u.int_in(d["contrib"], 0, 200000)
        yl = u.int_in(d["yrs_left"], 0, 30)
        if None in (bl, up, ct, yl):
            return u.inv(tid, "bad_input")
        mx = bl + min(bl, up) if 1 <= yl <= 3 else bl
        ov = max(0, ct - mx)
        return {
            "task_id": tid,
            "status": "valid",
            "max_contrib": mx,
            "excess": ov,
            "within_lim": ov == 0,
        }

    def fn_render_aca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["ft_emp"], 1, 50000)
        cv = u.int_in(d["covered"], 0, 50000)
        lp = u.int_in(d["late_pay"], 0, 5000)
        mp = u.int_in(d["min_pct"], 50, 100)
        if None in (ft, cv, lp, mp) or cv > ft:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cv * 10000, ft)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cbps,
            "uncov_n": ft - cv,
            "safe_2e": cbps >= mp * 100 and lp == 0,
        }

    def fn_render_stp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["base_c"], 500, 50000)
        sn = u.int_in(d["step_n"], 0, 30)
        ic = u.int_in(d["inc_c"], 10, 5000)
        cc = u.int_in(d["cap_c"], 500, 100000)
        if None in (bc, sn, ic, cc):
            return u.inv(tid, "bad_input")
        rw = bc + sn * ic
        rt = min(rw, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "raw_c": rw,
            "rate_c": rt,
            "capped": rw > cc,
        }

    def fn_render_lng(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 50000)
        mt = u.int_in(d["matched"], 0, 50000)
        wm = u.int_in(d["wait_m"], 0, 1000)
        mm = u.int_in(d["max_m"], 1, 1000)
        if None in (rq, mt, wm, mm) or mt > rq:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "unmatched": rq - mt,
            "sla_ok": mt == rq and wm <= mm,
        }

    RENDER_FNS = {
        "hr-403b-15yr-catchup-calc": fn_render_b403,
        "hr-457b-double-limit-catchup": fn_render_b457,
        "hr-aca-union-multiemployer-2e": fn_render_aca,
        "hr-comp-hourly-step-progression": fn_render_stp,
        "hr-loop-language-interpreter": fn_render_lng,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_cba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ye = u.int_in(d["yrs_exp"], 0, 50)
        ys = u.int_in(d["yr_step"], 1, 10)
        ms = u.int_in(d["max_stp"], 1, 30)
        bu = u.int_in(d["base_usd"], 10000, 500000)
        if None in (ye, ys, ms, bu):
            return u.inv(tid, "bad_input")
        st = min(ms, 1 + (ye // ys))
        return {
            "task_id": tid,
            "status": "valid",
            "placed_step": st,
            "at_top": st == ms,
            "offer_usd": bu + (st - 1) * 2000,
        }

    def fn_render_ksa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ks = u.int_in(d["ksas"], 1, 100)
        mk = u.int_in(d["met_k"], 0, 100)
        sc = u.int_in(d["score"], 0, 100)
        ps = u.int_in(d["pass_sc"], 1, 100)
        if None in (ks, mk, sc, ps) or mk > ks:
            return u.inv(tid, "bad_input")
        kbps = u.div_he(mk * 10000, ks)
        return {
            "task_id": tid,
            "status": "valid",
            "ksa_bps": kbps,
            "margin": sc - ps,
            "qual": mk == ks and sc >= ps,
        }

    def fn_render_fit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["staff"], 1, 50000)
        ts = u.int_in(d["tested"], 0, 50000)
        ov = u.int_in(d["overdue"], 0, 50000)
        fl = u.int_in(d["failed"], 0, 50000)
        if None in (st, ts, ov, fl) or ts + ov != st or fl > ts:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(ts * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "test_bps": tbps,
            "passed_n": ts - fl,
            "osha_ok": ov == 0 and fl == 0,
        }

    def fn_render_vet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        es = u.int_in(d["exam_sc"], 0, 100)
        vp = u.int_in(d["vet_pts"], 0, 15)
        ps = u.int_in(d["pass_sc"], 1, 100)
        cs = u.int_in(d["cap_sc"], 50, 120)
        if None in (es, vp, ps, cs):
            return u.inv(tid, "bad_input")
        fn = min(cs, es + vp) if es >= ps else es
        return {
            "task_id": tid,
            "status": "valid",
            "final_sc": fn,
            "pref_add": fn - es,
            "passed": es >= ps,
        }

    def fn_render_edu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["credits"], 0, 300)
        mc = u.int_in(d["min_cr"], 1, 300)
        lo = u.int_in(d["lic_ok"], 0, 10)
        ey = u.int_in(d["exp_yrs"], 0, 50)
        if None in (cr, mc, lo, ey):
            return u.inv(tid, "bad_input")
        cg = cr - mc
        return {
            "task_id": tid,
            "status": "valid",
            "credit_gap": cg,
            "has_lic": lo >= 1,
            "tier_ok": cg >= 0 and lo >= 1,
        }

    RENDER_FNS = {
        "hr-offer-cba-step-placement": fn_render_cba,
        "hr-resume-public-sector-ksas": fn_render_ksa,
        "hr-safety-resp-fit-test-annual": fn_render_fit,
        "hr-screen-civil-vet-preference": fn_render_vet,
        "hr-screen-edu-credential-tier": fn_render_edu,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_bmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lo = u.int_in(d["laid_off"], 1, 5000)
        pl = u.int_in(d["placed"], 0, 5000)
        rc = u.int_in(d["recall_n"], 0, 5000)
        sy = u.int_in(d["sen_yrs"], 1, 50)
        if None in (lo, pl, rc, sy) or pl > lo:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pl * 10000, lo)
        rem = lo - pl
        return {
            "task_id": tid,
            "status": "valid",
            "place_bps": pbps,
            "on_recall": rem,
            "list_match": rc == rem,
        }

    def fn_render_grt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ap = u.int_in(d["alloc_p"], 1, 150)
        cp = u.int_in(d["cert_p"], 0, 150)
        gr = u.int_in(d["grants"], 1, 50)
        ln = u.int_in(d["late_n"], 0, 50)
        if None in (ap, cp, gr, ln):
            return u.inv(tid, "bad_input")
        df = cp - ap
        return {
            "task_id": tid,
            "status": "valid",
            "diff_pct": df,
            "over_100": ap > 100 or cp > 100,
            "cfr_ok": abs(df) <= 5 and ap <= 100 and ln == 0,
        }

    def fn_render_uav(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        el = u.int_in(d["elig_n"], 1, 50000)
        nt = u.int_in(d["notified"], 0, 50000)
        ex = u.int_in(d["excluded"], 0, 50000)
        bx = u.int_in(d["bad_ex"], 0, 50000)
        if None in (el, nt, ex, bx) or nt > el or bx > ex:
            return u.inv(tid, "bad_input")
        nbps = u.div_he(nt * 10000, el)
        return {
            "task_id": tid,
            "status": "valid",
            "not_bps": nbps,
            "unnotified": el - nt,
            "ua_ok": nt == el and bx == 0,
        }

    def fn_render_ada(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["drivers"], 1, 5000)
        cn = u.int_in(d["cert_n"], 0, 5000)
        md = u.int_in(d["med_due"], 0, 5000)
        lo = u.int_in(d["lift_ok"], 0, 5000)
        if None in (dr, cn, md, lo) or cn > dr or lo > dr:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cn * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "cert_bps": cbps,
            "uncert": dr - cn,
            "fleet_ok": cn == dr and lo == dr and md == 0,
        }

    def fn_render_seg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hd = u.int_in(d["hrs_done"], 0, 5000)
        rh = u.int_in(d["req_hrs"], 300, 2000)
        au = u.int_in(d["award_u"], 1000, 20000)
        tm = u.int_in(d["terms"], 1, 4)
        if None in (hd, rh, au, tm):
            return u.inv(tid, "bad_input")
        pbps = u.div_he(hd * 10000, rh)
        rem = max(0, rh - hd)
        return {
            "task_id": tid,
            "status": "valid",
            "prog_bps": pbps,
            "rem_hrs": rem,
            "earned": rem == 0,
        }

    RENDER_FNS = {
        "hr-sep-union-bumping-recall-list": fn_render_bmp,
        "hr-soc-2cfr200-grant-effort": fn_render_grt,
        "hr-soc-403b-universal-avail-qa": fn_render_uav,
        "hr-soc-ada-para-transit-driver": fn_render_ada,
        "hr-soc-americorps-segal-hours": fn_render_seg,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        om = u.int_in(d["open_mo"], 1, 12)
        lr = u.int_in(d["low6_rev"], 0, 10**7)
        hr = u.int_in(d["hi6_rev"], 1, 10**7)
        hw = u.int_in(d["hrs_wk"], 1, 100)
        if None in (om, lr, hr, hw) or lr > hr:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(lr * 10000, hr)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "seas_ok": om <= 7,
            "ex_13a3": om <= 7 or rbps <= 3333,
        }

    def fn_render_ceu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["done_ceu"], 0, 500)
        rc = u.int_in(d["req_ceu"], 1, 500)
        ec = u.int_in(d["eth_ceu"], 0, 200)
        me = u.int_in(d["min_eth"], 0, 200)
        if None in (dc, rc, ec, me) or ec > dc:
            return u.inv(tid, "bad_input")
        rg = max(0, rc - dc)
        eg = max(0, me - ec)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_ceu": rg,
            "rem_eth": eg,
            "renew_ok": rg == 0 and eg == 0,
        }

    def fn_render_chd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kd = u.int_in(d["kids"], 1, 5000)
        st = u.int_in(d["staff"], 1, 1000)
        mr = u.int_in(d["max_rat"], 1, 50)
        rm = u.int_in(d["rooms"], 1, 200)
        if None in (kd, st, mr, rm):
            return u.inv(tid, "bad_input")
        cap = st * mr
        req_s = (kd + mr - 1) // mr
        return {
            "task_id": tid,
            "status": "valid",
            "max_kids": cap,
            "min_staff": req_s,
            "ratio_ok": kd <= cap,
        }

    def fn_render_r3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cands"], 1, 5000)
        tr = u.int_in(d["top_rank"], 1, 5000)
        mp = u.int_in(d["min_pick"], 1, 10)
        vt = u.int_in(d["vet_top"], 0, 10)
        if None in (cn, tr, mp, vt) or tr > cn:
            return u.inv(tid, "bad_input")
        pl = min(cn, mp)
        return {
            "task_id": tid,
            "status": "valid",
            "pool_size": pl,
            "in_rule3": tr <= pl,
            "vet_flag": vt >= 1,
        }

    def fn_render_clg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["desig_u"], 100, 500000)
        ac = u.int_in(d["actual_u"], 100, 500000)
        fv = u.int_in(d["frv_u"], 100, 500000)
        sl = u.int_in(d["salary_u"], 1000, 1000000)
        if None in (ds, ac, fv, sl):
            return u.inv(tid, "bad_input")
        ex = min(ds, ac, fv)
        tx = max(0, ds - ex)
        return {
            "task_id": tid,
            "status": "valid",
            "excl_usd": ex,
            "taxable_diff": tx,
            "full_excl": tx == 0,
        }

    RENDER_FNS = {
        "hr-soc-camp-counselor-flsa-13a3": fn_render_cmp,
        "hr-soc-ceus-lcsw-lpc-rn-renewal": fn_render_ceu,
        "hr-soc-childcare-age-ratio-grid": fn_render_chd,
        "hr-soc-civil-rule-of-three": fn_render_r3,
        "hr-soc-clergy-housing-allowance": fn_render_clg,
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
