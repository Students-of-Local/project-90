#!/usr/bin/env python3
"""Clean-room independent verifier for onet-12305-monitor-record-switchboard-control-board."""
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
  "onet-12305-monitor-record-switchboard-control-board": "onet-12305-monitor-record-switchboard-control-board",
  "onet-12308-calculate-load-estimates-equipment-requirements": "onet-12308-calculate-load-estimates-equipment-requirements",
  "onet-12309-record-compile-operational-data-chart": "onet-12309-record-compile-operational-data-chart",
  "onet-12312-implement-energy-schedules-real-time": "onet-12312-implement-energy-schedules-real-time",
  "onet-12324-record-compile-operational-data-completing": "onet-12324-record-compile-operational-data-completing",
  "onet-1358-prepare-technical-drawings-specifications-electric": "onet-1358-prepare-technical-drawings-specifications-electric",
  "onet-1391-analyze-statistical-data-product-specifications": "onet-1391-analyze-statistical-data-product-specifications",
  "onet-13949-read-blueprints-specifications-component-parts": "onet-13949-read-blueprints-specifications-component-parts",
  "onet-1403-record-oversee-recording-currency-engineering": "onet-1403-record-oversee-recording-currency-engineering",
  "onet-1407-evaluate-precision-accuracy-production-testing": "onet-1407-evaluate-precision-accuracy-production-testing",
  "onet-1411-read-interpret-blueprints-technical-drawings": "onet-1411-read-interpret-blueprints-technical-drawings",
  "onet-14290-record-review-compile-operations-records": "onet-14290-record-review-compile-operations-records",
  "onet-14302-calculate-gas-ratios-detect-deviations": "onet-14302-calculate-gas-ratios-detect-deviations",
  "onet-1462-draft-detailed-dimensional-drawings-design": "onet-1462-draft-detailed-dimensional-drawings-design",
  "onet-1464-read-review-project-blueprints-structural": "onet-1464-read-review-project-blueprints-structural",
  "onet-1476-review-project-instructions-blueprints-ascertain": "onet-1476-review-project-instructions-blueprints-ascertain",
  "onet-15093-assign-polish-symmetry-clarity-grades": "onet-15093-assign-polish-symmetry-clarity-grades",
  "onet-15094-estimate-wholesale-retail-value-gems": "onet-15094-estimate-wholesale-retail-value-gems",
  "onet-15106-measure-sizes-stones-bore-holes": "onet-15106-measure-sizes-stones-bore-holes",
  "onet-16310-prepare-final-project-layout-drawings": "onet-16310-prepare-final-project-layout-drawings"
}
REQ_FIELDS = {
  "onet-12305-monitor-record-switchboard-control-board": [
    "panels",
    "in_rng",
    "alarms",
    "logged_r"
  ],
  "onet-12308-calculate-load-estimates-equipment-requirements": [
    "peak_kw",
    "cap_kw",
    "units_n",
    "res_bps"
  ],
  "onet-12309-record-compile-operational-data-chart": [
    "pts_tot",
    "logged_p",
    "anom_p",
    "charts_n"
  ],
  "onet-12312-implement-energy-schedules-real-time": [
    "sched_mw",
    "act_mw",
    "res_mw",
    "tol_bps"
  ],
  "onet-12324-record-compile-operational-data-completing": [
    "forms",
    "comp_f",
    "sign_f",
    "late_f"
  ],
  "onet-1358-prepare-technical-drawings-specifications-electric": [
    "sheets",
    "rev_ok",
    "nec_ok",
    "err_cnt"
  ],
  "onet-1391-analyze-statistical-data-product-specifications": [
    "samples",
    "in_spec",
    "cpk_x100",
    "min_cpk"
  ],
  "onet-13949-read-blueprints-specifications-component-parts": [
    "parts",
    "seq_ok",
    "bom_ok",
    "miss_p"
  ],
  "onet-1403-record-oversee-recording-currency-engineering": [
    "dwgs",
    "cur_rev",
    "obs_cnt",
    "aud_ok"
  ],
  "onet-1407-evaluate-precision-accuracy-production-testing": [
    "gauges",
    "cal_ok",
    "err_um",
    "max_um"
  ],
  "onet-1411-read-interpret-blueprints-technical-drawings": [
    "callouts",
    "match_c",
    "tol_ok",
    "amb_cnt"
  ],
  "onet-14290-record-review-compile-operations-records": [
    "readings",
    "in_lim",
    "rev_ok",
    "miss_r"
  ],
  "onet-14302-calculate-gas-ratios-detect-deviations": [
    "gas_a",
    "gas_b",
    "tgt_bps",
    "tol_bps"
  ],
  "onet-1462-draft-detailed-dimensional-drawings-design": [
    "dims",
    "tol_ok",
    "chk_ok",
    "err_cnt"
  ],
  "onet-1464-read-review-project-blueprints-structural": [
    "beams",
    "load_ok",
    "code_ok",
    "redline"
  ],
  "onet-1476-review-project-instructions-blueprints-ascertain": [
    "tests",
    "spec_ok",
    "proc_ok",
    "equip_ok"
  ],
  "onet-15093-assign-polish-symmetry-clarity-grades": [
    "stones",
    "pol_ok",
    "sym_ok",
    "clr_ok"
  ],
  "onet-15094-estimate-wholesale-retail-value-gems": [
    "carats_x10",
    "whl_cts",
    "mup_bps",
    "cert_cnt"
  ],
  "onet-15106-measure-sizes-stones-bore-holes": [
    "bores",
    "in_tol",
    "nom_um",
    "act_um"
  ],
  "onet-16310-prepare-final-project-layout-drawings": [
    "sheets",
    "stress_ok",
    "sign_ok",
    "err_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-12305-monitor-record-switchboard-control-board": [
    "alarms",
    "in_rng",
    "logged_r",
    "panels"
  ],
  "onet-12308-calculate-load-estimates-equipment-requirements": [
    "cap_kw",
    "peak_kw",
    "res_bps",
    "units_n"
  ],
  "onet-12309-record-compile-operational-data-chart": [
    "anom_p",
    "charts_n",
    "logged_p",
    "pts_tot"
  ],
  "onet-12312-implement-energy-schedules-real-time": [
    "act_mw",
    "res_mw",
    "sched_mw",
    "tol_bps"
  ],
  "onet-12324-record-compile-operational-data-completing": [
    "comp_f",
    "forms",
    "late_f",
    "sign_f"
  ],
  "onet-1358-prepare-technical-drawings-specifications-electric": [
    "err_cnt",
    "nec_ok",
    "rev_ok",
    "sheets"
  ],
  "onet-1391-analyze-statistical-data-product-specifications": [
    "cpk_x100",
    "in_spec",
    "min_cpk",
    "samples"
  ],
  "onet-13949-read-blueprints-specifications-component-parts": [
    "bom_ok",
    "miss_p",
    "parts",
    "seq_ok"
  ],
  "onet-1403-record-oversee-recording-currency-engineering": [
    "aud_ok",
    "cur_rev",
    "dwgs",
    "obs_cnt"
  ],
  "onet-1407-evaluate-precision-accuracy-production-testing": [
    "cal_ok",
    "err_um",
    "gauges",
    "max_um"
  ],
  "onet-1411-read-interpret-blueprints-technical-drawings": [
    "amb_cnt",
    "callouts",
    "match_c",
    "tol_ok"
  ],
  "onet-14290-record-review-compile-operations-records": [
    "in_lim",
    "miss_r",
    "readings",
    "rev_ok"
  ],
  "onet-14302-calculate-gas-ratios-detect-deviations": [
    "gas_a",
    "gas_b",
    "tgt_bps",
    "tol_bps"
  ],
  "onet-1462-draft-detailed-dimensional-drawings-design": [
    "chk_ok",
    "dims",
    "err_cnt",
    "tol_ok"
  ],
  "onet-1464-read-review-project-blueprints-structural": [
    "beams",
    "code_ok",
    "load_ok",
    "redline"
  ],
  "onet-1476-review-project-instructions-blueprints-ascertain": [
    "equip_ok",
    "proc_ok",
    "spec_ok",
    "tests"
  ],
  "onet-15093-assign-polish-symmetry-clarity-grades": [
    "clr_ok",
    "pol_ok",
    "stones",
    "sym_ok"
  ],
  "onet-15094-estimate-wholesale-retail-value-gems": [
    "carats_x10",
    "cert_cnt",
    "mup_bps",
    "whl_cts"
  ],
  "onet-15106-measure-sizes-stones-bore-holes": [
    "act_um",
    "bores",
    "in_tol",
    "nom_um"
  ],
  "onet-16310-prepare-final-project-layout-drawings": [
    "err_cnt",
    "sheets",
    "sign_ok",
    "stress_ok"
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

    def fn_check_swb(tid, d, u):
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
        p = u.int_in(d["panels"], 1, 5000)
        i = u.int_in(d["in_rng"], 0, 5000)
        a = u.int_in(d["alarms"], 0, 5000)
        l = u.int_in(d["logged_r"], 0, 5000)
        if any(v is None for v in (p, i, a, l)) or i > p or l > p:
            return u.inv(tid, "bad_input")
        ri = rhe(i * 10000, p)
        rl = rhe(l * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["range_bps"] = ri
        res["log_bps"] = rl
        res["board_ok"] = (i == p) and (l == p) and (a == 0)
        return res

    def fn_check_les(tid, d, u):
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
        p = u.int_in(d["peak_kw"], 1, 10**7)
        c = u.int_in(d["cap_kw"], 1, 10**7)
        n = u.int_in(d["units_n"], 1, 500)
        r = u.int_in(d["res_bps"], 0, 5000)
        if any(v is None for v in (p, c, n, r)):
            return u.inv(tid, "bad_input")
        avail = n * c
        need = p + rhe(p * r, 10000)
        out = {"task_id": tid, "status": "valid"}
        out["total_kw"] = avail
        out["req_kw"] = need
        out["cap_met"] = avail >= need
        return out

    def fn_check_och(tid, d, u):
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
        p = u.int_in(d["pts_tot"], 1, 500000)
        l = u.int_in(d["logged_p"], 0, 500000)
        a = u.int_in(d["anom_p"], 0, 500000)
        c = u.int_in(d["charts_n"], 1, 5000)
        if any(v is None for v in (p, l, a, c)) or l > p or a > l:
            return u.inv(tid, "bad_input")
        rl = rhe(l * 10000, p)
        ra = rhe(a * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["log_bps"] = rl
        res["anom_bps"] = ra
        res["chart_ok"] = (l == p) and (a == 0)
        return res

    def fn_check_nsc(tid, d, u):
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
        s = u.int_in(d["sched_mw"], 1, 100000)
        a = u.int_in(d["act_mw"], 0, 100000)
        r = u.int_in(d["res_mw"], 0, 100000)
        t = u.int_in(d["tol_bps"], 10, 5000)
        if any(v is None for v in (s, a, r, t)):
            return u.inv(tid, "bad_input")
        df = a - s if a >= s else s - a
        rate = rhe(df * 10000, s)
        out = {"task_id": tid, "status": "valid"}
        out["dev_mw"] = df
        out["dev_bps"] = rate
        out["sched_pass"] = (rate <= t) and (r >= df)
        return out

    def fn_check_ofr(tid, d, u):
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
        f = u.int_in(d["forms"], 1, 50000)
        c = u.int_in(d["comp_f"], 0, 50000)
        s = u.int_in(d["sign_f"], 0, 50000)
        l = u.int_in(d["late_f"], 0, 50000)
        if any(v is None for v in (f, c, s, l)) or c > f or s > c or l > f:
            return u.inv(tid, "bad_input")
        rc = rhe(c * 10000, f)
        rs = rhe(s * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["comp_bps"] = rc
        res["sign_bps"] = rs
        res["forms_ok"] = (s == f) and (l == 0)
        return res

    CHECK_FNS = {
        "onet-12305-monitor-record-switchboard-control-board": fn_check_swb,
        "onet-12308-calculate-load-estimates-equipment-requirements": fn_check_les,
        "onet-12309-record-compile-operational-data-chart": fn_check_och,
        "onet-12312-implement-energy-schedules-real-time": fn_check_nsc,
        "onet-12324-record-compile-operational-data-completing": fn_check_ofr,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_elc(tid, d, u):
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
        s = u.int_in(d["sheets"], 1, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        n = u.int_in(d["nec_ok"], 0, 5000)
        e = u.int_in(d["err_cnt"], 0, 5000)
        if any(v is None for v in (s, r, n, e)) or r > s or n > s:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, s)
        rn = rhe(n * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["rev_bps"] = rr
        res["nec_bps"] = rn
        res["elec_ready"] = (r == s) and (n == s) and (e == 0)
        return res

    def fn_check_spa(tid, d, u):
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
        s = u.int_in(d["samples"], 1, 500000)
        i = u.int_in(d["in_spec"], 0, 500000)
        c = u.int_in(d["cpk_x100"], 0, 1000)
        m = u.int_in(d["min_cpk"], 1, 1000)
        if any(v is None for v in (s, i, c, m)) or i > s:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, s)
        short = m - c if m > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["spec_bps"] = rate
        out["cpk_gap"] = short
        out["capable"] = (i == s) and (c >= m)
        return out

    def fn_check_elm(tid, d, u):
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
        p = u.int_in(d["parts"], 1, 50000)
        s = u.int_in(d["seq_ok"], 0, 50000)
        b = u.int_in(d["bom_ok"], 0, 50000)
        m = u.int_in(d["miss_p"], 0, 50000)
        if any(v is None for v in (p, s, b, m)) or max(s, b, m) > p:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, p)
        rb = rhe(b * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["seq_bps"] = rs
        res["bom_bps"] = rb
        res["assy_ready"] = (s == p) and (b == p) and (m == 0)
        return res

    def fn_check_cur(tid, d, u):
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
        n = u.int_in(d["dwgs"], 1, 50000)
        c = u.int_in(d["cur_rev"], 0, 50000)
        o = u.int_in(d["obs_cnt"], 0, 50000)
        a = u.int_in(d["aud_ok"], 0, 50000)
        if any(v is None for v in (n, c, o, a)) or c + o > n or a > n:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, n)
        rem = n - c
        out = {"task_id": tid, "status": "valid"}
        out["cur_bps"] = rate
        out["stale_dwgs"] = rem
        out["rev_clean"] = (rem == 0) and (o == 0) and (a == n)
        return out

    def fn_check_tac(tid, d, u):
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
        g = u.int_in(d["gauges"], 1, 10000)
        c = u.int_in(d["cal_ok"], 0, 10000)
        e = u.int_in(d["err_um"], 0, 50000)
        m = u.int_in(d["max_um"], 1, 50000)
        if any(v is None for v in (g, c, e, m)) or c > g:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, g)
        ex = e - m if e > m else 0
        res = {"task_id": tid, "status": "valid"}
        res["cal_bps"] = rate
        res["err_excess"] = ex
        res["lab_ready"] = (c == g) and (e <= m)
        return res

    CHECK_FNS = {
        "onet-1358-prepare-technical-drawings-specifications-electric": fn_check_elc,
        "onet-1391-analyze-statistical-data-product-specifications": fn_check_spa,
        "onet-13949-read-blueprints-specifications-component-parts": fn_check_elm,
        "onet-1403-record-oversee-recording-currency-engineering": fn_check_cur,
        "onet-1407-evaluate-precision-accuracy-production-testing": fn_check_tac,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_bpi(tid, d, u):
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
        c = u.int_in(d["callouts"], 1, 50000)
        m = u.int_in(d["match_c"], 0, 50000)
        t = u.int_in(d["tol_ok"], 0, 50000)
        a = u.int_in(d["amb_cnt"], 0, 50000)
        if any(v is None for v in (c, m, t, a)) or max(m, t, a) > c:
            return u.inv(tid, "bad_input")
        rm = rhe(m * 10000, c)
        rt = rhe(t * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["match_bps"] = rm
        res["tol_bps"] = rt
        res["bp_clear"] = (m == c) and (t == c) and (a == 0)
        return res

    def fn_check_orc(tid, d, u):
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
        n = u.int_in(d["readings"], 1, 500000)
        i = u.int_in(d["in_lim"], 0, 500000)
        r = u.int_in(d["rev_ok"], 0, 500000)
        m = u.int_in(d["miss_r"], 0, 500000)
        if any(v is None for v in (n, i, r, m)) or max(i, r, m) > n:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, n)
        bad = n - i
        out = {"task_id": tid, "status": "valid"}
        out["lim_bps"] = rate
        out["out_lim"] = bad
        out["ops_pass"] = (bad == 0) and (r == n) and (m == 0)
        return out

    def fn_check_grt(tid, d, u):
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
        a = u.int_in(d["gas_a"], 1, 10**6)
        b = u.int_in(d["gas_b"], 1, 10**6)
        tg = u.int_in(d["tgt_bps"], 1, 10000)
        tl = u.int_in(d["tol_bps"], 1, 5000)
        if any(v is None for v in (a, b, tg, tl)):
            return u.inv(tid, "bad_input")
        sm = a + b
        frac = rhe(a * 10000, sm)
        df = frac - tg if frac >= tg else tg - frac
        res = {"task_id": tid, "status": "valid"}
        res["gas_a_bps"] = frac
        res["dev_bps"] = df
        res["mix_ok"] = df <= tl
        return res

    def fn_check_ddr(tid, d, u):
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
        n = u.int_in(d["dims"], 1, 50000)
        t = u.int_in(d["tol_ok"], 0, 50000)
        c = u.int_in(d["chk_ok"], 0, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(v is None for v in (n, t, c, e)) or t > n or c > n:
            return u.inv(tid, "bad_input")
        rt = rhe(t * 10000, n)
        rc = rhe(c * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["tol_bps"] = rt
        out["chk_bps"] = rc
        out["dwg_pass"] = (t == n) and (c == n) and (e == 0)
        return out

    def fn_check_sbp(tid, d, u):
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
        b = u.int_in(d["beams"], 1, 50000)
        l = u.int_in(d["load_ok"], 0, 50000)
        c = u.int_in(d["code_ok"], 0, 50000)
        r = u.int_in(d["redline"], 0, 50000)
        if any(v is None for v in (b, l, c, r)) or l > b or c > b:
            return u.inv(tid, "bad_input")
        rl = rhe(l * 10000, b)
        rc = rhe(c * 10000, b)
        res = {"task_id": tid, "status": "valid"}
        res["load_bps"] = rl
        res["code_bps"] = rc
        res["struct_ok"] = (l == b) and (c == b) and (r == 0)
        return res

    CHECK_FNS = {
        "onet-1411-read-interpret-blueprints-technical-drawings": fn_check_bpi,
        "onet-14290-record-review-compile-operations-records": fn_check_orc,
        "onet-14302-calculate-gas-ratios-detect-deviations": fn_check_grt,
        "onet-1462-draft-detailed-dimensional-drawings-design": fn_check_ddr,
        "onet-1464-read-review-project-blueprints-structural": fn_check_sbp,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_tob(tid, d, u):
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
        t = u.int_in(d["tests"], 1, 5000)
        s = u.int_in(d["spec_ok"], 0, 5000)
        p = u.int_in(d["proc_ok"], 0, 5000)
        e = u.int_in(d["equip_ok"], 0, 5000)
        if any(v is None for v in (t, s, p, e)) or max(s, p, e) > t:
            return u.inv(tid, "bad_input")
        sm = s + p + e
        rate = rhe(sm * 10000, 3 * t)
        miss_c = (t - s) + (t - p) + (t - e)
        res = {"task_id": tid, "status": "valid"}
        res["ready_bps"] = rate
        res["plan_gaps"] = miss_c
        res["test_ready"] = miss_c == 0
        return res

    def fn_check_gmg(tid, d, u):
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
        n = u.int_in(d["stones"], 1, 10000)
        p = u.int_in(d["pol_ok"], 0, 10000)
        s = u.int_in(d["sym_ok"], 0, 10000)
        c = u.int_in(d["clr_ok"], 0, 10000)
        if any(v is None for v in (n, p, s, c)) or max(p, s, c) > n:
            return u.inv(tid, "bad_input")
        sm = p + s + c
        rate = rhe(sm * 10000, 3 * n)
        bad = (n - p) + (n - s) + (n - c)
        out = {"task_id": tid, "status": "valid"}
        out["grade_bps"] = rate
        out["fail_dims"] = bad
        out["lot_top"] = bad == 0
        return out

    def fn_check_gmv(tid, d, u):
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
        ct = u.int_in(d["carats_x10"], 1, 10000)
        w = u.int_in(d["whl_cts"], 100, 10**9)
        m = u.int_in(d["mup_bps"], 0, 50000)
        c = u.int_in(d["cert_cnt"], 0, 100)
        if any(v is None for v in (ct, w, m, c)):
            return u.inv(tid, "bad_input")
        base = rhe(w * ct, 10)
        ask = base + rhe(base * m, 10000)
        res = {"task_id": tid, "status": "valid"}
        res["whl_total_cts"] = base
        res["retail_cts"] = ask
        res["certified"] = c > 0
        return res

    def fn_check_sbr(tid, d, u):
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
        b = u.int_in(d["bores"], 1, 50000)
        i = u.int_in(d["in_tol"], 0, 50000)
        n = u.int_in(d["nom_um"], 50, 50000)
        a = u.int_in(d["act_um"], 50, 50000)
        if any(v is None for v in (b, i, n, a)) or i > b:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, b)
        df = a - n if a >= n else n - a
        out = {"task_id": tid, "status": "valid"}
        out["tol_bps"] = rate
        out["dev_um"] = df
        out["bore_pass"] = (i == b) and (df <= 20)
        return out

    def fn_check_flay(tid, d, u):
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
        s = u.int_in(d["sheets"], 1, 5000)
        st = u.int_in(d["stress_ok"], 0, 5000)
        g = u.int_in(d["sign_ok"], 0, 5000)
        e = u.int_in(d["err_cnt"], 0, 5000)
        if any(v is None for v in (s, st, g, e)) or st > s or g > s:
            return u.inv(tid, "bad_input")
        rs = rhe(st * 10000, s)
        rg = rhe(g * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["stress_bps"] = rs
        res["sign_bps"] = rg
        res["final_ok"] = (st == s) and (g == s) and (e == 0)
        return res

    CHECK_FNS = {
        "onet-1476-review-project-instructions-blueprints-ascertain": fn_check_tob,
        "onet-15093-assign-polish-symmetry-clarity-grades": fn_check_gmg,
        "onet-15094-estimate-wholesale-retail-value-gems": fn_check_gmv,
        "onet-15106-measure-sizes-stones-bore-holes": fn_check_sbr,
        "onet-16310-prepare-final-project-layout-drawings": fn_check_flay,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Monitor and record switchboard or control board readings": "onet-12305-monitor-record-switchboard-control-board",
  "Calculate load estimates or equipment requirements to determine required control settings": "onet-12308-calculate-load-estimates-equipment-requirements",
  "Record and compile operational data": "onet-12309-record-compile-operational-data-chart",
  "Implement energy schedules, including real-time transmission reservations or schedules": "onet-12312-implement-energy-schedules-real-time",
  "Record and compile operational data by completing and maintaining forms, logs, or reports": "onet-12324-record-compile-operational-data-completing",
  "Prepare technical drawings, specifications of electrical systems": "onet-1358-prepare-technical-drawings-specifications-electric",
  "Analyze statistical data and product specifications": "onet-1391-analyze-statistical-data-product-specifications",
  "Read blueprints and specifications to determine component parts and assembly sequences of electromechanical units": "onet-13949-read-blueprints-specifications-component-parts",
  "Record or oversee recording of information": "onet-1403-record-oversee-recording-currency-engineering",
  "Evaluate precision and accuracy of production and testing equipment and engineering drawings": "onet-1407-evaluate-precision-accuracy-production-testing",
  "Read and interpret blueprints, technical drawings, schematics, or computer-generated reports": "onet-1411-read-interpret-blueprints-technical-drawings",
  "Record, review, and compile operations records, test results, and gauge readings such as temperatures, pressures": "onet-14290-record-review-compile-operations-records",
  "Calculate gas ratios to detect deviations from specifications, using testing apparatus": "onet-14302-calculate-gas-ratios-detect-deviations",
  "Draft detailed dimensional drawings and design layouts for projects to ensure conformance to specifications": "onet-1462-draft-detailed-dimensional-drawings-design",
  "Read and review project blueprints and structural specifications": "onet-1464-read-review-project-blueprints-structural",
  "Review project instructions and blueprints to ascertain test specifications, procedures, and objectives": "onet-1476-review-project-instructions-blueprints-ascertain",
  "Assign polish, symmetry, and clarity grades to stones, according to established grading systems": "onet-15093-assign-polish-symmetry-clarity-grades",
  "Estimate wholesale and retail value of gems, following pricing guides, market fluctuations": "onet-15094-estimate-wholesale-retail-value-gems",
  "Measure sizes of stones' bore holes and cuts to ensure adherence to specifications": "onet-15106-measure-sizes-stones-bore-holes",
  "Prepare final project layout drawings that include details such as stress calculations": "onet-16310-prepare-final-project-layout-drawings"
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
