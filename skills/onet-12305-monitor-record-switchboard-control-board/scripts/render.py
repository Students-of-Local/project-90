#!/usr/bin/env python3
"""Deterministic renderer for onet-12305-monitor-record-switchboard-control-board."""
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

    def fn_render_swb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["panels"], 1, 5000)
        ir = u.int_in(d["in_rng"], 0, 5000)
        al = u.int_in(d["alarms"], 0, 5000)
        lr = u.int_in(d["logged_r"], 0, 5000)
        if None in (pn, ir, al, lr) or ir > pn or lr > pn:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ir * 10000, pn)
        lbps = u.div_he(lr * 10000, pn)
        return {
            "task_id": tid,
            "status": "valid",
            "range_bps": rbps,
            "log_bps": lbps,
            "board_ok": ir == pn and lr == pn and al == 0,
        }

    def fn_render_les(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["peak_kw"], 1, 10**7)
        ck = u.int_in(d["cap_kw"], 1, 10**7)
        un = u.int_in(d["units_n"], 1, 500)
        rb = u.int_in(d["res_bps"], 0, 5000)
        if None in (pk, ck, un, rb):
            return u.inv(tid, "bad_input")
        tot_cap = ck * un
        req_cap = pk + u.div_he(pk * rb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_kw": tot_cap,
            "req_kw": req_cap,
            "cap_met": tot_cap >= req_cap,
        }

    def fn_render_och(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pts_tot"], 1, 500000)
        lp = u.int_in(d["logged_p"], 0, 500000)
        ap = u.int_in(d["anom_p"], 0, 500000)
        cn = u.int_in(d["charts_n"], 1, 5000)
        if None in (pt, lp, ap, cn) or lp > pt or ap > lp:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lp * 10000, pt)
        abps = u.div_he(ap * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "log_bps": lbps,
            "anom_bps": abps,
            "chart_ok": lp == pt and ap == 0,
        }

    def fn_render_nsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["sched_mw"], 1, 100000)
        am = u.int_in(d["act_mw"], 0, 100000)
        rm = u.int_in(d["res_mw"], 0, 100000)
        tb = u.int_in(d["tol_bps"], 10, 5000)
        if None in (sm, am, rm, tb):
            return u.inv(tid, "bad_input")
        dev = abs(am - sm)
        dbps = u.div_he(dev * 10000, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "dev_mw": dev,
            "dev_bps": dbps,
            "sched_pass": dbps <= tb and rm >= dev,
        }

    def fn_render_ofr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fr = u.int_in(d["forms"], 1, 50000)
        cf = u.int_in(d["comp_f"], 0, 50000)
        sf = u.int_in(d["sign_f"], 0, 50000)
        lf = u.int_in(d["late_f"], 0, 50000)
        if None in (fr, cf, sf, lf) or cf > fr or sf > cf or lf > fr:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cf * 10000, fr)
        sbps = u.div_he(sf * 10000, fr)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": cbps,
            "sign_bps": sbps,
            "forms_ok": sf == fr and lf == 0,
        }

    RENDER_FNS = {
        "onet-12305-monitor-record-switchboard-control-board": fn_render_swb,
        "onet-12308-calculate-load-estimates-equipment-requirements": fn_render_les,
        "onet-12309-record-compile-operational-data-chart": fn_render_och,
        "onet-12312-implement-energy-schedules-real-time": fn_render_nsc,
        "onet-12324-record-compile-operational-data-completing": fn_render_ofr,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_elc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["sheets"], 1, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        no = u.int_in(d["nec_ok"], 0, 5000)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        if None in (sh, ro, no, ec) or ro > sh or no > sh:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, sh)
        nbps = u.div_he(no * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "nec_bps": nbps,
            "elec_ready": ro == sh and no == sh and ec == 0,
        }

    def fn_render_spa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["samples"], 1, 500000)
        is_c = u.int_in(d["in_spec"], 0, 500000)
        cp = u.int_in(d["cpk_x100"], 0, 1000)
        mc = u.int_in(d["min_cpk"], 1, 1000)
        if None in (sm, is_c, cp, mc) or is_c > sm:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(is_c * 10000, sm)
        gap = max(0, mc - cp)
        return {
            "task_id": tid,
            "status": "valid",
            "spec_bps": sbps,
            "cpk_gap": gap,
            "capable": is_c == sm and gap == 0,
        }

    def fn_render_elm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["parts"], 1, 50000)
        so = u.int_in(d["seq_ok"], 0, 50000)
        bo = u.int_in(d["bom_ok"], 0, 50000)
        mp = u.int_in(d["miss_p"], 0, 50000)
        if None in (pt, so, bo, mp) or so > pt or bo > pt or mp > pt:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, pt)
        bbps = u.div_he(bo * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "seq_bps": sbps,
            "bom_bps": bbps,
            "assy_ready": so == pt and bo == pt and mp == 0,
        }

    def fn_render_cur(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dw = u.int_in(d["dwgs"], 1, 50000)
        cr = u.int_in(d["cur_rev"], 0, 50000)
        oc = u.int_in(d["obs_cnt"], 0, 50000)
        ao = u.int_in(d["aud_ok"], 0, 50000)
        if None in (dw, cr, oc, ao) or cr + oc > dw or ao > dw:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cr * 10000, dw)
        return {
            "task_id": tid,
            "status": "valid",
            "cur_bps": cbps,
            "stale_dwgs": dw - cr,
            "rev_clean": cr == dw and oc == 0 and ao == dw,
        }

    def fn_render_tac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gg = u.int_in(d["gauges"], 1, 10000)
        co = u.int_in(d["cal_ok"], 0, 10000)
        eu = u.int_in(d["err_um"], 0, 50000)
        mu = u.int_in(d["max_um"], 1, 50000)
        if None in (gg, co, eu, mu) or co > gg:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(co * 10000, gg)
        ov = max(0, eu - mu)
        return {
            "task_id": tid,
            "status": "valid",
            "cal_bps": cbps,
            "err_excess": ov,
            "lab_ready": co == gg and ov == 0,
        }

    RENDER_FNS = {
        "onet-1358-prepare-technical-drawings-specifications-electric": fn_render_elc,
        "onet-1391-analyze-statistical-data-product-specifications": fn_render_spa,
        "onet-13949-read-blueprints-specifications-component-parts": fn_render_elm,
        "onet-1403-record-oversee-recording-currency-engineering": fn_render_cur,
        "onet-1407-evaluate-precision-accuracy-production-testing": fn_render_tac,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_bpi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["callouts"], 1, 50000)
        mc = u.int_in(d["match_c"], 0, 50000)
        to = u.int_in(d["tol_ok"], 0, 50000)
        ac = u.int_in(d["amb_cnt"], 0, 50000)
        if None in (cl, mc, to, ac) or mc > cl or to > cl or ac > cl:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mc * 10000, cl)
        tbps = u.div_he(to * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "tol_bps": tbps,
            "bp_clear": mc == cl and to == cl and ac == 0,
        }

    def fn_render_orc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["readings"], 1, 500000)
        il = u.int_in(d["in_lim"], 0, 500000)
        ro = u.int_in(d["rev_ok"], 0, 500000)
        mr = u.int_in(d["miss_r"], 0, 500000)
        if None in (rd, il, ro, mr) or il > rd or ro > rd or mr > rd:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(il * 10000, rd)
        return {
            "task_id": tid,
            "status": "valid",
            "lim_bps": lbps,
            "out_lim": rd - il,
            "ops_pass": il == rd and ro == rd and mr == 0,
        }

    def fn_render_grt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ga = u.int_in(d["gas_a"], 1, 10**6)
        gb = u.int_in(d["gas_b"], 1, 10**6)
        tb = u.int_in(d["tgt_bps"], 1, 10000)
        tl = u.int_in(d["tol_bps"], 1, 5000)
        if None in (ga, gb, tb, tl):
            return u.inv(tid, "bad_input")
        tot = ga + gb
        a_bps = u.div_he(ga * 10000, tot)
        dev = abs(a_bps - tb)
        return {
            "task_id": tid,
            "status": "valid",
            "gas_a_bps": a_bps,
            "dev_bps": dev,
            "mix_ok": dev <= tl,
        }

    def fn_render_ddr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = u.int_in(d["dims"], 1, 50000)
        to = u.int_in(d["tol_ok"], 0, 50000)
        co = u.int_in(d["chk_ok"], 0, 50000)
        ec = u.int_in(d["err_cnt"], 0, 50000)
        if None in (dm, to, co, ec) or to > dm or co > dm:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(to * 10000, dm)
        cbps = u.div_he(co * 10000, dm)
        return {
            "task_id": tid,
            "status": "valid",
            "tol_bps": tbps,
            "chk_bps": cbps,
            "dwg_pass": to == dm and co == dm and ec == 0,
        }

    def fn_render_sbp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bm = u.int_in(d["beams"], 1, 50000)
        lo = u.int_in(d["load_ok"], 0, 50000)
        co = u.int_in(d["code_ok"], 0, 50000)
        rl = u.int_in(d["redline"], 0, 50000)
        if None in (bm, lo, co, rl) or lo > bm or co > bm:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lo * 10000, bm)
        cbps = u.div_he(co * 10000, bm)
        return {
            "task_id": tid,
            "status": "valid",
            "load_bps": lbps,
            "code_bps": cbps,
            "struct_ok": lo == bm and co == bm and rl == 0,
        }

    RENDER_FNS = {
        "onet-1411-read-interpret-blueprints-technical-drawings": fn_render_bpi,
        "onet-14290-record-review-compile-operations-records": fn_render_orc,
        "onet-14302-calculate-gas-ratios-detect-deviations": fn_render_grt,
        "onet-1462-draft-detailed-dimensional-drawings-design": fn_render_ddr,
        "onet-1464-read-review-project-blueprints-structural": fn_render_sbp,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_tob(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tests"], 1, 5000)
        so = u.int_in(d["spec_ok"], 0, 5000)
        po = u.int_in(d["proc_ok"], 0, 5000)
        eo = u.int_in(d["equip_ok"], 0, 5000)
        if None in (ts, so, po, eo) or so > ts or po > ts or eo > ts:
            return u.inv(tid, "bad_input")
        score = u.div_he((so + po + eo) * 10000, 3 * ts)
        gaps = 3 * ts - so - po - eo
        return {
            "task_id": tid,
            "status": "valid",
            "ready_bps": score,
            "plan_gaps": gaps,
            "test_ready": gaps == 0,
        }

    def fn_render_gmg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stones"], 1, 10000)
        po = u.int_in(d["pol_ok"], 0, 10000)
        so = u.int_in(d["sym_ok"], 0, 10000)
        co = u.int_in(d["clr_ok"], 0, 10000)
        if None in (st, po, so, co) or po > st or so > st or co > st:
            return u.inv(tid, "bad_input")
        score = u.div_he((po + so + co) * 10000, 3 * st)
        return {
            "task_id": tid,
            "status": "valid",
            "grade_bps": score,
            "fail_dims": 3 * st - po - so - co,
            "lot_top": po == st and so == st and co == st,
        }

    def fn_render_gmv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cx = u.int_in(d["carats_x10"], 1, 10000)
        wc = u.int_in(d["whl_cts"], 100, 10**9)
        mb = u.int_in(d["mup_bps"], 0, 50000)
        cc = u.int_in(d["cert_cnt"], 0, 100)
        if None in (cx, wc, mb, cc):
            return u.inv(tid, "bad_input")
        whl = u.div_he(cx * wc, 10)
        ret = whl + u.div_he(whl * mb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "whl_total_cts": whl,
            "retail_cts": ret,
            "certified": cc >= 1,
        }

    def fn_render_sbr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        br = u.int_in(d["bores"], 1, 50000)
        it = u.int_in(d["in_tol"], 0, 50000)
        nm = u.int_in(d["nom_um"], 50, 50000)
        ac = u.int_in(d["act_um"], 50, 50000)
        if None in (br, it, nm, ac) or it > br:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(it * 10000, br)
        dev = abs(ac - nm)
        return {
            "task_id": tid,
            "status": "valid",
            "tol_bps": ibps,
            "dev_um": dev,
            "bore_pass": it == br and dev <= 20,
        }

    def fn_render_flay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["sheets"], 1, 5000)
        so = u.int_in(d["stress_ok"], 0, 5000)
        sg = u.int_in(d["sign_ok"], 0, 5000)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        if None in (sh, so, sg, ec) or so > sh or sg > sh:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, sh)
        gbps = u.div_he(sg * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "stress_bps": sbps,
            "sign_bps": gbps,
            "final_ok": so == sh and sg == sh and ec == 0,
        }

    RENDER_FNS = {
        "onet-1476-review-project-instructions-blueprints-ascertain": fn_render_tob,
        "onet-15093-assign-polish-symmetry-clarity-grades": fn_render_gmg,
        "onet-15094-estimate-wholesale-retail-value-gems": fn_render_gmv,
        "onet-15106-measure-sizes-stones-bore-holes": fn_render_sbr,
        "onet-16310-prepare-final-project-layout-drawings": fn_render_flay,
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
