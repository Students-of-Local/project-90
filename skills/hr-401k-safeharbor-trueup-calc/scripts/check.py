#!/usr/bin/env python3
"""Clean-room independent verifier for hr-401k-safeharbor-trueup-calc."""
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
    def fn_check_safeharbor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        csv_ok = "paychecks_csv" in d and d.get("paychecks_csv") is not None
        json_ok = "paychecks" in d and d.get("paychecks") is not None
        need = []
        if "ytd_match_cents" not in d or d.get("ytd_match_cents") is None:
            need.append("ytd_match_cents")
        if not csv_ok and not json_ok:
            need.append("paychecks_csv")
        if need:
            return u.need(tid, need)
        ytd = u.int_in(d.get("ytd_match_cents"), 0, 10 ** 12)
        if ytd is None:
            return u.inv(tid, "E_VAL")
        total = 0
        total_def = 0
        if csv_ok:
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
                total = total + c
                total_def = total_def + dr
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
                total = total + c
                total_def = total_def + dr
        cap = 34500000
        capped = total if total <= cap else cap
        first_cap = u.div_he(capped * 3, 100)
        second_cap = u.div_he(capped * 2, 100)
        m1 = min(total_def, first_cap)
        m2 = u.div_he(min(max(0, total_def - first_cap), second_cap), 2)
        full = m1 + m2
        return {
            "task_id": tid,
            "status": "valid",
            "eligible_comp_cents": capped,
            "full_match_cents": full,
            "ytd_match_cents": ytd,
            "true_up_cents": max(0, full - ytd),
        }

    def fn_check_secure2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        keys = ("fica_wages_cents", "age", "catchup_cents")
        missing = []
        for k in keys:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        wages = u.int_in(d.get("fica_wages_cents"), 0, 10 ** 12)
        if wages is None:
            return u.inv(tid, "E_VAL")
        age = u.int_in(d.get("age"), 0, 120)
        if age is None:
            return u.inv(tid, "E_VAL")
        catch = u.int_in(d.get("catchup_cents"), 0, 2 * 10 ** 6)
        if catch is None:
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

    def fn_check_vesting(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        csv_ok = "hours_csv" in d and d.get("hours_csv") is not None
        json_ok = "hours" in d and d.get("hours") is not None
        need = []
        if "schedule" not in d or d.get("schedule") is None:
            need.append("schedule")
        if "match_cents" not in d or d.get("match_cents") is None:
            need.append("match_cents")
        if not csv_ok and not json_ok:
            need.append("hours_csv")
        if need:
            return u.need(tid, need)
        sched = u.str_id(d.get("schedule"))
        if sched not in ("cliff", "graded"):
            return u.inv(tid, "E_VAL")
        match = u.int_in(d.get("match_cents"), 0, 10 ** 12)
        if match is None:
            return u.inv(tid, "E_VAL")
        hours = []
        if csv_ok:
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
        yrs = sum(1 for h in hours if h >= 1000)
        if sched == "cliff":
            pct = 100 if yrs >= 3 else 0
        else:
            if yrs < 2:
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

    def fn_check_aca_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        missing = []
        for k in ("month", "line14", "line16"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        month = u.int_in(d.get("month"), 1, 12)
        if month is None:
            return u.inv(tid, "E_VAL")
        l14 = u.str_id(d.get("line14"), 8)
        if l14 is None:
            return u.inv(tid, "E_VAL")
        l16 = u.str_id(d.get("line16"), 8)
        if l16 is None:
            return u.inv(tid, "E_VAL")
        valid14 = {"1A", "1B", "1C", "1D", "1E", "1F", "1G", "1H", "1L", "1M", "1N", "1O", "1P", "1Q", "1R", "1S", "1T", "1U"}
        valid16 = {"2A", "2B", "2C", "2D", "2E", "2F", "2G", "2H", "2I"}
        if l14 not in valid14 or l16 not in valid16:
            return u.inv(tid, "E_VAL")
        if l14 == "1H" and l16 in ("2C", "2F", "2G", "2H"):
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

    def fn_check_line15(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        keys = ("premium_cents", "health_flex_credit_cents", "nonhealth_flex_credit_cents", "optout_cents")
        missing = []
        for k in keys:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        prem = u.int_in(d.get("premium_cents"), 0, 10 ** 12)
        if prem is None:
            return u.inv(tid, "E_VAL")
        hflex = u.int_in(d.get("health_flex_credit_cents"), 0, 10 ** 12)
        if hflex is None:
            return u.inv(tid, "E_VAL")
        nflex = u.int_in(d.get("nonhealth_flex_credit_cents"), 0, 10 ** 12)
        if nflex is None:
            return u.inv(tid, "E_VAL")
        opt = u.int_in(d.get("optout_cents"), 0, 10 ** 12)
        if opt is None:
            return u.inv(tid, "E_VAL")
        return {
            "task_id": tid,
            "status": "valid",
            "line15_cents": max(0, prem - hflex + opt),
            "excluded_nonhealth_flex_cents": nflex,
            "optout_addback_cents": opt,
        }

    CHECK_FNS = {
        "hr-401k-safeharbor-trueup-calc": fn_check_safeharbor,
        "hr-401k-secure2-high-earner-roth": fn_check_secure2,
        "hr-401k-vesting-cliff-graded": fn_check_vesting,
        "hr-aca-1095c-line14-16-matrix": fn_check_aca_matrix,
        "hr-aca-1095c-line15-flex-credit": fn_check_line15,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_p3(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        m = d.get("months")
        if not (type(m) is str and len(m) == 12 and set(m) <= {"0", "1"}):
            return u.inv(tid, "bad_months")
        s, b = d.get("ssn"), d.get("dob")
        if s is None and b is None:
            return u.need(tid, ["dob", "ssn"])
        good = False
        if type(s) is str and len(s) == 9 and all("0" <= ch <= "9" for ch in s):
            if s[0:3] != "000" and s[0:3] != "666" and s[0] != "9" and s[3:5] != "00" and s[5:9] != "0000":
                good = True
        kind = "ssn"
        if not good:
            pd = u.parse_date(b) if type(b) is str else None
            if pd is None:
                return u.inv(tid, "bad_tax_id")
            kind = "dob"
        total = 0
        for ch in m:
            if ch == "1":
                total += 1
        return {"task_id": tid, "status": "valid", "id_type": kind, "covered_months": total, "part3_ready": True}

    def fn_check_break(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if ("events" in d) and ("events_csv" in d):
            return u.inv(tid, "bad_shape")
        recs = []
        if "events_csv" in d:
            raw = d.get("events_csv")
            tab = u.parse_csv(raw, ("emp", "prior", "brk", "edu"), 50)
            if tab is None:
                return u.inv(tid, "bad_csv")
            for cells in tab:
                e = u.str_id(cells[0])
                p = u.csv_int(cells[1], 0, 10000)
                b = u.csv_int(cells[2], 0, 10000)
                g = u.csv_bool(cells[3])
                if e is None or p is None or b is None or g is None:
                    return u.inv(tid, "bad_csv")
                recs.append((e, p, b, g))
        elif "events" in d:
            lst = d.get("events")
            if type(lst) is not list or len(lst) == 0 or len(lst) > 50:
                return u.inv(tid, "bad_csv")
            for row in lst:
                if type(row) is not dict:
                    return u.inv(tid, "bad_csv")
                e = u.str_id(row.get("emp"))
                p = u.int_in(row.get("prior"), 0, 10000)
                b = u.int_in(row.get("brk"), 0, 10000)
                g = row.get("edu")
                if type(g) is not bool or e is None or p is None or b is None:
                    return u.inv(tid, "bad_csv")
                recs.append((e, p, b, g))
        else:
            return u.need(tid, ["events"])
        if len(recs) == 0:
            return u.inv(tid, "bad_csv")
        res = []
        for e, p, b, g in recs:
            limit = 26 if g else 13
            is_cont = (b < limit) and not (b >= 4 and b > p)
            res.append({"emp": e, "continuing": is_cont, "threshold": limit})
        return {"task_id": tid, "status": "valid", "results": res}

    def fn_check_hours(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if ("weeks" in d) and ("weeks_csv" in d):
            return u.inv(tid, "bad_shape")
        items = []
        if "weeks_csv" in d:
            tab = u.parse_csv(d.get("weeks_csv"), ("emp", "h"), 50)
            if tab is None:
                return u.inv(tid, "bad_csv")
            for c in tab:
                e = u.str_id(c[0])
                h = u.csv_int(c[1], 0, 1680)
                if e is None or h is None:
                    return u.inv(tid, "bad_csv")
                items.append((e, h))
        elif "weeks" in d:
            lst = d.get("weeks")
            if type(lst) is not list or len(lst) == 0 or len(lst) > 50:
                return u.inv(tid, "bad_csv")
            for row in lst:
                if type(row) is not dict:
                    return u.inv(tid, "bad_csv")
                e = u.str_id(row.get("emp"))
                h = u.int_in(row.get("h"), 0, 1680)
                if e is None or h is None:
                    return u.inv(tid, "bad_csv")
                items.append((e, h))
        else:
            return u.need(tid, ["weeks"])
        if len(items) == 0:
            return u.inv(tid, "bad_csv")
        acc = {}
        for e, h in items:
            if e not in acc:
                acc[e] = [0, 0]
            acc[e][0] += h
            acc[e][1] += 1
        out = []
        for e in sorted(acc):
            total, n = acc[e]
            avg = u.div_he(total, n)
            band = "over_30h" if avg >= 300 else ("creep_alert" if avg >= 280 else "ok")
            out.append({"emp": e, "avg_tenths": avg, "band": band})
        return {"task_id": tid, "status": "valid", "results": out}

    def fn_check_afford(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        vals = []
        for k in ("cost_cents", "fpl_monthly_cents", "rate_pay_monthly_cents", "w2_box1_annual_cents"):
            v = u.int_in(d.get(k), 0, 10 ** 12)
            if v is None:
                return u.inv(tid, "bad_amounts")
            vals.append(v)
        cost, fpl, rate, w2 = vals
        pct = 902
        raw_pct = d.get("pct_bps")
        if raw_pct is not None:
            pv = u.int_in(raw_pct, 1, 10000)
            if pv is None:
                return u.inv(tid, "bad_amounts")
            pct = pv
        fpl_lim = u.div_he(fpl * pct, 10000)
        rate_lim = u.div_he(rate * pct, 10000)
        w2_lim = u.div_he(u.div_he(w2 * pct, 10000), 12)
        limits = [
            ("2F", w2_lim),
            ("2G", fpl_lim),
            ("2H", rate_lim),
        ]
        best_code, best_lim = limits[0][0], limits[0][1]
        for code, lim in limits[1:]:
            if lim > best_lim:
                best_code, best_lim = code, lim
        return {
            "task_id": tid, "status": "valid", "fpl_limit_cents": fpl_lim,
            "rate_limit_cents": rate_lim, "w2_limit_cents": w2_lim,
            "best_code": best_code, "affordable": cost <= best_lim,
        }

    def fn_check_ichra(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        age = u.int_in(d.get("age"), 18, 64)
        if age is None:
            return u.inv(tid, "bad_age")
        zp = d.get("zip")
        if not (type(zp) is str and len(zp) == 5 and all(ch in "0123456789" for ch in zp)):
            return u.inv(tid, "bad_zip")
        allow = u.int_in(d.get("allowance_cents"), 0, 10 ** 9)
        inc = u.int_in(d.get("income_monthly_cents"), 0, 10 ** 12)
        if allow is None or inc is None:
            return u.inv(tid, "bad_amounts")
        pct = 902
        raw_pct = d.get("pct_bps")
        if raw_pct is not None:
            pv = u.int_in(raw_pct, 1, 10000)
            if pv is None:
                return u.inv(tid, "bad_amounts")
            pct = pv
        table = [41000, 42500, 44000, 45500, 47000, 48500, 50000, 51500, 53000, 54500]
        fac = 950 if age < 20 else 1000 + max(0, age - 20) * 35
        base = table[int(zp[0:2]) % 10]
        lcsp = u.div_he(base * fac, 1000)
        share = max(0, lcsp - allow)
        lim = u.div_he(inc * pct, 10000)
        aff = share <= lim
        cd = "1L" if aff else "1R"
        return {
            "task_id": tid, "status": "valid", "lcsp_cents": lcsp,
            "employee_share_cents": share, "affordable": aff, "code": cd,
        }

    CHECK_FNS = {
        "hr-aca-1095c-part3-self-funded": fn_check_p3,
        "hr-aca-13wk-break-parity-rule": fn_check_break,
        "hr-aca-30hr-parttime-creep": fn_check_hours,
        "hr-aca-affordability-3-harbors": fn_check_afford,
        "hr-aca-ichra-age-zip-afford": fn_check_ichra,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_w2c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        need_keys = ("ow","cw","of","cf","osw","csw","ost","cst","omw","cmw","omt","cmt","xf","xs","xm")
        missing = sorted([k for k in need_keys if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        n = {}
        for k in need_keys:
            lo = -10000000000000 if k in ("xf", "xs", "xm") else 0
            val = u.int_in(d[k], lo, 10000000000000)
            if val is None:
                return u.inv(tid, "bad_int")
            n[k] = val
        if u.div_he(n["csw"] * 62, 1000) != n["cst"] or u.div_he(n["cmw"] * 145, 10000) != n["cmt"]:
            return u.inv(tid, "fica_tie_mismatch")
        d_fit = n["cf"] - n["of"]
        d_ss = n["cst"] - n["ost"]
        d_med = n["cmt"] - n["omt"]
        if n["xf"] != d_fit or n["xs"] != d_ss or n["xm"] != d_med:
            return u.inv(tid, "x941x_tie_mismatch")
        rows = []
        for box, p, c in ((1, "ow", "cw"), (2, "of", "cf"), (3, "osw", "csw"),
                          (4, "ost", "cst"), (5, "omw", "cmw"), (6, "omt", "cmt")):
            if n[p] != n[c]:
                rows.append({"box": box, "reported": n[p], "corrected": n[c]})
        return {"task_id": tid, "status": "valid", "changed": rows,
                "fit_adjustment": d_fit, "ss_adjustment": d_ss, "medicare_adjustment": d_med}

    def fn_check_w4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("gross","pretax","periods","status","step2","step3","step4a","step4b","step4c","withheld")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ints = {}
        for k in ("gross","pretax","step3","step4a","step4b","step4c","withheld"):
            x = u.int_in(d[k], 0, 10**13)
            if x is None:
                return u.inv(tid, "bad_int")
            ints[k] = x
        per = u.int_in(d["periods"], 1, 366)
        if per is None:
            return u.inv(tid, "bad_periods")
        st = d["status"]
        if not isinstance(st, str) or st not in ("single", "mfj", "hoh"):
            return u.inv(tid, "bad_status")
        if type(d["step2"]) is not bool:
            return u.inv(tid, "bad_bool")
        if ints["pretax"] > ints["gross"]:
            return u.inv(tid, "pretax_exceeds_gross")
        annual = max(0, (ints["gross"] - ints["pretax"]) * per + ints["step4a"] - ints["step4b"])
        if st == "single":
            ded, br = 1460000, ((0,1160000,1000),(1160000,4715000,1200),(4715000,10052500,2200),
                (10052500,19195000,2400),(19195000,24372500,3200),(24372500,60935000,3500),(60935000,10**15,3700))
        elif st == "mfj":
            ded, br = 2920000, ((0,2320000,1000),(2320000,9430000,1200),(9430000,20105000,2200),
                (20105000,38390000,2400),(38390000,48745000,3200),(48745000,73120000,3500),(73120000,10**15,3700))
        else:
            ded, br = 2190000, ((0,1655000,1000),(1655000,6310000,1200),(6310000,10050000,2200),
                (10050000,19195000,2400),(19195000,24370000,3200),(24370000,60935000,3500),(60935000,10**15,3700))
        if d["step2"]:
            ded = u.div_he(ded, 2)
            br = tuple((u.div_he(lo, 2), hi if hi >= 10**15 else u.div_he(hi, 2), rate) for lo, hi, rate in br)
        taxable = max(0, annual - ded)
        tax = 0
        for lo, hi, rate in br:
            if taxable > lo:
                tax += u.div_he((min(taxable, hi) - lo) * rate, 10000)
        tax = max(0, tax - ints["step3"])
        exp = u.div_he(tax, per) + ints["step4c"]
        return {"task_id": tid, "status": "valid", "expected_withholding": exp,
                "match": exp == ints["withheld"], "annual_tax": tax}

    def fn_check_exempt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("year","prior_exempt","renewed","as_of")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        yr = u.int_in(d["year"], 2000, 2100)
        if yr is None:
            return u.inv(tid, "bad_year")
        if type(d["prior_exempt"]) is not bool or type(d["renewed"]) is not bool:
            return u.inv(tid, "bad_bool")
        day = u.parse_date(d["as_of"])
        if day is None:
            return u.inv(tid, "bad_date")
        flip = u.parse_date(f"{yr}-02-16")
        sched = d["prior_exempt"] and not d["renewed"]
        return {"task_id": tid, "status": "valid", "exempt_active": bool(d["renewed"] or (d["prior_exempt"] and day < flip)),
                "schedule_single_0": sched, "default_effective": (f"{yr}-02-16") if sched else None,
                "expired": bool(sched and day >= flip)}

    def fn_check_lockin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("max_allow","portal_allow","locked_single","portal_single","effective","as_of")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        maxa = u.int_in(d["max_allow"], 0, 99)
        porta = u.int_in(d["portal_allow"], 0, 99)
        if maxa is None or porta is None:
            return u.inv(tid, "bad_allowances")
        if type(d["locked_single"]) is not bool or type(d["portal_single"]) is not bool:
            return u.inv(tid, "bad_bool")
        eff = u.parse_date(d["effective"])
        asof = u.parse_date(d["as_of"])
        if eff is None or asof is None:
            return u.inv(tid, "bad_date")
        rel = None
        if "released" in d and d["released"] is not None:
            rel = u.parse_date(d["released"])
            if rel is None:
                return u.inv(tid, "bad_date")
        active = eff <= asof and (rel is None or asof < rel)
        if active:
            allow = porta if porta <= maxa else maxa
            single = True if (d["locked_single"] or d["portal_single"]) else False
            override = (allow != porta) or (single != d["portal_single"])
        else:
            allow = porta
            single = d["portal_single"]
            override = False
        return {"task_id": tid, "status": "valid", "lockin_active": active,
                "override_applied": override, "enforced_allowances": allow, "enforced_single": single}

    def fn_check_wacares(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("wages","pay_date","wa_resident","exempt")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        w = u.int_in(d["wages"], 0, 10**15)
        if w is None:
            return u.inv(tid, "bad_wages")
        pd = u.parse_date(d["pay_date"])
        if pd is None:
            return u.inv(tid, "bad_date")
        if type(d["wa_resident"]) is not bool or type(d["exempt"]) is not bool:
            return u.inv(tid, "bad_bool")
        ed = None
        if d["exempt"]:
            if "exempt_date" not in d or d["exempt_date"] is None:
                return u.need(tid, ["exempt_date"])
            ed = u.parse_date(d["exempt_date"])
            if ed is None:
                return u.inv(tid, "bad_date")
        elif "exempt_date" in d and d["exempt_date"] is not None:
            ed = u.parse_date(d["exempt_date"])
            if ed is None:
                return u.inv(tid, "bad_date")
        applied = d["exempt"] and ed is not None and ed <= pd
        base = 0 if (not d["wa_resident"] or applied) else w
        return {"task_id": tid, "status": "valid", "tax_cents": u.div_he(base * 58, 10000),
                "taxable_wages": base, "exempt_applied": bool(applied), "nonresident": bool(not d["wa_resident"])}

    CHECK_FNS = {
        "hr-tax-w2c-amendment-diff": fn_check_w2c,
        "hr-tax-w4-2020-bracket-check": fn_check_w4,
        "hr-tax-w4-exempt-feb15-expire": fn_check_exempt,
        "hr-tax-w4-lockin-letter-enforce": fn_check_lockin,
        "hr-tax-wa-cares-exempt-check": fn_check_wacares,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_ny(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("first_in_min", "last_out_min", "min_wage_cents", "industry")
        missing = sorted(k for k in keys if k not in d or d[k] is None or d[k] == "")
        if missing:
            return u.need(tid, missing)
        first = u.int_in(d["first_in_min"], 0, 2879)
        last = u.int_in(d["last_out_min"], 0, 2879)
        wage = u.int_in(d["min_wage_cents"], 0, 100000)
        if first is None or last is None or wage is None:
            return u.inv(tid, "bad_int")
        industry = d["industry"]
        if industry not in ("hospitality", "all_industry"):
            return u.inv(tid, "bad_industry")
        if last <= first:
            return u.inv(tid, "bad_span")
        minutes = last - first
        flag = minutes > 600
        return {"task_id": tid, "status": "valid", "spread_minutes": minutes, "over_10h": flag, "extra_hours": 1 if flag else 0, "extra_pay_cents": wage if flag else 0, "industry": industry}

    def fn_check_nyc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        sector = d.get("sector")
        if "sector" not in d or sector is None or sector == "":
            return u.need(tid, ["sector"])
        if sector not in ("fast_food", "retail"):
            return u.inv(tid, "bad_sector")
        parsed = []
        if "shifts" in d and d.get("shifts") is not None:
            arr = d.get("shifts")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_shifts")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                a = u.int_in(item.get("notice_days"), 0, 60)
                b = u.int_in(item.get("change_hours"), 0, 24)
                c = u.int_in(item.get("rest_hours"), 0, 24)
                f = item.get("is_clopening")
                if a is None or b is None or c is None or type(f) is not bool:
                    return u.inv(tid, "bad_row")
                parsed.append((a, b, c, f))
        elif "schedule_csv" in d and d.get("schedule_csv") is not None:
            grid = u.parse_csv(d.get("schedule_csv"), ("notice_days", "change_hours", "rest_hours", "is_clopening"))
            if grid is None:
                return u.inv(tid, "bad_csv")
            for line in grid:
                if not isinstance(line, list) or len(line) < 4:
                    return u.inv(tid, "bad_row")
                a = u.csv_int(line[0], 0, 60)
                b = u.csv_int(line[1], 0, 24)
                c = u.csv_int(line[2], 0, 24)
                f = u.csv_bool(line[3])
                if a is None or b is None or c is None or f is None:
                    return u.inv(tid, "bad_row")
                parsed.append((a, b, c, f))
        else:
            return u.need(tid, ["schedule_csv", "shifts"])
        total = 0
        clopen = 0
        for notice, _change, rest, is_clop in parsed:
            if notice <= 1:
                tier = 7500 if notice < 14 else 0
            elif notice <= 3:
                tier = 4500
            elif notice <= 6:
                tier = 2000
            elif notice <= 10:
                tier = 1500
            elif notice < 14:
                tier = 1000
            else:
                tier = 0
            total += tier
            if is_clop and rest < 11:
                total += 10000
                clopen += 1
        return {"task_id": tid, "status": "valid", "sector": sector, "row_count": len(parsed), "clopening_count": clopen, "total_premium_cents": total}

    def fn_check_oncall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("callbacks_7d", "response_min", "radius_miles", "max_callbacks", "max_response_min", "max_radius_miles")
        missing = sorted(k for k in fields if k not in d or d[k] is None or d[k] == "")
        if missing:
            return u.need(tid, missing)
        vals = []
        limits = ((0, 1000), (0, 1440), (0, 10000), (0, 1000), (0, 1440), (0, 10000))
        for k, (lo, hi) in zip(fields, limits):
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, "bad_int")
            vals.append(v)
        cb, resp, rad, mcb, mresp, mrad = vals
        flags = (cb >= mcb, resp <= mresp, rad <= mrad)
        return {"task_id": tid, "status": "valid", "compensable": any(flags), "flag_count": sum(1 for f in flags if f)}

    def fn_check_or(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "wage_cents" not in d or d["wage_cents"] is None or d["wage_cents"] == "":
            return u.need(tid, ["wage_cents"])
        wage = u.int_in(d["wage_cents"], 0, 100000)
        if wage is None:
            return u.inv(tid, "bad_int")
        records = []
        if "shifts" in d and d.get("shifts") is not None:
            arr = d.get("shifts")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_shifts")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                nd = u.int_in(item.get("notice_days"), 0, 60)
                hrs = u.int_in(item.get("hours"), 0, 24)
                sc = item.get("standby_consent")
                rh = u.int_in(item.get("rest_hours"), 0, 24)
                if nd is None or hrs is None or rh is None or type(sc) is not bool:
                    return u.inv(tid, "bad_row")
                records.append((nd, hrs, sc, rh))
        elif "shifts_csv" in d and d.get("shifts_csv") is not None:
            grid = u.parse_csv(d.get("shifts_csv"), ("notice_days", "hours", "standby_consent", "rest_hours"))
            if grid is None:
                return u.inv(tid, "bad_csv")
            for line in grid:
                if not isinstance(line, list) or len(line) < 4:
                    return u.inv(tid, "bad_row")
                nd = u.csv_int(line[0], 0, 60)
                hrs = u.csv_int(line[1], 0, 24)
                sc = u.csv_bool(line[2])
                rh = u.csv_int(line[3], 0, 24)
                if nd is None or hrs is None or rh is None or sc is None:
                    return u.inv(tid, "bad_row")
                records.append((nd, hrs, sc, rh))
        else:
            return u.need(tid, ["shifts", "shifts_csv"])
        pred = 0
        rest_bad = 0
        for notice, _hours, consent, rest in records:
            if notice < 14 and consent is False:
                pred += 1
            if rest < 10:
                rest_bad += 1
        pp = pred * wage
        rp = rest_bad * u.div_he(wage * 3, 2)
        return {"task_id": tid, "status": "valid", "row_count": len(records), "predictability_hours": pred, "predictability_pay_cents": pp, "rest_violation_count": rest_bad, "rest_penalty_cents": rp, "total_penalty_cents": pp + rp}

    def fn_check_overlap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "week_start" not in d or d["week_start"] is None or d["week_start"] == "":
            return u.need(tid, ["week_start"])
        if u.parse_date(d["week_start"]) is None:
            return u.inv(tid, "bad_date")
        records = []
        if "punches" in d and d.get("punches") is not None:
            arr = d.get("punches")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_punches")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                emp = u.str_id(item.get("employee_id"))
                cc = u.str_id(item.get("cost_center"))
                fc = u.str_id(item.get("facility"))
                st = u.int_in(item.get("start_min"), 0, 2879)
                en = u.int_in(item.get("end_min"), 0, 2879)
                if emp is None or cc is None or fc is None or st is None or en is None or en <= st:
                    return u.inv(tid, "bad_row")
                records.append((emp, cc, fc, st, en))
        elif "punches_csv" in d and d.get("punches_csv") is not None:
            grid = u.parse_csv(d.get("punches_csv"), ("employee_id", "cost_center", "facility", "start_min", "end_min"))
            if grid is None:
                return u.inv(tid, "bad_csv")
            for line in grid:
                if not isinstance(line, list) or len(line) < 5:
                    return u.inv(tid, "bad_row")
                emp = u.str_id(line[0])
                cc = u.str_id(line[1])
                fc = u.str_id(line[2])
                st = u.csv_int(line[3], 0, 2879)
                en = u.csv_int(line[4], 0, 2879)
                if emp is None or cc is None or fc is None or st is None or en is None or en <= st:
                    return u.inv(tid, "bad_row")
                records.append((emp, cc, fc, st, en))
        else:
            return u.need(tid, ["punches", "punches_csv"])
        overlap_sum = 0
        pair_count = 0
        peak = 0
        bad_emps = set()
        n = len(records)
        for a in range(n):
            ea, ca, fa, sa, ta = records[a]
            for b in range(a + 1, n):
                eb, cb, fb, sb, tb = records[b]
                if ea != eb or (ca == cb and fa == fb):
                    continue
                shared = (ta if ta < tb else tb) - (sa if sa > sb else sb)
                if shared > 0:
                    overlap_sum += shared
                    pair_count += 1
                    if shared > peak:
                        peak = shared
                    bad_emps.add(ea)
        return {"task_id": tid, "status": "valid", "overlap_pairs": pair_count, "overlap_minutes": overlap_sum, "max_overlap_minutes": peak, "conflict_employees": len(bad_emps)}

    CHECK_FNS = {
        "hr-timecard-ny-spread-of-hours": fn_check_ny,
        "hr-timecard-nyc-fair-workweek": fn_check_nyc,
        "hr-timecard-oncall-engaged-wait": fn_check_oncall,
        "hr-timecard-oregon-predictive-pay": fn_check_or,
        "hr-timecard-overlapping-punches": fn_check_overlap,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
