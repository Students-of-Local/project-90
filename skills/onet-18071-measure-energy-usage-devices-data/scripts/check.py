#!/usr/bin/env python3
"""Clean-room independent verifier for onet-18071-measure-energy-usage-devices-data."""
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

    def fn_check_en_meas(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pw = u.int_in(d["watts"], 10, 500000)
        tm = u.int_in(d["hours_n"], 1, 8760)
        ar = u.int_in(d["area_sf"], 50, 500000)
        if any(v is None for v in (pw, tm, ar)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        en = rhe(pw * tm, 1000)
        lpd = rhe(pw * 100, ar)
        return {
            "task_id": tid,
            "status": "valid",
            "energy_kwh": en,
            "lpd_w_sf100": lpd,
            "efficient_lpd": lpd <= 100,
        }

    def fn_check_en_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bas = u.int_in(d["base_kwh"], 100, 10000000)
        sav = u.int_in(d["save_kwh"], 0, 10000000)
        rat = u.int_in(d["rate_c10"], 50, 1000)
        if any(v is None for v in (bas, sav, rat)) or sav > bas:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bps = rhe(sav * 10000, bas)
        cts = rhe(sav * rat, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "savings_bps": bps,
            "savings_cents": cts,
            "post_kwh": bas - sav,
        }

    def fn_check_en_bill(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        kwh = u.int_in(d["kwh_used"], 10, 10000000)
        amt = u.int_in(d["bill_cts"], 100, 100000000)
        pkw = u.int_in(d["peak_kw"], 1, 50000)
        if any(v is None for v in (kwh, amt, pkw)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        c10 = rhe(amt * 10, kwh)
        lf = rhe(kwh * 10000, pkw * 730)
        if lf > 10000:
            lf = 10000
        return {
            "task_id": tid,
            "status": "valid",
            "blended_c10_kwh": c10,
            "load_factor_bps": lf,
        }

    def fn_check_en_fld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lgr = u.int_in(d["loggers"], 1, 1000)
        okp = u.int_in(d["valid_pts"], 0, 1000000)
        drp = u.int_in(d["dropouts"], 0, 1000000)
        if any(v is None for v in (lgr, okp, drp)) or okp + drp == 0:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        all_p = okp + drp
        bps = rhe(okp * 10000, all_p)
        return {
            "task_id": tid,
            "status": "valid",
            "total_points": all_p,
            "capture_bps": bps,
            "data_complete": bps >= 9500,
        }

    def fn_check_en_norm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sit = u.int_in(d["site_eui"], 5, 1000)
        nrm = u.int_in(d["norm_eui"], 5, 1000)
        flr = u.int_in(d["floor_sf"], 100, 1000000)
        if any(v is None for v in (sit, nrm, flr)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        dlt = sit - nrm
        bps = rhe(sit * 10000, nrm)
        return {
            "task_id": tid,
            "status": "valid",
            "eui_delta": dlt,
            "norm_ratio_bps": bps,
            "beats_benchmark": dlt <= 0,
        }

    CHECK_FNS = {
        "onet-18071-measure-energy-usage-devices-data": fn_check_en_meas,
        "onet-18074-prepare-audit-reports-containing-energy": fn_check_en_aud,
        "onet-18075-analyze-energy-bills-utility-rates": fn_check_en_bill,
        "onet-18078-collect-analyze-field-data-energy": fn_check_en_fld,
        "onet-18079-compare-existing-energy-consumption-levels": fn_check_en_norm,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_job_spec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["measures"], 1, 200)
        ok_r = u.int_in(d["rval_ok"], 0, 200)
        hrs = u.int_in(d["est_hrs"], 1, 2000)
        if any(v is None for v in (tot, ok_r, hrs)) or ok_r > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - ok_r
        bps = rhe(ok_r * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "rval_gaps": rem,
            "spec_bps": bps,
            "spec_complete": rem == 0,
        }

    def fn_check_wx_elig(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        inc = u.int_in(d["hh_inc"], 0, 500000)
        fpl = u.int_in(d["fpl_base"], 10000, 100000)
        cnt = u.int_in(d["hh_size"], 1, 15)
        if any(v is None for v in (inc, fpl, cnt)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        lim = fpl + fpl
        pct = rhe(inc * 100, fpl)
        return {
            "task_id": tid,
            "status": "valid",
            "fpl_pct": pct,
            "income_limit": lim,
            "wx_eligible": inc <= lim,
        }

    def fn_check_bldg_pln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["codes"], 1, 1000)
        ok_c = u.int_in(d["passed_c"], 0, 1000)
        saf = u.int_in(d["life_saf"], 0, 1)
        if any(v is None for v in (tot, ok_c, saf)) or ok_c > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - ok_c
        bps = rhe(ok_c * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "code_deficiencies": gap,
            "pass_bps": bps,
            "plan_approved": (gap == 0) and (saf == 1),
        }

    def fn_check_reno_est(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mat = u.int_in(d["mat_cts"], 0, 100000000)
        lab = u.int_in(d["lab_cts"], 0, 100000000)
        pct = u.int_in(d["cont_pct"], 0, 35)
        if any(v is None for v in (mat, lab, pct)) or mat + lab == 0:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        base = mat + lab
        res = rhe(base * pct, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_cents": base,
            "contingency_cents": res,
            "total_est_cents": base + res,
        }

    def fn_check_work_seq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        t_n = u.int_in(d["tasks_n"], 1, 5000)
        c_n = u.int_in(d["crews_n"], 1, 200)
        hrs = u.int_in(d["task_hrs"], 1, 50000)
        if any(v is None for v in (t_n, c_n, hrs)):
            return u.inv(tid, "bad_input")
        q1, r1 = divmod(hrs, c_n)
        hpc = q1 + (1 if r1 > 0 else 0)
        q2, r2 = divmod(hpc, 8)
        dys = q2 + (1 if r2 > 0 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "hours_per_crew": hpc,
            "shift_days": dys,
        }

    CHECK_FNS = {
        "onet-18086-prepare-job-specification-sheets-home": fn_check_job_spec,
        "onet-19563-verify-income-eligibility-participants-publicly": fn_check_wx_elig,
        "onet-20447-approve-building-plans-meet-required": fn_check_bldg_pln,
        "onet-20449-estimate-cost-completed-renovations-upgrades": fn_check_reno_est,
        "onet-2912-schedules-sequences-assignments-priority-quantity": fn_check_work_seq,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_cost_var(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        est = u.int_in(d["est_cts"], 100, 100000000)
        act = u.int_in(d["act_cts"], 0, 100000000)
        tol = u.int_in(d["tol_bps"], 100, 5000)
        if any(v is None for v in (est, act, tol)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        dif = act - est
        mag = dif if dif >= 0 else -dif
        bps = rhe(mag * 10000, est)
        return {
            "task_id": tid,
            "status": "valid",
            "variance_cents": dif,
            "abs_var_bps": bps,
            "within_budget": bps <= tol,
        }

    def fn_check_tmpl_lay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["ref_pts"], 1, 5000)
        ok_p = u.int_in(d["verified"], 0, 5000)
        dev = u.int_in(d["max_dev_mm"], 0, 500)
        if any(v is None for v in (tot, ok_p, dev)) or ok_p > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - ok_p
        bps = rhe(ok_p * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_pts": rem,
            "verified_bps": bps,
            "layout_ready": (rem == 0) and (dev <= 2),
        }

    def fn_check_ops_time(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        reg = u.int_in(d["reg_min"], 1, 100000)
        ovt = u.int_in(d["ot_min"], 0, 50000)
        cnt = u.int_in(d["shifts"], 1, 500)
        if any(v is None for v in (reg, ovt, cnt)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        all_m = reg + ovt
        bps = rhe(ovt * 10000, all_m)
        avg = rhe(all_m, cnt)
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": all_m,
            "ot_bps": bps,
            "avg_shift_min": avg,
        }

    def fn_check_emaint_p(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["assets"], 1, 50000)
        enr = u.int_in(d["enrolled"], 0, 50000)
        alt = u.int_in(d["alerts_ok"], 0, 50000)
        if any(v is None for v in (tot, enr, alt)) or enr > tot or alt > enr:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - enr
        bps = rhe(enr * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "untracked_assets": gap,
            "enrolled_bps": bps,
            "cmms_ready": (gap == 0) and (alt == enr),
        }

    def fn_check_med_fac(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["rooms"], 1, 2000)
        s_n = u.int_in(d["struct_ok"], 0, 2000)
        e_n = u.int_in(d["eq_ok"], 0, 2000)
        if any(v is None for v in (tot, s_n, e_n)) or s_n > tot or e_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        bs = tot - s_n
        be = tot - e_n
        lo = s_n if s_n < e_n else e_n
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "struct_issues": bs,
            "equip_issues": be,
            "ready_bps": bps,
            "facility_clear": (bs == 0) and (be == 0),
        }

    CHECK_FNS = {
        "onet-2919-compute-estimates-actual-costs-factors": fn_check_cost_var,
        "onet-2920-interpret-specifications-blueprints-job-orders": fn_check_tmpl_lay,
        "onet-2926-compile-operational-personnel-records-time": fn_check_ops_time,
        "onet-2931-develop-implement-electronic-maintenance-programs": fn_check_emaint_p,
        "onet-3062-examine-medical-equipment-facility-structural": fn_check_med_fac,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_tech_eval(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["req_specs"], 1, 500)
        met = u.int_in(d["met_specs"], 0, 500)
        cst = u.int_in(d["cost_k"], 1, 100000)
        if any(v is None for v in (tot, met, cst)) or met > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - met
        bps = rhe(met * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "spec_gaps": rem,
            "fit_bps": bps,
            "qualified": rem == 0,
        }

    def fn_check_pwr_space(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["units"], 1, 500)
        pwr = u.int_in(d["kw_each"], 1, 500)
        spc = u.int_in(d["sf_each"], 5, 5000)
        if any(v is None for v in (cnt, pwr, spc)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        kw = cnt * pwr
        dkw = rhe(kw * 125, 100)
        sf = cnt * spc
        return {
            "task_id": tid,
            "status": "valid",
            "total_kw": kw,
            "design_kw_125": dkw,
            "total_sf": sf,
        }

    def fn_check_fab_test(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["samples"], 1, 50000)
        ok_s = u.int_in(d["in_spec"], 0, 50000)
        rew = u.int_in(d["reworks"], 0, 50000)
        if any(v is None for v in (tot, ok_s, rew)) or ok_s + rew > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        scr = tot - (ok_s + rew)
        bps = rhe(ok_s * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "scrap_units": scr,
            "first_pass_bps": bps,
            "lot_accepted": (scr == 0) and (bps >= 9500),
        }

    def fn_check_site_plan(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["sheets"], 1, 2000)
        sig = u.int_in(d["signed_ok"], 0, 2000)
        rfi = u.int_in(d["rfis_open"], 0, 2000)
        if any(v is None for v in (tot, sig, rfi)) or sig > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - sig
        bps = rhe(sig * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned_sheets": gap,
            "signed_bps": bps,
            "ready_for_build": (gap == 0) and (rfi == 0),
        }

    def fn_check_lvl_align(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        run = u.int_in(d["span_mm"], 100, 100000)
        ris = u.int_in(d["tilt_mm10"], 0, 10000)
        cap = u.int_in(d["lim_mm10"], 1, 10000)
        if any(v is None for v in (run, ris, cap)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ppm = rhe(ris * 100000, run)
        return {
            "task_id": tid,
            "status": "valid",
            "slope_ppm": ppm,
            "within_level": ris <= cap,
        }

    CHECK_FNS = {
        "onet-3073-evaluate-technical-specifications-identify-equipme": fn_check_tech_eval,
        "onet-3075-compute-power-space-requirements-installing": fn_check_pwr_space,
        "onet-8447-record-test-data-document-fabrication": fn_check_fab_test,
        "onet-871-review-interpret-plans-blueprints-site": fn_check_site_plan,
        "onet-873-measure-dimensions-verify-level-alignment": fn_check_lvl_align,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Measure energy usage with devices such as data loggers, universal data recorders, light meters": "onet-18071-measure-energy-usage-devices-data",
  "Prepare audit reports containing energy analysis results or recommendations for energy cost savings": "onet-18074-prepare-audit-reports-containing-energy",
  "Analyze energy bills, including utility rates or tariffs, to gather historical energy usage data": "onet-18075-analyze-energy-bills-utility-rates",
  "Collect and analyze field data related to energy usage": "onet-18078-collect-analyze-field-data-energy",
  "Compare existing energy consumption levels to normative data": "onet-18079-compare-existing-energy-consumption-levels",
  "Prepare job specification sheets for home energy improvements": "onet-18086-prepare-job-specification-sheets-home",
  "Verify income eligibility of participants in publicly financed weatherization programs": "onet-19563-verify-income-eligibility-participants-publicly",
  "Approve building plans that meet required specifications": "onet-20447-approve-building-plans-meet-required",
  "Estimate cost of completed work or of needed renovations or upgrades": "onet-20449-estimate-cost-completed-renovations-upgrades",
  "Determine schedules, sequences, and assignments for work activities": "onet-2912-schedules-sequences-assignments-priority-quantity",
  "Compute estimates and actual costs of factors such as materials, labor, or outside contractors": "onet-2919-compute-estimates-actual-costs-factors",
  "Interpret specifications, blueprints, or job orders to construct templates and lay out reference points for workers": "onet-2920-interpret-specifications-blueprints-job-orders",
  "Compile operational or personnel records": "onet-2926-compile-operational-personnel-records-time",
  "Develop or implement electronic maintenance programs or computer information management systems": "onet-2931-develop-implement-electronic-maintenance-programs",
  "Examine medical equipment or facility's structural environment and check for proper use of equipment": "onet-3062-examine-medical-equipment-facility-structural",
  "Evaluate technical specifications to identify equipment or systems best suited": "onet-3073-evaluate-technical-specifications-identify-equipme",
  "Compute power and space requirements for installing medical, dental": "onet-3075-compute-power-space-requirements-installing",
  "Record test data and document fabrication techniques on reports": "onet-8447-record-test-data-document-fabrication",
  "Review and interpret plans, blueprints, site layouts, specifications": "onet-871-review-interpret-plans-blueprints-site",
  "Measure dimensions and verify level, alignment": "onet-873-measure-dimensions-verify-level-alignment"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
