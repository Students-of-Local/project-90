#!/usr/bin/env python3
"""Deterministic renderer for hr-garnish-state-stricter-caps."""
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
  "hr-garnish-state-stricter-caps": "hr-garnish-state-stricter-caps",
  "hr-garnish-student-loan-awg": "hr-garnish-student-loan-awg",
  "hr-global-au-super-guarantee-qa": "hr-global-au-super-guarantee-qa",
  "hr-global-ca-roe-insurable-hrs": "hr-global-ca-roe-insurable-hrs",
  "hr-global-ca-stat-holiday-pay": "hr-global-ca-stat-holiday-pay",
  "hr-global-de-kurzarbeit-eltern": "hr-global-de-kurzarbeit-eltern",
  "hr-global-eu-blue-card-salary": "hr-global-eu-blue-card-salary",
  "hr-global-eu-gdpr-dsar-hr-redact": "hr-global-eu-gdpr-dsar-hr-redact",
  "hr-global-fr-rtt-cp-leave-bank": "hr-global-fr-rtt-cp-leave-bank",
  "hr-global-gdpr-candidate-purge": "hr-global-gdpr-candidate-purge",
  "hr-hsa-medicare-6mo-lookback": "hr-hsa-medicare-6mo-lookback",
  "hr-hsa-pro-rata-last-month-qa": "hr-hsa-pro-rata-last-month-qa",
  "hr-i9-doc-list-combination-qa": "hr-i9-doc-list-combination-qa",
  "hr-i9-ead-540d-auto-extend": "hr-i9-ead-540d-auto-extend",
  "hr-i9-remote-alt-proc-qa": "hr-i9-remote-alt-proc-qa",
  "hr-jd-degree-inflation-check": "hr-jd-degree-inflation-check",
  "hr-jd-eeo-self-id-voluntary": "hr-jd-eeo-self-id-voluntary",
  "hr-jd-eu-pay-directive-lint": "hr-jd-eu-pay-directive-lint",
  "hr-jd-exp-years-contradiction": "hr-jd-exp-years-contradiction",
  "hr-jd-fair-chance-ban-box": "hr-jd-fair-chance-ban-box"
}
REQ_FIELDS = {
  "hr-garnish-state-stricter-caps": [
    "state_csv"
  ],
  "hr-garnish-student-loan-awg": [
    "disposable_cents",
    "requested_cents",
    "months_since_loss"
  ],
  "hr-global-au-super-guarantee-qa": [
    "super_csv"
  ],
  "hr-global-ca-roe-insurable-hrs": [
    "hours_per_week",
    "weeks",
    "weekly_earnings_cents",
    "vacation_pay_cents",
    "severance_pay_cents",
    "reason_code"
  ],
  "hr-global-ca-stat-holiday-pay": [
    "holiday_csv"
  ],
  "hr-global-de-kurzarbeit-eltern": [
    "employee_id",
    "diagnosis_id",
    "sick_start",
    "as_of",
    "elternzeit_start",
    "elternzeit_end"
  ],
  "hr-global-eu-blue-card-salary": [
    "offers"
  ],
  "hr-global-eu-gdpr-dsar-hr-redact": [
    "request_id",
    "request_date",
    "export_date",
    "record_types",
    "third_party_pii"
  ],
  "hr-global-fr-rtt-cp-leave-bank": [
    "employee_id",
    "year",
    "months_worked",
    "forfait_jours",
    "days_worked",
    "cp_taken_halfdays"
  ],
  "hr-global-gdpr-candidate-purge": [
    "candidates"
  ],
  "hr-hsa-medicare-6mo-lookback": [
    "employee_id",
    "plan_year",
    "birth_date",
    "medicare_effective_date",
    "annual_hsa_limit",
    "ytd_contributions"
  ],
  "hr-hsa-pro-rata-last-month-qa": [
    "employee_id",
    "plan_year",
    "birth_date",
    "enrolled_months",
    "ee_contributions",
    "er_contributions",
    "dec1_enrolled",
    "annual_base_limit"
  ],
  "hr-i9-doc-list-combination-qa": [
    "employee_id",
    "hire_date",
    "doc1_type",
    "doc1_expiry",
    "doc1_authority",
    "doc2_type",
    "doc2_expiry",
    "doc2_authority"
  ],
  "hr-i9-ead-540d-auto-extend": [
    "employee_id",
    "category_code",
    "ead_expiry_date",
    "receipt_date"
  ],
  "hr-i9-remote-alt-proc-qa": [
    "employee_id",
    "everify_enrolled",
    "inspection_date",
    "as_of_date",
    "alt_proc_checkbox",
    "front_copy_retained",
    "back_copy_retained"
  ],
  "hr-jd-degree-inflation-check": [
    "audit_id"
  ],
  "hr-jd-eeo-self-id-voluntary": [
    "form_id",
    "prompts"
  ],
  "hr-jd-eu-pay-directive-lint": [
    "posting_id",
    "title",
    "pay_min",
    "pay_max",
    "salary_history"
  ],
  "hr-jd-exp-years-contradiction": [
    "posting_id",
    "level",
    "min_years",
    "tech",
    "release_year",
    "year"
  ],
  "hr-jd-fair-chance-ban-box": [
    "posting_id",
    "jurisdiction",
    "pre_offer_q",
    "clean_record",
    "fair_notice"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-garnish-state-stricter-caps": [
    "rows",
    "state_csv"
  ],
  "hr-garnish-student-loan-awg": [
    "disposable_cents",
    "months_since_loss",
    "requested_cents"
  ],
  "hr-global-au-super-guarantee-qa": [
    "rows",
    "super_csv"
  ],
  "hr-global-ca-roe-insurable-hrs": [
    "hours_per_week",
    "reason_code",
    "severance_pay_cents",
    "vacation_pay_cents",
    "weekly_earnings_cents",
    "weeks"
  ],
  "hr-global-ca-stat-holiday-pay": [
    "holiday_csv",
    "rows"
  ],
  "hr-global-de-kurzarbeit-eltern": [
    "as_of",
    "diagnosis_id",
    "elternzeit_end",
    "elternzeit_start",
    "employee_id",
    "sick_start"
  ],
  "hr-global-eu-blue-card-salary": [
    "offers",
    "offers_csv"
  ],
  "hr-global-eu-gdpr-dsar-hr-redact": [
    "export_date",
    "record_types",
    "request_date",
    "request_id",
    "third_party_pii"
  ],
  "hr-global-fr-rtt-cp-leave-bank": [
    "cp_taken_halfdays",
    "days_worked",
    "employee_id",
    "forfait_jours",
    "months_worked",
    "year"
  ],
  "hr-global-gdpr-candidate-purge": [
    "candidates",
    "candidates_csv"
  ],
  "hr-hsa-medicare-6mo-lookback": [
    "annual_hsa_limit",
    "birth_date",
    "employee_id",
    "medicare_effective_date",
    "plan_year",
    "ytd_contributions"
  ],
  "hr-hsa-pro-rata-last-month-qa": [
    "annual_base_limit",
    "birth_date",
    "dec1_enrolled",
    "ee_contributions",
    "employee_id",
    "enrolled_months",
    "er_contributions",
    "plan_year"
  ],
  "hr-i9-doc-list-combination-qa": [
    "doc1_authority",
    "doc1_expiry",
    "doc1_type",
    "doc2_authority",
    "doc2_expiry",
    "doc2_type",
    "employee_id",
    "hire_date"
  ],
  "hr-i9-ead-540d-auto-extend": [
    "category_code",
    "ead_expiry_date",
    "employee_id",
    "receipt_date"
  ],
  "hr-i9-remote-alt-proc-qa": [
    "alt_proc_checkbox",
    "as_of_date",
    "back_copy_retained",
    "employee_id",
    "everify_enrolled",
    "front_copy_retained",
    "inspection_date"
  ],
  "hr-jd-degree-inflation-check": [
    "audit_id",
    "reqs",
    "reqs_csv"
  ],
  "hr-jd-eeo-self-id-voluntary": [
    "form_id",
    "prompts"
  ],
  "hr-jd-eu-pay-directive-lint": [
    "pay_max",
    "pay_min",
    "posting_id",
    "salary_history",
    "title"
  ],
  "hr-jd-exp-years-contradiction": [
    "level",
    "min_years",
    "posting_id",
    "release_year",
    "tech",
    "year"
  ],
  "hr-jd-fair-chance-ban-box": [
    "clean_record",
    "fair_notice",
    "jurisdiction",
    "posting_id",
    "pre_offer_q"
  ]
}.items()}
CSV_MODES = {
  "hr-garnish-state-stricter-caps": [
    "rows",
    "state_csv"
  ],
  "hr-global-au-super-guarantee-qa": [
    "rows",
    "super_csv"
  ],
  "hr-global-ca-stat-holiday-pay": [
    "rows",
    "holiday_csv"
  ],
  "hr-global-eu-blue-card-salary": [
    "offers",
    "offers_csv"
  ],
  "hr-global-gdpr-candidate-purge": [
    "candidates",
    "candidates_csv"
  ],
  "hr-jd-degree-inflation-check": [
    "reqs",
    "reqs_csv"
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
    def fn_render_garnish_state(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        header = ("state", "gross_cents", "disp_cents", "is_consumer", "requested_cents")
        raw = d.get("state_csv")
        jrows = d.get("rows")
        if raw is None and jrows is None:
            return u.need(tid, ["state_csv"])
        def iv(x, lo, hi):
            if isinstance(x, bool):
                return None
            if isinstance(x, int):
                return u.int_in(x, lo, hi)
            if isinstance(x, str):
                return u.csv_int(x, lo, hi)
            return None
        def bv(x):
            if isinstance(x, bool):
                return x
            if isinstance(x, str):
                return u.csv_bool(x)
            return None
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, header, 50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
        else:
            if not isinstance(jrows, list) or len(jrows) == 0 or len(jrows) > 50:
                return u.inv(tid, "bad_input")
            rows = jrows
        total = 0
        total_cap = 0
        count = 0
        for r in rows:
            if not isinstance(r, (list, tuple)) or len(r) != 5:
                return u.inv(tid, "bad_input")
            if not isinstance(r[0], str):
                return u.inv(tid, "bad_input")
            st = u.str_id(r[0], cap=2)
            if st not in ("NY", "CA", "PA", "TX"):
                return u.inv(tid, "bad_input")
            gross = iv(r[1], 0, 1000000000)
            disp = iv(r[2], 0, 1000000000)
            cons = bv(r[3])
            req = iv(r[4], 0, 1000000000)
            if gross is None or disp is None or cons is None or req is None:
                return u.inv(tid, "bad_input")
            fed = min(u.div_he(disp * 25, 100), 21750)
            if st == "NY":
                cap = min(u.div_he(gross * 10, 100), u.div_he(disp * 25, 100))
            elif st == "CA":
                cap = min(u.div_he(disp * 25, 100), 64000)
            else:
                cap = 0 if cons else fed
            total_cap += cap
            total += req if req < cap else cap
            count += 1
        return {"task_id": tid, "status": "valid", "withheld_cents": total, "cap_cents": total_cap, "row_count": count}

    def fn_render_awg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("disposable_cents", "requested_cents", "months_since_loss")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        disp = u.int_in(d.get("disposable_cents"), 0, 1000000000)
        asked = u.int_in(d.get("requested_cents"), 0, 1000000000)
        months = u.int_in(d.get("months_since_loss"), 0, 1200)
        if disp is None or asked is None or months is None:
            return u.inv(tid, "bad_input")
        cap = min(u.div_he(disp * 15, 100), 21750)
        blocked = months < 12
        withheld = 0 if blocked else (asked if asked < cap else cap)
        return {"task_id": tid, "status": "valid", "withheld_cents": withheld, "cap_cents": cap, "wait_blocked": blocked}

    def fn_render_au_super(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        header = ("earnings_cents", "is_overtime", "sg_bps", "max_base_cents")
        raw = d.get("super_csv")
        jrows = d.get("rows")
        if raw is None and jrows is None:
            return u.need(tid, ["super_csv"])
        def iv(x, lo, hi):
            if isinstance(x, bool):
                return None
            if isinstance(x, int):
                return u.int_in(x, lo, hi)
            if isinstance(x, str):
                return u.csv_int(x, lo, hi)
            return None
        def bv(x):
            if isinstance(x, bool):
                return x
            if isinstance(x, str):
                return u.csv_bool(x)
            return None
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, header, 50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
        else:
            if not isinstance(jrows, list) or len(jrows) == 0 or len(jrows) > 50:
                return u.inv(tid, "bad_input")
            rows = jrows
        total_super = 0
        total_base = 0
        count = 0
        for r in rows:
            if not isinstance(r, (list, tuple)) or len(r) != 4:
                return u.inv(tid, "bad_input")
            earn = iv(r[0], 0, 1000000000)
            ot = bv(r[1])
            bps = iv(r[2], 0, 10000)
            maxb = iv(r[3], 0, 1000000000)
            if earn is None or ot is None or bps is None or maxb is None:
                return u.inv(tid, "bad_input")
            if bps != 1150 and bps != 1200:
                return u.inv(tid, "bad_input")
            ote = 0 if ot else earn
            base = ote if ote < maxb else maxb
            total_super += u.div_he(base * bps, 10000)
            total_base += base
            count += 1
        return {"task_id": tid, "status": "valid", "super_cents": total_super, "ote_base_cents": total_base, "row_count": count}

    def fn_render_ca_roe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("hours_per_week", "weeks", "weekly_earnings_cents", "vacation_pay_cents", "severance_pay_cents", "reason_code")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        h = u.int_in(d.get("hours_per_week"), 0, 168)
        wk = u.int_in(d.get("weeks"), 1, 53)
        we = u.int_in(d.get("weekly_earnings_cents"), 0, 1000000000)
        vp = u.int_in(d.get("vacation_pay_cents"), 0, 1000000000)
        sp = u.int_in(d.get("severance_pay_cents"), 0, 1000000000)
        rc = d.get("reason_code")
        if not isinstance(rc, str):
            return u.inv(tid, "bad_input")
        code = u.str_id(rc, cap=2)
        if code not in ("A", "H", "E", "M"):
            return u.inv(tid, "bad_input")
        if h is None or wk is None or we is None or vp is None or sp is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "hours_15a": h * wk, "earnings_15b": we * wk + vp, "vacation_pay_cents": vp, "severance_pay_cents": sp, "separation_code": code}

    def fn_render_ca_stat_holiday(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        header = ("province", "wages_cents", "days_worked")
        raw = d.get("holiday_csv")
        jrows = d.get("rows")
        if raw is None and jrows is None:
            return u.need(tid, ["holiday_csv"])
        def iv(x, lo, hi):
            if isinstance(x, bool):
                return None
            if isinstance(x, int):
                return u.int_in(x, lo, hi)
            if isinstance(x, str):
                return u.csv_int(x, lo, hi)
            return None
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, header, 50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
        else:
            if not isinstance(jrows, list) or len(jrows) == 0 or len(jrows) > 50:
                return u.inv(tid, "bad_input")
            rows = jrows
        total = 0
        count = 0
        for r in rows:
            if not isinstance(r, (list, tuple)) or len(r) != 3:
                return u.inv(tid, "bad_input")
            if not isinstance(r[0], str):
                return u.inv(tid, "bad_input")
            prov = u.str_id(r[0], cap=2)
            if prov not in ("ON", "BC", "QC"):
                return u.inv(tid, "bad_input")
            wages = iv(r[1], 0, 1000000000)
            days = iv(r[2], 0, 31)
            if wages is None or days is None:
                return u.inv(tid, "bad_input")
            if prov == "BC":
                pay = 0 if days < 15 else u.div_he(wages, days)
            else:
                pay = u.div_he(wages, 20)
            total += pay
            count += 1
        return {"task_id": tid, "status": "valid", "holiday_pay_cents": total, "row_count": count}

    RENDER_FNS = {
        "hr-garnish-state-stricter-caps": fn_render_garnish_state,
        "hr-garnish-student-loan-awg": fn_render_awg,
        "hr-global-au-super-guarantee-qa": fn_render_au_super,
        "hr-global-ca-roe-insurable-hrs": fn_render_ca_roe,
        "hr-global-ca-stat-holiday-pay": fn_render_ca_stat_holiday,
    }
    return RENDER_FNS


def _init_b1():
    import datetime

    def render_de_entgelt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("employee_id", "diagnosis_id", "sick_start", "as_of", "elternzeit_start", "elternzeit_end")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        eid = u.str_id(d.get("employee_id"))
        did = u.str_id(d.get("diagnosis_id"))
        ss = u.parse_date(d.get("sick_start"))
        ad = u.parse_date(d.get("as_of"))
        es = u.parse_date(d.get("elternzeit_start"))
        ee = u.parse_date(d.get("elternzeit_end"))
        if None in (eid, did, ss, ad, es, ee) or ss.year > 9000 or ad.year > 9000 or ee.year > 9000:
            return u.inv(tid, "bad_input")
        if ad < ss or ee < es:
            return u.inv(tid, "bad_input")
        end = ss + datetime.timedelta(days=41)
        handoff = ss + datetime.timedelta(days=42)
        elapsed = (ad - ss).days + 1
        used = elapsed if elapsed < 42 else 42
        overlap = not (ee < ss or es > end)
        return {
            "task_id": tid, "status": "valid", "sick_pay_end": end.isoformat(),
            "krankengeld_from": handoff.isoformat(), "days_used": used,
            "remaining_entgelt_days": 42 - used, "handoff_due": elapsed > 42,
            "elternzeit_intersects_sick": overlap,
        }

    def render_blue_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        has_j = "offers" in d
        has_c = "offers_csv" in d
        if has_j and has_c:
            return u.inv(tid, "bad_input")
        if not has_j and not has_c:
            return u.need(tid, ["offers"])
        if has_j and d.get("offers") is None:
            return u.need(tid, ["offers"])
        if has_c and d.get("offers_csv") is None:
            return u.need(tid, ["offers"])
        floors = {
            "DE": (48300, 43758), "FR": (53271, 47944), "NL": (56878, 45253),
            "ES": (40000, 36000), "IT": (35000, 31500),
        }
        items = []
        if has_c:
            raw = d.get("offers_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("country", "occupation", "annual_salary", "shortage"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                c = u.str_id(row[0])
                o = u.str_id(row[1])
                sal = u.csv_int(row[2], 0, 10000000)
                sh = u.csv_bool(row[3])
                if c is None or o is None or sal is None or sh is None or c not in floors:
                    return u.inv(tid, "bad_input")
                items.append((c, sal, sh))
        else:
            raw = d.get("offers")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                c = u.str_id(it.get("country"))
                o = u.str_id(it.get("occupation"))
                sal = u.int_in(it.get("annual_salary"), 0, 10000000)
                sh = it.get("shortage")
                if c is None or o is None or sal is None or type(sh) is not bool or c not in floors:
                    return u.inv(tid, "bad_input")
                items.append((c, sal, sh))
        eligible = 0
        shortfall = 0
        for c, sal, sh in items:
            std, short_floor = floors[c]
            floor = short_floor if sh else std
            if sal >= floor:
                eligible += 1
            else:
                shortfall += floor - sal
        n = len(items)
        return {
            "task_id": tid, "status": "valid", "offers_checked": n,
            "eligible_count": eligible, "all_eligible": eligible == n,
            "total_shortfall_eur": shortfall,
        }

    def render_dsar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("request_id", "request_date", "export_date", "record_types", "third_party_pii")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        rid = u.str_id(d.get("request_id"))
        rq = u.parse_date(d.get("request_date"))
        ex = u.parse_date(d.get("export_date"))
        pii = u.int_in(d.get("third_party_pii"), 0, 100000)
        rt = d.get("record_types")
        if rid is None or rq is None or ex is None or pii is None or not isinstance(rt, list):
            return u.inv(tid, "bad_input")
        if rq.year > 9000 or ex.year > 9000 or ex < rq:
            return u.inv(tid, "bad_input")
        seen = set()
        for x in rt:
            if not isinstance(x, str):
                return u.inv(tid, "bad_input")
            v = u.str_id(x)
            if v not in ("personnel", "payroll", "ats"):
                return u.inv(tid, "bad_input")
            seen.add(v)
        days = (ex - rq).days
        within = days <= 30
        cov = "personnel" in seen and "payroll" in seen and "ats" in seen
        red = pii == 0
        return {
            "task_id": tid, "status": "valid", "days_used": days,
            "within_30_days": within, "covers_personnel": "personnel" in seen,
            "covers_payroll": "payroll" in seen, "covers_ats": "ats" in seen,
            "covers_all": cov, "third_party_pii_zero": red,
            "compliant": within and cov and red,
        }

    def render_rtt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("employee_id", "year", "months_worked", "forfait_jours", "days_worked", "cp_taken_halfdays")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        eid = u.str_id(d.get("employee_id"))
        year = u.int_in(d.get("year"), 2000, 2100)
        months = u.int_in(d.get("months_worked"), 0, 12)
        forfait = u.int_in(d.get("forfait_jours"), 180, 260)
        days = u.int_in(d.get("days_worked"), 0, 366)
        taken = u.int_in(d.get("cp_taken_halfdays"), 0, 60)
        if None in (eid, year, months, forfait, days, taken):
            return u.inv(tid, "bad_input")
        cp_half = months * 5
        cp_days = u.div_he(cp_half, 2)
        diff = cp_half - taken
        bal = u.div_he(diff, 2) if diff >= 0 else -u.div_he(-diff, 2)
        rtt = forfait - 218 if forfait > 218 else 0
        over = days - 218 if days > 218 else 0
        return {
            "task_id": tid, "status": "valid", "cp_accrued_days": cp_days,
            "cp_accrued_halfdays": cp_half, "cp_balance_days": bal,
            "rtt_days": rtt, "days_over_cap": over, "forfait_cap_ok": days <= 218,
        }

    def render_purge(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        has_j = "candidates" in d
        has_c = "candidates_csv" in d
        if has_j and has_c:
            return u.inv(tid, "bad_input")
        if not has_j and not has_c:
            return u.need(tid, ["candidates"])
        if has_j and d.get("candidates") is None:
            return u.need(tid, ["candidates"])
        if has_c and d.get("candidates_csv") is None:
            return u.need(tid, ["candidates"])
        limits = {
            "DE": 6, "FR": 24, "UK": 12, "NL": 12, "ES": 12, "IT": 12,
            "AT": 12, "BE": 12, "IE": 12, "PL": 12,
        }

        def add_months(dt, months):
            y = dt.year + (dt.month - 1 + months) // 12
            mo = (dt.month - 1 + months) % 12 + 1
            if mo == 2:
                leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
                dim = 29 if leap else 28
            elif mo in (4, 6, 9, 11):
                dim = 30
            else:
                dim = 31
            day = dt.day if dt.day <= dim else dim
            return datetime.date(y, mo, day)

        rows = []
        if has_c:
            raw = d.get("candidates_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(
                raw,
                ("candidate_id", "country", "rejected_date", "as_of", "consent_extension"),
                max_rows=50,
            )
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                cid = u.str_id(row[0])
                cc = u.str_id(row[1])
                rej = u.parse_date(row[2])
                asof = u.parse_date(row[3])
                con = u.csv_bool(row[4])
                if cid is None or cc is None or rej is None or asof is None or con is None or cc not in limits:
                    return u.inv(tid, "bad_input")
                rows.append((cid, cc, rej, asof, con))
        else:
            raw = d.get("candidates")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                cid = u.str_id(it.get("candidate_id"))
                cc = u.str_id(it.get("country"))
                rej = u.parse_date(it.get("rejected_date"))
                asof = u.parse_date(it.get("as_of"))
                con = it.get("consent_extension")
                if cid is None or cc is None or rej is None or asof is None or type(con) is not bool or cc not in limits:
                    return u.inv(tid, "bad_input")
                rows.append((cid, cc, rej, asof, con))
        due = []
        retained = []
        for cid, cc, rej, asof, con in rows:
            if rej.year > 9000 or asof < rej:
                return u.inv(tid, "bad_input")
            limit_date = add_months(rej, limits[cc])
            if (not con) and asof >= limit_date:
                due.append(cid)
            else:
                retained.append(cid)
        due.sort()
        retained.sort()
        return {
            "task_id": tid, "status": "valid", "evaluated": len(rows),
            "purge_due_count": len(due), "retained_count": len(retained),
            "purge_due_ids": due, "retained_ids": retained,
        }

    RENDER_FNS = {
        "hr-global-de-kurzarbeit-eltern": render_de_entgelt,
        "hr-global-eu-blue-card-salary": render_blue_card,
        "hr-global-eu-gdpr-dsar-hr-redact": render_dsar,
        "hr-global-fr-rtt-cp-leave-bank": render_rtt,
        "hr-global-gdpr-candidate-purge": render_purge,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_hsa_med(tid, d, u):
        import datetime
        req = ("employee_id", "plan_year", "birth_date", "medicare_effective_date", "annual_hsa_limit", "ytd_contributions")
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        emp = u.str_id(d["employee_id"])
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        py = u.int_in(d["plan_year"], 2000, 2100)
        if py is None:
            return u.inv(tid, "bad_plan_year")
        bd = u.parse_date(d["birth_date"])
        if bd is None or bd.year < 1900 or bd.year > py:
            return u.inv(tid, "bad_birth_date")
        med = u.parse_date(d["medicare_effective_date"])
        if med is None or med < bd:
            return u.inv(tid, "bad_medicare_date")
        lim = u.int_in(d["annual_hsa_limit"], 0, 100000)
        if lim is None:
            return u.inv(tid, "bad_annual_limit")
        ytd = u.int_in(d["ytd_contributions"], 0, 100000)
        if ytd is None:
            return u.inv(tid, "bad_ytd_contributions")
        try:
            age65 = datetime.date(bd.year + 65, bd.month, bd.day)
        except ValueError:
            age65 = datetime.date(bd.year + 65, 2, 28)
        y = med.year
        m = med.month - 6
        while m < 1:
            m += 12
            y -= 1
        day = med.day
        raw = datetime.date(y, m, 1)
        while True:
            try:
                raw = datetime.date(y, m, day)
                break
            except ValueError:
                day -= 1
        retro = raw if raw >= age65 else age65
        start = datetime.date(py, 1, 1)
        end = datetime.date(py, 12, 31)
        if retro <= start:
            months = 0
        elif retro > end:
            months = 12
        else:
            months = retro.month - 1
        prorated = u.div_he(lim * months, 12)
        excess = ytd - prorated if ytd > prorated else 0
        flag = bool(age65.year == py or (retro > start and retro <= end) or excess > 0)
        return {"task_id": tid, "status": "valid", "employee_id": emp, "retroactive_part_a_date": retro.isoformat(), "eligible_months": months, "prorated_hsa_limit": prorated, "excess_contributions": excess, "flag": flag}

    def fn_render_hsa_prorata(tid, d, u):
        req = ("employee_id", "plan_year", "birth_date", "enrolled_months", "ee_contributions", "er_contributions", "dec1_enrolled", "annual_base_limit")
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        emp = u.str_id(d["employee_id"])
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        py = u.int_in(d["plan_year"], 2000, 2100)
        if py is None:
            return u.inv(tid, "bad_plan_year")
        bd = u.parse_date(d["birth_date"])
        if bd is None or bd.year < 1900 or bd.year > py:
            return u.inv(tid, "bad_birth_date")
        months = u.int_in(d["enrolled_months"], 0, 12)
        if months is None:
            return u.inv(tid, "bad_enrolled_months")
        ee = u.int_in(d["ee_contributions"], 0, 100000)
        if ee is None:
            return u.inv(tid, "bad_ee_contributions")
        er = u.int_in(d["er_contributions"], 0, 100000)
        if er is None:
            return u.inv(tid, "bad_er_contributions")
        dec1 = d["dec1_enrolled"]
        if type(dec1) is not bool:
            return u.inv(tid, "bad_dec1_enrolled")
        base = u.int_in(d["annual_base_limit"], 0, 100000)
        if base is None:
            return u.inv(tid, "bad_annual_base_limit")
        age = py - bd.year
        catchup = 1000 if age >= 55 else 0
        cap = base + catchup
        prorated = u.div_he(cap * months, 12)
        total = ee + er
        excess = total - prorated if total > prorated else 0
        last_flag = bool(dec1 and months < 12)
        return {"task_id": tid, "status": "valid", "employee_id": emp, "age": age, "catch_up_applied": catchup == 1000, "eligible_annual_limit": cap, "prorated_limit": prorated, "total_contributions": total, "excess_contributions": excess, "last_month_testing_flag": last_flag}

    def fn_render_i9_docs(tid, d, u):
        import re
        req = ("employee_id", "hire_date", "doc1_type", "doc1_expiry", "doc1_authority", "doc2_type", "doc2_expiry", "doc2_authority")
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        emp = u.str_id(d["employee_id"])
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        hire = u.parse_date(d["hire_date"])
        if hire is None:
            return u.inv(tid, "bad_hire_date")
        types = []
        for i in (1, 2):
            t = d["doc%d_type" % i]
            if not isinstance(t, str) or t not in ("A", "B", "C", "NONE"):
                return u.inv(tid, "bad_doc_type")
            a = d["doc%d_authority" % i]
            if not isinstance(a, str) or re.fullmatch(r"(DHS|DOS|SSA|STATE|NONE)", a) is None:
                return u.inv(tid, "bad_authority")
            if t == "A" and a not in ("DHS", "DOS"):
                return u.inv(tid, "bad_authority")
            if t == "B" and a != "STATE":
                return u.inv(tid, "bad_authority")
            if t == "C" and a not in ("SSA", "STATE", "DOS"):
                return u.inv(tid, "bad_authority")
            if t == "NONE" and a != "NONE":
                return u.inv(tid, "bad_authority")
            exp = d["doc%d_expiry" % i]
            if not isinstance(exp, str):
                return u.inv(tid, "bad_expiry")
            if t == "NONE":
                if exp != "":
                    return u.inv(tid, "bad_expiry")
            elif exp != "":
                ed = u.parse_date(exp)
                if ed is None:
                    return u.inv(tid, "bad_expiry")
                if ed < hire:
                    return u.inv(tid, "document_expired")
            types.append(t)
        if types.count("A") == 1 and "B" not in types and "C" not in types:
            combo = "A"
        elif "A" not in types and types.count("B") == 1 and types.count("C") == 1:
            combo = "B+C"
        else:
            return u.inv(tid, "bad_combination")
        return {"task_id": tid, "status": "valid", "employee_id": emp, "hire_date": hire.isoformat(), "combination": combo}

    def fn_render_ead(tid, d, u):
        import datetime, re
        req = ("employee_id", "category_code", "ead_expiry_date", "receipt_date")
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        emp = u.str_id(d["employee_id"])
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        cat = d["category_code"]
        if not isinstance(cat, str) or re.fullmatch(r"[AC][0-9]{2}", cat) is None:
            return u.inv(tid, "bad_category")
        if cat not in ("A12", "A17", "C08", "C09"):
            return u.inv(tid, "ineligible_category")
        ead = u.parse_date(d["ead_expiry_date"])
        if ead is None:
            return u.inv(tid, "bad_ead_expiry_date")
        rcpt = u.parse_date(d["receipt_date"])
        if rcpt is None:
            return u.inv(tid, "bad_receipt_date")
        if rcpt > ead:
            return u.inv(tid, "untimely_filing")
        ext = ead + datetime.timedelta(days=540)
        return {"task_id": tid, "status": "valid", "employee_id": emp, "category_code": cat, "ead_expiry_date": ead.isoformat(), "receipt_date": rcpt.isoformat(), "extension_end_date": ext.isoformat(), "auto_extension_days": 540, "timely": True}

    def fn_render_alt(tid, d, u):
        req = ("employee_id", "everify_enrolled", "inspection_date", "as_of_date", "alt_proc_checkbox", "front_copy_retained", "back_copy_retained")
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        emp = u.str_id(d["employee_id"])
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        ev = d["everify_enrolled"]
        if type(ev) is not bool:
            return u.inv(tid, "bad_everify_enrolled")
        insp = u.parse_date(d["inspection_date"])
        if insp is None:
            return u.inv(tid, "bad_inspection_date")
        asof = u.parse_date(d["as_of_date"])
        if asof is None:
            return u.inv(tid, "bad_as_of_date")
        alt = d["alt_proc_checkbox"]
        if type(alt) is not bool:
            return u.inv(tid, "bad_alt_proc_checkbox")
        front = d["front_copy_retained"]
        if type(front) is not bool:
            return u.inv(tid, "bad_front_copy_retained")
        back = d["back_copy_retained"]
        if type(back) is not bool:
            return u.inv(tid, "bad_back_copy_retained")
        issues = []
        if not ev:
            issues.append("not_enrolled")
        if not alt:
            issues.append("missing_alt_proc_checkbox")
        if not front:
            issues.append("missing_front_copy")
        if not back:
            issues.append("missing_back_copy")
        if insp > asof:
            issues.append("future_inspection")
        issues.sort()
        return {"task_id": tid, "status": "valid", "employee_id": emp, "inspection_date": insp.isoformat(), "as_of_date": asof.isoformat(), "compliant": len(issues) == 0, "issues": issues}

    RENDER_FNS = {
        "hr-hsa-medicare-6mo-lookback": fn_render_hsa_med,
        "hr-hsa-pro-rata-last-month-qa": fn_render_hsa_prorata,
        "hr-i9-doc-list-combination-qa": fn_render_i9_docs,
        "hr-i9-ead-540d-auto-extend": fn_render_ead,
        "hr-i9-remote-alt-proc-qa": fn_render_alt,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_degree(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "audit_id" not in d or d.get("audit_id") is None:
            return u.need(tid, ["audit_id"])
        aid = u.str_id(d.get("audit_id"))
        if aid is None:
            return u.inv(tid, "bad_audit_id")
        rows = []
        if "reqs_csv" in d and d.get("reqs_csv") not in (None, ""):
            raw = d.get("reqs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            tab = u.parse_csv(raw, ("req_id", "level", "licensed", "degree", "equivalent", "headcount"), max_rows=50)
            if tab is None:
                return u.inv(tid, "bad_csv")
            for r in tab:
                rid = u.str_id(r[0])
                lvl = r[1]
                lic = u.csv_bool(r[2])
                deg = r[3]
                eq = u.csv_bool(r[4])
                hc = u.csv_int(r[5], 1, 1000)
                if rid is None or lvl not in ("entry", "mid", "senior") or lic is None or deg not in ("none", "bachelors", "masters") or eq is None or hc is None:
                    return u.inv(tid, "bad_row")
                rows.append((rid, lvl, lic, deg, eq, hc))
        elif "reqs" in d and d.get("reqs") is not None:
            arr = d.get("reqs")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_reqs")
            for x in arr:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_row")
                rid = u.str_id(x.get("req_id"))
                lvl = x.get("level")
                lic = x.get("licensed")
                deg = x.get("degree")
                eq = x.get("equivalent")
                hc = u.int_in(x.get("headcount"), 1, 1000)
                if rid is None or not isinstance(lvl, str) or lvl not in ("entry", "mid", "senior") or type(lic) is not bool or not isinstance(deg, str) or deg not in ("none", "bachelors", "masters") or type(eq) is not bool or hc is None:
                    return u.inv(tid, "bad_row")
                rows.append((rid, lvl, lic, deg, eq, hc))
        else:
            return u.need(tid, ["reqs", "reqs_csv"])
        if not rows:
            return u.need(tid, ["reqs", "reqs_csv"])
        seen = set()
        for r in rows:
            if r[0] in seen:
                return u.inv(tid, "dup_req_id")
            seen.add(r[0])
        flagged = 0
        for rid, lvl, lic, deg, eq, hc in rows:
            if lvl in ("entry", "mid") and lic is False and deg in ("bachelors", "masters") and eq is False:
                flagged += 1
        return {"task_id": tid, "status": "valid", "total": len(rows), "flagged": flagged, "ok": flagged == 0}

    def fn_render_eeo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("form_id", "prompts") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("form_id")) is None:
            return u.inv(tid, "bad_form_id")
        ps = d.get("prompts")
        if not isinstance(ps, list):
            return u.inv(tid, "bad_prompts")
        if not ps:
            return u.need(tid, ["prompts"])
        keys = set()
        bad = 0
        for p in ps:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_prompt")
            key = u.str_id(p.get("key"))
            vol = p.get("vol")
            pn = p.get("pn")
            w = p.get("w")
            if key is None or type(vol) is not bool or type(pn) is not bool or not isinstance(w, str) or len(w) > 120:
                return u.inv(tid, "bad_prompt")
            if key in keys:
                return u.inv(tid, "dup_prompt")
            keys.add(key)
            if (not vol) or (not pn) or (key == "disability" and w != "Form CC-305"):
                bad += 1
        return {"task_id": tid, "status": "valid", "total": len(ps), "bad": bad, "ok": bad == 0}

    def fn_render_eu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("posting_id", "title", "pay_min", "pay_max", "salary_history")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("posting_id"))
        title = u.str_id(d.get("title"))
        lo = u.int_in(d.get("pay_min"), 1, 1000000000)
        hi = u.int_in(d.get("pay_max"), 1, 1000000000)
        sh = d.get("salary_history")
        if pid is None or title is None:
            return u.inv(tid, "bad_text")
        if lo is None or hi is None or lo > hi:
            return u.inv(tid, "bad_pay")
        if type(sh) is not bool:
            return u.inv(tid, "bad_salary_history")
        toks = []
        cur = []
        for ch in title.lower():
            if "a" <= ch <= "z":
                cur.append(ch)
            elif cur:
                toks.append("".join(cur))
                cur = []
        if cur:
            toks.append("".join(cur))
        banned = {"salesman", "saleswoman", "chairman", "foreman", "waitress", "stewardess", "policeman", "fireman"}
        neutral = not any(t in banned for t in toks)
        bad = (0 if neutral else 1) + (1 if sh else 0)
        return {"task_id": tid, "status": "valid", "violations": bad, "ok": bad == 0}

    def fn_render_years(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("posting_id", "level", "min_years", "tech", "release_year", "year")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("posting_id"))
        lvl = d.get("level")
        if pid is None:
            return u.inv(tid, "bad_text")
        if not isinstance(lvl, str) or lvl not in ("entry", "mid", "senior"):
            return u.inv(tid, "bad_level")
        my = u.int_in(d.get("min_years"), 0, 50)
        tech = u.str_id(d.get("tech"))
        ry = u.int_in(d.get("release_year"), 1950, 2100)
        yr = u.int_in(d.get("year"), 1950, 2100)
        if my is None or tech is None or ry is None or yr is None or ry > yr:
            return u.inv(tid, "bad_years")
        cap = {"entry": 2, "mid": 6, "senior": 99}[lvl]
        bad = (1 if my > cap else 0) + (1 if my > yr - ry else 0)
        return {"task_id": tid, "status": "valid", "violations": bad, "ok": bad == 0}

    def fn_render_fair(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("posting_id", "jurisdiction", "pre_offer_q", "clean_record", "fair_notice")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("posting_id"))
        jur = d.get("jurisdiction")
        if pid is None:
            return u.inv(tid, "bad_text")
        if not isinstance(jur, str) or jur not in ("nyc", "california", "philadelphia", "none"):
            return u.inv(tid, "bad_jurisdiction")
        q = d.get("pre_offer_q")
        cr = d.get("clean_record")
        fn = d.get("fair_notice")
        if type(q) is not bool or type(cr) is not bool or type(fn) is not bool:
            return u.inv(tid, "bad_flag")
        bad = 0
        if q:
            bad += 1
        if cr:
            bad += 1
        if jur in ("nyc", "california", "philadelphia") and not fn:
            bad += 1
        return {"task_id": tid, "status": "valid", "violations": bad, "ok": bad == 0}

    RENDER_FNS = {
        "hr-jd-degree-inflation-check": fn_render_degree,
        "hr-jd-eeo-self-id-voluntary": fn_render_eeo,
        "hr-jd-eu-pay-directive-lint": fn_render_eu,
        "hr-jd-exp-years-contradiction": fn_render_years,
        "hr-jd-fair-chance-ban-box": fn_render_fair,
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
