#!/usr/bin/env python3
"""Deterministic renderer for hr-sep-fsa-underspent-cobra."""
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
  "hr-sep-fsa-underspent-cobra": "hr-sep-fsa-underspent-cobra",
  "hr-sep-garden-leave-payroll": "hr-sep-garden-leave-payroll",
  "hr-sep-iso-90d-ptew-expiry": "hr-sep-iso-90d-ptew-expiry",
  "hr-sep-nlrb-mclaren-lint": "hr-sep-nlrb-mclaren-lint",
  "hr-sep-ny-6day-benefit-notice": "hr-sep-ny-6day-benefit-notice",
  "hr-sick-wa-unlimited-accrual": "hr-sick-wa-unlimited-accrual",
  "hr-std-elimination-salary-coord": "hr-std-elimination-salary-coord",
  "hr-tax-addl-medicare-200k": "hr-tax-addl-medicare-200k",
  "hr-tax-co-opt-head-tax-split": "hr-tax-co-opt-head-tax-split",
  "hr-tax-convenience-rule-audit": "hr-tax-convenience-rule-audit",
  "hr-tax-f1-j1-fica-exempt-audit": "hr-tax-f1-j1-fica-exempt-audit",
  "hr-tax-foreign-earned-911-audit": "hr-tax-foreign-earned-911-audit",
  "hr-tax-imputed-giftcard-deminimis": "hr-tax-imputed-giftcard-deminimis",
  "hr-tax-imputed-life-gtl-sec79": "hr-tax-imputed-life-gtl-sec79",
  "hr-tax-ky-local-occ-license": "hr-tax-ky-local-occ-license",
  "hr-tax-nra-notice1392-treaty": "hr-tax-nra-notice1392-treaty",
  "hr-tax-ohio-municipal-jedd": "hr-tax-ohio-municipal-jedd",
  "hr-tax-or-transit-trmet-ltd": "hr-tax-or-transit-trmet-ltd",
  "hr-tax-pa-act32-eit-psd-match": "hr-tax-pa-act32-eit-psd-match",
  "hr-tax-pa-lst-52-pro-rata": "hr-tax-pa-lst-52-pro-rata"
}
REQ_FIELDS = {
  "hr-sep-fsa-underspent-cobra": [
    "employee_id",
    "ytd_deductions_cents",
    "approved_claims_cents"
  ],
  "hr-sep-garden-leave-payroll": [
    "employee_id",
    "as_of",
    "garden_leave_end",
    "base_pay_cents",
    "benefits_continue",
    "accrual_excluded"
  ],
  "hr-sep-iso-90d-ptew-expiry": [
    "grants"
  ],
  "hr-sep-nlrb-mclaren-lint": [
    "template_id",
    "clause_text",
    "has_sec7_carveout",
    "supervisory_role"
  ],
  "hr-sep-ny-6day-benefit-notice": [
    "employees"
  ],
  "hr-sick-wa-unlimited-accrual": [
    "employee_id",
    "days_of_service"
  ],
  "hr-std-elimination-salary-coord": [
    "employee_id",
    "claim_id",
    "claim_type",
    "pto_balance_cents"
  ],
  "hr-tax-addl-medicare-200k": [
    "employee_id",
    "prior_ytd_cents",
    "current_pay_cents"
  ],
  "hr-tax-co-opt-head-tax-split": [
    "employee_id",
    "city"
  ],
  "hr-tax-convenience-rule-audit": [
    "employee_id",
    "assigned_state",
    "home_state",
    "remote"
  ],
  "hr-tax-f1-j1-fica-exempt-audit": [
    "visa_type",
    "role",
    "entry_year",
    "pay_year",
    "wages_cents"
  ],
  "hr-tax-foreign-earned-911-audit": [
    "tax_year",
    "days_abroad",
    "foreign_wages_cents",
    "form673_submitted"
  ],
  "hr-tax-imputed-giftcard-deminimis": [
    "awards"
  ],
  "hr-tax-imputed-life-gtl-sec79": [
    "basic_coverage_cents",
    "supplemental_coverage_cents",
    "age",
    "months_covered",
    "employee_paid_cents"
  ],
  "hr-tax-ky-local-occ-license": [
    "jurisdiction",
    "residency",
    "wages_cents",
    "work_days_in_jurisdiction",
    "total_work_days"
  ],
  "hr-tax-nra-notice1392-treaty": [
    "employee_id",
    "tax_year",
    "pay_date",
    "gross_wages_cents",
    "treaty_exempt_cents",
    "form8233_year",
    "is_india_student",
    "fit_rate_bp"
  ],
  "hr-tax-ohio-municipal-jedd": [
    "employee_id",
    "days_in_work_city",
    "work_city",
    "live_city",
    "work_rate_bp",
    "live_rate_bp",
    "wages_cents"
  ],
  "hr-tax-or-transit-trmet-ltd": [
    "employee_id",
    "state",
    "work_zip",
    "wages_cents"
  ],
  "hr-tax-pa-act32-eit-psd-match": [
    "employee_id",
    "home_psd",
    "work_psd",
    "home_rate_bp",
    "work_rate_bp",
    "wages_cents"
  ],
  "hr-tax-pa-lst-52-pro-rata": [
    "pay_periods",
    "employees"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-sep-fsa-underspent-cobra": [
    "approved_claims_cents",
    "employee_id",
    "ytd_deductions_cents"
  ],
  "hr-sep-garden-leave-payroll": [
    "accrual_excluded",
    "as_of",
    "base_pay_cents",
    "benefits_continue",
    "employee_id",
    "garden_leave_end"
  ],
  "hr-sep-iso-90d-ptew-expiry": [
    "grants",
    "grants_csv"
  ],
  "hr-sep-nlrb-mclaren-lint": [
    "clause_text",
    "has_sec7_carveout",
    "supervisory_role",
    "template_id"
  ],
  "hr-sep-ny-6day-benefit-notice": [
    "employees",
    "employees_csv"
  ],
  "hr-sick-wa-unlimited-accrual": [
    "days_of_service",
    "employee_id",
    "hours_worked",
    "hours_worked_csv"
  ],
  "hr-std-elimination-salary-coord": [
    "claim_id",
    "claim_type",
    "employee_id",
    "pto_balance_cents",
    "weekly_salary_cents",
    "weekly_salary_cents_csv"
  ],
  "hr-tax-addl-medicare-200k": [
    "current_pay_cents",
    "employee_id",
    "prior_ytd_cents"
  ],
  "hr-tax-co-opt-head-tax-split": [
    "city",
    "employee_id",
    "monthly_cents",
    "monthly_cents_csv"
  ],
  "hr-tax-convenience-rule-audit": [
    "assigned_state",
    "employee_id",
    "home_state",
    "remote"
  ],
  "hr-tax-f1-j1-fica-exempt-audit": [
    "entry_year",
    "pay_year",
    "role",
    "visa_type",
    "wages_cents"
  ],
  "hr-tax-foreign-earned-911-audit": [
    "days_abroad",
    "foreign_wages_cents",
    "form673_submitted",
    "tax_year"
  ],
  "hr-tax-imputed-giftcard-deminimis": [
    "awards",
    "awards_csv"
  ],
  "hr-tax-imputed-life-gtl-sec79": [
    "age",
    "basic_coverage_cents",
    "employee_paid_cents",
    "months_covered",
    "supplemental_coverage_cents"
  ],
  "hr-tax-ky-local-occ-license": [
    "jurisdiction",
    "residency",
    "total_work_days",
    "wages_cents",
    "work_days_in_jurisdiction"
  ],
  "hr-tax-nra-notice1392-treaty": [
    "employee_id",
    "fit_rate_bp",
    "form8233_year",
    "gross_wages_cents",
    "is_india_student",
    "pay_date",
    "tax_year",
    "treaty_exempt_cents"
  ],
  "hr-tax-ohio-municipal-jedd": [
    "days_in_work_city",
    "employee_id",
    "live_city",
    "live_rate_bp",
    "wages_cents",
    "work_city",
    "work_rate_bp"
  ],
  "hr-tax-or-transit-trmet-ltd": [
    "employee_id",
    "state",
    "wages_cents",
    "work_zip"
  ],
  "hr-tax-pa-act32-eit-psd-match": [
    "employee_id",
    "home_psd",
    "home_rate_bp",
    "wages_cents",
    "work_psd",
    "work_rate_bp"
  ],
  "hr-tax-pa-lst-52-pro-rata": [
    "employees",
    "employees_csv",
    "pay_periods"
  ]
}.items()}
CSV_MODES = {
  "hr-sep-iso-90d-ptew-expiry": [
    "grants",
    "grants_csv"
  ],
  "hr-sep-ny-6day-benefit-notice": [
    "employees",
    "employees_csv"
  ],
  "hr-sick-wa-unlimited-accrual": [
    "hours_worked",
    "hours_worked_csv"
  ],
  "hr-std-elimination-salary-coord": [
    "weekly_salary_cents",
    "weekly_salary_cents_csv"
  ],
  "hr-tax-co-opt-head-tax-split": [
    "monthly_cents",
    "monthly_cents_csv"
  ],
  "hr-tax-imputed-giftcard-deminimis": [
    "awards",
    "awards_csv"
  ],
  "hr-tax-pa-lst-52-pro-rata": [
    "employees",
    "employees_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_r_fsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("employee_id", "ytd_deductions_cents", "approved_claims_cents")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        eid = u.str_id(d.get("employee_id"))
        ded = u.int_in(d.get("ytd_deductions_cents"), 0, 10 ** 12)
        clm = u.int_in(d.get("approved_claims_cents"), 0, 10 ** 12)
        if eid is None or ded is None or clm is None:
            return u.inv(tid, "BAD_FIELD")
        under = ded > clm
        return {"task_id": tid, "status": "valid", "employee_id": eid, "underspent": under,
                "remaining_cents": (ded - clm) if under else 0}

    def fn_r_garden(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("employee_id", "as_of", "garden_leave_end", "base_pay_cents", "benefits_continue", "accrual_excluded")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        eid = u.str_id(d.get("employee_id"))
        as_of = u.parse_date(d.get("as_of"))
        end = u.parse_date(d.get("garden_leave_end"))
        pay = u.int_in(d.get("base_pay_cents"), 0, 10 ** 12)
        ben = d.get("benefits_continue")
        acc = d.get("accrual_excluded")
        if not isinstance(ben, bool) or not isinstance(acc, bool):
            return u.inv(tid, "BAD_BOOL")
        if eid is None or as_of is None or end is None or pay is None:
            return u.inv(tid, "BAD_FIELD")
        on = as_of <= end
        return {"task_id": tid, "status": "valid", "employee_id": eid, "on_garden_leave": on,
                "active_base_pay_cents": pay if on else 0,
                "benefits_continue": bool(ben and on), "accrual_excluded": acc}

    def fn_r_iso(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        import datetime
        if "grants" in d and d.get("grants") is not None:
            src, csv = d.get("grants"), isinstance(d.get("grants"), str)
        elif "grants_csv" in d and d.get("grants_csv") is not None:
            src, csv = d.get("grants_csv"), True
        else:
            return u.need(tid, ["grants", "grants_csv"])
        if csv:
            if not isinstance(src, str):
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(src, ("employee_id", "grant_id", "last_day", "shares"), max_rows=50)
            if rows is None:
                return u.inv(tid, "BAD_CSV")
        elif isinstance(src, list):
            rows = src
        else:
            return u.inv(tid, "BAD_ROWS")
        out, seen = [], set()
        for row in rows:
            if csv:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "BAD_CSV")
                eid, gid, ld = u.str_id(row[0]), u.str_id(row[1]), u.parse_date(row[2])
                sh = u.csv_int(row[3], 1, 10 ** 9)
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "BAD_ROWS")
                if any(k not in row for k in ("employee_id", "grant_id", "last_day", "shares")):
                    return u.inv(tid, "BAD_ROWS")
                eid, gid, ld = u.str_id(row.get("employee_id")), u.str_id(row.get("grant_id")), u.parse_date(row.get("last_day"))
                sh = u.int_in(row.get("shares"), 1, 10 ** 9)
            if eid is None or gid is None or ld is None or sh is None:
                return u.inv(tid, "BAD_FIELD")
            if gid in seen:
                return u.inv(tid, "DUP_GRANT")
            seen.add(gid)
            out.append({"employee_id": eid, "grant_id": gid, "shares": sh,
                        "iso_expiry": (ld + datetime.timedelta(days=90)).isoformat(),
                        "nso_conversion": (ld + datetime.timedelta(days=91)).isoformat()})
        return {"task_id": tid, "status": "valid", "grants": out, "count": len(out)}

    def fn_r_nlrb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("template_id", "clause_text", "has_sec7_carveout", "supervisory_role")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        tpl = u.str_id(d.get("template_id"))
        txt = u.str_id(d.get("clause_text"))
        carve = d.get("has_sec7_carveout")
        sup = d.get("supervisory_role")
        if not isinstance(carve, bool) or not isinstance(sup, bool):
            return u.inv(tid, "BAD_BOOL")
        if tpl is None or txt is None:
            return u.inv(tid, "BAD_FIELD")
        low = txt.lower()
        broad = ("confiden" in low) or ("disparag" in low)
        flagged = bool(broad and (not carve) and (not sup))
        return {"task_id": tid, "status": "valid", "template_id": tpl, "broad": broad,
                "sec7_carveout": carve, "supervisory_exempt": sup, "flagged": flagged}

    def fn_r_ny(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        import datetime
        if "employees" in d and d.get("employees") is not None:
            src, csv = d.get("employees"), isinstance(d.get("employees"), str)
        elif "employees_csv" in d and d.get("employees_csv") is not None:
            src, csv = d.get("employees_csv"), True
        else:
            return u.need(tid, ["employees", "employees_csv"])
        if csv:
            if not isinstance(src, str):
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(src, ("employee_id", "termination_date", "notice_date", "benefit_cancel_date", "written_notice"), max_rows=50)
            if rows is None:
                return u.inv(tid, "BAD_CSV")
        elif isinstance(src, list):
            rows = src
        else:
            return u.inv(tid, "BAD_ROWS")
        out, seen = [], set()
        for row in rows:
            if csv:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "BAD_CSV")
                eid = u.str_id(row[0])
                term, notice, bc = u.parse_date(row[1]), u.parse_date(row[2]), u.parse_date(row[3])
                wr = u.csv_bool(row[4])
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "BAD_ROWS")
                if any(k not in row for k in ("employee_id", "termination_date", "notice_date", "benefit_cancel_date", "written_notice")):
                    return u.inv(tid, "BAD_ROWS")
                eid = u.str_id(row.get("employee_id"))
                term, notice, bc = u.parse_date(row.get("termination_date")), u.parse_date(row.get("notice_date")), u.parse_date(row.get("benefit_cancel_date"))
                wr = row.get("written_notice")
                if not isinstance(wr, bool):
                    return u.inv(tid, "BAD_BOOL")
            if eid is None or term is None or notice is None or bc is None or wr is None:
                return u.inv(tid, "BAD_FIELD")
            if eid in seen:
                return u.inv(tid, "DUP_EMPLOYEE")
            seen.add(eid)
            due, cnt = term, 0
            while cnt < 5:
                due = due + datetime.timedelta(days=1)
                if due.weekday() < 5:
                    cnt += 1
            ok = bool(wr and term <= notice <= due)
            out.append({"employee_id": eid, "termination_date": term.isoformat(), "notice_date": notice.isoformat(),
                        "benefit_cancel_date": bc.isoformat(), "due_date": due.isoformat(),
                        "written_notice": wr, "compliant": ok})
        return {"task_id": tid, "status": "valid", "employees": out, "count": len(out)}

    RENDER_FNS = {
        "hr-sep-fsa-underspent-cobra": fn_r_fsa,
        "hr-sep-garden-leave-payroll": fn_r_garden,
        "hr-sep-iso-90d-ptew-expiry": fn_r_iso,
        "hr-sep-nlrb-mclaren-lint": fn_r_nlrb,
        "hr-sep-ny-6day-benefit-notice": fn_r_ny,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_wasi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for f in ("employee_id", "days_of_service"):
            if d.get(f) is None:
                miss.append(f)
        use_csv = d.get("hours_worked_csv") is not None
        use_json = d.get("hours_worked") is not None
        if not use_csv and not use_json:
            miss.append("hours_worked")
        if miss:
            return u.need(tid, miss)
        eid = u.str_id(d.get("employee_id"))
        days = u.int_in(d.get("days_of_service"), 0, 36500)
        if eid is None or days is None:
            return u.inv(tid, "invalid_input")
        vals = []
        if use_csv:
            raw = d.get("hours_worked_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("hours_worked",), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 1:
                    return u.inv(tid, "invalid_input")
                cell = row[0]
                if not isinstance(cell, str):
                    return u.inv(tid, "invalid_input")
                if cell == "hours_worked":
                    continue
                v = u.csv_int(cell, 0, 1000)
                if v is None:
                    return u.inv(tid, "invalid_input")
                vals.append(v)
        else:
            arr = d.get("hours_worked")
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for x in arr:
                v = u.int_in(x, 0, 1000)
                if v is None:
                    return u.inv(tid, "invalid_input")
                vals.append(v)
        if not vals:
            return u.inv(tid, "invalid_input")
        total = 0
        for v in vals:
            total += v
        accrued = total // 40
        eligible = days >= 90
        return {"task_id": tid, "status": "valid", "accrued_hours": accrued, "usage_eligible": eligible,
                "usable_hours": accrued if eligible else 0, "next_year_carryover_hours": accrued if accrued < 40 else 40}

    def fn_render_std(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for f in ("employee_id", "claim_id", "claim_type", "pto_balance_cents"):
            if d.get(f) is None:
                miss.append(f)
        use_csv = d.get("weekly_salary_cents_csv") is not None
        use_json = d.get("weekly_salary_cents") is not None
        if not use_csv and not use_json:
            miss.append("weekly_salary_cents")
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("employee_id")) is None or u.str_id(d.get("claim_id")) is None:
            return u.inv(tid, "invalid_input")
        ct = d.get("claim_type")
        if not isinstance(ct, str) or ct not in ("illness", "accident"):
            return u.inv(tid, "invalid_input")
        pto = u.int_in(d.get("pto_balance_cents"), 0, 1000000000)
        if pto is None:
            return u.inv(tid, "invalid_input")
        vals = []
        if use_csv:
            raw = d.get("weekly_salary_cents_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("weekly_salary_cents",), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 1:
                    return u.inv(tid, "invalid_input")
                cell = row[0]
                if not isinstance(cell, str):
                    return u.inv(tid, "invalid_input")
                if cell == "weekly_salary_cents":
                    continue
                v = u.csv_int(cell, 0, 1000000000)
                if v is None:
                    return u.inv(tid, "invalid_input")
                vals.append(v)
        else:
            v = u.int_in(d.get("weekly_salary_cents"), 0, 1000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            vals.append(v)
        if not vals:
            return u.inv(tid, "invalid_input")
        salary = 0
        for v in vals:
            salary += v
        elim = 7 if ct == "illness" else 0
        std = u.div_he(salary * 60, 100)
        remaining = salary - std
        bridge = remaining if remaining < pto else pto
        return {"task_id": tid, "status": "valid", "elimination_days": elim, "std_weekly_cents": std,
                "pto_bridge_cents": bridge, "shortfall_cents": remaining - bridge}

    def fn_render_med(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for f in ("employee_id", "prior_ytd_cents", "current_pay_cents"):
            if d.get(f) is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("employee_id")) is None:
            return u.inv(tid, "invalid_input")
        prior = u.int_in(d.get("prior_ytd_cents"), 0, 1000000000000)
        cur = u.int_in(d.get("current_pay_cents"), 0, 1000000000000)
        if prior is None or cur is None:
            return u.inv(tid, "invalid_input")
        threshold = 20000000
        total = prior + cur
        base = prior if prior > threshold else threshold
        taxable = total - base if total > base else 0
        tax = u.div_he(taxable * 9, 1000)
        return {"task_id": tid, "status": "valid", "taxable_slice_cents": taxable,
                "employee_tax_cents": tax, "employer_tax_cents": 0, "ytd_after_cents": total}

    def fn_render_opt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for f in ("employee_id", "city"):
            if d.get(f) is None:
                miss.append(f)
        use_csv = d.get("monthly_cents_csv") is not None
        use_json = d.get("monthly_cents") is not None
        if not use_csv and not use_json:
            miss.append("monthly_cents")
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("employee_id")) is None or u.str_id(d.get("city"), cap=40) is None:
            return u.inv(tid, "invalid_input")
        city = d.get("city")
        vals = []
        if use_csv:
            raw = d.get("monthly_cents_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("monthly_cents",), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 1:
                    return u.inv(tid, "invalid_input")
                cell = row[0]
                if not isinstance(cell, str):
                    return u.inv(tid, "invalid_input")
                if cell == "monthly_cents":
                    continue
                v = u.csv_int(cell, 0, 1000000000)
                if v is None:
                    return u.inv(tid, "invalid_input")
                vals.append(v)
        else:
            arr = d.get("monthly_cents")
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for x in arr:
                v = u.int_in(x, 0, 1000000000)
                if v is None:
                    return u.inv(tid, "invalid_input")
                vals.append(v)
        if not vals:
            return u.inv(tid, "invalid_input")
        total = 0
        for v in vals:
            total += v
        covered = city in ("Denver", "Aurora", "Greenwood Village") and total >= 50000
        ee = 575 if covered else 0
        er = 400 if covered else 0
        return {"task_id": tid, "status": "valid", "qualifying": covered,
                "ee_tax_cents": ee, "er_tax_cents": er, "total_tax_cents": ee + er, "monthly_total_cents": total}

    def fn_render_conv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for f in ("employee_id", "assigned_state", "home_state", "remote"):
            if d.get(f) is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("employee_id")) is None:
            return u.inv(tid, "invalid_input")
        assigned = u.str_id(d.get("assigned_state"), cap=2)
        home = u.str_id(d.get("home_state"), cap=2)
        if assigned is None or home is None or len(assigned) != 2 or len(home) != 2:
            return u.inv(tid, "invalid_input")
        for c in assigned:
            if c < "A" or c > "Z":
                return u.inv(tid, "invalid_input")
        for c in home:
            if c < "A" or c > "Z":
                return u.inv(tid, "invalid_input")
        rv = d.get("remote")
        if type(rv) is bool:
            remote = rv
        else:
            remote = u.csv_bool(rv)
        if remote is None:
            return u.inv(tid, "invalid_input")
        states = {"NY", "DE", "NE", "NJ", "CT", "PA"}
        flag = remote and assigned in states and assigned != home
        return {"task_id": tid, "status": "valid", "convenience_rule_flag": flag,
                "dual_state_withholding_review": flag, "withholding_states": 2 if flag else 1}

    RENDER_FNS = {
        "hr-sick-wa-unlimited-accrual": fn_render_wasi,
        "hr-std-elimination-salary-coord": fn_render_std,
        "hr-tax-addl-medicare-200k": fn_render_med,
        "hr-tax-co-opt-head-tax-split": fn_render_opt,
        "hr-tax-convenience-rule-audit": fn_render_conv,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_fica(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("visa_type", "role", "entry_year", "pay_year", "wages_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vt = d["visa_type"]
        if not isinstance(vt, str) or vt not in ("F-1", "J-1"):
            return u.inv(tid, "bad_field")
        role = d["role"]
        if not isinstance(role, str) or role not in ("student", "scholar"):
            return u.inv(tid, "bad_field")
        ey = u.int_in(d["entry_year"], 1900, 2100)
        py = u.int_in(d["pay_year"], 1900, 2100)
        w = u.int_in(d["wages_cents"], 0, 10 ** 12)
        if ey is None or py is None or w is None or py < ey:
            return u.inv(tid, "bad_field")
        limit = 5 if role == "student" else 2
        exempt = (py - ey) < limit
        ss = 0 if exempt else u.div_he(w * 62, 1000)
        med = 0 if exempt else u.div_he(w * 145, 10000)
        return {"task_id": tid, "status": "valid", "calendar_year_index": py - ey + 1,
                "exempt_limit_years": limit, "fica_exempt": exempt,
                "social_security_cents": ss, "medicare_cents": med,
                "total_fica_cents": ss + med}

    def fn_render_feie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("tax_year", "days_abroad", "foreign_wages_cents", "form673_submitted")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ty = u.int_in(d["tax_year"], 1900, 2100)
        days = u.int_in(d["days_abroad"], 0, 366)
        w = u.int_in(d["foreign_wages_cents"], 0, 10 ** 12)
        sub = d["form673_submitted"]
        if ty is None or days is None or w is None or not isinstance(sub, bool):
            return u.inv(tid, "bad_field")
        met = days >= 330
        suspended = met and sub
        wh = 0 if suspended else u.div_he(w * 22, 100)
        short = 0 if days >= 330 else 330 - days
        return {"task_id": tid, "status": "valid", "presence_test_met": met,
                "withholding_suspended": suspended, "days_short": short,
                "federal_withholding_cents": wh}

    def fn_render_giftcard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        has_j = "awards" in d and d["awards"] is not None
        has_c = "awards_csv" in d and d["awards_csv"] is not None
        if has_j and has_c:
            return u.inv(tid, "bad_field")
        if not has_j and not has_c:
            return u.need(tid, ["awards"])
        items = []
        good = ("gift_card", "cash_prize", "noncash_award")
        if has_c:
            raw = d["awards_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            rows = u.parse_csv(raw, ("kind", "amount_cents", "de_minimis_claimed"), 50)
            if rows is None:
                return u.inv(tid, "bad_field")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_field")
                kind = u.str_id(row[0], 20)
                amt = u.csv_int(row[1], 0, 10 ** 12)
                clm = u.csv_bool(row[2])
                if kind is None or kind not in good or amt is None or clm is None:
                    return u.inv(tid, "bad_field")
                items.append((kind, amt, clm))
        else:
            arr = d["awards"]
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "bad_field")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_field")
                if "kind" not in it or "amount_cents" not in it or "de_minimis_claimed" not in it:
                    return u.inv(tid, "bad_field")
                kind = it["kind"]
                if not isinstance(kind, str) or kind not in good:
                    return u.inv(tid, "bad_field")
                amt = u.int_in(it["amount_cents"], 0, 10 ** 12)
                clm = it["de_minimis_claimed"]
                if amt is None or not isinstance(clm, bool):
                    return u.inv(tid, "bad_field")
                items.append((kind, amt, clm))
        total = cnt = viol = 0
        for kind, amt, clm in items:
            cash_eq = kind == "gift_card" or kind == "cash_prize"
            taxable = cash_eq or amt > 2500
            if taxable:
                total += amt
                cnt += 1
            if clm and cash_eq:
                viol += 1
        return {"task_id": tid, "status": "valid", "item_count": len(items),
                "taxable_count": cnt, "taxable_total_cents": total,
                "deminimis_violation_count": viol, "all_de_minimis_ok": viol == 0}

    def fn_render_gtl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("basic_coverage_cents", "supplemental_coverage_cents", "age", "months_covered", "employee_paid_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        basic = u.int_in(d["basic_coverage_cents"], 0, 10 ** 12)
        supp = u.int_in(d["supplemental_coverage_cents"], 0, 10 ** 12)
        age = u.int_in(d["age"], 0, 120)
        months = u.int_in(d["months_covered"], 1, 12)
        paid = u.int_in(d["employee_paid_cents"], 0, 10 ** 12)
        if basic is None or supp is None or age is None or months is None or paid is None:
            return u.inv(tid, "bad_field")
        if age < 25:
            rate = 5
        elif age < 30:
            rate = 6
        elif age < 35:
            rate = 8
        elif age < 40:
            rate = 9
        elif age < 45:
            rate = 10
        elif age < 50:
            rate = 15
        elif age < 55:
            rate = 23
        elif age < 60:
            rate = 43
        elif age < 65:
            rate = 66
        elif age < 70:
            rate = 127
        else:
            rate = 206
        total = basic + supp
        excess = total - 5_000_000 if total > 5_000_000 else 0
        table1 = u.div_he(excess * rate * months, 100000)
        box = table1 - paid if table1 > paid else 0
        return {"task_id": tid, "status": "valid", "rate_cents_per_1000_month": rate,
                "excess_coverage_cents": excess, "table1_cost_cents": table1,
                "box12c_cents": box}

    def fn_render_ky(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("jurisdiction", "residency", "wages_cents", "work_days_in_jurisdiction", "total_work_days")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        jur = d["jurisdiction"]
        res = d["residency"]
        if not isinstance(jur, str) or jur not in ("boone_county", "kenton_county"):
            return u.inv(tid, "bad_field")
        if not isinstance(res, str) or res not in ("resident", "nonresident"):
            return u.inv(tid, "bad_field")
        w = u.int_in(d["wages_cents"], 0, 10 ** 12)
        wd = u.int_in(d["work_days_in_jurisdiction"], 0, 366)
        td = u.int_in(d["total_work_days"], 1, 366)
        if w is None or wd is None or td is None or wd > td:
            return u.inv(tid, "bad_field")
        if jur == "boone_county":
            rate, cap = 80, 7_500_000
        else:
            rate, cap = 100, 5_000_000
        if res == "resident":
            base = w if w < cap else cap
        else:
            pro = u.div_he(w * wd, td)
            base = pro if pro < cap else cap
        tax = u.div_he(base * rate, 10000)
        return {"task_id": tid, "status": "valid", "rate_bp": rate,
                "wage_cap_cents": cap, "taxable_wages_cents": base,
                "occupational_tax_cents": tax}

    RENDER_FNS = {
        "hr-tax-f1-j1-fica-exempt-audit": fn_render_fica,
        "hr-tax-foreign-earned-911-audit": fn_render_feie,
        "hr-tax-imputed-giftcard-deminimis": fn_render_giftcard,
        "hr-tax-imputed-life-gtl-sec79": fn_render_gtl,
        "hr-tax-ky-local-occ-license": fn_render_ky,
    }
    return RENDER_FNS


def _init_b3():
    T0 = "hr-tax-nra-notice1392-treaty"

    T1 = "hr-tax-ohio-municipal-jedd"

    T2 = "hr-tax-or-transit-trmet-ltd"

    T3 = "hr-tax-pa-act32-eit-psd-match"

    T4 = "hr-tax-pa-lst-52-pro-rata"

    ALLOWED_FIELDS[T4].add("employees_csv")

    def fn_render_nra(tid, d, u):
        eid = u.str_id(d.get("employee_id"), 40)
        if eid is None:
            return u.inv(tid, "bad_employee_id")
        ty = u.int_in(d.get("tax_year"), 2000, 2100)
        if ty is None:
            return u.inv(tid, "bad_tax_year")
        pd = u.parse_date(d.get("pay_date"))
        if pd is None:
            return u.inv(tid, "bad_pay_date")
        gw = u.int_in(d.get("gross_wages_cents"), 0, 10 ** 12)
        if gw is None:
            return u.inv(tid, "bad_gross_wages")
        ex = u.int_in(d.get("treaty_exempt_cents"), 0, 10 ** 12)
        if ex is None:
            return u.inv(tid, "bad_treaty_exempt")
        fy = u.int_in(d.get("form8233_year"), 2000, 2100)
        if fy is None:
            return u.inv(tid, "bad_form8233")
        ind = d.get("is_india_student")
        if type(ind) is not bool:
            return u.inv(tid, "bad_india_flag")
        rate = u.int_in(d.get("fit_rate_bp"), 0, 5000)
        if rate is None:
            return u.inv(tid, "bad_fit_rate")
        if pd.year != ty:
            return u.inv(tid, "year_mismatch")
        if fy > ty:
            return u.inv(tid, "form_year_future")
        if ex > gw:
            return u.inv(tid, "exempt_gt_gross")
        active = (fy == ty)
        eff = ex if active else 0
        addback = 0 if ind else eff
        base = gw - eff + addback
        fit = u.div_he(base * rate, 10000)
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "treaty_status": "active" if active else "expired",
                "effective_exempt_cents": eff, "notice1392_addback_cents": addback,
                "fit_withholding_cents": fit}

    def fn_render_ohio(tid, d, u):
        eid = u.str_id(d.get("employee_id"), 40)
        if eid is None:
            return u.inv(tid, "bad_employee_id")
        days = u.int_in(d.get("days_in_work_city"), 0, 366)
        if days is None:
            return u.inv(tid, "bad_days")
        work_city = u.str_id(d.get("work_city"), 40)
        if work_city is None:
            return u.inv(tid, "bad_work_city")
        live_city = u.str_id(d.get("live_city"), 40)
        if live_city is None:
            return u.inv(tid, "bad_live_city")
        wr = u.int_in(d.get("work_rate_bp"), 0, 500)
        if wr is None:
            return u.inv(tid, "bad_work_rate")
        lr = u.int_in(d.get("live_rate_bp"), 0, 500)
        if lr is None:
            return u.inv(tid, "bad_live_rate")
        wages = u.int_in(d.get("wages_cents"), 0, 10 ** 12)
        if wages is None:
            return u.inv(tid, "bad_wages")
        if work_city == live_city:
            city_tax = u.div_he(wages * lr, 10000)
            work_w = city_tax
            res_tax = city_tax
            credit = 0
            res_bal = 0
            total = city_tax
        else:
            work_w = 0 if days <= 20 else u.div_he(wages * wr, 10000)
            res_tax = u.div_he(wages * lr, 10000)
            cap_rate = wr if wr < lr else lr
            limit = u.div_he(wages * cap_rate, 10000)
            credit = min(work_w, res_tax, limit)
            res_bal = res_tax - credit
            total = work_w + res_bal
        occasional = (work_city != live_city and days <= 20)
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "occasional_entrant": occasional,
                "work_withholding_cents": work_w, "resident_tax_cents": res_tax,
                "resident_credit_cents": credit, "resident_balance_cents": res_bal,
                "total_withheld_cents": total}

    def fn_render_or(tid, d, u):
        trim = {"97201", "97204", "97205", "97209", "97214", "97220", "97230",
                "97232", "97239", "97005", "97006", "97030", "97060", "97123", "97124"}
        ltd = {"97401", "97402", "97404", "97405", "97408", "97424", "97477", "97478"}
        eid = u.str_id(d.get("employee_id"), 40)
        if eid is None:
            return u.inv(tid, "bad_employee_id")
        state = u.str_id(d.get("state"), 2)
        if state != "OR":
            return u.inv(tid, "bad_state")
        zp = u.str_id(d.get("work_zip"), 5)
        if zp is None or len(zp) != 5 or not all("0" <= c <= "9" for c in zp):
            return u.inv(tid, "bad_zip")
        wages = u.int_in(d.get("wages_cents"), 0, 10 ** 12)
        if wages is None:
            return u.inv(tid, "bad_wages")
        if zp in trim:
            district = "TriMet"
            rate_pm = 73
        elif zp in ltd:
            district = "Lane Transit District"
            rate_pm = 70
        else:
            district = "none"
            rate_pm = 0
        statewide = u.div_he(wages * 10, 10000)
        employer = u.div_he(wages * rate_pm, 1000000)
        return {"task_id": tid, "status": "valid", "employee_id": eid, "work_zip": zp,
                "transit_district": district,
                "statewide_transit_tax_cents": statewide,
                "employer_payroll_tax_cents": employer,
                "total_tax_cents": statewide + employer}

    def fn_render_pa32(tid, d, u):
        eid = u.str_id(d.get("employee_id"), 40)
        if eid is None:
            return u.inv(tid, "bad_employee_id")
        home = u.str_id(d.get("home_psd"), 6)
        if home is None or len(home) != 6 or not all("0" <= c <= "9" for c in home):
            return u.inv(tid, "bad_home_psd")
        work = u.str_id(d.get("work_psd"), 6)
        if work is None or len(work) != 6 or not all("0" <= c <= "9" for c in work):
            return u.inv(tid, "bad_work_psd")
        hr = u.int_in(d.get("home_rate_bp"), 0, 400)
        if hr is None:
            return u.inv(tid, "bad_home_rate")
        wr = u.int_in(d.get("work_rate_bp"), 0, 400)
        if wr is None:
            return u.inv(tid, "bad_work_rate")
        wages = u.int_in(d.get("wages_cents"), 0, 10 ** 12)
        if wages is None:
            return u.inv(tid, "bad_wages")
        res_tax = u.div_he(wages * hr, 10000)
        work_tax = u.div_he(wages * wr, 10000)
        if home == work:
            nonres = 0
            credit = 0
            balance = 0
            total = res_tax
            higher_bp = hr
        else:
            nonres = work_tax
            credit = min(work_tax, res_tax)
            balance = res_tax - credit
            total = work_tax + balance
            higher_bp = hr if hr >= wr else wr
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "home_psd": home, "work_psd": work,
                "resident_eit_cents": res_tax, "nonresident_eit_cents": nonres,
                "resident_credit_cents": credit, "resident_balance_cents": balance,
                "total_eit_cents": total, "tcd_remittance_cents": total,
                "higher_rate_bp": higher_bp}

    def fn_render_lst(tid, d, u):
        hdr = ("employee_id", "annual_wages_cents", "exempt_cert", "ytd_lst_cents")
        periods = u.int_in(d.get("pay_periods"), 1, 52)
        if periods is None:
            return u.inv(tid, "bad_periods")
        norm = []
        if "employees_csv" in d:
            rows = u.parse_csv(d.get("employees_csv"), hdr, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                eid = u.str_id(row[0], 40)
                wages = u.csv_int(row[1], 0, 10 ** 12)
                cert = u.csv_bool(row[2])
                ytd = u.csv_int(row[3], 0, 5200)
                if eid is None or wages is None or cert is None or ytd is None:
                    return u.inv(tid, "bad_csv")
                norm.append((eid, wages, cert, ytd))
        else:
            emps = d.get("employees")
            if type(emps) is not list or len(emps) < 1 or len(emps) > 50:
                return u.inv(tid, "bad_employees")
            keys = {"employee_id", "annual_wages_cents", "exempt_cert", "ytd_lst_cents"}
            for row in emps:
                if type(row) is not dict or set(row.keys()) != keys:
                    return u.inv(tid, "bad_employees")
                eid = u.str_id(row.get("employee_id"), 40)
                wages = u.int_in(row.get("annual_wages_cents"), 0, 10 ** 12)
                cert = row.get("exempt_cert")
                ytd = u.int_in(row.get("ytd_lst_cents"), 0, 5200)
                if eid is None or wages is None or type(cert) is not bool or ytd is None:
                    return u.inv(tid, "bad_employees")
                norm.append((eid, wages, cert, ytd))
        per = u.div_he(5200, periods)
        out = []
        total = 0
        for eid, wages, cert, ytd in norm:
            if cert and wages >= 1200000:
                return u.inv(tid, "exemption_over_12k")
            exempt = bool(cert and wages < 1200000)
            if exempt:
                withheld = 0
            else:
                rem = 5200 - ytd
                if rem < 0:
                    rem = 0
                withheld = per if per < rem else rem
            new_ytd = ytd + withheld
            total += withheld
            out.append({"employee_id": eid, "exempt": exempt,
                        "withheld_cents": withheld, "new_ytd_lst_cents": new_ytd})
        return {"task_id": tid, "status": "valid", "pay_periods": periods,
                "per_period_cents": per, "total_withheld_cents": total,
                "employees": out}

    RENDER_FNS = {T0: fn_render_nra, T1: fn_render_ohio, T2: fn_render_or,
                  T3: fn_render_pa32, T4: fn_render_lst}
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
