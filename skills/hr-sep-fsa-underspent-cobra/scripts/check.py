#!/usr/bin/env python3
"""Clean-room independent verifier for hr-sep-fsa-underspent-cobra."""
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
    def fn_c_fsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        for k in ("employee_id", "ytd_deductions_cents", "approved_claims_cents"):
            if k not in d:
                return u.need(tid, [k for k in ("employee_id", "ytd_deductions_cents", "approved_claims_cents") if k not in d])
        eid = u.str_id(d.get("employee_id"))
        ded = u.int_in(d.get("ytd_deductions_cents"), 0, 10 ** 12)
        clm = u.int_in(d.get("approved_claims_cents"), 0, 10 ** 12)
        if eid is None or ded is None or clm is None:
            return u.inv(tid, "BAD_FIELD")
        ok = ded > clm
        rem = ded - clm if ok else 0
        return {"remaining_cents": rem, "underspent": ok, "employee_id": eid, "status": "valid", "task_id": tid}

    def fn_c_garden(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("employee_id", "as_of", "garden_leave_end", "base_pay_cents", "benefits_continue", "accrual_excluded")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        eid = u.str_id(d.get("employee_id"))
        as_of = u.parse_date(d.get("as_of"))
        end = u.parse_date(d.get("garden_leave_end"))
        pay = u.int_in(d.get("base_pay_cents"), 0, 10 ** 12)
        ben = d.get("benefits_continue")
        acc = d.get("accrual_excluded")
        if type(ben) is not bool or type(acc) is not bool:
            return u.inv(tid, "BAD_BOOL")
        if eid is None or as_of is None or end is None or pay is None:
            return u.inv(tid, "BAD_FIELD")
        on = as_of <= end
        return {"accrual_excluded": acc, "benefits_continue": bool(ben and on),
                "active_base_pay_cents": pay if on else 0, "on_garden_leave": on,
                "employee_id": eid, "status": "valid", "task_id": tid}

    def fn_c_iso(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        import datetime
        if "grants" in d and d.get("grants") is not None:
            src, csv = d.get("grants"), type(d.get("grants")) is str
        elif "grants_csv" in d and d.get("grants_csv") is not None:
            src, csv = d.get("grants_csv"), True
        else:
            return u.need(tid, ["grants", "grants_csv"])
        if csv:
            if type(src) is not str:
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(src, ("employee_id", "grant_id", "last_day", "shares"), max_rows=50)
            if rows is None:
                return u.inv(tid, "BAD_CSV")
        elif type(src) is list:
            rows = src
        else:
            return u.inv(tid, "BAD_ROWS")
        out, seen = [], set()
        for row in rows:
            if csv:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "BAD_CSV")
                eid, gid, ld, sh = u.str_id(row[0]), u.str_id(row[1]), u.parse_date(row[2]), u.csv_int(row[3], 1, 10 ** 9)
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "BAD_ROWS")
                if not all(k in row for k in ("employee_id", "grant_id", "last_day", "shares")):
                    return u.inv(tid, "BAD_ROWS")
                eid, gid, ld = u.str_id(row.get("employee_id")), u.str_id(row.get("grant_id")), u.parse_date(row.get("last_day"))
                sh = u.int_in(row.get("shares"), 1, 10 ** 9)
            if eid is None or gid is None or ld is None or sh is None:
                return u.inv(tid, "BAD_FIELD")
            if gid in seen:
                return u.inv(tid, "DUP_GRANT")
            seen.add(gid)
            out.append({"grant_id": gid, "employee_id": eid, "shares": sh,
                        "iso_expiry": (ld + datetime.timedelta(days=90)).isoformat(),
                        "nso_conversion": (ld + datetime.timedelta(days=91)).isoformat()})
        return {"count": len(out), "grants": out, "status": "valid", "task_id": tid}

    def fn_c_nlrb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("template_id", "clause_text", "has_sec7_carveout", "supervisory_role")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        tpl = u.str_id(d.get("template_id"))
        txt = u.str_id(d.get("clause_text"))
        carve = d.get("has_sec7_carveout")
        sup = d.get("supervisory_role")
        if type(carve) is not bool or type(sup) is not bool:
            return u.inv(tid, "BAD_BOOL")
        if tpl is None or txt is None:
            return u.inv(tid, "BAD_FIELD")
        low = txt.lower()
        broad = ("confiden" in low) or ("disparag" in low)
        return {"flagged": bool(broad and not carve and not sup), "supervisory_exempt": sup,
                "sec7_carveout": carve, "broad": broad, "template_id": tpl,
                "status": "valid", "task_id": tid}

    def fn_c_ny(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        import datetime
        if "employees" in d and d.get("employees") is not None:
            src, csv = d.get("employees"), type(d.get("employees")) is str
        elif "employees_csv" in d and d.get("employees_csv") is not None:
            src, csv = d.get("employees_csv"), True
        else:
            return u.need(tid, ["employees", "employees_csv"])
        if csv:
            if type(src) is not str:
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(src, ("employee_id", "termination_date", "notice_date", "benefit_cancel_date", "written_notice"), max_rows=50)
            if rows is None:
                return u.inv(tid, "BAD_CSV")
        elif type(src) is list:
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
                if not all(k in row for k in ("employee_id", "termination_date", "notice_date", "benefit_cancel_date", "written_notice")):
                    return u.inv(tid, "BAD_ROWS")
                eid = u.str_id(row.get("employee_id"))
                term, notice, bc = u.parse_date(row.get("termination_date")), u.parse_date(row.get("notice_date")), u.parse_date(row.get("benefit_cancel_date"))
                wr = row.get("written_notice")
                if type(wr) is not bool:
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
            out.append({"employee_id": eid, "termination_date": term.isoformat(), "notice_date": notice.isoformat(),
                        "benefit_cancel_date": bc.isoformat(), "due_date": due.isoformat(),
                        "written_notice": wr, "compliant": bool(wr and term <= notice <= due)})
        return {"count": len(out), "employees": out, "status": "valid", "task_id": tid}

    CHECK_FNS = {
        "hr-sep-fsa-underspent-cobra": fn_c_fsa,
        "hr-sep-garden-leave-payroll": fn_c_garden,
        "hr-sep-iso-90d-ptew-expiry": fn_c_iso,
        "hr-sep-nlrb-mclaren-lint": fn_c_nlrb,
        "hr-sep-ny-6day-benefit-notice": fn_c_ny,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_wasi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_fields = []
        for name in ("employee_id", "days_of_service"):
            if d.get(name) is None:
                need_fields.append(name)
        csv_present = d.get("hours_worked_csv") is not None
        json_present = d.get("hours_worked") is not None
        if not csv_present and not json_present:
            need_fields.append("hours_worked")
        if need_fields:
            return u.need(tid, need_fields)
        if u.str_id(d.get("employee_id")) is None:
            return u.inv(tid, "invalid_input")
        days = u.int_in(d.get("days_of_service"), 0, 36500)
        if days is None:
            return u.inv(tid, "invalid_input")
        vals = []
        if csv_present:
            raw = d.get("hours_worked_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("hours_worked",), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 1:
                    return u.inv(tid, "invalid_input")
                if not isinstance(row[0], str):
                    return u.inv(tid, "invalid_input")
                if row[0] == "hours_worked":
                    continue
                v = u.csv_int(row[0], 0, 1000)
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
        if len(vals) == 0:
            return u.inv(tid, "invalid_input")
        total = sum(vals)
        accrued = total // 40
        eligible = days >= 90
        carry = accrued if accrued <= 40 else 40
        return {"task_id": tid, "status": "valid", "accrued_hours": accrued, "usage_eligible": eligible,
                "usable_hours": accrued if eligible else 0, "next_year_carryover_hours": carry}

    def fn_check_std(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = []
        for name in ("employee_id", "claim_id", "claim_type", "pto_balance_cents"):
            if d.get(name) is None:
                req.append(name)
        csv_present = d.get("weekly_salary_cents_csv") is not None
        json_present = d.get("weekly_salary_cents") is not None
        if not csv_present and not json_present:
            req.append("weekly_salary_cents")
        if req:
            return u.need(tid, req)
        ct = d.get("claim_type")
        if (not isinstance(ct, str)) or ct not in ("illness", "accident"):
            return u.inv(tid, "invalid_input")
        if u.str_id(d.get("employee_id")) is None or u.str_id(d.get("claim_id")) is None:
            return u.inv(tid, "invalid_input")
        pto = u.int_in(d.get("pto_balance_cents"), 0, 1000000000)
        if pto is None:
            return u.inv(tid, "invalid_input")
        vals = []
        if csv_present:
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
                val = u.csv_int(cell, 0, 1000000000)
                if val is None:
                    return u.inv(tid, "invalid_input")
                vals.append(val)
        else:
            val = u.int_in(d.get("weekly_salary_cents"), 0, 1000000000)
            if val is None:
                return u.inv(tid, "invalid_input")
            vals.append(val)
        if len(vals) == 0:
            return u.inv(tid, "invalid_input")
        salary = sum(vals)
        elim = 7 if ct == "illness" else 0
        std = u.div_he(salary * 60, 100)
        remain = salary - std
        bridge = remain if remain < pto else pto
        return {"task_id": tid, "status": "valid", "elimination_days": elim, "std_weekly_cents": std,
                "pto_bridge_cents": bridge, "shortfall_cents": remain - bridge}

    def fn_check_med(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for name in ("employee_id", "prior_ytd_cents", "current_pay_cents"):
            if d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("employee_id")) is None:
            return u.inv(tid, "invalid_input")
        prior = u.int_in(d.get("prior_ytd_cents"), 0, 1000000000000)
        cur = u.int_in(d.get("current_pay_cents"), 0, 1000000000000)
        if prior is None or cur is None:
            return u.inv(tid, "invalid_input")
        limit = 20000000
        total = cur + prior
        already = prior if prior > limit else limit
        slice_amt = total - already if total > already else 0
        tax = u.div_he(slice_amt * 9, 1000)
        return {"task_id": tid, "status": "valid", "taxable_slice_cents": slice_amt,
                "employee_tax_cents": tax, "employer_tax_cents": 0, "ytd_after_cents": total}

    def fn_check_opt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_fields = []
        for name in ("employee_id", "city"):
            if d.get(name) is None:
                need_fields.append(name)
        csv_present = d.get("monthly_cents_csv") is not None
        json_present = d.get("monthly_cents") is not None
        if not csv_present and not json_present:
            need_fields.append("monthly_cents")
        if need_fields:
            return u.need(tid, need_fields)
        if u.str_id(d.get("employee_id")) is None:
            return u.inv(tid, "invalid_input")
        city = u.str_id(d.get("city"), cap=40)
        if city is None:
            return u.inv(tid, "invalid_input")
        vals = []
        if csv_present:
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
                val = u.csv_int(cell, 0, 1000000000)
                if val is None:
                    return u.inv(tid, "invalid_input")
                vals.append(val)
        else:
            arr = d.get("monthly_cents")
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for x in arr:
                val = u.int_in(x, 0, 1000000000)
                if val is None:
                    return u.inv(tid, "invalid_input")
                vals.append(val)
        if len(vals) == 0:
            return u.inv(tid, "invalid_input")
        total = sum(vals)
        qualifying = (city == "Denver" or city == "Aurora" or city == "Greenwood Village") and total >= 50000
        ee = 575 if qualifying else 0
        er = 400 if qualifying else 0
        return {"task_id": tid, "status": "valid", "qualifying": qualifying,
                "ee_tax_cents": ee, "er_tax_cents": er, "total_tax_cents": ee + er, "monthly_total_cents": total}

    def fn_check_conv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for name in ("employee_id", "assigned_state", "home_state", "remote"):
            if d.get(name) is None:
                missing.append(name)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("employee_id")) is None:
            return u.inv(tid, "invalid_input")
        assigned = u.str_id(d.get("assigned_state"), cap=2)
        home = u.str_id(d.get("home_state"), cap=2)
        if assigned is None or home is None:
            return u.inv(tid, "invalid_input")
        if len(assigned) != 2 or len(home) != 2:
            return u.inv(tid, "invalid_input")
        valid_chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for ch in assigned + home:
            if ch not in valid_chars:
                return u.inv(tid, "invalid_input")
        rv = d.get("remote")
        remote = rv if type(rv) is bool else u.csv_bool(rv)
        if remote is None:
            return u.inv(tid, "invalid_input")
        convenience = {"NY", "DE", "NE", "NJ", "CT", "PA"}
        applies = bool(remote and assigned in convenience and home != assigned)
        return {"task_id": tid, "status": "valid", "convenience_rule_flag": applies,
                "dual_state_withholding_review": applies, "withholding_states": 2 if applies else 1}

    CHECK_FNS = {
        "hr-sick-wa-unlimited-accrual": fn_check_wasi,
        "hr-std-elimination-salary-coord": fn_check_std,
        "hr-tax-addl-medicare-200k": fn_check_med,
        "hr-tax-co-opt-head-tax-split": fn_check_opt,
        "hr-tax-convenience-rule-audit": fn_check_conv,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_fica(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = []
        for f in ("visa_type", "role", "entry_year", "pay_year", "wages_cents"):
            if f not in d or d[f] is None:
                need.append(f)
        if need:
            return u.need(tid, need)
        vt, role = d["visa_type"], d["role"]
        if not isinstance(vt, str) or (vt != "F-1" and vt != "J-1"):
            return u.inv(tid, "bad_field")
        if not isinstance(role, str) or (role != "student" and role != "scholar"):
            return u.inv(tid, "bad_field")
        ey = u.int_in(d["entry_year"], 1900, 2100)
        py = u.int_in(d["pay_year"], 1900, 2100)
        w = u.int_in(d["wages_cents"], 0, 10 ** 12)
        if ey is None or py is None or w is None or py < ey:
            return u.inv(tid, "bad_field")
        limit = 2 if role == "scholar" else 5
        exempt = py - ey < limit
        if exempt:
            ss, med = 0, 0
        else:
            ss = u.div_he(w * 62, 1000)
            med = u.div_he(w * 145, 10000)
        return {"task_id": tid, "status": "valid", "calendar_year_index": py - ey + 1,
                "exempt_limit_years": limit, "fica_exempt": exempt,
                "social_security_cents": ss, "medicare_cents": med,
                "total_fica_cents": ss + med}

    def fn_check_feie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("tax_year", "days_abroad", "foreign_wages_cents", "form673_submitted"):
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        y = u.int_in(d["tax_year"], 1900, 2100)
        n = u.int_in(d["days_abroad"], 0, 366)
        w = u.int_in(d["foreign_wages_cents"], 0, 10 ** 12)
        b = d["form673_submitted"]
        if y is None or n is None or w is None or not isinstance(b, bool):
            return u.inv(tid, "bad_field")
        ok = n >= 330
        susp = ok and b
        return {"task_id": tid, "status": "valid", "presence_test_met": ok,
                "withholding_suspended": susp,
                "days_short": (330 - n) if n < 330 else 0,
                "federal_withholding_cents": 0 if susp else u.div_he(w * 22, 100)}

    def fn_check_giftcard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        jmode = "awards" in d and d["awards"] is not None
        cmode = "awards_csv" in d and d["awards_csv"] is not None
        if jmode and cmode:
            return u.inv(tid, "bad_field")
        if not jmode and not cmode:
            return u.need(tid, ["awards"])
        raw_items = []
        if cmode:
            raw = d["awards_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            rows = u.parse_csv(raw, ("kind", "amount_cents", "de_minimis_claimed"), 50)
            if rows is None:
                return u.inv(tid, "bad_field")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 3:
                    return u.inv(tid, "bad_field")
                k = u.str_id(r[0], 20)
                a = u.csv_int(r[1], 0, 10 ** 12)
                c = u.csv_bool(r[2])
                if k is None or a is None or c is None:
                    return u.inv(tid, "bad_field")
                if k != "gift_card" and k != "cash_prize" and k != "noncash_award":
                    return u.inv(tid, "bad_field")
                raw_items.append((k, a, c))
        else:
            arr = d["awards"]
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "bad_field")
            for it in arr:
                if not isinstance(it, dict) or "kind" not in it or "amount_cents" not in it or "de_minimis_claimed" not in it:
                    return u.inv(tid, "bad_field")
                k = it["kind"]
                if not isinstance(k, str) or (k != "gift_card" and k != "cash_prize" and k != "noncash_award"):
                    return u.inv(tid, "bad_field")
                a = u.int_in(it["amount_cents"], 0, 10 ** 12)
                c = it["de_minimis_claimed"]
                if a is None or not isinstance(c, bool):
                    return u.inv(tid, "bad_field")
                raw_items.append((k, a, c))
        total = 0
        taxable_n = 0
        bad_claims = 0
        for k, a, c in raw_items:
            is_cash = k == "gift_card" or k == "cash_prize"
            if is_cash or a > 2500:
                total += a
                taxable_n += 1
            if is_cash and c:
                bad_claims += 1
        return {"task_id": tid, "status": "valid", "item_count": len(raw_items),
                "taxable_count": taxable_n, "taxable_total_cents": total,
                "deminimis_violation_count": bad_claims, "all_de_minimis_ok": bad_claims == 0}

    def fn_check_gtl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("basic_coverage_cents", "supplemental_coverage_cents", "age", "months_covered", "employee_paid_cents"):
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        b = u.int_in(d["basic_coverage_cents"], 0, 10 ** 12)
        s = u.int_in(d["supplemental_coverage_cents"], 0, 10 ** 12)
        a = u.int_in(d["age"], 0, 120)
        m = u.int_in(d["months_covered"], 1, 12)
        p = u.int_in(d["employee_paid_cents"], 0, 10 ** 12)
        if b is None or s is None or a is None or m is None or p is None:
            return u.inv(tid, "bad_field")
        if a <= 24:
            r = 5
        elif a <= 29:
            r = 6
        elif a <= 34:
            r = 8
        elif a <= 39:
            r = 9
        elif a <= 44:
            r = 10
        elif a <= 49:
            r = 15
        elif a <= 54:
            r = 23
        elif a <= 59:
            r = 43
        elif a <= 64:
            r = 66
        elif a <= 69:
            r = 127
        else:
            r = 206
        ex = (b + s) - 5_000_000
        if ex < 0:
            ex = 0
        t1 = u.div_he(ex * r * m, 100000)
        return {"task_id": tid, "status": "valid", "rate_cents_per_1000_month": r,
                "excess_coverage_cents": ex, "table1_cost_cents": t1,
                "box12c_cents": max(0, t1 - p)}

    def fn_check_ky(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("jurisdiction", "residency", "wages_cents", "work_days_in_jurisdiction", "total_work_days"):
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        jur, res = d["jurisdiction"], d["residency"]
        if not isinstance(jur, str) or (jur != "boone_county" and jur != "kenton_county"):
            return u.inv(tid, "bad_field")
        if not isinstance(res, str) or (res != "resident" and res != "nonresident"):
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
            base = min(w, cap)
        else:
            base = min(u.div_he(w * wd, td), cap)
        return {"task_id": tid, "status": "valid", "rate_bp": rate,
                "wage_cap_cents": cap, "taxable_wages_cents": base,
                "occupational_tax_cents": u.div_he(base * rate, 10000)}

    CHECK_FNS = {
        "hr-tax-f1-j1-fica-exempt-audit": fn_check_fica,
        "hr-tax-foreign-earned-911-audit": fn_check_feie,
        "hr-tax-imputed-giftcard-deminimis": fn_check_giftcard,
        "hr-tax-imputed-life-gtl-sec79": fn_check_gtl,
        "hr-tax-ky-local-occ-license": fn_check_ky,
    }
    return CHECK_FNS


def _init_b3():
    T0 = "hr-tax-nra-notice1392-treaty"

    T1 = "hr-tax-ohio-municipal-jedd"

    T2 = "hr-tax-or-transit-trmet-ltd"

    T3 = "hr-tax-pa-act32-eit-psd-match"

    T4 = "hr-tax-pa-lst-52-pro-rata"

    ALLOWED_FIELDS[T4].add("employees_csv")

    def fn_check_nra(tid, d, u):
        eid = u.str_id(d.get("employee_id"), 40)
        if not eid:
            return u.inv(tid, "bad_employee_id")
        tax_year = u.int_in(d.get("tax_year"), 2000, 2100)
        if tax_year is None:
            return u.inv(tid, "bad_tax_year")
        pay_date = u.parse_date(d.get("pay_date"))
        if pay_date is None:
            return u.inv(tid, "bad_pay_date")
        gross = u.int_in(d.get("gross_wages_cents"), 0, 10 ** 12)
        if gross is None:
            return u.inv(tid, "bad_gross_wages")
        exempt = u.int_in(d.get("treaty_exempt_cents"), 0, 10 ** 12)
        if exempt is None:
            return u.inv(tid, "bad_treaty_exempt")
        form_year = u.int_in(d.get("form8233_year"), 2000, 2100)
        if form_year is None:
            return u.inv(tid, "bad_form8233")
        india = d.get("is_india_student")
        if type(india) is not bool:
            return u.inv(tid, "bad_india_flag")
        fit_bp = u.int_in(d.get("fit_rate_bp"), 0, 5000)
        if fit_bp is None:
            return u.inv(tid, "bad_fit_rate")
        if pay_date.year != tax_year:
            return u.inv(tid, "year_mismatch")
        if form_year > tax_year:
            return u.inv(tid, "form_year_future")
        if exempt > gross:
            return u.inv(tid, "exempt_gt_gross")
        active = form_year == tax_year
        effective = exempt if active else 0
        add_back = 0 if india else effective
        fit_base = gross - effective + add_back
        withheld = u.div_he(fit_base * fit_bp, 10000)
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "treaty_status": "active" if active else "expired",
                "effective_exempt_cents": effective,
                "notice1392_addback_cents": add_back,
                "fit_withholding_cents": withheld}

    def fn_check_ohio(tid, d, u):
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
        work_bp = u.int_in(d.get("work_rate_bp"), 0, 500)
        if work_bp is None:
            return u.inv(tid, "bad_work_rate")
        live_bp = u.int_in(d.get("live_rate_bp"), 0, 500)
        if live_bp is None:
            return u.inv(tid, "bad_live_rate")
        wages = u.int_in(d.get("wages_cents"), 0, 10 ** 12)
        if wages is None:
            return u.inv(tid, "bad_wages")
        same = work_city == live_city
        if same:
            res_tax = u.div_he(wages * live_bp, 10000)
            work_w = res_tax
            credit = 0
            res_bal = 0
            total = res_tax
        else:
            work_w = u.div_he(wages * work_bp, 10000) if days > 20 else 0
            res_tax = u.div_he(wages * live_bp, 10000)
            credit = min(work_w, res_tax, u.div_he(wages * min(work_bp, live_bp), 10000))
            res_bal = res_tax - credit
            total = work_w + res_bal
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "occasional_entrant": (not same and days <= 20),
                "work_withholding_cents": work_w, "resident_tax_cents": res_tax,
                "resident_credit_cents": credit, "resident_balance_cents": res_bal,
                "total_withheld_cents": total}

    def fn_check_or(tid, d, u):
        trim_zips = ("97201", "97204", "97205", "97209", "97214", "97220", "97230",
                     "97232", "97239", "97005", "97006", "97030", "97060", "97123", "97124")
        ltd_zips = ("97401", "97402", "97404", "97405", "97408", "97424", "97477", "97478")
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
        if zp in trim_zips:
            district, per_million = "TriMet", 73
        elif zp in ltd_zips:
            district, per_million = "Lane Transit District", 70
        else:
            district, per_million = "none", 0
        statewide = u.div_he(wages * 10, 10000)
        employer = u.div_he(wages * per_million, 1000000)
        return {"task_id": tid, "status": "valid", "employee_id": eid, "work_zip": zp,
                "transit_district": district,
                "statewide_transit_tax_cents": statewide,
                "employer_payroll_tax_cents": employer,
                "total_tax_cents": statewide + employer}

    def fn_check_pa32(tid, d, u):
        eid = u.str_id(d.get("employee_id"), 40)
        if eid is None:
            return u.inv(tid, "bad_employee_id")
        home = u.str_id(d.get("home_psd"), 6)
        if home is None or len(home) != 6 or not all("0" <= c <= "9" for c in home):
            return u.inv(tid, "bad_home_psd")
        work = u.str_id(d.get("work_psd"), 6)
        if work is None or len(work) != 6 or not all("0" <= c <= "9" for c in work):
            return u.inv(tid, "bad_work_psd")
        home_bp = u.int_in(d.get("home_rate_bp"), 0, 400)
        if home_bp is None:
            return u.inv(tid, "bad_home_rate")
        work_bp = u.int_in(d.get("work_rate_bp"), 0, 400)
        if work_bp is None:
            return u.inv(tid, "bad_work_rate")
        wages = u.int_in(d.get("wages_cents"), 0, 10 ** 12)
        if wages is None:
            return u.inv(tid, "bad_wages")
        res_tax = u.div_he(wages * home_bp, 10000)
        work_tax = u.div_he(wages * work_bp, 10000)
        if home == work:
            nonres, credit, balance, total, high = 0, 0, 0, res_tax, home_bp
        else:
            nonres = work_tax
            credit = res_tax if res_tax < work_tax else work_tax
            balance = res_tax - credit
            total = nonres + balance
            high = home_bp if home_bp >= work_bp else work_bp
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "home_psd": home, "work_psd": work,
                "resident_eit_cents": res_tax, "nonresident_eit_cents": nonres,
                "resident_credit_cents": credit, "resident_balance_cents": balance,
                "total_eit_cents": total, "tcd_remittance_cents": total,
                "higher_rate_bp": high}

    def fn_check_lst(tid, d, u):
        header = ("employee_id", "annual_wages_cents", "exempt_cert", "ytd_lst_cents")
        periods = u.int_in(d.get("pay_periods"), 1, 52)
        if periods is None:
            return u.inv(tid, "bad_periods")
        parsed = []
        if "employees_csv" in d:
            rows = u.parse_csv(d.get("employees_csv"), header, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                eid = u.str_id(r[0], 40)
                wages = u.csv_int(r[1], 0, 10 ** 12)
                cert = u.csv_bool(r[2])
                ytd = u.csv_int(r[3], 0, 5200)
                if eid is None or wages is None or cert is None or ytd is None:
                    return u.inv(tid, "bad_csv")
                parsed.append((eid, wages, cert, ytd))
        else:
            emps = d.get("employees")
            if type(emps) is not list or len(emps) < 1 or len(emps) > 50:
                return u.inv(tid, "bad_employees")
            need_keys = {"employee_id", "annual_wages_cents", "exempt_cert", "ytd_lst_cents"}
            for r in emps:
                if type(r) is not dict or set(r.keys()) != need_keys:
                    return u.inv(tid, "bad_employees")
                eid = u.str_id(r.get("employee_id"), 40)
                wages = u.int_in(r.get("annual_wages_cents"), 0, 10 ** 12)
                cert = r.get("exempt_cert")
                ytd = u.int_in(r.get("ytd_lst_cents"), 0, 5200)
                if eid is None or wages is None or type(cert) is not bool or ytd is None:
                    return u.inv(tid, "bad_employees")
                parsed.append((eid, wages, cert, ytd))
        per = u.div_he(5200, periods)
        results = []
        total = 0
        for eid, wages, cert, ytd in parsed:
            if cert and wages >= 1200000:
                return u.inv(tid, "exemption_over_12k")
            is_exempt = bool(cert and wages < 1200000)
            if is_exempt:
                w = 0
            else:
                cap_left = 5200 - ytd
                if cap_left < 0:
                    cap_left = 0
                w = min(per, cap_left)
            total += w
            results.append({"employee_id": eid, "exempt": is_exempt,
                            "withheld_cents": w, "new_ytd_lst_cents": ytd + w})
        return {"task_id": tid, "status": "valid", "pay_periods": periods,
                "per_period_cents": per, "total_withheld_cents": total,
                "employees": results}

    CHECK_FNS = {T0: fn_check_nra, T1: fn_check_ohio, T2: fn_check_or,
                 T3: fn_check_pa32, T4: fn_check_lst}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Terminated employee Healthcare FSA YTD ledger to COBRA eligibility QA": "hr-sep-fsa-underspent-cobra",
  "Executive/garden-leave notice agreements to active-status payroll run": "hr-sep-garden-leave-payroll",
  "Terminated option holders CSV to 90-day ISO post-term exercise expiry": "hr-sep-iso-90d-ptew-expiry",
  "Separation agreement templates to NLRB McLaren Macomb confidentiality QA": "hr-sep-nlrb-mclaren-lint",
  "NY terminated employees CSV to Labor Law §195(6) 5-working-day notice": "hr-sep-ny-6day-benefit-notice",
  "WA non-exempt hours worked CSV to 1h/40h sick leave & 40h carryover": "hr-sick-wa-unlimited-accrual",
  "Short-term disability claims CSV to 7/14-day elimination & PTO bridge": "hr-std-elimination-salary-coord",
  "YTD FICA wages crossing $200,000 threshold to 0.9% Additional Medicare": "hr-tax-addl-medicare-200k",
  "Denver/Aurora/Greenwood Village monthly work CSV to CO OPT head tax": "hr-tax-co-opt-head-tax-split",
  "Remote worker home-vs-assigned-office states to convenience-rule audit": "hr-tax-convenience-rule-audit",
  "F-1/J-1 OPT/CPT visa entry year & payroll log to IRC §3121(b)(19) FICA": "hr-tax-f1-j1-fica-exempt-audit",
  "Expat physical-presence day calendar + payroll to §911 Form 673 check": "hr-tax-foreign-earned-911-audit",
  "Spot-award gift cards & cash prizes CSV to zero-de-minimis payroll tax": "hr-tax-imputed-giftcard-deminimis",
  "Basic + supplemental employer-paid life >$50k to IRC §79 Table I tax": "hr-tax-imputed-life-gtl-sec79",
  "Kentucky employee county/city work logs to KY occupational license tax": "hr-tax-ky-local-occ-license",
  "Nonresident alien employee payroll + Form 8233 to Notice 1392 add-back": "hr-tax-nra-notice1392-treaty",
  "Ohio employee work/live municipality & JEDD logs to RITA/CCA tax split": "hr-tax-ohio-municipal-jedd",
  "Oregon payroll ZIPs + employee wages to OR Statewide Transit & TriMet": "hr-tax-or-transit-trmet-ltd",
  "Pennsylvania employee home/work PSD codes to Act 32 EIT higher-rate tax": "hr-tax-pa-act32-eit-psd-match",
  "Pennsylvania municipal Local Services Tax CSV to $1/wk & $12k exemption": "hr-tax-pa-lst-52-pro-rata"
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
                return ["FIX: unknown workflow slug. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow slug; match the opening Subject/Ticket/Memo/Work Request title line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed bullet key, or wrong JSON type.{cnt_hint} Copy ONLY the exact bullet keys from the memo; never invent keys from the title."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY bullet from the memo verbatim."]
        return [f"FIX: extracted payload disagrees with the memo bullets.{cnt_hint} Copy every bullet key and value verbatim without inventing, dropping, renaming, or reformatting."]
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
