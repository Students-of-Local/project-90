#!/usr/bin/env python3
"""Deterministic renderer for onet-18071-measure-energy-usage-devices-data."""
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
  "onet-18071-measure-energy-usage-devices-data": "onet-18071-measure-energy-usage-devices-data",
  "onet-18074-prepare-audit-reports-containing-energy": "onet-18074-prepare-audit-reports-containing-energy",
  "onet-18075-analyze-energy-bills-utility-rates": "onet-18075-analyze-energy-bills-utility-rates",
  "onet-18078-collect-analyze-field-data-energy": "onet-18078-collect-analyze-field-data-energy",
  "onet-18079-compare-existing-energy-consumption-levels": "onet-18079-compare-existing-energy-consumption-levels",
  "onet-18086-prepare-job-specification-sheets-home": "onet-18086-prepare-job-specification-sheets-home",
  "onet-19563-verify-income-eligibility-participants-publicly": "onet-19563-verify-income-eligibility-participants-publicly",
  "onet-20447-approve-building-plans-meet-required": "onet-20447-approve-building-plans-meet-required",
  "onet-20449-estimate-cost-completed-renovations-upgrades": "onet-20449-estimate-cost-completed-renovations-upgrades",
  "onet-2912-schedules-sequences-assignments-priority-quantity": "onet-2912-schedules-sequences-assignments-priority-quantity",
  "onet-2919-compute-estimates-actual-costs-factors": "onet-2919-compute-estimates-actual-costs-factors",
  "onet-2920-interpret-specifications-blueprints-job-orders": "onet-2920-interpret-specifications-blueprints-job-orders",
  "onet-2926-compile-operational-personnel-records-time": "onet-2926-compile-operational-personnel-records-time",
  "onet-2931-develop-implement-electronic-maintenance-programs": "onet-2931-develop-implement-electronic-maintenance-programs",
  "onet-3062-examine-medical-equipment-facility-structural": "onet-3062-examine-medical-equipment-facility-structural",
  "onet-3073-evaluate-technical-specifications-identify-equipme": "onet-3073-evaluate-technical-specifications-identify-equipme",
  "onet-3075-compute-power-space-requirements-installing": "onet-3075-compute-power-space-requirements-installing",
  "onet-8447-record-test-data-document-fabrication": "onet-8447-record-test-data-document-fabrication",
  "onet-871-review-interpret-plans-blueprints-site": "onet-871-review-interpret-plans-blueprints-site",
  "onet-873-measure-dimensions-verify-level-alignment": "onet-873-measure-dimensions-verify-level-alignment"
}
REQ_FIELDS = {
  "onet-18071-measure-energy-usage-devices-data": [
    "watts",
    "hours_n",
    "area_sf"
  ],
  "onet-18074-prepare-audit-reports-containing-energy": [
    "base_kwh",
    "save_kwh",
    "rate_c10"
  ],
  "onet-18075-analyze-energy-bills-utility-rates": [
    "kwh_used",
    "bill_cts",
    "peak_kw"
  ],
  "onet-18078-collect-analyze-field-data-energy": [
    "loggers",
    "valid_pts",
    "dropouts"
  ],
  "onet-18079-compare-existing-energy-consumption-levels": [
    "site_eui",
    "norm_eui",
    "floor_sf"
  ],
  "onet-18086-prepare-job-specification-sheets-home": [
    "measures",
    "rval_ok",
    "est_hrs"
  ],
  "onet-19563-verify-income-eligibility-participants-publicly": [
    "hh_inc",
    "fpl_base",
    "hh_size"
  ],
  "onet-20447-approve-building-plans-meet-required": [
    "codes",
    "passed_c",
    "life_saf"
  ],
  "onet-20449-estimate-cost-completed-renovations-upgrades": [
    "mat_cts",
    "lab_cts",
    "cont_pct"
  ],
  "onet-2912-schedules-sequences-assignments-priority-quantity": [
    "tasks_n",
    "crews_n",
    "task_hrs"
  ],
  "onet-2919-compute-estimates-actual-costs-factors": [
    "est_cts",
    "act_cts",
    "tol_bps"
  ],
  "onet-2920-interpret-specifications-blueprints-job-orders": [
    "ref_pts",
    "verified",
    "max_dev_mm"
  ],
  "onet-2926-compile-operational-personnel-records-time": [
    "reg_min",
    "ot_min",
    "shifts"
  ],
  "onet-2931-develop-implement-electronic-maintenance-programs": [
    "assets",
    "enrolled",
    "alerts_ok"
  ],
  "onet-3062-examine-medical-equipment-facility-structural": [
    "rooms",
    "struct_ok",
    "eq_ok"
  ],
  "onet-3073-evaluate-technical-specifications-identify-equipme": [
    "req_specs",
    "met_specs",
    "cost_k"
  ],
  "onet-3075-compute-power-space-requirements-installing": [
    "units",
    "kw_each",
    "sf_each"
  ],
  "onet-8447-record-test-data-document-fabrication": [
    "samples",
    "in_spec",
    "reworks"
  ],
  "onet-871-review-interpret-plans-blueprints-site": [
    "sheets",
    "signed_ok",
    "rfis_open"
  ],
  "onet-873-measure-dimensions-verify-level-alignment": [
    "span_mm",
    "tilt_mm10",
    "lim_mm10"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-18071-measure-energy-usage-devices-data": [
    "area_sf",
    "hours_n",
    "watts"
  ],
  "onet-18074-prepare-audit-reports-containing-energy": [
    "base_kwh",
    "rate_c10",
    "save_kwh"
  ],
  "onet-18075-analyze-energy-bills-utility-rates": [
    "bill_cts",
    "kwh_used",
    "peak_kw"
  ],
  "onet-18078-collect-analyze-field-data-energy": [
    "dropouts",
    "loggers",
    "valid_pts"
  ],
  "onet-18079-compare-existing-energy-consumption-levels": [
    "floor_sf",
    "norm_eui",
    "site_eui"
  ],
  "onet-18086-prepare-job-specification-sheets-home": [
    "est_hrs",
    "measures",
    "rval_ok"
  ],
  "onet-19563-verify-income-eligibility-participants-publicly": [
    "fpl_base",
    "hh_inc",
    "hh_size"
  ],
  "onet-20447-approve-building-plans-meet-required": [
    "codes",
    "life_saf",
    "passed_c"
  ],
  "onet-20449-estimate-cost-completed-renovations-upgrades": [
    "cont_pct",
    "lab_cts",
    "mat_cts"
  ],
  "onet-2912-schedules-sequences-assignments-priority-quantity": [
    "crews_n",
    "task_hrs",
    "tasks_n"
  ],
  "onet-2919-compute-estimates-actual-costs-factors": [
    "act_cts",
    "est_cts",
    "tol_bps"
  ],
  "onet-2920-interpret-specifications-blueprints-job-orders": [
    "max_dev_mm",
    "ref_pts",
    "verified"
  ],
  "onet-2926-compile-operational-personnel-records-time": [
    "ot_min",
    "reg_min",
    "shifts"
  ],
  "onet-2931-develop-implement-electronic-maintenance-programs": [
    "alerts_ok",
    "assets",
    "enrolled"
  ],
  "onet-3062-examine-medical-equipment-facility-structural": [
    "eq_ok",
    "rooms",
    "struct_ok"
  ],
  "onet-3073-evaluate-technical-specifications-identify-equipme": [
    "cost_k",
    "met_specs",
    "req_specs"
  ],
  "onet-3075-compute-power-space-requirements-installing": [
    "kw_each",
    "sf_each",
    "units"
  ],
  "onet-8447-record-test-data-document-fabrication": [
    "in_spec",
    "reworks",
    "samples"
  ],
  "onet-871-review-interpret-plans-blueprints-site": [
    "rfis_open",
    "sheets",
    "signed_ok"
  ],
  "onet-873-measure-dimensions-verify-level-alignment": [
    "lim_mm10",
    "span_mm",
    "tilt_mm10"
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

    def fn_render_en_meas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        wt = u.int_in(d["watts"], 10, 500000)
        hr = u.int_in(d["hours_n"], 1, 8760)
        sf = u.int_in(d["area_sf"], 50, 500000)
        if None in (wt, hr, sf):
            return u.inv(tid, "bad_input")
        kwh = u.div_he(wt * hr, 1000)
        w_per_sf100 = u.div_he(wt * 100, sf)
        return {
            "task_id": tid,
            "status": "valid",
            "energy_kwh": kwh,
            "lpd_w_sf100": w_per_sf100,
            "efficient_lpd": w_per_sf100 <= 100,
        }

    def fn_render_en_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bk = u.int_in(d["base_kwh"], 100, 10000000)
        sk = u.int_in(d["save_kwh"], 0, 10000000)
        rc = u.int_in(d["rate_c10"], 50, 1000)
        if None in (bk, sk, rc) or sk > bk:
            return u.inv(tid, "bad_input")
        save_bps = u.div_he(sk * 10000, bk)
        save_cts = u.div_he(sk * rc, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "savings_bps": save_bps,
            "savings_cents": save_cts,
            "post_kwh": bk - sk,
        }

    def fn_render_en_bill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ku = u.int_in(d["kwh_used"], 10, 10000000)
        bc = u.int_in(d["bill_cts"], 100, 100000000)
        pk = u.int_in(d["peak_kw"], 1, 50000)
        if None in (ku, bc, pk):
            return u.inv(tid, "bad_input")
        blend_c10 = u.div_he(bc * 10, ku)
        load_fac_bps = min(10000, u.div_he(ku * 10000, pk * 730))
        return {
            "task_id": tid,
            "status": "valid",
            "blended_c10_kwh": blend_c10,
            "load_factor_bps": load_fac_bps,
        }

    def fn_render_en_fld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lg = u.int_in(d["loggers"], 1, 1000)
        vp = u.int_in(d["valid_pts"], 0, 1000000)
        dr = u.int_in(d["dropouts"], 0, 1000000)
        if None in (lg, vp, dr) or (vp + dr) == 0:
            return u.inv(tid, "bad_input")
        tot_p = vp + dr
        cap_bps = u.div_he(vp * 10000, tot_p)
        return {
            "task_id": tid,
            "status": "valid",
            "total_points": tot_p,
            "capture_bps": cap_bps,
            "data_complete": cap_bps >= 9500,
        }

    def fn_render_en_norm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        se = u.int_in(d["site_eui"], 5, 1000)
        ne = u.int_in(d["norm_eui"], 5, 1000)
        fs = u.int_in(d["floor_sf"], 100, 1000000)
        if None in (se, ne, fs):
            return u.inv(tid, "bad_input")
        delta_eui = se - ne
        ratio_bps = u.div_he(se * 10000, ne)
        return {
            "task_id": tid,
            "status": "valid",
            "eui_delta": delta_eui,
            "norm_ratio_bps": ratio_bps,
            "beats_benchmark": se <= ne,
        }

    RENDER_FNS = {
        "onet-18071-measure-energy-usage-devices-data": fn_render_en_meas,
        "onet-18074-prepare-audit-reports-containing-energy": fn_render_en_aud,
        "onet-18075-analyze-energy-bills-utility-rates": fn_render_en_bill,
        "onet-18078-collect-analyze-field-data-energy": fn_render_en_fld,
        "onet-18079-compare-existing-energy-consumption-levels": fn_render_en_norm,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_job_spec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ms = u.int_in(d["measures"], 1, 200)
        ro = u.int_in(d["rval_ok"], 0, 200)
        eh = u.int_in(d["est_hrs"], 1, 2000)
        if None in (ms, ro, eh) or ro > ms:
            return u.inv(tid, "bad_input")
        gaps = ms - ro
        spec_bps = u.div_he(ro * 10000, ms)
        return {
            "task_id": tid,
            "status": "valid",
            "rval_gaps": gaps,
            "spec_bps": spec_bps,
            "spec_complete": gaps == 0,
        }

    def fn_render_wx_elig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hi = u.int_in(d["hh_inc"], 0, 500000)
        fb = u.int_in(d["fpl_base"], 10000, 100000)
        hs = u.int_in(d["hh_size"], 1, 15)
        if None in (hi, fb, hs):
            return u.inv(tid, "bad_input")
        cap = fb * 2
        fpl_pct = u.div_he(hi * 100, fb)
        return {
            "task_id": tid,
            "status": "valid",
            "fpl_pct": fpl_pct,
            "income_limit": cap,
            "wx_eligible": hi <= cap,
        }

    def fn_render_bldg_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cd = u.int_in(d["codes"], 1, 1000)
        pc = u.int_in(d["passed_c"], 0, 1000)
        ls = u.int_in(d["life_saf"], 0, 1)
        if None in (cd, pc, ls) or pc > cd:
            return u.inv(tid, "bad_input")
        defic = cd - pc
        pass_bps = u.div_he(pc * 10000, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "code_deficiencies": defic,
            "pass_bps": pass_bps,
            "plan_approved": defic == 0 and ls == 1,
        }

    def fn_render_reno_est(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mc = u.int_in(d["mat_cts"], 0, 100000000)
        lc = u.int_in(d["lab_cts"], 0, 100000000)
        cp = u.int_in(d["cont_pct"], 0, 35)
        if None in (mc, lc, cp) or (mc + lc) == 0:
            return u.inv(tid, "bad_input")
        sub = mc + lc
        cont = u.div_he(sub * cp, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_cents": sub,
            "contingency_cents": cont,
            "total_est_cents": sub + cont,
        }

    def fn_render_work_seq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tn = u.int_in(d["tasks_n"], 1, 5000)
        cn = u.int_in(d["crews_n"], 1, 200)
        th = u.int_in(d["task_hrs"], 1, 50000)
        if None in (tn, cn, th):
            return u.inv(tid, "bad_input")
        hrs_per_crew = (th + cn - 1) // cn
        days_need = (hrs_per_crew + 7) // 8
        return {
            "task_id": tid,
            "status": "valid",
            "hours_per_crew": hrs_per_crew,
            "shift_days": days_need,
        }

    RENDER_FNS = {
        "onet-18086-prepare-job-specification-sheets-home": fn_render_job_spec,
        "onet-19563-verify-income-eligibility-participants-publicly": fn_render_wx_elig,
        "onet-20447-approve-building-plans-meet-required": fn_render_bldg_pln,
        "onet-20449-estimate-cost-completed-renovations-upgrades": fn_render_reno_est,
        "onet-2912-schedules-sequences-assignments-priority-quantity": fn_render_work_seq,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_cost_var(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ec = u.int_in(d["est_cts"], 100, 100000000)
        ac = u.int_in(d["act_cts"], 0, 100000000)
        tb = u.int_in(d["tol_bps"], 100, 5000)
        if None in (ec, ac, tb):
            return u.inv(tid, "bad_input")
        var_cts = ac - ec
        abs_var_bps = u.div_he(abs(var_cts) * 10000, ec)
        return {
            "task_id": tid,
            "status": "valid",
            "variance_cents": var_cts,
            "abs_var_bps": abs_var_bps,
            "within_budget": abs_var_bps <= tb,
        }

    def fn_render_tmpl_lay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rp = u.int_in(d["ref_pts"], 1, 5000)
        vr = u.int_in(d["verified"], 0, 5000)
        md = u.int_in(d["max_dev_mm"], 0, 500)
        if None in (rp, vr, md) or vr > rp:
            return u.inv(tid, "bad_input")
        unver = rp - vr
        ver_bps = u.div_he(vr * 10000, rp)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_pts": unver,
            "verified_bps": ver_bps,
            "layout_ready": unver == 0 and md <= 2,
        }

    def fn_render_ops_time(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rm = u.int_in(d["reg_min"], 1, 100000)
        om = u.int_in(d["ot_min"], 0, 50000)
        sh = u.int_in(d["shifts"], 1, 500)
        if None in (rm, om, sh):
            return u.inv(tid, "bad_input")
        tot_min = rm + om
        ot_bps = u.div_he(om * 10000, tot_min)
        avg_shift = u.div_he(tot_min, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": tot_min,
            "ot_bps": ot_bps,
            "avg_shift_min": avg_shift,
        }

    def fn_render_emaint_p(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        as_n = u.int_in(d["assets"], 1, 50000)
        en = u.int_in(d["enrolled"], 0, 50000)
        al = u.int_in(d["alerts_ok"], 0, 50000)
        if None in (as_n, en, al) or en > as_n or al > en:
            return u.inv(tid, "bad_input")
        untracked = as_n - en
        enr_bps = u.div_he(en * 10000, as_n)
        return {
            "task_id": tid,
            "status": "valid",
            "untracked_assets": untracked,
            "enrolled_bps": enr_bps,
            "cmms_ready": untracked == 0 and al == en,
        }

    def fn_render_med_fac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rm = u.int_in(d["rooms"], 1, 2000)
        so = u.int_in(d["struct_ok"], 0, 2000)
        eo = u.int_in(d["eq_ok"], 0, 2000)
        if None in (rm, so, eo) or so > rm or eo > rm:
            return u.inv(tid, "bad_input")
        bad_s = rm - so
        bad_e = rm - eo
        ok_bps = u.div_he(min(so, eo) * 10000, rm)
        return {
            "task_id": tid,
            "status": "valid",
            "struct_issues": bad_s,
            "equip_issues": bad_e,
            "ready_bps": ok_bps,
            "facility_clear": bad_s == 0 and bad_e == 0,
        }

    RENDER_FNS = {
        "onet-2919-compute-estimates-actual-costs-factors": fn_render_cost_var,
        "onet-2920-interpret-specifications-blueprints-job-orders": fn_render_tmpl_lay,
        "onet-2926-compile-operational-personnel-records-time": fn_render_ops_time,
        "onet-2931-develop-implement-electronic-maintenance-programs": fn_render_emaint_p,
        "onet-3062-examine-medical-equipment-facility-structural": fn_render_med_fac,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_tech_eval(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rs = u.int_in(d["req_specs"], 1, 500)
        ms = u.int_in(d["met_specs"], 0, 500)
        ck = u.int_in(d["cost_k"], 1, 100000)
        if None in (rs, ms, ck) or ms > rs:
            return u.inv(tid, "bad_input")
        gaps = rs - ms
        fit_bps = u.div_he(ms * 10000, rs)
        return {
            "task_id": tid,
            "status": "valid",
            "spec_gaps": gaps,
            "fit_bps": fit_bps,
            "qualified": gaps == 0,
        }

    def fn_render_pwr_space(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        un = u.int_in(d["units"], 1, 500)
        kw = u.int_in(d["kw_each"], 1, 500)
        sf = u.int_in(d["sf_each"], 5, 5000)
        if None in (un, kw, sf):
            return u.inv(tid, "bad_input")
        tot_kw = un * kw
        design_kw = u.div_he(tot_kw * 125, 100)
        tot_sf = un * sf
        return {
            "task_id": tid,
            "status": "valid",
            "total_kw": tot_kw,
            "design_kw_125": design_kw,
            "total_sf": tot_sf,
        }

    def fn_render_fab_test(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sm = u.int_in(d["samples"], 1, 50000)
        sp = u.int_in(d["in_spec"], 0, 50000)
        rw = u.int_in(d["reworks"], 0, 50000)
        if None in (sm, sp, rw) or sp + rw > sm:
            return u.inv(tid, "bad_input")
        scrap = sm - sp - rw
        fpy_bps = u.div_he(sp * 10000, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "scrap_units": scrap,
            "first_pass_bps": fpy_bps,
            "lot_accepted": scrap == 0 and fpy_bps >= 9500,
        }

    def fn_render_site_plan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["sheets"], 1, 2000)
        sg = u.int_in(d["signed_ok"], 0, 2000)
        rf = u.int_in(d["rfis_open"], 0, 2000)
        if None in (sh, sg, rf) or sg > sh:
            return u.inv(tid, "bad_input")
        unsigned = sh - sg
        sign_bps = u.div_he(sg * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned_sheets": unsigned,
            "signed_bps": sign_bps,
            "ready_for_build": unsigned == 0 and rf == 0,
        }

    def fn_render_lvl_align(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sp = u.int_in(d["span_mm"], 100, 100000)
        tl = u.int_in(d["tilt_mm10"], 0, 10000)
        lm = u.int_in(d["lim_mm10"], 1, 10000)
        if None in (sp, tl, lm):
            return u.inv(tid, "bad_input")
        slope_ppm = u.div_he(tl * 100000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "slope_ppm": slope_ppm,
            "within_level": tl <= lm,
        }

    RENDER_FNS = {
        "onet-3073-evaluate-technical-specifications-identify-equipme": fn_render_tech_eval,
        "onet-3075-compute-power-space-requirements-installing": fn_render_pwr_space,
        "onet-8447-record-test-data-document-fabrication": fn_render_fab_test,
        "onet-871-review-interpret-plans-blueprints-site": fn_render_site_plan,
        "onet-873-measure-dimensions-verify-level-alignment": fn_render_lvl_align,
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
