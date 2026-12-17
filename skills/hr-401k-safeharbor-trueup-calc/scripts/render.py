#!/usr/bin/env python3
"""Deterministic renderer for hr-401k-safeharbor-trueup-calc."""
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
  "hr-401k-safeharbor-trueup-calc": "hr-401k-safeharbor-trueup-calc",
  "hr-401k-secure2-high-earner-roth": "hr-401k-secure2-high-earner-roth",
  "hr-401k-vesting-cliff-graded": "hr-401k-vesting-cliff-graded",
  "hr-aca-1095c-line14-16-matrix": "hr-aca-1095c-line14-16-matrix",
  "hr-aca-1095c-line15-flex-credit": "hr-aca-1095c-line15-flex-credit",
  "hr-aca-1095c-part3-self-funded": "hr-aca-1095c-part3-self-funded",
  "hr-aca-13wk-break-parity-rule": "hr-aca-13wk-break-parity-rule",
  "hr-aca-30hr-parttime-creep": "hr-aca-30hr-parttime-creep",
  "hr-aca-affordability-3-harbors": "hr-aca-affordability-3-harbors",
  "hr-aca-ichra-age-zip-afford": "hr-aca-ichra-age-zip-afford",
  "hr-tax-w2c-amendment-diff": "hr-tax-w2c-amendment-diff",
  "hr-tax-w4-2020-bracket-check": "hr-tax-w4-2020-bracket-check",
  "hr-tax-w4-exempt-feb15-expire": "hr-tax-w4-exempt-feb15-expire",
  "hr-tax-w4-lockin-letter-enforce": "hr-tax-w4-lockin-letter-enforce",
  "hr-tax-wa-cares-exempt-check": "hr-tax-wa-cares-exempt-check",
  "hr-timecard-ny-spread-of-hours": "hr-timecard-ny-spread-of-hours",
  "hr-timecard-nyc-fair-workweek": "hr-timecard-nyc-fair-workweek",
  "hr-timecard-oncall-engaged-wait": "hr-timecard-oncall-engaged-wait",
  "hr-timecard-oregon-predictive-pay": "hr-timecard-oregon-predictive-pay",
  "hr-timecard-overlapping-punches": "hr-timecard-overlapping-punches"
}
REQ_FIELDS = {
  "hr-401k-safeharbor-trueup-calc": [
    "ytd_match_cents"
  ],
  "hr-401k-secure2-high-earner-roth": [
    "fica_wages_cents",
    "age",
    "catchup_cents"
  ],
  "hr-401k-vesting-cliff-graded": [
    "schedule",
    "match_cents"
  ],
  "hr-aca-1095c-line14-16-matrix": [
    "month",
    "line14",
    "line16"
  ],
  "hr-aca-1095c-line15-flex-credit": [
    "premium_cents",
    "health_flex_credit_cents",
    "nonhealth_flex_credit_cents",
    "optout_cents"
  ],
  "hr-aca-1095c-part3-self-funded": [
    "months"
  ],
  "hr-aca-13wk-break-parity-rule": [
    "events"
  ],
  "hr-aca-30hr-parttime-creep": [
    "weeks"
  ],
  "hr-aca-affordability-3-harbors": [
    "cost_cents",
    "fpl_monthly_cents",
    "rate_pay_monthly_cents",
    "w2_box1_annual_cents"
  ],
  "hr-aca-ichra-age-zip-afford": [
    "age",
    "zip",
    "allowance_cents",
    "income_monthly_cents"
  ],
  "hr-tax-w2c-amendment-diff": [
    "ow",
    "cw",
    "of",
    "cf",
    "osw",
    "csw",
    "ost",
    "cst",
    "omw",
    "cmw",
    "omt",
    "cmt",
    "xf",
    "xs",
    "xm"
  ],
  "hr-tax-w4-2020-bracket-check": [
    "gross",
    "pretax",
    "periods",
    "status",
    "step2",
    "step3",
    "step4a",
    "step4b",
    "step4c",
    "withheld"
  ],
  "hr-tax-w4-exempt-feb15-expire": [
    "year",
    "prior_exempt",
    "renewed",
    "as_of"
  ],
  "hr-tax-w4-lockin-letter-enforce": [
    "max_allow",
    "portal_allow",
    "locked_single",
    "portal_single",
    "effective",
    "as_of"
  ],
  "hr-tax-wa-cares-exempt-check": [
    "wages",
    "pay_date",
    "wa_resident",
    "exempt"
  ],
  "hr-timecard-ny-spread-of-hours": [
    "first_in_min",
    "last_out_min",
    "min_wage_cents",
    "industry"
  ],
  "hr-timecard-nyc-fair-workweek": [
    "sector"
  ],
  "hr-timecard-oncall-engaged-wait": [
    "callbacks_7d",
    "response_min",
    "radius_miles",
    "max_callbacks",
    "max_response_min",
    "max_radius_miles"
  ],
  "hr-timecard-oregon-predictive-pay": [
    "wage_cents"
  ],
  "hr-timecard-overlapping-punches": [
    "week_start"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-401k-safeharbor-trueup-calc": [
    "paychecks",
    "paychecks_csv",
    "ytd_match_cents"
  ],
  "hr-401k-secure2-high-earner-roth": [
    "age",
    "catchup_cents",
    "fica_wages_cents"
  ],
  "hr-401k-vesting-cliff-graded": [
    "hours",
    "hours_csv",
    "match_cents",
    "schedule"
  ],
  "hr-aca-1095c-line14-16-matrix": [
    "line14",
    "line16",
    "month"
  ],
  "hr-aca-1095c-line15-flex-credit": [
    "health_flex_credit_cents",
    "nonhealth_flex_credit_cents",
    "optout_cents",
    "premium_cents"
  ],
  "hr-aca-1095c-part3-self-funded": [
    "dob",
    "months",
    "ssn"
  ],
  "hr-aca-13wk-break-parity-rule": [
    "events",
    "events_csv"
  ],
  "hr-aca-30hr-parttime-creep": [
    "weeks",
    "weeks_csv"
  ],
  "hr-aca-affordability-3-harbors": [
    "cost_cents",
    "fpl_monthly_cents",
    "pct_bps",
    "rate_pay_monthly_cents",
    "w2_box1_annual_cents"
  ],
  "hr-aca-ichra-age-zip-afford": [
    "age",
    "allowance_cents",
    "income_monthly_cents",
    "pct_bps",
    "zip"
  ],
  "hr-tax-w2c-amendment-diff": [
    "cf",
    "cmt",
    "cmw",
    "cst",
    "csw",
    "cw",
    "of",
    "omt",
    "omw",
    "ost",
    "osw",
    "ow",
    "xf",
    "xm",
    "xs"
  ],
  "hr-tax-w4-2020-bracket-check": [
    "gross",
    "periods",
    "pretax",
    "status",
    "step2",
    "step3",
    "step4a",
    "step4b",
    "step4c",
    "withheld"
  ],
  "hr-tax-w4-exempt-feb15-expire": [
    "as_of",
    "prior_exempt",
    "renewed",
    "year"
  ],
  "hr-tax-w4-lockin-letter-enforce": [
    "as_of",
    "effective",
    "locked_single",
    "max_allow",
    "portal_allow",
    "portal_single",
    "released"
  ],
  "hr-tax-wa-cares-exempt-check": [
    "exempt",
    "exempt_date",
    "pay_date",
    "wa_resident",
    "wages"
  ],
  "hr-timecard-ny-spread-of-hours": [
    "first_in_min",
    "industry",
    "last_out_min",
    "min_wage_cents"
  ],
  "hr-timecard-nyc-fair-workweek": [
    "schedule_csv",
    "sector",
    "shifts"
  ],
  "hr-timecard-oncall-engaged-wait": [
    "callbacks_7d",
    "max_callbacks",
    "max_radius_miles",
    "max_response_min",
    "radius_miles",
    "response_min"
  ],
  "hr-timecard-oregon-predictive-pay": [
    "shifts",
    "shifts_csv",
    "wage_cents"
  ],
  "hr-timecard-overlapping-punches": [
    "punches",
    "punches_csv",
    "week_start"
  ]
}.items()}
CSV_MODES = {
  "hr-401k-safeharbor-trueup-calc": [
    "paychecks",
    "paychecks_csv"
  ],
  "hr-401k-vesting-cliff-graded": [
    "hours",
    "hours_csv"
  ],
  "hr-aca-13wk-break-parity-rule": [
    "events",
    "events_csv"
  ],
  "hr-aca-30hr-parttime-creep": [
    "weeks",
    "weeks_csv"
  ],
  "hr-timecard-nyc-fair-workweek": [
    "shifts",
    "schedule_csv"
  ],
  "hr-timecard-oregon-predictive-pay": [
    "shifts",
    "shifts_csv"
  ],
  "hr-timecard-overlapping-punches": [
    "punches",
    "punches_csv"
  ]
}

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
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_safeharbor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        has_csv = "paychecks_csv" in d and d.get("paychecks_csv") is not None
        has_json = "paychecks" in d and d.get("paychecks") is not None
        req = ["ytd_match_cents"]
        if not has_csv and not has_json:
            req.append("paychecks_csv")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ytd = u.int_in(d.get("ytd_match_cents"), 0, 10 ** 12)
        if ytd is None:
            return u.inv(tid, "E_VAL")
        total = 0
        total_def = 0
        if has_csv:
            raw = d.get("paychecks_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "E_VAL")
            rows = u.parse_csv(raw, ("comp_cents", "deferral_cents"), max_rows=60)
            if rows is None or len(rows) < 1:
                return u.inv(tid, "E_VAL")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "E_VAL")
                c = u.csv_int(row[0], 0, 10 ** 12)
                dr = u.csv_int(row[1], 0, 10 ** 12)
                if c is None or dr is None:
                    return u.inv(tid, "E_VAL")
                total += c
                total_def += dr
        else:
            arr = d.get("paychecks")
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 60:
                return u.inv(tid, "E_VAL")
            for row in arr:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "E_VAL")
                c = u.int_in(row[0], 0, 10 ** 12)
                dr = u.int_in(row[1], 0, 10 ** 12)
                if c is None or dr is None:
                    return u.inv(tid, "E_VAL")
                total += c
                total_def += dr
        capped = total if total < 34500000 else 34500000
        first3_cap = u.div_he(capped * 3, 100)
        next2_cap = u.div_he(capped * 2, 100)
        t1 = total_def if total_def < first3_cap else first3_cap
        rem_def = total_def - first3_cap if total_def > first3_cap else 0
        t2 = rem_def if rem_def < next2_cap else next2_cap
        full_match = t1 + u.div_he(t2, 2)
        true_up = full_match - ytd if full_match > ytd else 0
        return {
            "task_id": tid,
            "status": "valid",
            "eligible_comp_cents": capped,
            "full_match_cents": full_match,
            "ytd_match_cents": ytd,
            "true_up_cents": true_up,
        }

    def fn_render_secure2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        fields = ("fica_wages_cents", "age", "catchup_cents")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        wages = u.int_in(d.get("fica_wages_cents"), 0, 10 ** 12)
        age = u.int_in(d.get("age"), 0, 120)
        catch = u.int_in(d.get("catchup_cents"), 0, 2 * 10 ** 6)
        if wages is None or age is None or catch is None:
            return u.inv(tid, "E_VAL")
        if age < 50 and catch > 0:
            return u.inv(tid, "E_VAL")
        high = wages > 14500000
        roth = catch if (high and age >= 50) else 0
        return {
            "task_id": tid,
            "status": "valid",
            "high_earner": high,
            "age": age,
            "roth_catchup_cents": roth,
            "pre_tax_catchup_cents": catch - roth,
        }

    def fn_render_vesting(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        has_csv = "hours_csv" in d and d.get("hours_csv") is not None
        has_json = "hours" in d and d.get("hours") is not None
        req = ["schedule", "match_cents"]
        if not has_csv and not has_json:
            req.append("hours_csv")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sched = u.str_id(d.get("schedule"))
        if sched not in ("cliff", "graded"):
            return u.inv(tid, "E_VAL")
        match = u.int_in(d.get("match_cents"), 0, 10 ** 12)
        if match is None:
            return u.inv(tid, "E_VAL")
        hours = []
        if has_csv:
            raw = d.get("hours_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "E_VAL")
            rows = u.parse_csv(raw, ("hours",), max_rows=30)
            if rows is None or len(rows) < 1:
                return u.inv(tid, "E_VAL")
            for row in rows:
                if not isinstance(row, list) or len(row) != 1:
                    return u.inv(tid, "E_VAL")
                h = u.csv_int(row[0], 0, 9000)
                if h is None:
                    return u.inv(tid, "E_VAL")
                hours.append(h)
        else:
            arr = d.get("hours")
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 30:
                return u.inv(tid, "E_VAL")
            for x in arr:
                h = u.int_in(x, 0, 9000)
                if h is None:
                    return u.inv(tid, "E_VAL")
                hours.append(h)
        yrs = 0
        for h in hours:
            if h >= 1000:
                yrs += 1
        if sched == "cliff":
            pct = 100 if yrs >= 3 else 0
        elif yrs < 2:
            pct = 0
        elif yrs >= 6:
            pct = 100
        else:
            pct = 20 * (yrs - 1)
        vested = u.div_he(match * pct, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "service_years": yrs,
            "vest_pct": pct,
            "vested_cents": vested,
            "forfeited_cents": match - vested,
        }

    def fn_render_aca_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        fields = ("month", "line14", "line16")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        month = u.int_in(d.get("month"), 1, 12)
        l14 = u.str_id(d.get("line14"), 8)
        l16 = u.str_id(d.get("line16"), 8)
        if month is None or l14 is None or l16 is None:
            return u.inv(tid, "E_VAL")
        valid14 = {"1A", "1B", "1C", "1D", "1E", "1F", "1G", "1H", "1L", "1M", "1N", "1O", "1P", "1Q", "1R", "1S", "1T", "1U"}
        valid16 = {"2A", "2B", "2C", "2D", "2E", "2F", "2G", "2H", "2I"}
        if l14 not in valid14 or l16 not in valid16:
            return u.inv(tid, "E_VAL")
        if l14 == "1H" and l16 in {"2C", "2F", "2G", "2H"}:
            return u.inv(tid, "E_VAL")
        if l14 == "1A" and l16 == "2A":
            return u.inv(tid, "E_VAL")
        return {
            "task_id": tid,
            "status": "valid",
            "month": month,
            "line14": l14,
            "line16": l16,
            "compliant": True,
        }

    def fn_render_line15(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        fields = ("premium_cents", "health_flex_credit_cents", "nonhealth_flex_credit_cents", "optout_cents")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        prem = u.int_in(d.get("premium_cents"), 0, 10 ** 12)
        hflex = u.int_in(d.get("health_flex_credit_cents"), 0, 10 ** 12)
        nflex = u.int_in(d.get("nonhealth_flex_credit_cents"), 0, 10 ** 12)
        opt = u.int_in(d.get("optout_cents"), 0, 10 ** 12)
        if prem is None or hflex is None or nflex is None or opt is None:
            return u.inv(tid, "E_VAL")
        line15 = max(0, prem - hflex + opt)
        return {
            "task_id": tid,
            "status": "valid",
            "line15_cents": line15,
            "excluded_nonhealth_flex_cents": nflex,
            "optout_addback_cents": opt,
        }

    RENDER_FNS = {
        "hr-401k-safeharbor-trueup-calc": fn_render_safeharbor,
        "hr-401k-secure2-high-earner-roth": fn_render_secure2,
        "hr-401k-vesting-cliff-graded": fn_render_vesting,
        "hr-aca-1095c-line14-16-matrix": fn_render_aca_matrix,
        "hr-aca-1095c-line15-flex-credit": fn_render_line15,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_p3(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        months = d.get("months")
        if type(months) is not str or len(months) != 12 or any(c not in "01" for c in months):
            return u.inv(tid, "bad_months")
        ssn = d.get("ssn")
        dob = d.get("dob")
        if ssn is None and dob is None:
            return u.need(tid, ["dob", "ssn"])
        ssn_ok = False
        if type(ssn) is str and len(ssn) == 9 and ssn.isascii() and ssn.isdigit():
            area, group, serial = ssn[:3], ssn[3:5], ssn[5:]
            ssn_ok = area not in ("000", "666") and area[0] != "9" and group != "00" and serial != "0000"
        if ssn_ok:
            id_type = "ssn"
        else:
            dt = u.parse_date(dob) if type(dob) is str else None
            if dt is None:
                return u.inv(tid, "bad_tax_id")
            id_type = "dob"
        return {
            "task_id": tid, "status": "valid", "id_type": id_type,
            "covered_months": months.count("1"), "part3_ready": True,
        }

    def fn_render_break(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "events" in d and "events_csv" in d:
            return u.inv(tid, "bad_shape")
        evs = []
        if "events_csv" in d:
            rows = u.parse_csv(d.get("events_csv"), ("emp", "prior", "brk", "edu"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                emp = u.str_id(r[0])
                prior = u.csv_int(r[1], 0, 10000)
                brk = u.csv_int(r[2], 0, 10000)
                edu = u.csv_bool(r[3])
                if emp is None or prior is None or brk is None or edu is None:
                    return u.inv(tid, "bad_csv")
                evs.append((emp, prior, brk, edu))
        elif "events" in d:
            raw = d.get("events")
            if type(raw) is not list or not raw or len(raw) > 50:
                return u.inv(tid, "bad_csv")
            for item in raw:
                if type(item) is not dict:
                    return u.inv(tid, "bad_csv")
                emp = u.str_id(item.get("emp"))
                prior = u.int_in(item.get("prior"), 0, 10000)
                brk = u.int_in(item.get("brk"), 0, 10000)
                edu = item.get("edu")
                if type(edu) is not bool:
                    return u.inv(tid, "bad_csv")
                if emp is None or prior is None or brk is None:
                    return u.inv(tid, "bad_csv")
                evs.append((emp, prior, brk, edu))
        else:
            return u.need(tid, ["events"])
        if not evs:
            return u.inv(tid, "bad_csv")
        out = []
        for emp, prior, brk, edu in evs:
            th = 26 if edu else 13
            cont = (brk < th) and not (brk >= 4 and brk > prior)
            out.append({"emp": emp, "continuing": cont, "threshold": th})
        return {"task_id": tid, "status": "valid", "results": out}

    def fn_render_hours(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "weeks" in d and "weeks_csv" in d:
            return u.inv(tid, "bad_shape")
        pairs = []
        if "weeks_csv" in d:
            rows = u.parse_csv(d.get("weeks_csv"), ("emp", "h"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                emp = u.str_id(r[0])
                h = u.csv_int(r[1], 0, 1680)
                if emp is None or h is None:
                    return u.inv(tid, "bad_csv")
                pairs.append((emp, h))
        elif "weeks" in d:
            raw = d.get("weeks")
            if type(raw) is not list or not raw or len(raw) > 50:
                return u.inv(tid, "bad_csv")
            for item in raw:
                if type(item) is not dict:
                    return u.inv(tid, "bad_csv")
                emp = u.str_id(item.get("emp"))
                h = u.int_in(item.get("h"), 0, 1680)
                if emp is None or h is None:
                    return u.inv(tid, "bad_csv")
                pairs.append((emp, h))
        else:
            return u.need(tid, ["weeks"])
        if not pairs:
            return u.inv(tid, "bad_csv")
        sums = {}
        cnts = {}
        for emp, h in pairs:
            sums[emp] = sums.get(emp, 0) + h
            cnts[emp] = cnts.get(emp, 0) + 1
        out = []
        for emp in sorted(sums):
            avg = u.div_he(sums[emp], cnts[emp])
            if avg >= 300:
                band = "over_30h"
            elif avg >= 280:
                band = "creep_alert"
            else:
                band = "ok"
            out.append({"emp": emp, "avg_tenths": avg, "band": band})
        return {"task_id": tid, "status": "valid", "results": out}

    def fn_render_afford(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cost = u.int_in(d.get("cost_cents"), 0, 10 ** 12)
        fpl = u.int_in(d.get("fpl_monthly_cents"), 0, 10 ** 12)
        rate = u.int_in(d.get("rate_pay_monthly_cents"), 0, 10 ** 12)
        w2 = u.int_in(d.get("w2_box1_annual_cents"), 0, 10 ** 12)
        if cost is None or fpl is None or rate is None or w2 is None:
            return u.inv(tid, "bad_amounts")
        pct = 902
        if "pct_bps" in d and d.get("pct_bps") is not None:
            pv = u.int_in(d.get("pct_bps"), 1, 10000)
            if pv is None:
                return u.inv(tid, "bad_amounts")
            pct = pv
        fl = u.div_he(fpl * pct, 10000)
        rl = u.div_he(rate * pct, 10000)
        wl = u.div_he(u.div_he(w2 * pct, 10000), 12)
        best = "2F"
        bl = wl
        if fl > bl:
            best, bl = "2G", fl
        if rl > bl:
            best, bl = "2H", rl
        return {
            "task_id": tid, "status": "valid", "fpl_limit_cents": fl,
            "rate_limit_cents": rl, "w2_limit_cents": wl,
            "best_code": best, "affordable": cost <= bl,
        }

    def fn_render_ichra(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        age = u.int_in(d.get("age"), 18, 64)
        if age is None:
            return u.inv(tid, "bad_age")
        zp = d.get("zip")
        if type(zp) is not str or len(zp) != 5 or not zp.isascii() or not zp.isdigit():
            return u.inv(tid, "bad_zip")
        allow = u.int_in(d.get("allowance_cents"), 0, 10 ** 9)
        inc = u.int_in(d.get("income_monthly_cents"), 0, 10 ** 12)
        if allow is None or inc is None:
            return u.inv(tid, "bad_amounts")
        pct = 902
        if "pct_bps" in d and d.get("pct_bps") is not None:
            pv = u.int_in(d.get("pct_bps"), 1, 10000)
            if pv is None:
                return u.inv(tid, "bad_amounts")
            pct = pv
        bases = (41000, 42500, 44000, 45500, 47000, 48500, 50000, 51500, 53000, 54500)
        factor = 950 if age <= 19 else (1000 if age <= 20 else 1000 + (age - 20) * 35)
        lcsp = u.div_he(bases[int(zp[:2]) % 10] * factor, 1000)
        share = lcsp - allow
        if share < 0:
            share = 0
        limit = u.div_he(inc * pct, 10000)
        affordable = share <= limit
        code = "1L" if affordable else "1R"
        return {
            "task_id": tid, "status": "valid", "lcsp_cents": lcsp,
            "employee_share_cents": share, "affordable": affordable, "code": code,
        }

    RENDER_FNS = {
        "hr-aca-1095c-part3-self-funded": fn_render_p3,
        "hr-aca-13wk-break-parity-rule": fn_render_break,
        "hr-aca-30hr-parttime-creep": fn_render_hours,
        "hr-aca-affordability-3-harbors": fn_render_afford,
        "hr-aca-ichra-age-zip-afford": fn_render_ichra,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_w2c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("ow","cw","of","cf","osw","csw","ost","cst","omw","cmw","omt","cmt","xf","xs","xm")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        v = {}
        signed = {"xf", "xs", "xm"}
        for k in req:
            lo = -10**13 if k in signed else 0
            x = u.int_in(d[k], lo, 10**13)
            if x is None:
                return u.inv(tid, "bad_int")
            v[k] = x
        ow, cw, of, cf = v["ow"], v["cw"], v["of"], v["cf"]
        osw, csw, ost, cst = v["osw"], v["csw"], v["ost"], v["cst"]
        omw, cmw, omt, cmt = v["omw"], v["cmw"], v["omt"], v["cmt"]
        if u.div_he(csw * 62, 1000) != cst or u.div_he(cmw * 145, 10000) != cmt:
            return u.inv(tid, "fica_tie_mismatch")
        ff, fs, fm = cf - of, cst - ost, cmt - omt
        if v["xf"] != ff or v["xs"] != fs or v["xm"] != fm:
            return u.inv(tid, "x941x_tie_mismatch")
        pairs = ((1, ow, cw), (2, of, cf), (3, osw, csw), (4, ost, cst), (5, omw, cmw), (6, omt, cmt))
        changed = []
        for box, a, b in pairs:
            if a != b:
                changed.append({"box": box, "reported": a, "corrected": b})
        return {"task_id": tid, "status": "valid", "changed": changed,
                "fit_adjustment": ff, "ss_adjustment": fs, "medicare_adjustment": fm}

    def fn_render_w4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("gross","pretax","periods","status","step2","step3","step4a","step4b","step4c","withheld")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        for k in ("gross","pretax","step3","step4a","step4b","step4c","withheld"):
            if u.int_in(d[k], 0, 10**13) is None:
                return u.inv(tid, "bad_int")
        periods = u.int_in(d["periods"], 1, 366)
        if periods is None:
            return u.inv(tid, "bad_periods")
        status = d["status"]
        if not isinstance(status, str) or status not in ("single", "mfj", "hoh"):
            return u.inv(tid, "bad_status")
        if type(d["step2"]) is not bool:
            return u.inv(tid, "bad_bool")
        gross, pretax, step3 = d["gross"], d["pretax"], d["step3"]
        step4a, step4b, step4c = d["step4a"], d["step4b"], d["step4c"]
        if pretax > gross:
            return u.inv(tid, "pretax_exceeds_gross")
        annual = max(0, (gross - pretax) * periods + step4a - step4b)
        if status == "single":
            ded = 1460000
            br = ((0,1160000,1000),(1160000,4715000,1200),(4715000,10052500,2200),(10052500,19195000,2400),
                  (19195000,24372500,3200),(24372500,60935000,3500),(60935000,10**15,3700))
        elif status == "mfj":
            ded = 2920000
            br = ((0,2320000,1000),(2320000,9430000,1200),(9430000,20105000,2200),(20105000,38390000,2400),
                  (38390000,48745000,3200),(48745000,73120000,3500),(73120000,10**15,3700))
        else:
            ded = 2190000
            br = ((0,1655000,1000),(1655000,6310000,1200),(6310000,10050000,2200),(10050000,19195000,2400),
                  (19195000,24370000,3200),(24370000,60935000,3500),(60935000,10**15,3700))
        if d["step2"]:
            ded = u.div_he(ded, 2)
            br = tuple((u.div_he(lo, 2), hi if hi >= 10**15 else u.div_he(hi, 2), rate) for lo, hi, rate in br)
        taxable = max(0, annual - ded)
        tax = 0
        for lo, hi, rate in br:
            if taxable > lo:
                part = min(taxable, hi) - lo
                tax += u.div_he(part * rate, 10000)
        tax = max(0, tax - step3)
        expected = u.div_he(tax, periods) + step4c
        return {"task_id": tid, "status": "valid", "expected_withholding": expected,
                "match": expected == d["withheld"], "annual_tax": tax}

    def fn_render_exempt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("year","prior_exempt","renewed","as_of")
        if [k for k in req if k not in d or d[k] is None]:
            return u.need(tid, [k for k in req if k not in d or d[k] is None])
        year = u.int_in(d["year"], 2000, 2100)
        if year is None:
            return u.inv(tid, "bad_year")
        if type(d["prior_exempt"]) is not bool or type(d["renewed"]) is not bool:
            return u.inv(tid, "bad_bool")
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_date")
        flip = u.parse_date(str(year) + "-02-16")
        schedule = bool(d["prior_exempt"] and not d["renewed"])
        expired = bool(schedule and as_of >= flip)
        return {"task_id": tid, "status": "valid", "exempt_active": bool(d["renewed"] or (d["prior_exempt"] and as_of < flip)),
                "schedule_single_0": schedule, "default_effective": (str(year) + "-02-16") if schedule else None,
                "expired": expired}

    def fn_render_lockin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("max_allow","portal_allow","locked_single","portal_single","effective","as_of")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ma, pa = u.int_in(d["max_allow"], 0, 99), u.int_in(d["portal_allow"], 0, 99)
        if ma is None or pa is None:
            return u.inv(tid, "bad_allowances")
        if type(d["locked_single"]) is not bool or type(d["portal_single"]) is not bool:
            return u.inv(tid, "bad_bool")
        eff, asof = u.parse_date(d["effective"]), u.parse_date(d["as_of"])
        if eff is None or asof is None:
            return u.inv(tid, "bad_date")
        rel = None
        if "released" in d and d["released"] is not None:
            rel = u.parse_date(d["released"])
            if rel is None:
                return u.inv(tid, "bad_date")
        active = eff <= asof and (rel is None or asof < rel)
        if active:
            allow = min(pa, ma)
            single = bool(d["locked_single"] or d["portal_single"])
            override = allow != pa or single != d["portal_single"]
        else:
            allow, single, override = pa, d["portal_single"], False
        return {"task_id": tid, "status": "valid", "lockin_active": active,
                "override_applied": override, "enforced_allowances": allow, "enforced_single": single}

    def fn_render_wacares(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("wages","pay_date","wa_resident","exempt")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        wages = u.int_in(d["wages"], 0, 10**15)
        if wages is None:
            return u.inv(tid, "bad_wages")
        pay = u.parse_date(d["pay_date"])
        if pay is None:
            return u.inv(tid, "bad_date")
        if type(d["wa_resident"]) is not bool or type(d["exempt"]) is not bool:
            return u.inv(tid, "bad_bool")
        exdate = None
        if d["exempt"]:
            if "exempt_date" not in d or d["exempt_date"] is None:
                return u.need(tid, ["exempt_date"])
            exdate = u.parse_date(d["exempt_date"])
            if exdate is None:
                return u.inv(tid, "bad_date")
        elif "exempt_date" in d and d["exempt_date"] is not None:
            exdate = u.parse_date(d["exempt_date"])
            if exdate is None:
                return u.inv(tid, "bad_date")
        exempt_applied = bool(d["exempt"] and exdate is not None and exdate <= pay)
        taxable = 0 if (not d["wa_resident"] or exempt_applied) else wages
        return {"task_id": tid, "status": "valid", "tax_cents": u.div_he(taxable * 58, 10000),
                "taxable_wages": taxable, "exempt_applied": exempt_applied, "nonresident": not d["wa_resident"]}

    RENDER_FNS = {
        "hr-tax-w2c-amendment-diff": fn_render_w2c,
        "hr-tax-w4-2020-bracket-check": fn_render_w4,
        "hr-tax-w4-exempt-feb15-expire": fn_render_exempt,
        "hr-tax-w4-lockin-letter-enforce": fn_render_lockin,
        "hr-tax-wa-cares-exempt-check": fn_render_wacares,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_ny(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("first_in_min", "last_out_min", "min_wage_cents", "industry") if k not in d or d[k] is None or d[k] == "")
        if miss:
            return u.need(tid, miss)
        a = u.int_in(d["first_in_min"], 0, 2879)
        b = u.int_in(d["last_out_min"], 0, 2879)
        w = u.int_in(d["min_wage_cents"], 0, 100000)
        if a is None or b is None or w is None:
            return u.inv(tid, "bad_int")
        ind = d["industry"]
        if ind not in ("hospitality", "all_industry"):
            return u.inv(tid, "bad_industry")
        if b <= a:
            return u.inv(tid, "bad_span")
        span = b - a
        over = span > 600
        return {"task_id": tid, "status": "valid", "spread_minutes": span, "over_10h": over, "extra_hours": 1 if over else 0, "extra_pay_cents": w if over else 0, "industry": ind}

    def fn_render_nyc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "sector" not in d or d["sector"] is None or d["sector"] == "":
            return u.need(tid, ["sector"])
        sec = d["sector"]
        if sec not in ("fast_food", "retail"):
            return u.inv(tid, "bad_sector")
        rows = []
        if d.get("shifts") is not None:
            sh = d.get("shifts")
            if not isinstance(sh, list):
                return u.inv(tid, "bad_shifts")
            for r in sh:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                nd = u.int_in(r.get("notice_days"), 0, 60)
                ch = u.int_in(r.get("change_hours"), 0, 24)
                rh = u.int_in(r.get("rest_hours"), 0, 24)
                cc = r.get("is_clopening")
                if nd is None or ch is None or rh is None or type(cc) is not bool:
                    return u.inv(tid, "bad_row")
                rows.append((nd, ch, rh, cc))
        elif d.get("schedule_csv") is not None:
            ps = u.parse_csv(d.get("schedule_csv"), ("notice_days", "change_hours", "rest_hours", "is_clopening"))
            if ps is None:
                return u.inv(tid, "bad_csv")
            for r in ps:
                if not isinstance(r, list) or len(r) < 4:
                    return u.inv(tid, "bad_row")
                nd = u.csv_int(r[0], 0, 60)
                ch = u.csv_int(r[1], 0, 24)
                rh = u.csv_int(r[2], 0, 24)
                cc = u.csv_bool(r[3])
                if nd is None or ch is None or rh is None or cc is None:
                    return u.inv(tid, "bad_row")
                rows.append((nd, ch, rh, cc))
        else:
            return u.need(tid, ["schedule_csv", "shifts"])
        prem = 0
        clop = 0
        for nd, ch, rh, cc in rows:
            if nd < 14:
                if nd <= 1:
                    prem += 7500
                elif nd <= 3:
                    prem += 4500
                elif nd <= 6:
                    prem += 2000
                elif nd <= 10:
                    prem += 1500
                else:
                    prem += 1000
            if cc and rh < 11:
                prem += 10000
                clop += 1
        return {"task_id": tid, "status": "valid", "sector": sec, "row_count": len(rows), "clopening_count": clop, "total_premium_cents": prem}

    def fn_render_oncall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("callbacks_7d", "response_min", "radius_miles", "max_callbacks", "max_response_min", "max_radius_miles") if k not in d or d[k] is None or d[k] == "")
        if miss:
            return u.need(tid, miss)
        cb = u.int_in(d["callbacks_7d"], 0, 1000)
        resp = u.int_in(d["response_min"], 0, 1440)
        rad = u.int_in(d["radius_miles"], 0, 10000)
        mcb = u.int_in(d["max_callbacks"], 0, 1000)
        mresp = u.int_in(d["max_response_min"], 0, 1440)
        mrad = u.int_in(d["max_radius_miles"], 0, 10000)
        if cb is None or resp is None or rad is None or mcb is None or mresp is None or mrad is None:
            return u.inv(tid, "bad_int")
        c1 = cb >= mcb
        c2 = resp <= mresp
        c3 = rad <= mrad
        return {"task_id": tid, "status": "valid", "compensable": c1 or c2 or c3, "flag_count": int(c1) + int(c2) + int(c3)}

    def fn_render_or(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "wage_cents" not in d or d["wage_cents"] is None or d["wage_cents"] == "":
            return u.need(tid, ["wage_cents"])
        wage = u.int_in(d["wage_cents"], 0, 100000)
        if wage is None:
            return u.inv(tid, "bad_int")
        rows = []
        if d.get("shifts") is not None:
            sh = d.get("shifts")
            if not isinstance(sh, list):
                return u.inv(tid, "bad_shifts")
            for r in sh:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                nd = u.int_in(r.get("notice_days"), 0, 60)
                hrs = u.int_in(r.get("hours"), 0, 24)
                sc = r.get("standby_consent")
                rh = u.int_in(r.get("rest_hours"), 0, 24)
                if nd is None or hrs is None or rh is None or type(sc) is not bool:
                    return u.inv(tid, "bad_row")
                rows.append((nd, hrs, sc, rh))
        elif d.get("shifts_csv") is not None:
            ps = u.parse_csv(d.get("shifts_csv"), ("notice_days", "hours", "standby_consent", "rest_hours"))
            if ps is None:
                return u.inv(tid, "bad_csv")
            for r in ps:
                if not isinstance(r, list) or len(r) < 4:
                    return u.inv(tid, "bad_row")
                nd = u.csv_int(r[0], 0, 60)
                hrs = u.csv_int(r[1], 0, 24)
                sc = u.csv_bool(r[2])
                rh = u.csv_int(r[3], 0, 24)
                if nd is None or hrs is None or rh is None or sc is None:
                    return u.inv(tid, "bad_row")
                rows.append((nd, hrs, sc, rh))
        else:
            return u.need(tid, ["shifts", "shifts_csv"])
        pred_hours = 0
        rest_viol = 0
        for nd, hrs, sc, rh in rows:
            if nd < 14 and not sc:
                pred_hours += 1
            if rh < 10:
                rest_viol += 1
        pred_pay = pred_hours * wage
        rest_pay = rest_viol * u.div_he(wage * 3, 2)
        return {"task_id": tid, "status": "valid", "row_count": len(rows), "predictability_hours": pred_hours, "predictability_pay_cents": pred_pay, "rest_violation_count": rest_viol, "rest_penalty_cents": rest_pay, "total_penalty_cents": pred_pay + rest_pay}

    def fn_render_overlap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "week_start" not in d or d["week_start"] is None or d["week_start"] == "":
            return u.need(tid, ["week_start"])
        if u.parse_date(d["week_start"]) is None:
            return u.inv(tid, "bad_date")
        rows = []
        if d.get("punches") is not None:
            p = d.get("punches")
            if not isinstance(p, list):
                return u.inv(tid, "bad_punches")
            for r in p:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                emp = u.str_id(r.get("employee_id"))
                cc = u.str_id(r.get("cost_center"))
                fc = u.str_id(r.get("facility"))
                st = u.int_in(r.get("start_min"), 0, 2879)
                en = u.int_in(r.get("end_min"), 0, 2879)
                if emp is None or cc is None or fc is None or st is None or en is None or en <= st:
                    return u.inv(tid, "bad_row")
                rows.append((emp, cc, fc, st, en))
        elif d.get("punches_csv") is not None:
            ps = u.parse_csv(d.get("punches_csv"), ("employee_id", "cost_center", "facility", "start_min", "end_min"))
            if ps is None:
                return u.inv(tid, "bad_csv")
            for r in ps:
                if not isinstance(r, list) or len(r) < 5:
                    return u.inv(tid, "bad_row")
                emp = u.str_id(r[0])
                cc = u.str_id(r[1])
                fc = u.str_id(r[2])
                st = u.csv_int(r[3], 0, 2879)
                en = u.csv_int(r[4], 0, 2879)
                if emp is None or cc is None or fc is None or st is None or en is None or en <= st:
                    return u.inv(tid, "bad_row")
                rows.append((emp, cc, fc, st, en))
        else:
            return u.need(tid, ["punches", "punches_csv"])
        total = 0
        pairs = 0
        maxov = 0
        emps = set()
        for i in range(len(rows)):
            e1, c1, f1, s1, t1 = rows[i]
            for j in range(i + 1, len(rows)):
                e2, c2, f2, s2, t2 = rows[j]
                if e1 != e2:
                    continue
                if c1 == c2 and f1 == f2:
                    continue
                ov = min(t1, t2) - max(s1, s2)
                if ov > 0:
                    total += ov
                    pairs += 1
                    if ov > maxov:
                        maxov = ov
                    emps.add(e1)
        return {"task_id": tid, "status": "valid", "overlap_pairs": pairs, "overlap_minutes": total, "max_overlap_minutes": maxov, "conflict_employees": len(emps)}

    RENDER_FNS = {
        "hr-timecard-ny-spread-of-hours": fn_render_ny,
        "hr-timecard-nyc-fair-workweek": fn_render_nyc,
        "hr-timecard-oncall-engaged-wait": fn_render_oncall,
        "hr-timecard-oregon-predictive-pay": fn_render_or,
        "hr-timecard-overlapping-punches": fn_render_overlap,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
