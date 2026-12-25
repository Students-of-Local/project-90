#!/usr/bin/env python3
"""Clean-room independent verifier for hr-garnish-state-stricter-caps."""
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
    def fn_check_garnish_state(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("state", "gross_cents", "disp_cents", "is_consumer", "requested_cents")
        raw = d.get("state_csv")
        jr = d.get("rows")
        if raw is None and jr is None:
            return u.need(tid, ["state_csv"])
        def to_num(x, lo, hi):
            if isinstance(x, bool):
                return None
            if isinstance(x, int):
                return u.int_in(x, lo, hi)
            if isinstance(x, str):
                return u.csv_int(x, lo, hi)
            return None
        def to_bool(x):
            if isinstance(x, bool):
                return x
            if isinstance(x, str):
                return u.csv_bool(x)
            return None
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, hdr, 50)
            if parsed is None or not parsed:
                return u.inv(tid, "bad_input")
            data = parsed
        else:
            if not isinstance(jr, list) or not jr or len(jr) > 50:
                return u.inv(tid, "bad_input")
            data = jr
        tot = 0
        cap_sum = 0
        n = 0
        for row in data:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_input")
            if not isinstance(row[0], str):
                return u.inv(tid, "bad_input")
            state = u.str_id(row[0], cap=2)
            if state != "NY" and state != "CA" and state != "PA" and state != "TX":
                return u.inv(tid, "bad_input")
            g = to_num(row[1], 0, 1000000000)
            dp = to_num(row[2], 0, 1000000000)
            cb = to_bool(row[3])
            rq = to_num(row[4], 0, 1000000000)
            if g is None or dp is None or cb is None or rq is None:
                return u.inv(tid, "bad_input")
            quarter = u.div_he(dp * 25, 100)
            if state == "NY":
                cap = min(u.div_he(g * 10, 100), quarter)
            elif state == "CA":
                cap = min(quarter, 64000)
            elif cb:
                cap = 0
            else:
                cap = min(quarter, 21750)
            cap_sum += cap
            tot += min(rq, cap)
            n += 1
        return {"task_id": tid, "status": "valid", "withheld_cents": tot, "cap_cents": cap_sum, "row_count": n}

    def fn_check_awg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("disposable_cents", "requested_cents", "months_since_loss")
        absent = []
        for k in keys:
            if k not in d or d.get(k) is None:
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        disposable = u.int_in(d.get("disposable_cents"), 0, 1000000000)
        request = u.int_in(d.get("requested_cents"), 0, 1000000000)
        since = u.int_in(d.get("months_since_loss"), 0, 1200)
        if disposable is None or request is None or since is None:
            return u.inv(tid, "bad_input")
        cap = min(u.div_he(disposable * 15, 100), 21750)
        wait = since < 12
        if wait:
            out = 0
        else:
            out = request if request < cap else cap
        return {"task_id": tid, "status": "valid", "withheld_cents": out, "cap_cents": cap, "wait_blocked": wait}

    def fn_check_au_super(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("earnings_cents", "is_overtime", "sg_bps", "max_base_cents")
        raw = d.get("super_csv")
        jr = d.get("rows")
        if raw is None and jr is None:
            return u.need(tid, ["super_csv"])
        def num(x, lo, hi):
            if isinstance(x, bool):
                return None
            if isinstance(x, int):
                return u.int_in(x, lo, hi)
            if isinstance(x, str):
                return u.csv_int(x, lo, hi)
            return None
        def boolean(x):
            if isinstance(x, bool):
                return x
            if isinstance(x, str):
                return u.csv_bool(x)
            return None
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, hdr, 50)
            if parsed is None or not parsed:
                return u.inv(tid, "bad_input")
            data = parsed
        else:
            if not isinstance(jr, list) or not jr or len(jr) > 50:
                return u.inv(tid, "bad_input")
            data = jr
        sup = 0
        bas = 0
        n = 0
        for row in data:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_input")
            e = num(row[0], 0, 1000000000)
            o = boolean(row[1])
            b = num(row[2], 0, 10000)
            m = num(row[3], 0, 1000000000)
            if e is None or o is None or b is None or m is None:
                return u.inv(tid, "bad_input")
            if b not in (1150, 1200):
                return u.inv(tid, "bad_input")
            q = 0 if o else e
            base = min(q, m)
            sup += u.div_he(base * b, 10000)
            bas += base
            n += 1
        return {"task_id": tid, "status": "valid", "super_cents": sup, "ote_base_cents": bas, "row_count": n}

    def fn_check_ca_roe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("hours_per_week", "weeks", "weekly_earnings_cents", "vacation_pay_cents", "severance_pay_cents", "reason_code")
        absent = []
        for k in fields:
            if k not in d or d.get(k) is None:
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        hours = u.int_in(d.get("hours_per_week"), 0, 168)
        weeks = u.int_in(d.get("weeks"), 1, 53)
        weekly = u.int_in(d.get("weekly_earnings_cents"), 0, 1000000000)
        vac = u.int_in(d.get("vacation_pay_cents"), 0, 1000000000)
        sev = u.int_in(d.get("severance_pay_cents"), 0, 1000000000)
        raw_code = d.get("reason_code")
        if not isinstance(raw_code, str):
            return u.inv(tid, "bad_input")
        code = u.str_id(raw_code, cap=2)
        if code != "A" and code != "H" and code != "E" and code != "M":
            return u.inv(tid, "bad_input")
        if hours is None or weeks is None or weekly is None or vac is None or sev is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "hours_15a": hours * weeks, "earnings_15b": weekly * weeks + vac, "vacation_pay_cents": vac, "severance_pay_cents": sev, "separation_code": code}

    def fn_check_ca_stat_holiday(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("province", "wages_cents", "days_worked")
        raw = d.get("holiday_csv")
        jr = d.get("rows")
        if raw is None and jr is None:
            return u.need(tid, ["holiday_csv"])
        def num(x, lo, hi):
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
            parsed = u.parse_csv(raw, hdr, 50)
            if parsed is None or not parsed:
                return u.inv(tid, "bad_input")
            data = parsed
        else:
            if not isinstance(jr, list) or not jr or len(jr) > 50:
                return u.inv(tid, "bad_input")
            data = jr
        tot = 0
        n = 0
        for row in data:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_input")
            if not isinstance(row[0], str):
                return u.inv(tid, "bad_input")
            prov = u.str_id(row[0], cap=2)
            if prov != "ON" and prov != "BC" and prov != "QC":
                return u.inv(tid, "bad_input")
            w = num(row[1], 0, 1000000000)
            days = num(row[2], 0, 31)
            if w is None or days is None:
                return u.inv(tid, "bad_input")
            if prov == "BC":
                if days < 15:
                    pay = 0
                else:
                    pay = u.div_he(w, days)
            else:
                pay = u.div_he(w, 20)
            tot += pay
            n += 1
        return {"task_id": tid, "status": "valid", "holiday_pay_cents": tot, "row_count": n}

    CHECK_FNS = {
        "hr-garnish-state-stricter-caps": fn_check_garnish_state,
        "hr-garnish-student-loan-awg": fn_check_awg,
        "hr-global-au-super-guarantee-qa": fn_check_au_super,
        "hr-global-ca-roe-insurable-hrs": fn_check_ca_roe,
        "hr-global-ca-stat-holiday-pay": fn_check_ca_stat_holiday,
    }
    return CHECK_FNS


def _init_b1():
    import datetime

    def check_de_entgelt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ["employee_id", "diagnosis_id", "sick_start", "as_of", "elternzeit_start", "elternzeit_end"]
        missing = [x for x in keys if x not in d]
        if missing:
            return u.need(tid, sorted(missing))
        eid = u.str_id(d.get("employee_id"))
        did = u.str_id(d.get("diagnosis_id"))
        ss = u.parse_date(d.get("sick_start"))
        ad = u.parse_date(d.get("as_of"))
        es = u.parse_date(d.get("elternzeit_start"))
        ee = u.parse_date(d.get("elternzeit_end"))
        if any(v is None for v in (eid, did, ss, ad, es, ee)):
            return u.inv(tid, "bad_input")
        if ss.year > 9000 or ad.year > 9000 or ee.year > 9000:
            return u.inv(tid, "bad_input")
        if ee < es or ad < ss:
            return u.inv(tid, "bad_input")
        day42 = ss + datetime.timedelta(days=41)
        day43 = ss + datetime.timedelta(days=42)
        elapsed = (ad - ss).days + 1
        capped = min(elapsed, 42)
        overlap = not (ee < ss or es > day42)
        return {
            "task_id": tid, "status": "valid", "sick_pay_end": day42.isoformat(),
            "krankengeld_from": day43.isoformat(), "days_used": capped,
            "remaining_entgelt_days": 42 - capped, "handoff_due": elapsed > 42,
            "elternzeit_intersects_sick": overlap,
        }

    def check_blue_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        has_j = "offers" in d
        has_c = "offers_csv" in d
        if has_j and has_c:
            return u.inv(tid, "bad_input")
        if not has_j and not has_c:
            return u.need(tid, ["offers"])
        if (has_j and d.get("offers") is None) or (has_c and d.get("offers_csv") is None):
            return u.need(tid, ["offers"])
        floors = {
            "DE": (48300, 43758), "FR": (53271, 47944), "NL": (56878, 45253),
            "ES": (40000, 36000), "IT": (35000, 31500),
        }
        rows_out = []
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
                cc = u.str_id(row[0])
                oc = u.str_id(row[1])
                sc = u.csv_int(row[2], 0, 10000000)
                bc = u.csv_bool(row[3])
                if cc is None or oc is None or sc is None or bc is None or cc not in floors:
                    return u.inv(tid, "bad_input")
                rows_out.append((cc, sc, bc))
        else:
            raw = d.get("offers")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for rec in raw:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                cc = u.str_id(rec.get("country"))
                oc = u.str_id(rec.get("occupation"))
                sc = u.int_in(rec.get("annual_salary"), 0, 10000000)
                bc = rec.get("shortage")
                if cc is None or oc is None or sc is None or not isinstance(bc, bool) or cc not in floors:
                    return u.inv(tid, "bad_input")
                rows_out.append((cc, sc, bc))
        eligible = 0
        shortfall = 0
        for cc, sc, bc in rows_out:
            std, short_floor = floors[cc]
            need = short_floor if bc else std
            if sc >= need:
                eligible += 1
            else:
                shortfall += need - sc
        n = len(rows_out)
        return {
            "task_id": tid, "status": "valid", "offers_checked": n,
            "eligible_count": eligible, "all_eligible": eligible == n,
            "total_shortfall_eur": shortfall,
        }

    def check_dsar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ["request_id", "request_date", "export_date", "record_types", "third_party_pii"]
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        rid = u.str_id(d.get("request_id"))
        rq = u.parse_date(d.get("request_date"))
        ex = u.parse_date(d.get("export_date"))
        pii = u.int_in(d.get("third_party_pii"), 0, 100000)
        rt = d.get("record_types")
        if any(v is None for v in (rid, rq, ex, pii)) or not isinstance(rt, list):
            return u.inv(tid, "bad_input")
        if rq.year > 9000 or ex.year > 9000 or ex < rq:
            return u.inv(tid, "bad_input")
        seen = set()
        for item in rt:
            if not isinstance(item, str):
                return u.inv(tid, "bad_input")
            val = u.str_id(item)
            if val != "personnel" and val != "payroll" and val != "ats":
                return u.inv(tid, "bad_input")
            seen.add(val)
        days = (ex - rq).days
        within = days <= 30
        cov = all(x in seen for x in ("personnel", "payroll", "ats"))
        red = pii == 0
        return {
            "task_id": tid, "status": "valid", "days_used": days,
            "within_30_days": within, "covers_personnel": "personnel" in seen,
            "covers_payroll": "payroll" in seen, "covers_ats": "ats" in seen,
            "covers_all": cov, "third_party_pii_zero": red,
            "compliant": within and cov and red,
        }

    def check_rtt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ["employee_id", "year", "months_worked", "forfait_jours", "days_worked", "cp_taken_halfdays"]
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        eid = u.str_id(d.get("employee_id"))
        year = u.int_in(d.get("year"), 2000, 2100)
        months = u.int_in(d.get("months_worked"), 0, 12)
        forfait = u.int_in(d.get("forfait_jours"), 180, 260)
        days = u.int_in(d.get("days_worked"), 0, 366)
        taken = u.int_in(d.get("cp_taken_halfdays"), 0, 60)
        if any(v is None for v in (eid, year, months, forfait, days, taken)):
            return u.inv(tid, "bad_input")
        cp_half = months * 5
        cp_days = u.div_he(cp_half, 2)
        diff = cp_half - taken
        if diff >= 0:
            bal = u.div_he(diff, 2)
        else:
            bal = -u.div_he(-diff, 2)
        rtt = max(0, forfait - 218)
        over = max(0, days - 218)
        return {
            "task_id": tid, "status": "valid", "cp_accrued_days": cp_days,
            "cp_accrued_halfdays": cp_half, "cp_balance_days": bal,
            "rtt_days": rtt, "days_over_cap": over, "forfait_cap_ok": days <= 218,
        }

    def check_purge(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        has_j = "candidates" in d
        has_c = "candidates_csv" in d
        if has_j and has_c:
            return u.inv(tid, "bad_input")
        if not has_j and not has_c:
            return u.need(tid, ["candidates"])
        if (has_j and d.get("candidates") is None) or (has_c and d.get("candidates_csv") is None):
            return u.need(tid, ["candidates"])
        limits = {
            "DE": 6, "FR": 24, "UK": 12, "NL": 12, "ES": 12, "IT": 12,
            "AT": 12, "BE": 12, "IE": 12, "PL": 12,
        }

        def plus_months(dt, months):
            y = dt.year + (dt.month - 1 + months) // 12
            m = (dt.month - 1 + months) % 12 + 1
            if m == 2:
                dim = 29 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 28
            elif m == 4 or m == 6 or m == 9 or m == 11:
                dim = 30
            else:
                dim = 31
            day = min(dt.day, dim)
            return datetime.date(y, m, day)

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
                if any(v is None for v in (cid, cc, rej, asof, con)) or cc not in limits:
                    return u.inv(tid, "bad_input")
                rows.append((cid, cc, rej, asof, con))
        else:
            raw = d.get("candidates")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for rec in raw:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                cid = u.str_id(rec.get("candidate_id"))
                cc = u.str_id(rec.get("country"))
                rej = u.parse_date(rec.get("rejected_date"))
                asof = u.parse_date(rec.get("as_of"))
                con = rec.get("consent_extension")
                if any(v is None for v in (cid, cc, rej, asof)) or not isinstance(con, bool) or cc not in limits:
                    return u.inv(tid, "bad_input")
                rows.append((cid, cc, rej, asof, con))
        due = []
        retained = []
        for cid, cc, rej, asof, con in rows:
            if rej.year > 9000 or asof < rej:
                return u.inv(tid, "bad_input")
            lim = plus_months(rej, limits[cc])
            if (not con) and asof >= lim:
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

    CHECK_FNS = {
        "hr-global-de-kurzarbeit-eltern": check_de_entgelt,
        "hr-global-eu-blue-card-salary": check_blue_card,
        "hr-global-eu-gdpr-dsar-hr-redact": check_dsar,
        "hr-global-fr-rtt-cp-leave-bank": check_rtt,
        "hr-global-gdpr-candidate-purge": check_purge,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_hsa_med(tid, d, u):
        import datetime, calendar
        req = ("employee_id", "plan_year", "birth_date", "medicare_effective_date", "annual_hsa_limit", "ytd_contributions")
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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
            age65 = bd.replace(year=bd.year + 65)
        except ValueError:
            age65 = datetime.date(bd.year + 65, 2, 28)
        total_m = med.year * 12 + (med.month - 1) - 6
        y2, m0 = divmod(total_m, 12)
        mo = m0 + 1
        day = med.day
        raw = datetime.date(y2, mo, 1)
        while day >= 1:
            try:
                raw = datetime.date(y2, mo, day)
                break
            except ValueError:
                day -= 1
        retro = raw if raw > age65 else age65
        months = 0
        for mo2 in range(1, 13):
            last = datetime.date(py, mo2, calendar.monthrange(py, mo2)[1])
            if last < retro:
                months += 1
        prorated = u.div_he(lim * months, 12)
        excess = max(0, ytd - prorated)
        flag = (age65.year == py) or (datetime.date(py, 1, 1) < retro <= datetime.date(py, 12, 31)) or (excess > 0)
        return {"task_id": tid, "status": "valid", "employee_id": emp, "retroactive_part_a_date": retro.isoformat(), "eligible_months": months, "prorated_hsa_limit": prorated, "excess_contributions": excess, "flag": bool(flag)}

    def fn_check_hsa_prorata(tid, d, u):
        req = ("employee_id", "plan_year", "birth_date", "enrolled_months", "ee_contributions", "er_contributions", "dec1_enrolled", "annual_base_limit")
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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
        extra = 1000 if age >= 55 else 0
        cap = base + extra
        prorated = u.div_he(cap * months, 12)
        total = ee + er
        excess = max(0, total - prorated)
        return {"task_id": tid, "status": "valid", "employee_id": emp, "age": age, "catch_up_applied": bool(extra), "eligible_annual_limit": cap, "prorated_limit": prorated, "total_contributions": total, "excess_contributions": excess, "last_month_testing_flag": bool(dec1 and months < 12)}

    def fn_check_i9_docs(tid, d, u):
        import re
        req = ("employee_id", "hire_date", "doc1_type", "doc1_expiry", "doc1_authority", "doc2_type", "doc2_expiry", "doc2_authority")
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        emp = u.str_id(d["employee_id"])
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        hire = u.parse_date(d["hire_date"])
        if hire is None:
            return u.inv(tid, "bad_hire_date")
        seen = []
        auth_ok = {"A": ("DHS", "DOS"), "B": ("STATE",), "C": ("SSA", "STATE", "DOS"), "NONE": ("NONE",)}
        for i in (1, 2):
            t = d["doc%d_type" % i]
            if not isinstance(t, str) or t not in ("A", "B", "C", "NONE"):
                return u.inv(tid, "bad_doc_type")
            a = d["doc%d_authority" % i]
            if not isinstance(a, str) or re.fullmatch(r"(DHS|DOS|SSA|STATE|NONE)", a) is None:
                return u.inv(tid, "bad_authority")
            if a not in auth_ok[t]:
                return u.inv(tid, "bad_authority")
            exp = d["doc%d_expiry" % i]
            if not isinstance(exp, str):
                return u.inv(tid, "bad_expiry")
            if t == "NONE":
                if exp:
                    return u.inv(tid, "bad_expiry")
            else:
                if exp != "":
                    ed = u.parse_date(exp)
                    if ed is None:
                        return u.inv(tid, "bad_expiry")
                    if ed < hire:
                        return u.inv(tid, "document_expired")
            seen.append(t)
        na = seen.count("A")
        nb = seen.count("B")
        nc = seen.count("C")
        if (na, nb, nc) == (1, 0, 0):
            combo = "A"
        elif (na, nb, nc) == (0, 1, 1):
            combo = "B+C"
        else:
            return u.inv(tid, "bad_combination")
        return {"task_id": tid, "status": "valid", "employee_id": emp, "hire_date": hire.isoformat(), "combination": combo}

    def fn_check_ead(tid, d, u):
        import re
        from datetime import timedelta
        req = ("employee_id", "category_code", "ead_expiry_date", "receipt_date")
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        emp = u.str_id(d["employee_id"])
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        cat = d["category_code"]
        if not isinstance(cat, str) or re.fullmatch(r"[AC][0-9]{2}", cat) is None:
            return u.inv(tid, "bad_category")
        if cat not in {"A12", "A17", "C08", "C09"}:
            return u.inv(tid, "ineligible_category")
        ead = u.parse_date(d["ead_expiry_date"])
        if ead is None:
            return u.inv(tid, "bad_ead_expiry_date")
        rcpt = u.parse_date(d["receipt_date"])
        if rcpt is None:
            return u.inv(tid, "bad_receipt_date")
        if rcpt > ead:
            return u.inv(tid, "untimely_filing")
        ext = ead + timedelta(days=540)
        return {"task_id": tid, "status": "valid", "employee_id": emp, "category_code": cat, "ead_expiry_date": ead.isoformat(), "receipt_date": rcpt.isoformat(), "extension_end_date": ext.isoformat(), "auto_extension_days": 540, "timely": True}

    def fn_check_alt(tid, d, u):
        req = ("employee_id", "everify_enrolled", "inspection_date", "as_of_date", "alt_proc_checkbox", "front_copy_retained", "back_copy_retained")
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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
        issues = set()
        if not ev:
            issues.add("not_enrolled")
        if not alt:
            issues.add("missing_alt_proc_checkbox")
        if not front:
            issues.add("missing_front_copy")
        if not back:
            issues.add("missing_back_copy")
        if insp > asof:
            issues.add("future_inspection")
        out_issues = sorted(issues)
        return {"task_id": tid, "status": "valid", "employee_id": emp, "inspection_date": insp.isoformat(), "as_of_date": asof.isoformat(), "compliant": len(out_issues) == 0, "issues": out_issues}

    CHECK_FNS = {
        "hr-hsa-medicare-6mo-lookback": fn_check_hsa_med,
        "hr-hsa-pro-rata-last-month-qa": fn_check_hsa_prorata,
        "hr-i9-doc-list-combination-qa": fn_check_i9_docs,
        "hr-i9-ead-540d-auto-extend": fn_check_ead,
        "hr-i9-remote-alt-proc-qa": fn_check_alt,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_degree(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "audit_id" not in d or d.get("audit_id") is None:
            return u.need(tid, ["audit_id"])
        if u.str_id(d.get("audit_id")) is None:
            return u.inv(tid, "bad_audit_id")
        data = []
        csvv = d.get("reqs_csv")
        if "reqs_csv" in d and csvv not in (None, ""):
            if not isinstance(csvv, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(csvv, ("req_id", "level", "licensed", "degree", "equivalent", "headcount"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                a = u.str_id(row[0])
                b = row[1]
                c = u.csv_bool(row[2])
                e = row[3]
                f = u.csv_bool(row[4])
                g = u.csv_int(row[5], 1, 1000)
                if a is None or b not in ("entry", "mid", "senior") or c is None or e not in ("none", "bachelors", "masters") or f is None or g is None:
                    return u.inv(tid, "bad_row")
                data.append((a, b, c, e, f, g))
        elif "reqs" in d and d.get("reqs") is not None:
            vals = d.get("reqs")
            if not isinstance(vals, list):
                return u.inv(tid, "bad_reqs")
            for item in vals:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                a = u.str_id(item.get("req_id"))
                b = item.get("level")
                c = item.get("licensed")
                e = item.get("degree")
                f = item.get("equivalent")
                g = u.int_in(item.get("headcount"), 1, 1000)
                if a is None or not isinstance(b, str) or b not in ("entry", "mid", "senior") or type(c) is not bool or not isinstance(e, str) or e not in ("none", "bachelors", "masters") or type(f) is not bool or g is None:
                    return u.inv(tid, "bad_row")
                data.append((a, b, c, e, f, g))
        else:
            return u.need(tid, ["reqs", "reqs_csv"])
        if len(data) == 0:
            return u.need(tid, ["reqs", "reqs_csv"])
        uniq = set()
        for row in data:
            if row[0] in uniq:
                return u.inv(tid, "dup_req_id")
            uniq.add(row[0])
        fl = 0
        for a, b, c, e, f, g in data:
            if b in ("entry", "mid") and c is False and e in ("bachelors", "masters") and f is False:
                fl += 1
        return {"task_id": tid, "status": "valid", "total": len(data), "flagged": fl, "ok": fl == 0}

    def fn_check_eeo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("form_id", "prompts"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("form_id")) is None:
            return u.inv(tid, "bad_form_id")
        arr = d.get("prompts")
        if not isinstance(arr, list):
            return u.inv(tid, "bad_prompts")
        if len(arr) == 0:
            return u.need(tid, ["prompts"])
        seen = set()
        bad = 0
        for item in arr:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_prompt")
            key = u.str_id(item.get("key"))
            vol = item.get("vol")
            pn = item.get("pn")
            w = item.get("w")
            if key is None or type(vol) is not bool or type(pn) is not bool or not isinstance(w, str) or len(w) > 120:
                return u.inv(tid, "bad_prompt")
            if key in seen:
                return u.inv(tid, "dup_prompt")
            seen.add(key)
            if not vol or not pn or (key == "disability" and w != "Form CC-305"):
                bad += 1
        return {"task_id": tid, "status": "valid", "total": len(arr), "bad": bad, "ok": bad == 0}

    def fn_check_eu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("posting_id", "title", "pay_min", "pay_max", "salary_history")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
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
        words = []
        buf = ""
        for ch in title.lower():
            if "a" <= ch <= "z":
                buf += ch
            else:
                if buf:
                    words.append(buf)
                    buf = ""
        if buf:
            words.append(buf)
        banned = ("salesman", "saleswoman", "chairman", "foreman", "waitress", "stewardess", "policeman", "fireman")
        bad = 0
        if sh:
            bad += 1
        for w in words:
            if w in banned:
                bad += 1
                break
        return {"task_id": tid, "status": "valid", "violations": bad, "ok": bad == 0}

    def fn_check_years(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("posting_id", "level", "min_years", "tech", "release_year", "year")
        miss = []
        for k in keys:
            if k not in d or d.get(k) is None:
                miss.append(k)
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
        bad = 0
        if my > {"entry": 2, "mid": 6, "senior": 99}[lvl]:
            bad += 1
        if my > yr - ry:
            bad += 1
        return {"task_id": tid, "status": "valid", "violations": bad, "ok": bad == 0}

    def fn_check_fair(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("posting_id", "jurisdiction", "pre_offer_q", "clean_record", "fair_notice")
        miss = []
        for k in keys:
            if k not in d or d.get(k) is None:
                miss.append(k)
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
        if jur in ("nyc", "california", "philadelphia") and fn is False:
            bad += 1
        return {"task_id": tid, "status": "valid", "violations": bad, "ok": bad == 0}

    CHECK_FNS = {
        "hr-jd-degree-inflation-check": fn_check_degree,
        "hr-jd-eeo-self-id-voluntary": fn_check_eeo,
        "hr-jd-eu-pay-directive-lint": fn_check_eu,
        "hr-jd-exp-years-contradiction": fn_check_years,
        "hr-jd-fair-chance-ban-box": fn_check_fair,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Multi-state creditor garnishments CSV to NY/CA/PA/TX stricter cap audit": "hr-garnish-state-stricter-caps",
  "Federal Education AWG notice + disposable earnings to 15% cap math": "hr-garnish-student-loan-awg",
  "Australian OTE payroll register CSV to 11.5%/12% Superannuation SG math": "hr-global-au-super-guarantee-qa",
  "Canadian terminated/LOA employee payroll to Service Canada ROE Blocks 15-17": "hr-global-ca-roe-insurable-hrs",
  "Canadian provincial employee 4-week wages CSV to statutory holiday pay": "hr-global-ca-stat-holiday-pay",
  "German payroll sick-6wk (Entgeltfortzahlung) & parental leave tracker": "hr-global-de-kurzarbeit-eltern",
  "EU Blue Card sponsorship offers CSV to national 1.0x/1.5x salary floor": "hr-global-eu-blue-card-salary",
  "Employee/candidate GDPR Art 15 SAR export to third-party PII redaction": "hr-global-eu-gdpr-dsar-hr-redact",
  "French employee 35h/Forfait-Jours logs to CP 2.08/2.5 & RTT day ledger": "hr-global-fr-rtt-cp-leave-bank",
  "Rejected EU/UK ATS applicants CSV to 6-to-24-month GDPR deletion queue": "hr-global-gdpr-candidate-purge",
  "Age-65+ employees applying for Medicare Part A to 6-mo HSA clawback risk": "hr-hsa-medicare-6mo-lookback",
  "HDHP enrollment months + HSA EE/ER contributions + age to IRC §223 cap": "hr-hsa-pro-rata-last-month-qa",
  "Form I-9 presented document entries to List A vs List B+C validity audit": "hr-i9-doc-list-combination-qa",
  "Expired EAD + timely I-797C receipt notice to 540-day auto-extension date": "hr-i9-ead-540d-auto-extend",
  "Remote E-Verify I-9 inspection logs to DHS alternative-procedure audit": "hr-i9-remote-alt-proc-qa",
  "Job req library CSV to degree-requirement vs skill-tier inflation audit": "hr-jd-degree-inflation-check",
  "ATS EEO/VEVRAA/503 self-ID form JSON to OMB-approved wording & opt-out QA": "hr-jd-eeo-self-id-voluntary",
  "EU job posting draft to EU Pay Transparency Directive pre-interview lint": "hr-jd-eu-pay-directive-lint",
  "Job posting bullet list to contradictory years-experience & title check": "hr-jd-exp-years-contradiction",
  "Application form & job posting to Ban-the-Box criminal-history lint": "hr-jd-fair-chance-ban-box"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
