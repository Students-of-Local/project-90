#!/usr/bin/env python3
"""Clean-room independent verifier for hr-soc-eldercare-24x7-rn-floor."""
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
  "hr-soc-eldercare-24x7-rn-floor": "hr-soc-eldercare-24x7-rn-floor",
  "hr-soc-foster-kinship-background": "hr-soc-foster-kinship-background",
  "hr-soc-headstart-parent-hire-pref": "hr-soc-headstart-parent-hire-pref",
  "hr-soc-home-visitor-safety-chk": "hr-soc-home-visitor-safety-chk",
  "hr-soc-kelly-day-fire-schedule": "hr-soc-kelly-day-fire-schedule",
  "hr-soc-municipal-residency-qa": "hr-soc-municipal-residency-qa",
  "hr-soc-nonprofit-990-comp-sched": "hr-soc-nonprofit-990-comp-sched",
  "hr-soc-nonprofit-board-990-indep": "hr-soc-nonprofit-board-990-indep",
  "hr-soc-nonprofit-ed-eval-board": "hr-soc-nonprofit-ed-eval-board",
  "hr-soc-peer-specialist-supervis": "hr-soc-peer-specialist-supervis",
  "hr-soc-pension-pers-strs-tier": "hr-soc-pension-pers-strs-tier",
  "hr-soc-police-extra-duty-detail": "hr-soc-police-extra-duty-detail",
  "hr-soc-prison-prea-background": "hr-soc-prison-prea-background",
  "hr-soc-school-bus-cdl-physical": "hr-soc-school-bus-cdl-physical",
  "hr-soc-social-work-loan-repay": "hr-soc-social-work-loan-repay",
  "hr-soc-stipend-fellow-w2-vs-1099": "hr-soc-stipend-fellow-w2-vs-1099",
  "hr-soc-teacher-10vs12-escrow": "hr-soc-teacher-10vs12-escrow",
  "hr-soc-teacher-lane-credit-audit": "hr-soc-teacher-lane-credit-audit",
  "hr-soc-title-ix-ferpa-annual": "hr-soc-title-ix-ferpa-annual",
  "hr-soc-title-vi-lep-linguist": "hr-soc-title-vi-lep-linguist"
}
REQ_FIELDS = {
  "hr-soc-eldercare-24x7-rn-floor": [
    "rn_hrs",
    "min_hrs",
    "beds",
    "cna_n"
  ],
  "hr-soc-foster-kinship-background": [
    "adults",
    "cleared",
    "flags",
    "days_old"
  ],
  "hr-soc-headstart-parent-hire-pref": [
    "openings",
    "par_app",
    "par_hire",
    "min_pct"
  ],
  "hr-soc-home-visitor-safety-chk": [
    "visits",
    "chk_in",
    "missed",
    "buddy_n"
  ],
  "hr-soc-kelly-day-fire-schedule": [
    "shifts",
    "hrs_sh",
    "kelly_n",
    "flsa_cap"
  ],
  "hr-soc-municipal-residency-qa": [
    "emp_n",
    "in_city",
    "waivers",
    "out_n"
  ],
  "hr-soc-nonprofit-990-comp-sched": [
    "base_u",
    "bonus_u",
    "ben_u",
    "thr_u"
  ],
  "hr-soc-nonprofit-board-990-indep": [
    "voting",
    "indep_n",
    "conf_n",
    "min_pct"
  ],
  "hr-soc-nonprofit-ed-eval-board": [
    "goals",
    "met_g",
    "board_n",
    "quorum"
  ],
  "hr-soc-peer-specialist-supervis": [
    "peers",
    "sup_hrs",
    "min_hr",
    "caseload"
  ],
  "hr-soc-pension-pers-strs-tier": [
    "yrs_svc",
    "mult_bps",
    "fas_u",
    "cap_pct"
  ],
  "hr-soc-police-extra-duty-detail": [
    "reg_hrs",
    "det_hrs",
    "max_wk",
    "rate_u"
  ],
  "hr-soc-prison-prea-background": [
    "staff",
    "checked",
    "hits",
    "yrs_cyc"
  ],
  "hr-soc-school-bus-cdl-physical": [
    "drivers",
    "valid_m",
    "exp_30d",
    "expired"
  ],
  "hr-soc-social-work-loan-repay": [
    "pmts",
    "req_pmt",
    "bal_u",
    "cap_u"
  ],
  "hr-soc-stipend-fellow-w2-vs-1099": [
    "ctrl_pts",
    "svc_hrs",
    "stip_u",
    "w2_thr"
  ],
  "hr-soc-teacher-10vs12-escrow": [
    "ann_u",
    "work_mo",
    "pay_mo",
    "esc_mo"
  ],
  "hr-soc-teacher-lane-credit-audit": [
    "grad_cr",
    "req_cr",
    "app_cr",
    "bump_u"
  ],
  "hr-soc-title-ix-ferpa-annual": [
    "staff",
    "tix_ok",
    "ferp_ok",
    "overdue"
  ],
  "hr-soc-title-vi-lep-linguist": [
    "lep_pop",
    "tot_pop",
    "docs_tr",
    "docs_rq"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-soc-eldercare-24x7-rn-floor": [
    "beds",
    "cna_n",
    "min_hrs",
    "rn_hrs"
  ],
  "hr-soc-foster-kinship-background": [
    "adults",
    "cleared",
    "days_old",
    "flags"
  ],
  "hr-soc-headstart-parent-hire-pref": [
    "min_pct",
    "openings",
    "par_app",
    "par_hire"
  ],
  "hr-soc-home-visitor-safety-chk": [
    "buddy_n",
    "chk_in",
    "missed",
    "visits"
  ],
  "hr-soc-kelly-day-fire-schedule": [
    "flsa_cap",
    "hrs_sh",
    "kelly_n",
    "shifts"
  ],
  "hr-soc-municipal-residency-qa": [
    "emp_n",
    "in_city",
    "out_n",
    "waivers"
  ],
  "hr-soc-nonprofit-990-comp-sched": [
    "base_u",
    "ben_u",
    "bonus_u",
    "thr_u"
  ],
  "hr-soc-nonprofit-board-990-indep": [
    "conf_n",
    "indep_n",
    "min_pct",
    "voting"
  ],
  "hr-soc-nonprofit-ed-eval-board": [
    "board_n",
    "goals",
    "met_g",
    "quorum"
  ],
  "hr-soc-peer-specialist-supervis": [
    "caseload",
    "min_hr",
    "peers",
    "sup_hrs"
  ],
  "hr-soc-pension-pers-strs-tier": [
    "cap_pct",
    "fas_u",
    "mult_bps",
    "yrs_svc"
  ],
  "hr-soc-police-extra-duty-detail": [
    "det_hrs",
    "max_wk",
    "rate_u",
    "reg_hrs"
  ],
  "hr-soc-prison-prea-background": [
    "checked",
    "hits",
    "staff",
    "yrs_cyc"
  ],
  "hr-soc-school-bus-cdl-physical": [
    "drivers",
    "exp_30d",
    "expired",
    "valid_m"
  ],
  "hr-soc-social-work-loan-repay": [
    "bal_u",
    "cap_u",
    "pmts",
    "req_pmt"
  ],
  "hr-soc-stipend-fellow-w2-vs-1099": [
    "ctrl_pts",
    "stip_u",
    "svc_hrs",
    "w2_thr"
  ],
  "hr-soc-teacher-10vs12-escrow": [
    "ann_u",
    "esc_mo",
    "pay_mo",
    "work_mo"
  ],
  "hr-soc-teacher-lane-credit-audit": [
    "app_cr",
    "bump_u",
    "grad_cr",
    "req_cr"
  ],
  "hr-soc-title-ix-ferpa-annual": [
    "ferp_ok",
    "overdue",
    "staff",
    "tix_ok"
  ],
  "hr-soc-title-vi-lep-linguist": [
    "docs_rq",
    "docs_tr",
    "lep_pop",
    "tot_pop"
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

    def fn_check_eld(tid, d, u):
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
        r = u.int_in(d["rn_hrs"], 0, 500)
        m = u.int_in(d["min_hrs"], 1, 500)
        b = u.int_in(d["beds"], 1, 1000)
        c = u.int_in(d["cna_n"], 1, 500)
        if any(v is None for v in (r, m, b, c)):
            return u.inv(tid, "bad_input")
        diff = r - m
        res = {"task_id": tid, "status": "valid"}
        res["rn_gap"] = diff
        res["beds_x10"] = rhe(b * 10, c)
        res["floor_ok"] = r >= m
        return res

    def fn_check_fst(tid, d, u):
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
        a = u.int_in(d["adults"], 1, 500)
        c = u.int_in(d["cleared"], 0, 500)
        f = u.int_in(d["flags"], 0, 500)
        dy = u.int_in(d["days_old"], 0, 3650)
        if any(v is None for v in (a, c, f, dy)) or c > a:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["clr_bps"] = rhe(c * 10000, a)
        out["pending_n"] = a - c
        out["home_ok"] = (c == a) and (f == 0) and (dy <= 365)
        return out

    def fn_check_hst(tid, d, u):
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
        o = u.int_in(d["openings"], 1, 5000)
        a = u.int_in(d["par_app"], 0, 5000)
        h = u.int_in(d["par_hire"], 0, 5000)
        m = u.int_in(d["min_pct"], 1, 100)
        if any(v is None for v in (o, a, h, m)) or h > o or h > a:
            return u.inv(tid, "bad_input")
        rate = rhe(h * 10000, o)
        res = {"task_id": tid, "status": "valid"}
        res["par_bps"] = rate
        res["par_hired"] = h
        res["pref_met"] = rate >= 100 * m
        return res

    def fn_check_hmv(tid, d, u):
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
        c = u.int_in(d["chk_in"], 0, 50000)
        m = u.int_in(d["missed"], 0, 50000)
        b = u.int_in(d["buddy_n"], 0, 50000)
        if any(x is None for x in (v, c, m, b)) or c + m != v:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["chk_bps"] = rhe(c * 10000, v)
        out["missed_cnt"] = m
        out["safe_ok"] = m == 0
        return out

    def fn_check_kly(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["shifts"], 1, 30)
        h = u.int_in(d["hrs_sh"], 8, 24)
        k = u.int_in(d["kelly_n"], 0, 10)
        c = u.int_in(d["flsa_cap"], 100, 300)
        if any(v is None for v in (s, h, k, c)) or k > s:
            return u.inv(tid, "bad_input")
        tot = h * (s - k)
        ov = tot - c if tot > c else 0
        res = {"task_id": tid, "status": "valid"}
        res["net_hrs"] = tot
        res["ot_hrs"] = ov
        res["no_ot"] = tot <= c
        return res

    CHECK_FNS = {
        "hr-soc-eldercare-24x7-rn-floor": fn_check_eld,
        "hr-soc-foster-kinship-background": fn_check_fst,
        "hr-soc-headstart-parent-hire-pref": fn_check_hst,
        "hr-soc-home-visitor-safety-chk": fn_check_hmv,
        "hr-soc-kelly-day-fire-schedule": fn_check_kly,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_mun(tid, d, u):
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
        e = u.int_in(d["emp_n"], 1, 50000)
        i = u.int_in(d["in_city"], 0, 50000)
        w = u.int_in(d["waivers"], 0, 50000)
        o = u.int_in(d["out_n"], 0, 50000)
        if any(v is None for v in (e, i, w, o)) or i + w + o != e:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["comp_bps"] = rhe((w + i) * 10000, e)
        res["non_comp"] = o
        res["res_ok"] = o == 0
        return res

    def fn_check_990c(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_u"], 1000, 5 * 10**6)
        n = u.int_in(d["bonus_u"], 0, 2 * 10**6)
        f = u.int_in(d["ben_u"], 0, 10**6)
        t = u.int_in(d["thr_u"], 10000, 10**6)
        if any(v is None for v in (b, n, f, t)):
            return u.inv(tid, "bad_input")
        sm = f + n + b
        ex = sm - t if sm > t else 0
        out = {"task_id": tid, "status": "valid"}
        out["tot_comp"] = sm
        out["over_thr"] = ex
        out["sched_j"] = sm >= t
        return out

    def fn_check_ind(tid, d, u):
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
        v = u.int_in(d["voting"], 1, 200)
        i = u.int_in(d["indep_n"], 0, 200)
        c = u.int_in(d["conf_n"], 0, 200)
        m = u.int_in(d["min_pct"], 50, 100)
        if any(x is None for x in (v, i, c, m)) or i > v:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, v)
        res = {"task_id": tid, "status": "valid"}
        res["indep_bps"] = rate
        res["non_indep"] = v - i
        res["board_ok"] = (rate >= 100 * m) and (c == 0)
        return res

    def fn_check_ede(tid, d, u):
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
        g = u.int_in(d["goals"], 1, 100)
        m = u.int_in(d["met_g"], 0, 100)
        b = u.int_in(d["board_n"], 1, 100)
        q = u.int_in(d["quorum"], 1, 100)
        if any(v is None for v in (g, m, b, q)) or m > g:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, g)
        ok_q = b >= q
        out = {"task_id": tid, "status": "valid"}
        out["goal_bps"] = rate
        out["quorum_ok"] = ok_q
        out["eval_ok"] = ok_q and (rate >= 8000)
        return out

    def fn_check_psp(tid, d, u):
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
        p = u.int_in(d["peers"], 1, 500)
        s = u.int_in(d["sup_hrs"], 0, 5000)
        m = u.int_in(d["min_hr"], 1, 100)
        c = u.int_in(d["caseload"], 1, 50000)
        if any(v is None for v in (p, s, m, c)):
            return u.inv(tid, "bad_input")
        need = m * p
        res = {"task_id": tid, "status": "valid"}
        res["req_hrs"] = need
        res["cases_peer"] = rhe(c, p)
        res["sup_ok"] = s >= need
        return res

    CHECK_FNS = {
        "hr-soc-municipal-residency-qa": fn_check_mun,
        "hr-soc-nonprofit-990-comp-sched": fn_check_990c,
        "hr-soc-nonprofit-board-990-indep": fn_check_ind,
        "hr-soc-nonprofit-ed-eval-board": fn_check_ede,
        "hr-soc-peer-specialist-supervis": fn_check_psp,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_pen(tid, d, u):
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
        y = u.int_in(d["yrs_svc"], 1, 60)
        m = u.int_in(d["mult_bps"], 50, 500)
        f = u.int_in(d["fas_u"], 10000, 500000)
        c = u.int_in(d["cap_pct"], 50, 100)
        if any(v is None for v in (y, m, f, c)):
            return u.inv(tid, "bad_input")
        raw = m * y
        lim = 100 * c
        eff = lim if raw > lim else raw
        res = {"task_id": tid, "status": "valid"}
        res["eff_bps"] = eff
        res["ann_ben"] = rhe(f * eff, 10000)
        res["capped"] = raw > lim
        return res

    def fn_check_pol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reg_hrs"], 0, 80)
        dt = u.int_in(d["det_hrs"], 0, 60)
        m = u.int_in(d["max_wk"], 40, 100)
        rt = u.int_in(d["rate_u"], 20, 500)
        if any(v is None for v in (r, dt, m, rt)):
            return u.inv(tid, "bad_input")
        tot = dt + r
        out = {"task_id": tid, "status": "valid"}
        out["total_hrs"] = tot
        out["det_pay"] = rt * dt
        out["within_cap"] = m >= tot
        return out

    def fn_check_prea(tid, d, u):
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
        c = u.int_in(d["checked"], 0, 50000)
        h = u.int_in(d["hits"], 0, 50000)
        y = u.int_in(d["yrs_cyc"], 1, 20)
        if any(v is None for v in (s, c, h, y)) or c > s:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["chk_bps"] = rhe(c * 10000, s)
        res["unchecked"] = s - c
        res["prea_ok"] = (c == s) and (h == 0) and (y <= 5)
        return res

    def fn_check_cdl(tid, d, u):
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
        dr = u.int_in(d["drivers"], 1, 10000)
        v = u.int_in(d["valid_m"], 0, 10000)
        e3 = u.int_in(d["exp_30d"], 0, 10000)
        ex = u.int_in(d["expired"], 0, 10000)
        if any(x is None for x in (dr, v, e3, ex)) or v + ex != dr or e3 > v:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["valid_bps"] = rhe(v * 10000, dr)
        out["exp_cnt"] = ex
        out["cdl_ok"] = ex == 0
        return out

    def fn_check_swl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pmts"], 0, 240)
        r = u.int_in(d["req_pmt"], 12, 240)
        b = u.int_in(d["bal_u"], 100, 500000)
        c = u.int_in(d["cap_u"], 1000, 500000)
        if any(v is None for v in (p, r, b, c)):
            return u.inv(tid, "bad_input")
        left = r - p if r > p else 0
        aw = 0
        if left == 0:
            aw = b if b < c else c
        res = {"task_id": tid, "status": "valid"}
        res["rem_pmts"] = left
        res["forgive_u"] = aw
        res["elig"] = p >= r
        return res

    CHECK_FNS = {
        "hr-soc-pension-pers-strs-tier": fn_check_pen,
        "hr-soc-police-extra-duty-detail": fn_check_pol,
        "hr-soc-prison-prea-background": fn_check_prea,
        "hr-soc-school-bus-cdl-physical": fn_check_cdl,
        "hr-soc-social-work-loan-repay": fn_check_swl,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_flw(tid, d, u):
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
        c = u.int_in(d["ctrl_pts"], 0, 100)
        h = u.int_in(d["svc_hrs"], 0, 2500)
        s = u.int_in(d["stip_u"], 500, 200000)
        w = u.int_in(d["w2_thr"], 1, 100)
        if any(v is None for v in (c, h, s, w)):
            return u.inv(tid, "bad_input")
        rate = rhe(s, h) if h > 0 else 0
        res = {"task_id": tid, "status": "valid"}
        res["eff_hr_u"] = rate
        res["ctrl_gap"] = c - w
        res["is_w2"] = c >= w
        return res

    def fn_check_esc(tid, d, u):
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
        a = u.int_in(d["ann_u"], 12000, 300000)
        w = u.int_in(d["work_mo"], 8, 12)
        p = u.int_in(d["pay_mo"], 8, 12)
        e = u.int_in(d["esc_mo"], 0, 10)
        if any(v is None for v in (a, w, p, e)) or p < w:
            return u.inv(tid, "bad_input")
        pmt = rhe(a, p)
        ern = rhe(a, w)
        out = {"task_id": tid, "status": "valid"}
        out["mo_pay"] = pmt
        out["escrow_u"] = e * (ern - pmt)
        out["is_deferred"] = p > w
        return out

    def fn_check_lan(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["grad_cr"], 0, 200)
        r = u.int_in(d["req_cr"], 1, 200)
        a = u.int_in(d["app_cr"], 0, 200)
        b = u.int_in(d["bump_u"], 100, 50000)
        if any(v is None for v in (g, r, a, b)) or a > g:
            return u.inv(tid, "bad_input")
        need = r - a if r > a else 0
        res = {"task_id": tid, "status": "valid"}
        res["rem_cr"] = need
        res["unapp_cr"] = g - a
        res["lane_ok"] = a >= r
        return res

    def fn_check_tix(tid, d, u):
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
        s = u.int_in(d["staff"], 1, 50000)
        t = u.int_in(d["tix_ok"], 0, 50000)
        f = u.int_in(d["ferp_ok"], 0, 50000)
        o = u.int_in(d["overdue"], 0, 50000)
        if any(v is None for v in (s, t, f, o)) or t > s or f > s:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["tix_bps"] = rhe(t * 10000, s)
        out["ferp_bps"] = rhe(f * 10000, s)
        out["comp_ok"] = (t == s) and (f == s) and (o == 0)
        return out

    def fn_check_lep(tid, d, u):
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
        l = u.int_in(d["lep_pop"], 0, 10**6)
        t = u.int_in(d["tot_pop"], 1, 10**7)
        tr = u.int_in(d["docs_tr"], 0, 5000)
        rq = u.int_in(d["docs_rq"], 1, 5000)
        if any(v is None for v in (l, t, tr, rq)) or l > t:
            return u.inv(tid, "bad_input")
        rate = rhe(l * 10000, t)
        trig = (l >= 1000) or (rate >= 500)
        res = {"task_id": tid, "status": "valid"}
        res["lep_bps"] = rate
        res["safe_harbor"] = trig
        res["tvi_ok"] = (tr >= rq) if trig else True
        return res

    CHECK_FNS = {
        "hr-soc-stipend-fellow-w2-vs-1099": fn_check_flw,
        "hr-soc-teacher-10vs12-escrow": fn_check_esc,
        "hr-soc-teacher-lane-credit-audit": fn_check_lan,
        "hr-soc-title-ix-ferpa-annual": fn_check_tix,
        "hr-soc-title-vi-lep-linguist": fn_check_lep,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Long-term care / group-home shift roster to CMS PPD & RN-cover audit": "hr-soc-eldercare-24x7-rn-floor",
  "Social-agency staff & adult-household checks to Adam Walsh Act audit": "hr-soc-foster-kinship-background",
  "Head Start hiring logs + parent-applicant flags to 45 CFR §1302.90 QA": "hr-soc-headstart-parent-hire-pref",
  "Community health/caseworker field-visit calendar to check-in/out SLA": "hr-soc-home-visitor-safety-chk",
  "Firefighter 24/48 Platoon calendar + Kelly Days to 53h/wk FLSA §207(k)": "hr-soc-kelly-day-fire-schedule",
  "City/county employee home addresses + ordinance exemptions to residency": "hr-soc-municipal-residency-qa",
  "501(c)(3) officer/director/key-employee W-2s to Form 990 Part VII/J": "hr-soc-nonprofit-990-comp-sched",
  "Nonprofit board & executive COI questionnaires to Form 990 Part VI": "hr-soc-nonprofit-board-990-indep",
  "Executive Director annual board evaluation + IRS 990 comparability QA": "hr-soc-nonprofit-ed-eval-board",
  "Community Health / Peer Specialist shift logs to clinical supervision QA": "hr-soc-peer-specialist-supervis",
  "Public-sector hire dates + prior reciprocity to CalPERS/STRS pension": "hr-soc-pension-pers-strs-tier",
  "Municipal officer off-duty vendor detail logs to FLSA §7(p)(1) separate": "hr-soc-police-extra-duty-detail",
  "Corrections/juvenile-facility staff & contractor checks to PREA 5-yr QA": "hr-soc-prison-prea-background",
  "School district bus driver roster to CDL-S/P, DOT physical & 19A audit": "hr-soc-school-bus-cdl-physical",
  "NHSC / state behavioral-health loan-repayment staff to 2-yr service log": "hr-soc-social-work-loan-repay",
  "Nonprofit/university postdoc & fellow stipends to IRS Notice 87-31 tax": "hr-soc-stipend-fellow-w2-vs-1099",
  "10-month school staff electing 12-month summer pay to IRC §409A escrow": "hr-soc-teacher-10vs12-escrow",
  "Public-school teacher official transcripts + CEUs to CBA lane change": "hr-soc-teacher-lane-credit-audit",
  "University/K-12 faculty & staff roster to Title IX, Clery & FERPA QA": "hr-soc-title-ix-ferpa-annual",
  "Public benefits agency bilingual staff roster to Title VI LEP access QA": "hr-soc-title-vi-lep-linguist"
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
