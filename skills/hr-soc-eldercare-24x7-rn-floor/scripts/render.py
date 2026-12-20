#!/usr/bin/env python3
"""Deterministic renderer for hr-soc-eldercare-24x7-rn-floor."""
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

    def fn_render_eld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rh = u.int_in(d["rn_hrs"], 0, 500)
        mh = u.int_in(d["min_hrs"], 1, 500)
        bd = u.int_in(d["beds"], 1, 1000)
        cn = u.int_in(d["cna_n"], 1, 500)
        if None in (rh, mh, bd, cn):
            return u.inv(tid, "bad_input")
        gp = rh - mh
        bc = u.div_he(bd * 10, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "rn_gap": gp,
            "beds_x10": bc,
            "floor_ok": gp >= 0,
        }

    def fn_render_fst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ad = u.int_in(d["adults"], 1, 500)
        cl = u.int_in(d["cleared"], 0, 500)
        fl = u.int_in(d["flags"], 0, 500)
        dy = u.int_in(d["days_old"], 0, 3650)
        if None in (ad, cl, fl, dy) or cl > ad:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cl * 10000, ad)
        return {
            "task_id": tid,
            "status": "valid",
            "clr_bps": cbps,
            "pending_n": ad - cl,
            "home_ok": cl == ad and fl == 0 and dy <= 365,
        }

    def fn_render_hst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["openings"], 1, 5000)
        pa = u.int_in(d["par_app"], 0, 5000)
        ph = u.int_in(d["par_hire"], 0, 5000)
        mp = u.int_in(d["min_pct"], 1, 100)
        if None in (op, pa, ph, mp) or ph > op or ph > pa:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ph * 10000, op)
        return {
            "task_id": tid,
            "status": "valid",
            "par_bps": pbps,
            "par_hired": ph,
            "pref_met": pbps >= mp * 100,
        }

    def fn_render_hmv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["visits"], 1, 50000)
        ci = u.int_in(d["chk_in"], 0, 50000)
        ms = u.int_in(d["missed"], 0, 50000)
        bn = u.int_in(d["buddy_n"], 0, 50000)
        if None in (vs, ci, ms, bn) or ci + ms != vs:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ci * 10000, vs)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_bps": cbps,
            "missed_cnt": ms,
            "safe_ok": ms == 0,
        }

    def fn_render_kly(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shifts"], 1, 30)
        hs = u.int_in(d["hrs_sh"], 8, 24)
        kn = u.int_in(d["kelly_n"], 0, 10)
        fc = u.int_in(d["flsa_cap"], 100, 300)
        if None in (sh, hs, kn, fc) or kn > sh:
            return u.inv(tid, "bad_input")
        nh = (sh - kn) * hs
        ot = max(0, nh - fc)
        return {
            "task_id": tid,
            "status": "valid",
            "net_hrs": nh,
            "ot_hrs": ot,
            "no_ot": ot == 0,
        }

    RENDER_FNS = {
        "hr-soc-eldercare-24x7-rn-floor": fn_render_eld,
        "hr-soc-foster-kinship-background": fn_render_fst,
        "hr-soc-headstart-parent-hire-pref": fn_render_hst,
        "hr-soc-home-visitor-safety-chk": fn_render_hmv,
        "hr-soc-kelly-day-fire-schedule": fn_render_kly,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_mun(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["emp_n"], 1, 50000)
        ic = u.int_in(d["in_city"], 0, 50000)
        wv = u.int_in(d["waivers"], 0, 50000)
        on = u.int_in(d["out_n"], 0, 50000)
        if None in (en, ic, wv, on) or ic + wv + on != en:
            return u.inv(tid, "bad_input")
        cbps = u.div_he((ic + wv) * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": cbps,
            "non_comp": on,
            "res_ok": on == 0,
        }

    def fn_render_990c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bu = u.int_in(d["base_u"], 1000, 5 * 10**6)
        bn = u.int_in(d["bonus_u"], 0, 2 * 10**6)
        bf = u.int_in(d["ben_u"], 0, 10**6)
        tu = u.int_in(d["thr_u"], 10000, 10**6)
        if None in (bu, bn, bf, tu):
            return u.inv(tid, "bad_input")
        tot = bu + bn + bf
        return {
            "task_id": tid,
            "status": "valid",
            "tot_comp": tot,
            "over_thr": max(0, tot - tu),
            "sched_j": tot >= tu,
        }

    def fn_render_ind(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vt = u.int_in(d["voting"], 1, 200)
        ip = u.int_in(d["indep_n"], 0, 200)
        cf = u.int_in(d["conf_n"], 0, 200)
        mp = u.int_in(d["min_pct"], 50, 100)
        if None in (vt, ip, cf, mp) or ip > vt:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(ip * 10000, vt)
        return {
            "task_id": tid,
            "status": "valid",
            "indep_bps": ibps,
            "non_indep": vt - ip,
            "board_ok": ibps >= mp * 100 and cf == 0,
        }

    def fn_render_ede(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gl = u.int_in(d["goals"], 1, 100)
        mg = u.int_in(d["met_g"], 0, 100)
        bn = u.int_in(d["board_n"], 1, 100)
        qr = u.int_in(d["quorum"], 1, 100)
        if None in (gl, mg, bn, qr) or mg > gl:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(mg * 10000, gl)
        return {
            "task_id": tid,
            "status": "valid",
            "goal_bps": gbps,
            "quorum_ok": bn >= qr,
            "eval_ok": bn >= qr and gbps >= 8000,
        }

    def fn_render_psp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["peers"], 1, 500)
        sh = u.int_in(d["sup_hrs"], 0, 5000)
        mh = u.int_in(d["min_hr"], 1, 100)
        cl = u.int_in(d["caseload"], 1, 50000)
        if None in (pr, sh, mh, cl):
            return u.inv(tid, "bad_input")
        req_h = pr * mh
        per_p = u.div_he(cl, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "req_hrs": req_h,
            "cases_peer": per_p,
            "sup_ok": sh >= req_h,
        }

    RENDER_FNS = {
        "hr-soc-municipal-residency-qa": fn_render_mun,
        "hr-soc-nonprofit-990-comp-sched": fn_render_990c,
        "hr-soc-nonprofit-board-990-indep": fn_render_ind,
        "hr-soc-nonprofit-ed-eval-board": fn_render_ede,
        "hr-soc-peer-specialist-supervis": fn_render_psp,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_pen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ys = u.int_in(d["yrs_svc"], 1, 60)
        mb = u.int_in(d["mult_bps"], 50, 500)
        fa = u.int_in(d["fas_u"], 10000, 500000)
        cp = u.int_in(d["cap_pct"], 50, 100)
        if None in (ys, mb, fa, cp):
            return u.inv(tid, "bad_input")
        rb = min(ys * mb, cp * 100)
        bn = u.div_he(fa * rb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": rb,
            "ann_ben": bn,
            "capped": ys * mb > cp * 100,
        }

    def fn_render_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rh = u.int_in(d["reg_hrs"], 0, 80)
        dh = u.int_in(d["det_hrs"], 0, 60)
        mw = u.int_in(d["max_wk"], 40, 100)
        ru = u.int_in(d["rate_u"], 20, 500)
        if None in (rh, dh, mw, ru):
            return u.inv(tid, "bad_input")
        th = rh + dh
        dp = dh * ru
        return {
            "task_id": tid,
            "status": "valid",
            "total_hrs": th,
            "det_pay": dp,
            "within_cap": th <= mw,
        }

    def fn_render_prea(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["staff"], 1, 50000)
        ck = u.int_in(d["checked"], 0, 50000)
        ht = u.int_in(d["hits"], 0, 50000)
        yc = u.int_in(d["yrs_cyc"], 1, 20)
        if None in (st, ck, ht, yc) or ck > st:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ck * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_bps": cbps,
            "unchecked": st - ck,
            "prea_ok": ck == st and ht == 0 and yc <= 5,
        }

    def fn_render_cdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["drivers"], 1, 10000)
        vm = u.int_in(d["valid_m"], 0, 10000)
        e3 = u.int_in(d["exp_30d"], 0, 10000)
        ex = u.int_in(d["expired"], 0, 10000)
        if None in (dr, vm, e3, ex) or vm + ex != dr or e3 > vm:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vm * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": vbps,
            "exp_cnt": ex,
            "cdl_ok": ex == 0,
        }

    def fn_render_swl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pm = u.int_in(d["pmts"], 0, 240)
        rp = u.int_in(d["req_pmt"], 12, 240)
        bu = u.int_in(d["bal_u"], 100, 500000)
        cu = u.int_in(d["cap_u"], 1000, 500000)
        if None in (pm, rp, bu, cu):
            return u.inv(tid, "bad_input")
        rem = max(0, rp - pm)
        gr = min(bu, cu) if rem == 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "rem_pmts": rem,
            "forgive_u": gr,
            "elig": rem == 0,
        }

    RENDER_FNS = {
        "hr-soc-pension-pers-strs-tier": fn_render_pen,
        "hr-soc-police-extra-duty-detail": fn_render_pol,
        "hr-soc-prison-prea-background": fn_render_prea,
        "hr-soc-school-bus-cdl-physical": fn_render_cdl,
        "hr-soc-social-work-loan-repay": fn_render_swl,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_flw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cp = u.int_in(d["ctrl_pts"], 0, 100)
        sh = u.int_in(d["svc_hrs"], 0, 2500)
        su = u.int_in(d["stip_u"], 500, 200000)
        wt = u.int_in(d["w2_thr"], 1, 100)
        if None in (cp, sh, su, wt):
            return u.inv(tid, "bad_input")
        hr = u.div_he(su, sh) if sh > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "eff_hr_u": hr,
            "ctrl_gap": cp - wt,
            "is_w2": cp >= wt,
        }

    def fn_render_esc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        au = u.int_in(d["ann_u"], 12000, 300000)
        wm = u.int_in(d["work_mo"], 8, 12)
        pm = u.int_in(d["pay_mo"], 8, 12)
        em = u.int_in(d["esc_mo"], 0, 10)
        if None in (au, wm, pm, em) or pm < wm:
            return u.inv(tid, "bad_input")
        mo_p = u.div_he(au, pm)
        earn_m = u.div_he(au, wm)
        held = (earn_m - mo_p) * em
        return {
            "task_id": tid,
            "status": "valid",
            "mo_pay": mo_p,
            "escrow_u": held,
            "is_deferred": pm > wm,
        }

    def fn_render_lan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gc = u.int_in(d["grad_cr"], 0, 200)
        rc = u.int_in(d["req_cr"], 1, 200)
        ac = u.int_in(d["app_cr"], 0, 200)
        bu = u.int_in(d["bump_u"], 100, 50000)
        if None in (gc, rc, ac, bu) or ac > gc:
            return u.inv(tid, "bad_input")
        gap = max(0, rc - ac)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cr": gap,
            "unapp_cr": gc - ac,
            "lane_ok": gap == 0,
        }

    def fn_render_tix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["staff"], 1, 50000)
        tx = u.int_in(d["tix_ok"], 0, 50000)
        fp = u.int_in(d["ferp_ok"], 0, 50000)
        ov = u.int_in(d["overdue"], 0, 50000)
        if None in (st, tx, fp, ov) or tx > st or fp > st:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tx * 10000, st)
        fbps = u.div_he(fp * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "tix_bps": tbps,
            "ferp_bps": fbps,
            "comp_ok": tx == st and fp == st and ov == 0,
        }

    def fn_render_lep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lp = u.int_in(d["lep_pop"], 0, 10**6)
        tp = u.int_in(d["tot_pop"], 1, 10**7)
        dt = u.int_in(d["docs_tr"], 0, 5000)
        dr = u.int_in(d["docs_rq"], 1, 5000)
        if None in (lp, tp, dt, dr) or lp > tp:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lp * 10000, tp)
        sh = lp >= 1000 or lbps >= 500
        return {
            "task_id": tid,
            "status": "valid",
            "lep_bps": lbps,
            "safe_harbor": sh,
            "tvi_ok": (not sh) or (dt >= dr),
        }

    RENDER_FNS = {
        "hr-soc-stipend-fellow-w2-vs-1099": fn_render_flw,
        "hr-soc-teacher-10vs12-escrow": fn_render_esc,
        "hr-soc-teacher-lane-credit-audit": fn_render_lan,
        "hr-soc-title-ix-ferpa-annual": fn_render_tix,
        "hr-soc-title-vi-lep-linguist": fn_render_lep,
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
