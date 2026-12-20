#!/usr/bin/env python3
"""Clean-room independent verifier for hr-401k-415c-annual-additions."""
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
  "hr-401k-415c-annual-additions": "hr-401k-415c-annual-additions",
  "hr-401k-auto-escalate-eaca": "hr-401k-auto-escalate-eaca",
  "hr-401k-deferral-super-catchup": "hr-401k-deferral-super-catchup",
  "hr-401k-loan-repayment-sched": "hr-401k-loan-repayment-sched",
  "hr-401k-prior-employer-402g": "hr-401k-prior-employer-402g",
  "hr-aca-lookback-stability-calc": "hr-aca-lookback-stability-calc",
  "hr-aca-special-unpaid-leave-501h": "hr-aca-special-unpaid-leave-501h",
  "hr-aca-state-mandate-ca-nj-ma": "hr-aca-state-mandate-ca-nj-ma",
  "hr-aca-tin-mismatch-972cg-fix": "hr-aca-tin-mismatch-972cg-fix",
  "hr-aca-w2-box1-safe-harbor-qa": "hr-aca-w2-box1-safe-harbor-qa",
  "hr-cobra-state-mini-calcobra": "hr-cobra-state-mini-calcobra",
  "hr-comp-col-stipend-tax-grossup": "hr-comp-col-stipend-tax-grossup",
  "hr-comp-compression-new-vs-vet": "hr-comp-compression-new-vs-vet",
  "hr-comp-exempt-floor-jan1-audit": "hr-comp-exempt-floor-jan1-audit",
  "hr-comp-minimum-wage-jan1-bump": "hr-comp-minimum-wage-jan1-bump",
  "hr-tax-state-pfml-sdi-rates": "hr-tax-state-pfml-sdi-rates",
  "hr-tax-state-reciprocity-qa": "hr-tax-state-reciprocity-qa",
  "hr-tax-traveling-workday-split": "hr-tax-traveling-workday-split",
  "hr-tax-w2-box-reconcile": "hr-tax-w2-box-reconcile",
  "hr-tax-w2-box12-dd-health-cost": "hr-tax-w2-box12-dd-health-cost"
}
REQ_FIELDS = {
  "hr-401k-415c-annual-additions": [
    "rows"
  ],
  "hr-401k-auto-escalate-eaca": [
    "cohort",
    "cap",
    "as_of"
  ],
  "hr-401k-deferral-super-catchup": [
    "ytd",
    "dob",
    "year",
    "proposed"
  ],
  "hr-401k-loan-repayment-sched": [
    "id",
    "principal",
    "apr_bp",
    "periods",
    "paid",
    "payment",
    "missed",
    "due"
  ],
  "hr-401k-prior-employer-402g": [
    "prior",
    "ytd",
    "year"
  ],
  "hr-aca-lookback-stability-calc": [
    "measurement_start",
    "measurement_end",
    "stability_start",
    "stability_end"
  ],
  "hr-aca-special-unpaid-leave-501h": [
    "measurement_weeks",
    "worked_hours",
    "leave_type",
    "leave_weeks",
    "leave_hours"
  ],
  "hr-aca-state-mandate-ca-nj-ma": [
    "residence_state",
    "employer_state",
    "full_time_employees",
    "coverage_offered"
  ],
  "hr-aca-tin-mismatch-972cg-fix": [
    "rejection_code",
    "tin_status",
    "first_solicitation_date",
    "second_solicitation_date",
    "notice_date"
  ],
  "hr-aca-w2-box1-safe-harbor-qa": [
    "box1_wages_cents",
    "months_employed",
    "monthly_premium_cents",
    "rate_bp"
  ],
  "hr-cobra-state-mini-calcobra": [
    "state",
    "employees",
    "months"
  ],
  "hr-comp-col-stipend-tax-grossup": [
    "plan_type",
    "monthly_cents",
    "receipt_cents"
  ],
  "hr-comp-compression-new-vs-vet": [
    "employees"
  ],
  "hr-comp-exempt-floor-jan1-audit": [
    "employees"
  ],
  "hr-comp-minimum-wage-jan1-bump": [
    "roster"
  ],
  "hr-tax-state-pfml-sdi-rates": [
    "rows"
  ],
  "hr-tax-state-reciprocity-qa": [
    "live_state",
    "work_state",
    "cert_valid",
    "work_withheld"
  ],
  "hr-tax-traveling-workday-split": [
    "wages_cents",
    "days"
  ],
  "hr-tax-w2-box-reconcile": [
    "rows"
  ],
  "hr-tax-w2-box12-dd-health-cost": [
    "rows"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-401k-415c-annual-additions": [
    "rows",
    "rows_csv"
  ],
  "hr-401k-auto-escalate-eaca": [
    "as_of",
    "cap",
    "cohort",
    "optouts",
    "withdrawals"
  ],
  "hr-401k-deferral-super-catchup": [
    "dob",
    "proposed",
    "year",
    "ytd"
  ],
  "hr-401k-loan-repayment-sched": [
    "apr_bp",
    "due",
    "id",
    "missed",
    "paid",
    "payment",
    "periods",
    "principal"
  ],
  "hr-401k-prior-employer-402g": [
    "prior",
    "year",
    "ytd"
  ],
  "hr-aca-lookback-stability-calc": [
    "hours_csv",
    "hours_rows",
    "measurement_end",
    "measurement_start",
    "stability_end",
    "stability_start"
  ],
  "hr-aca-special-unpaid-leave-501h": [
    "leave_hours",
    "leave_type",
    "leave_weeks",
    "measurement_weeks",
    "worked_hours"
  ],
  "hr-aca-state-mandate-ca-nj-ma": [
    "coverage_offered",
    "employer_state",
    "full_time_employees",
    "residence_state"
  ],
  "hr-aca-tin-mismatch-972cg-fix": [
    "first_solicitation_date",
    "notice_date",
    "rejection_code",
    "second_solicitation_date",
    "tin_status"
  ],
  "hr-aca-w2-box1-safe-harbor-qa": [
    "box1_wages_cents",
    "monthly_premium_cents",
    "months_employed",
    "rate_bp"
  ],
  "hr-cobra-state-mini-calcobra": [
    "employees",
    "months",
    "state"
  ],
  "hr-comp-col-stipend-tax-grossup": [
    "monthly_cents",
    "plan_type",
    "receipt_cents"
  ],
  "hr-comp-compression-new-vs-vet": [
    "employees",
    "employees_csv"
  ],
  "hr-comp-exempt-floor-jan1-audit": [
    "employees",
    "employees_csv"
  ],
  "hr-comp-minimum-wage-jan1-bump": [
    "roster",
    "roster_csv"
  ],
  "hr-tax-state-pfml-sdi-rates": [
    "rows",
    "rows_csv"
  ],
  "hr-tax-state-reciprocity-qa": [
    "cert_valid",
    "live_state",
    "work_state",
    "work_withheld"
  ],
  "hr-tax-traveling-workday-split": [
    "days",
    "wages_cents"
  ],
  "hr-tax-w2-box-reconcile": [
    "rows",
    "rows_csv"
  ],
  "hr-tax-w2-box12-dd-health-cost": [
    "rows",
    "rows_csv"
  ]
}.items()}
CSV_MODES = {
  "hr-401k-415c-annual-additions": [
    "rows",
    "rows_csv"
  ],
  "hr-aca-lookback-stability-calc": [
    "hours_rows",
    "hours_csv"
  ],
  "hr-comp-compression-new-vs-vet": [
    "employees",
    "employees_csv"
  ],
  "hr-comp-exempt-floor-jan1-audit": [
    "employees",
    "employees_csv"
  ],
  "hr-comp-minimum-wage-jan1-bump": [
    "roster",
    "roster_csv"
  ],
  "hr-tax-state-pfml-sdi-rates": [
    "rows",
    "rows_csv"
  ],
  "hr-tax-w2-box-reconcile": [
    "rows",
    "rows_csv"
  ],
  "hr-tax-w2-box12-dd-health-cost": [
    "rows",
    "rows_csv"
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
    def check_415c(tid, d, u):
        cap = 72000
        hdr = ("employee_id", "elective", "after_tax", "employer")
        items = []
        if "rows_csv" in d:
            raw = d.get("rows_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, hdr, max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for r in table:
                eid = u.str_id(r[0])
                v1 = u.csv_int(r[1], 0, 100000000)
                v2 = u.csv_int(r[2], 0, 100000000)
                v3 = u.csv_int(r[3], 0, 100000000)
                if eid is None:
                    return u.inv(tid, "bad_id")
                if v1 is None or v2 is None or v3 is None:
                    return u.inv(tid, "bad_amt")
                items.append((eid, v1, v2, v3))
        else:
            rows = d.get("rows")
            if type(rows) is not list:
                return u.inv(tid, "bad_shape")
            if len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_rows")
            need = ("employee_id", "elective", "after_tax", "employer")
            for row in rows:
                if type(row) is not dict:
                    return u.inv(tid, "bad_shape")
                if len(row) != 4 or any(k not in row for k in need):
                    return u.inv(tid, "bad_shape")
                eid = u.str_id(row["employee_id"])
                v1 = u.int_in(row["elective"], 0, 100000000)
                v2 = u.int_in(row["after_tax"], 0, 100000000)
                v3 = u.int_in(row["employer"], 0, 100000000)
                if eid is None:
                    return u.inv(tid, "bad_id")
                if v1 is None or v2 is None or v3 is None:
                    return u.inv(tid, "bad_amt")
                items.append((eid, v1, v2, v3))
        seen = set()
        total = 0
        for it in items:
            if it[0] in seen:
                return u.inv(tid, "dup_id")
            seen.add(it[0])
            total = total + it[1] + it[2] + it[3]
        if total > cap:
            return u.inv(tid, "over_cap")
        return {"task_id": tid, "status": "valid", "count": len(items), "total": total, "remaining": cap - total}

    def check_escalate(tid, d, u):
        cap = u.int_in(d.get("cap"), 10, 15)
        if cap is None:
            return u.inv(tid, "bad_num")
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_date")
        cohort = d.get("cohort")
        if type(cohort) is not list or len(cohort) < 1 or len(cohort) > 50:
            return u.inv(tid, "bad_shape") if type(cohort) is not list else u.inv(tid, "bad_rows")
        people = {}
        for row in cohort:
            if type(row) is not dict or len(row) != 3 or "id" not in row or "hire" not in row or "start" not in row:
                return u.inv(tid, "bad_shape")
            eid = u.str_id(row["id"])
            hire = u.parse_date(row["hire"])
            start = u.int_in(row["start"], 3, 10)
            if eid is None:
                return u.inv(tid, "bad_id")
            if hire is None:
                return u.inv(tid, "bad_date")
            if start is None:
                return u.inv(tid, "bad_num")
            if hire > as_of:
                return u.inv(tid, "bad_date")
            if eid in people:
                return u.inv(tid, "dup_id")
            people[eid] = (hire, start)
        opt = d.get("optouts", [])
        if opt is None:
            opt = []
        if type(opt) is not list or len(opt) > 50:
            return u.inv(tid, "bad_shape")
        opted = set()
        for row in opt:
            if type(row) is not dict or len(row) != 2 or "id" not in row or "date" not in row:
                return u.inv(tid, "bad_shape")
            oid = u.str_id(row["id"])
            od = u.parse_date(row["date"])
            if oid is None:
                return u.inv(tid, "bad_id")
            if od is None:
                return u.inv(tid, "bad_date")
            if od <= as_of:
                opted.add(oid)
        wd = d.get("withdrawals", [])
        if wd is None:
            wd = []
        if type(wd) is not list or len(wd) > 50:
            return u.inv(tid, "bad_shape")
        wrecs = []
        for row in wd:
            if type(row) is not dict or len(row) != 2 or "id" not in row or "date" not in row:
                return u.inv(tid, "bad_shape")
            wid = u.str_id(row["id"])
            wdt = u.parse_date(row["date"])
            if wid is None:
                return u.inv(tid, "bad_id")
            if wdt is None:
                return u.inv(tid, "bad_date")
            wrecs.append((wid, wdt))
        active = {}
        skipped = 0
        for eid, (hire, start) in people.items():
            if eid in opted:
                skipped += 1
            else:
                pct = start + (as_of.year - hire.year)
                active[eid] = (hire, pct if pct <= cap else cap)
        refund_ids = set()
        for wid, wdt in wrecs:
            if wid in active:
                hire = active[wid][0]
                if wdt >= hire and wdt <= as_of and (wdt - hire).days <= 90:
                    refund_ids.add(wid)
        enrolled = []
        for eid in sorted(active.keys()):
            hire, pct = active[eid]
            enrolled.append({"id": eid, "pct": pct, "eff": hire.isoformat(), "refund": eid in refund_ids})
        return {"task_id": tid, "status": "valid", "enrolled": enrolled, "skipped": skipped, "refunds": len(refund_ids)}

    def check_catchup(tid, d, u):
        ytd = u.int_in(d.get("ytd"), 0, 1000000)
        if ytd is None:
            return u.inv(tid, "bad_num")
        dob = u.parse_date(d.get("dob"))
        if dob is None:
            return u.inv(tid, "bad_date")
        year = u.int_in(d.get("year"), 2020, 2100)
        if year is None:
            return u.inv(tid, "bad_year")
        proposed = u.int_in(d.get("proposed"), 0, 100000)
        if proposed is None:
            return u.inv(tid, "bad_num")
        age = year - dob.year
        if age < 0:
            return u.inv(tid, "bad_dob")
        add = 0
        kind = "none"
        if age >= 50:
            if age <= 63 and age >= 60:
                add = 11250
                kind = "super60"
            else:
                add = 7500
                kind = "age50"
        limit = 23500 + add
        if ytd > limit:
            return u.inv(tid, "over_limit")
        room = limit - ytd
        allowed = proposed if proposed < room else room
        new_ytd = ytd + allowed
        return {"task_id": tid, "status": "valid", "limit": limit, "allowed": allowed, "new_ytd": new_ytd, "remaining": limit - new_ytd, "catchup": kind}

    def check_loan(tid, d, u):
        lid = u.str_id(d.get("id"))
        if lid is None:
            return u.inv(tid, "bad_id")
        principal = u.int_in(d.get("principal"), 1, 10000000)
        apr_bp = u.int_in(d.get("apr_bp"), 0, 3000)
        periods = u.int_in(d.get("periods"), 1, 600)
        paid = u.int_in(d.get("paid"), 0, 600)
        payment = u.int_in(d.get("payment"), 1, 10000000)
        missed = d.get("missed")
        due = u.parse_date(d.get("due"))
        if principal is None or apr_bp is None or periods is None or paid is None or payment is None:
            return u.inv(tid, "bad_num")
        if type(missed) is not bool:
            return u.inv(tid, "bad_bool")
        if due is None:
            return u.inv(tid, "bad_date")
        if paid > periods:
            return u.inv(tid, "bad_paid")
        bal = principal
        n = 0
        for i in range(paid):
            if bal <= 0:
                break
            int_amt = u.div_he(bal * apr_bp, 120000)
            bal = bal + int_amt - payment
            n = i + 1
            if bal < 0:
                bal = 0
        if bal > 0 and paid >= periods:
            return u.inv(tid, "short_term")
        state = "paid_off" if bal <= 0 else "active"
        cure = None
        if missed:
            q = (due.month - 1) // 3 + 1
            nq = q % 4 + 1
            yy = due.year + (1 if nq == 1 else 0)
            mm = 3 * nq
            dd = 31 if nq == 1 or nq == 4 else 30
            cure = "%04d-%02d-%02d" % (yy, mm, dd)
        return {"task_id": tid, "status": "valid", "balance": bal, "payment": payment, "state": state, "applied": n, "excess": paid - n, "cure": cure}

    def check_prior(tid, d, u):
        prior = u.int_in(d.get("prior"), 0, 1000000)
        if prior is None:
            return u.inv(tid, "bad_num")
        ytd = u.int_in(d.get("ytd"), 0, 1000000)
        if ytd is None:
            return u.inv(tid, "bad_num")
        year = u.int_in(d.get("year"), 2020, 2100)
        if year is None:
            return u.inv(tid, "bad_year")
        limit = 24500 if year >= 2026 else 23500
        total = prior + ytd
        if total > limit:
            return u.inv(tid, "over_cap")
        return {"task_id": tid, "status": "valid", "limit": limit, "total": total, "remaining": limit - total}

    CHECK_FNS = {
        "hr-401k-415c-annual-additions": check_415c,
        "hr-401k-auto-escalate-eaca": check_escalate,
        "hr-401k-deferral-super-catchup": check_catchup,
        "hr-401k-loan-repayment-sched": check_loan,
        "hr-401k-prior-employer-402g": check_prior,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_lookback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = {"measurement_start", "measurement_end", "stability_start", "stability_end"}
        missing = sorted(f for f in req if d.get(f) is None)
        if missing:
            return u.need(tid, missing)
        dates = {}
        for f in ("measurement_start", "measurement_end", "stability_start", "stability_end"):
            v = d.get(f)
            if type(v) is not str:
                return u.inv(tid, "bad_input")
            dt = u.parse_date(v)
            if dt is None:
                return u.inv(tid, "bad_input")
            dates[f] = dt
        if dates["measurement_end"] < dates["measurement_start"] or dates["stability_end"] < dates["stability_start"]:
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("hours_csv") is not None:
            raw = d.get("hours_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            csv_rows = u.parse_csv(raw, ("date", "hours"), max_rows=50)
            if csv_rows is None:
                return u.inv(tid, "bad_input")
            for row in csv_rows:
                if type(row) not in (list, tuple) or len(row) < 2:
                    return u.inv(tid, "bad_input")
                if type(row[0]) is not str:
                    return u.inv(tid, "bad_input")
                dt = u.parse_date(row[0])
                hv = u.csv_int(row[1], 0, 100000)
                if dt is None or hv is None:
                    return u.inv(tid, "bad_input")
                rows.append((dt, hv))
        elif d.get("hours_rows") is not None:
            jr = d.get("hours_rows")
            if type(jr) is not list:
                return u.inv(tid, "bad_input")
            for row in jr:
                if type(row) not in (list, tuple) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                if type(row[0]) is not str:
                    return u.inv(tid, "bad_input")
                dt = u.parse_date(row[0])
                if dt is None:
                    return u.inv(tid, "bad_input")
                c = row[1]
                if type(c) is int:
                    hv = u.int_in(c, 0, 100000)
                elif type(c) is str:
                    hv = u.csv_int(c, 0, 100000)
                else:
                    hv = None
                if hv is None:
                    return u.inv(tid, "bad_input")
                rows.append((dt, hv))
        else:
            return u.need(tid, ["hours_rows"])
        lo, hi = dates["measurement_start"], dates["measurement_end"]
        total = 0
        for dt, hv in rows:
            if lo <= dt <= hi:
                total += hv
        months = (hi.year - lo.year) * 12 + hi.month - lo.month + 1
        if months <= 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid", "total_hours": total,
            "monthly_avg_hours": u.div_he(total, months), "measurement_months": months,
            "full_time": "yes" if total >= 130 * months else "no",
        }

    def fn_check_unpaid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("measurement_weeks", "worked_hours", "leave_type", "leave_weeks", "leave_hours")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        weeks = u.int_in(d.get("measurement_weeks"), 1, 52)
        worked = u.int_in(d.get("worked_hours"), 0, 100000)
        lraw = d.get("leave_type")
        if type(lraw) is not str:
            return u.inv(tid, "bad_input")
        lt = u.str_id(lraw, cap=20)
        lweeks = u.int_in(d.get("leave_weeks"), 0, 52)
        lhours = u.int_in(d.get("leave_hours"), 0, 100000)
        if weeks is None or worked is None or lt is None or lweeks is None or lhours is None:
            return u.inv(tid, "bad_input")
        lt = lt.lower()
        if lt not in ("fmla", "userra", "jury", "none") or lweeks > weeks or weeks - lweeks <= 0:
            return u.inv(tid, "bad_input")
        ww = weeks - lweeks
        wkavg = u.div_he(worked, ww)
        prot = lt in ("fmla", "userra", "jury")
        adj = worked + wkavg * lweeks if prot else worked
        ann = u.div_he(adj * 52, weeks)
        return {
            "task_id": tid, "status": "valid", "weekly_avg_hours": wkavg,
            "adjusted_hours": adj, "annualized_hours": ann,
            "monthly_avg_hours": u.div_he(ann, 12),
            "protected_leave": "yes" if prot else "no",
            "full_time": "yes" if ann >= 1560 else "no",
        }

    def fn_check_mandate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("residence_state", "employer_state", "full_time_employees", "coverage_offered")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        a = d.get("residence_state")
        b = d.get("employer_state")
        if type(a) is not str or type(b) is not str:
            return u.inv(tid, "bad_input")
        r = u.str_id(a, cap=2)
        e = u.str_id(b, cap=2)
        fte = u.int_in(d.get("full_time_employees"), 1, 1000000)
        c0 = d.get("coverage_offered")
        if type(c0) is not str:
            return u.inv(tid, "bad_input")
        c = u.str_id(c0, cap=5)
        if r is None or e is None or fte is None or c is None:
            return u.inv(tid, "bad_input")
        r, e, c = r.upper(), e.upper(), c.lower()
        if len(r) != 2 or not (r.isascii() and r.isalpha()) or len(e) != 2 or not (e.isascii() and e.isalpha()):
            return u.inv(tid, "bad_input")
        if c not in ("yes", "no"):
            return u.inv(tid, "bad_input")
        st1095 = r in ("CA", "NJ", "RI", "DC")
        ma = r == "MA"
        return {
            "task_id": tid, "status": "valid",
            "mandate_state": r if r in ("CA", "NJ", "MA", "RI", "DC") else "none",
            "filing": "ma_1099_hc" if ma else ("state_1095" if st1095 else "none"),
            "state_1095_required": "yes" if st1095 else "no",
            "ma_1099hc_required": "yes" if ma else "no",
            "coverage_offered": c,
        }

    def fn_check_tin(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("rejection_code", "tin_status", "first_solicitation_date", "second_solicitation_date", "notice_date")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        if any(type(d.get(k)) is not str for k in req):
            return u.inv(tid, "bad_input")
        code = u.str_id(d.get("rejection_code"), cap=30)
        ts = u.str_id(d.get("tin_status"), cap=10)
        if code is None or ts is None:
            return u.inv(tid, "bad_input")
        code, ts = code.upper(), ts.lower()
        if code not in ("TIN_MISMATCH", "TIN_INVALID", "TIN_MISSING", "NAME_MISMATCH"):
            return u.inv(tid, "bad_input")
        if ts not in ("valid", "missing", "invalid"):
            return u.inv(tid, "bad_input")
        fv, sv, nv = d.get("first_solicitation_date"), d.get("second_solicitation_date"), d.get("notice_date")
        first = None if fv == "none" else u.parse_date(fv)
        second = None if sv == "none" else u.parse_date(sv)
        notice = u.parse_date(nv)
        if (fv != "none" and first is None) or (sv != "none" and second is None) or notice is None:
            return u.inv(tid, "bad_input")
        need = "yes" if code.startswith("TIN_") or (code == "NAME_MISMATCH" and ts != "valid") else "no"
        if need == "no":
            step = "none"
        elif first is None:
            step = "first"
        elif second is None:
            step = "second"
        else:
            step = "complete"
        if step == "first":
            due = (notice + timedelta(days=15)).isoformat()
        elif step == "second" and first is not None:
            due = (first + timedelta(days=30)).isoformat()
        else:
            due = "none"
        return {
            "task_id": tid, "status": "valid", "requires_solicitation": need,
            "solicitation_step": step, "next_due_date": due,
            "penalty_972cg": "yes" if step == "second" and (notice - first).days > 30 else "no",
        }

    def fn_check_w2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("box1_wages_cents", "months_employed", "monthly_premium_cents", "rate_bp")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        wages = u.int_in(d.get("box1_wages_cents"), 0, 100000000000)
        months = u.int_in(d.get("months_employed"), 1, 12)
        premium = u.int_in(d.get("monthly_premium_cents"), 0, 100000000)
        rate = u.int_in(d.get("rate_bp"), 1, 10000)
        if wages is None or months is None or premium is None or rate is None:
            return u.inv(tid, "bad_input")
        annualized = u.div_he(wages * 12, months)
        limit_annual = u.div_he(annualized * rate, 10000)
        limit = u.div_he(limit_annual * months, 12)
        contribution = u.div_he(premium * 12 * months, 12)
        ok = "yes" if contribution <= limit else "no"
        return {
            "task_id": tid, "status": "valid", "annualized_box1_cents": annualized,
            "max_affordable_cents": limit, "required_contribution_cents": contribution,
            "affordable": ok, "safe_harbor": ok,
        }

    CHECK_FNS = {
        "hr-aca-lookback-stability-calc": fn_check_lookback,
        "hr-aca-special-unpaid-leave-501h": fn_check_unpaid,
        "hr-aca-state-mandate-ca-nj-ma": fn_check_mandate,
        "hr-aca-tin-mismatch-972cg-fix": fn_check_tin,
        "hr-aca-w2-box1-safe-harbor-qa": fn_check_w2,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_mini(tid, d, u):
        st = u.str_id(d.get("state"), 8)
        ee = u.int_in(d.get("employees"), 1, 9999)
        mo = u.int_in(d.get("months"), 1, 60)
        if ee is None or mo is None or st is None or st not in ["NY", "CA", "TX"]:
            return u.inv(tid, "bad_input")
        exempt = ee < 20
        applies = ee >= 20
        mini = exempt and (st == "NY" or st == "CA")
        maxmo = 0
        if applies:
            maxmo = 18
        elif mini:
            maxmo = 36
        eligible = maxmo > 0 and mo <= maxmo
        return {
            "task_id": tid, "status": "valid", "federal_exempt": exempt,
            "federal_applies": applies, "mini_eligible": mini,
            "max_months": maxmo, "eligible": eligible,
        }

    def fn_check_wfh(tid, d, u):
        pt = u.str_id(d.get("plan_type"), 16)
        m = u.int_in(d.get("monthly_cents"), 0, 10000000)
        r = u.int_in(d.get("receipt_cents"), 0, 10000000)
        if pt is None or m is None or r is None or pt not in ["accountable", "flat"]:
            return u.inv(tid, "bad_input")
        accountable = pt == "accountable"
        if accountable:
            substantiated = r if r <= m else m
            taxable_cents = m - substantiated
        else:
            substantiated = 0
            taxable_cents = m
        return {
            "task_id": tid, "status": "valid", "accountable": accountable,
            "monthly_cents": m, "substantiated_cents": substantiated,
            "taxable_cents": taxable_cents, "taxable": taxable_cents != 0,
        }

    def fn_check_compression(tid, d, u):
        rows = []
        if "employees_csv" in d:
            p = u.parse_csv(d.get("employees_csv"), ("team", "job", "geo", "tenure", "rating", "salary"), 50)
            if p is None:
                return u.inv(tid, "bad_input")
            for r in p:
                if type(r) != list or len(r) != 6:
                    return u.inv(tid, "bad_input")
                vals = [u.str_id(r[0], 40), u.str_id(r[1], 40), u.str_id(r[2], 40)]
                ten, rat, sal = u.csv_int(r[3], 0, 60), u.csv_int(r[4], 1, 5), u.csv_int(r[5], 0, 1000000000)
                if None in (vals[0], vals[1], vals[2], ten, rat, sal):
                    return u.inv(tid, "bad_input")
                rows.append((vals[0], vals[1], vals[2], ten, rat, sal))
        else:
            raw = d.get("employees")
            if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "bad_input")
            for r in raw:
                if type(r) != list or len(r) != 6:
                    return u.inv(tid, "bad_input")
                vals = [u.str_id(r[0], 40), u.str_id(r[1], 40), u.str_id(r[2], 40)]
                ten, rat, sal = u.int_in(r[3], 0, 60), u.int_in(r[4], 1, 5), u.int_in(r[5], 0, 1000000000)
                if None in (vals[0], vals[1], vals[2], ten, rat, sal):
                    return u.inv(tid, "bad_input")
                rows.append((vals[0], vals[1], vals[2], ten, rat, sal))
        invs = []
        bad_teams = set()
        for nh in rows:
            if nh[3] > 1:
                continue
            for vet in rows:
                if vet[3] >= 3 and vet[4] >= 4 and nh[1] == vet[1] and nh[2] == vet[2] and nh[5] > vet[5]:
                    invs.append(nh[5] - vet[5])
                    bad_teams.add(nh[0])
        return {
            "task_id": tid, "status": "valid", "inversion_count": len(invs),
            "max_gap": max(invs) if invs else 0, "flagged_teams": sorted(bad_teams),
        }

    def fn_check_exempt(tid, d, u):
        thr = {"CA": 68480, "NY": 62400, "WA": 78456, "CO": 62500, "ME": 61939, "AK": 60800}
        rows = []
        if "employees_csv" in d:
            p = u.parse_csv(d.get("employees_csv"), ("emp", "state", "salary"), 50)
            if p is None:
                return u.inv(tid, "bad_input")
            for r in p:
                if type(r) != list or len(r) != 3:
                    return u.inv(tid, "bad_input")
                emp, st, sal = u.str_id(r[0], 40), u.str_id(r[1], 8), u.csv_int(r[2], 0, 100000000)
                if emp is None or sal is None or st is None or st not in thr:
                    return u.inv(tid, "bad_input")
                rows.append((emp, st, sal))
        else:
            raw = d.get("employees")
            if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "bad_input")
            for r in raw:
                if type(r) != list or len(r) != 3:
                    return u.inv(tid, "bad_input")
                emp, st, sal = u.str_id(r[0], 40), u.str_id(r[1], 8), u.int_in(r[2], 0, 100000000)
                if emp is None or sal is None or st is None or st not in thr:
                    return u.inv(tid, "bad_input")
                rows.append((emp, st, sal))
        raise_t = 0
        ot_t = 0
        below = 0
        cheaper = 0
        for _, st, sal in rows:
            floor = thr[st]
            if sal >= floor:
                continue
            below += 1
            rc = (floor - sal) * 100
            oc = u.div_he(sal * 13000, 2080)
            raise_t += rc
            ot_t += oc
            if rc <= oc:
                cheaper += 1
        return {
            "task_id": tid, "status": "valid", "employee_count": len(rows),
            "below_count": below, "raise_total_cents": raise_t,
            "reclassify_total_cents": ot_t, "raise_cheaper_count": cheaper,
        }

    def fn_check_minwage(tid, d, u):
        tbl = {"CA": 1660, "NYC": 1700, "NYS": 1600, "WA": 1666, "CO": 1520, "AK": 1195}
        rows = []
        if "roster_csv" in d:
            p = u.parse_csv(d.get("roster_csv"), ("emp", "loc", "rate_cents", "active"), 50)
            if p is None:
                return u.inv(tid, "bad_input")
            for r in p:
                if type(r) != list or len(r) != 4:
                    return u.inv(tid, "bad_input")
                emp, loc = u.str_id(r[0], 40), u.str_id(r[1], 8)
                rate, active = u.csv_int(r[2], 0, 1000000), u.csv_bool(r[3])
                if emp is None or rate is None or active is None or loc is None or loc not in tbl:
                    return u.inv(tid, "bad_input")
                rows.append((emp, loc, rate, active))
        else:
            raw = d.get("roster")
            if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "bad_input")
            for r in raw:
                if type(r) != list or len(r) != 4:
                    return u.inv(tid, "bad_input")
                emp, loc = u.str_id(r[0], 40), u.str_id(r[1], 8)
                rate = u.int_in(r[2], 0, 1000000)
                active = r[3] if type(r[3]) is bool else None
                if emp is None or rate is None or active is None or loc is None or loc not in tbl:
                    return u.inv(tid, "bad_input")
                rows.append((emp, loc, rate, active))
        out = []
        tot_b = 0
        tot_a = 0
        for emp, loc, rate, active in rows:
            floor = tbl[loc]
            if active and rate < floor:
                inc = floor - rate
                cost = inc * 2080
                out.append([emp, inc, cost])
                tot_b += inc
                tot_a += cost
        out.sort()
        return {
            "task_id": tid, "status": "valid", "bump_count": len(out),
            "total_bump_cents": tot_b, "total_annual_cost_cents": tot_a, "bumps": out,
        }

    CHECK_FNS = {
        "hr-cobra-state-mini-calcobra": fn_check_mini,
        "hr-comp-col-stipend-tax-grossup": fn_check_wfh,
        "hr-comp-compression-new-vs-vet": fn_check_compression,
        "hr-comp-exempt-floor-jan1-audit": fn_check_exempt,
        "hr-comp-minimum-wage-jan1-bump": fn_check_minwage,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_pfml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        rates = {
            "CA": (None, 1100, 0), "NY": (8993800, 373, 0), "WA": (6850000, 413, 327),
            "MA": (16860000, 460, 420), "CO": (16860000, 450, 450),
        }
        jr = d.get("rows") if "rows" in d else None
        rc = d.get("rows_csv") if "rows_csv" in d else None
        if jr is not None and rc is not None:
            return u.inv(tid, "bad_shape")
        if jr is None and rc is None:
            return u.need(tid, ["rows"])
        records = []
        if rc is not None:
            grid = u.parse_csv(rc, ("emp", "state", "wages_cents"), 50)
            if grid is None or len(grid) == 0:
                return u.inv(tid, "bad_csv")
            for row in grid:
                records.append((row[0], row[1], u.csv_int(row[2], 0, 100000000000)))
        else:
            if type(jr) is not list or len(jr) == 0 or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            for row in jr:
                if type(row) is not dict or set(row.keys()) != {"emp", "state", "wages_cents"}:
                    return u.inv(tid, "bad_row")
                records.append((row["emp"], row["state"], row["wages_cents"]))
        results = []
        for emp, st, wages in records:
            e = u.str_id(emp, 80)
            s = u.str_id(st, 8)
            w = u.int_in(wages, 0, 100000000000)
            if e is None or s is None or s not in rates or w is None:
                return u.inv(tid, "bad_row")
            cap, er_rate, ee_rate = rates[s]
            taxable = w if (cap is None or w <= cap) else cap
            ee = u.div_he(taxable * ee_rate, 100000)
            er = u.div_he(taxable * er_rate, 100000)
            results.append({"emp": e, "state": s, "employee_cents": ee, "employer_cents": er})
        return {
            "task_id": tid, "status": "valid", "rows": results,
            "total_employee_cents": sum(r["employee_cents"] for r in results),
            "total_employer_cents": sum(r["employer_cents"] for r in results),
        }

    def fn_check_recip(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        matrix = {
            frozenset(("PA", "NJ")), frozenset(("PA", "OH")), frozenset(("PA", "WV")),
            frozenset(("PA", "VA")), frozenset(("PA", "MD")), frozenset(("PA", "IN")),
            frozenset(("PA", "KY")), frozenset(("PA", "MI")), frozenset(("OH", "MI")),
            frozenset(("OH", "WV")), frozenset(("OH", "IN")), frozenset(("OH", "KY")),
            frozenset(("VA", "DC")), frozenset(("VA", "MD")), frozenset(("VA", "WV")),
            frozenset(("VA", "KY")), frozenset(("MD", "DC")), frozenset(("MD", "WV")),
            frozenset(("IL", "IA")), frozenset(("IL", "KY")), frozenset(("IL", "MI")),
            frozenset(("IL", "WI")), frozenset(("KY", "MI")), frozenset(("KY", "WI")),
            frozenset(("MI", "WI")), frozenset(("IN", "KY")), frozenset(("IN", "MI")),
            frozenset(("IN", "OH")), frozenset(("MN", "ND")), frozenset(("MN", "MI")),
        }
        valid_states = {
            "CA", "NY", "WA", "MA", "CO", "PA", "NJ", "OH", "WV", "VA", "MD", "DC",
            "IN", "KY", "MI", "IL", "IA", "WI", "MN", "ND",
        }
        need = []
        for key in ("live_state", "work_state", "cert_valid", "work_withheld"):
            if key not in d or d[key] is None:
                need.append(key)
        if need:
            return u.need(tid, need)
        live = u.str_id(d["live_state"], 2)
        work = u.str_id(d["work_state"], 2)
        if live is None or work is None or live not in valid_states or work not in valid_states:
            return u.inv(tid, "bad_state")
        cert = d["cert_valid"]
        withheld = d["work_withheld"]
        if type(cert) is not bool or type(withheld) is not bool:
            return u.inv(tid, "bad_bool")
        is_recip = frozenset((live, work)) in matrix
        applies = is_recip and cert
        return {
            "task_id": tid, "status": "valid", "live_state": live, "work_state": work,
            "reciprocal": is_recip, "exemption_applies": applies,
            "flag_mismatch": bool(applies and withheld),
        }

    def fn_check_travel(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        allowed_states = {
            "CA", "NY", "WA", "MA", "CO", "TX", "PA", "NJ", "OH", "IL", "VA", "MD",
            "DC", "FL", "GA", "AZ", "NC", "MI", "KY", "WI",
        }
        missing = []
        for key in ("wages_cents", "days"):
            if key not in d or d[key] is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        wages = u.int_in(d["wages_cents"], 0, 100000000000)
        if wages is None:
            return u.inv(tid, "bad_int")
        entries = d["days"]
        if type(entries) is not list or len(entries) == 0 or len(entries) > 50:
            return u.inv(tid, "bad_days")
        by_state = {}
        for entry in entries:
            if type(entry) is not dict or set(entry.keys()) != {"state", "days"}:
                return u.inv(tid, "bad_days")
            st = u.str_id(entry["state"], 2)
            qty = u.int_in(entry["days"], 0, 366)
            if st is None or st not in allowed_states or qty is None:
                return u.inv(tid, "bad_days")
            by_state[st] = by_state.get(st, 0) + qty
        all_days = sum(by_state.values())
        if all_days <= 0:
            return u.inv(tid, "bad_days")
        chosen = []
        for st in sorted(by_state):
            qty = by_state[st]
            share = u.div_he(wages * qty, all_days)
            day_limit, dollar_limit = (0, 0) if st == "TX" else (183, 1000000)
            if qty > day_limit or share > dollar_limit:
                chosen.append(st)
        if not chosen:
            chosen = [sorted(by_state.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]]
        chosen_days = sum(by_state[s] for s in chosen)
        amounts = {}
        for s in chosen:
            amounts[s] = u.div_he(wages * by_state[s], chosen_days)
        left = wages - sum(amounts.values())
        if left:
            biggest = sorted(chosen, key=lambda s: (-by_state[s], s))[0]
            amounts[biggest] += left
        return {
            "task_id": tid, "status": "valid", "wages_cents": wages,
            "allocations": [
                {"state": s, "days": by_state[s], "wages_cents": amounts[s]}
                for s in sorted(chosen)
            ],
        }

    def fn_check_w2rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        valid_codes = {
            "A", "B", "C", "D", "E", "F", "G", "H", "J", "K", "L", "M", "N", "P",
            "Q", "R", "S", "T", "U", "V", "W", "Y", "Z", "AA", "BB", "DD", "EE",
            "FF", "GG", "HH",
        }
        cols = (
            "emp", "gross_cents", "pretax401_cents", "sec125_cents", "gtl_cents",
            "box1_cents", "box3_cents", "box5_cents", "box12",
        )
        jr = d.get("rows") if "rows" in d else None
        rc = d.get("rows_csv") if "rows_csv" in d else None
        if jr is not None and rc is not None:
            return u.inv(tid, "bad_shape")
        if jr is None and rc is None:
            return u.need(tid, ["rows"])
        table = []
        if rc is not None:
            grid = u.parse_csv(rc, cols, 50)
            if grid is None or len(grid) == 0:
                return u.inv(tid, "bad_csv")
            for r in grid:
                nums = [u.csv_int(r[i], 0, 100000000000) for i in range(1, 8)]
                table.append([r[0]] + nums + [r[8]])
        else:
            if type(jr) is not list or len(jr) == 0 or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            for r in jr:
                if type(r) is not dict or set(r.keys()) != set(cols):
                    return u.inv(tid, "bad_row")
                table.append([r[k] for k in cols])
        results = []
        for rec in table:
            emp = u.str_id(rec[0], 80)
            vals = [u.int_in(x, 0, 100000000000) for x in rec[1:8]]
            holder = rec[8]
            if emp is None or any(x is None for x in vals):
                return u.inv(tid, "bad_row")
            if type(holder) is not str or len(holder) > 100:
                return u.inv(tid, "bad_box12")
            if holder == "":
                parsed_codes = []
            else:
                parsed_codes = holder.split(";")
                for code in parsed_codes:
                    if code not in valid_codes:
                        return u.inv(tid, "bad_box12")
            gross, k401, s125, gtl, b1, b3, b5 = vals
            checks = (
                b1 == gross - k401 - s125 + gtl,
                b3 <= 16860000,
                b5 == gross - s125,
                len(parsed_codes) == len(set(parsed_codes)),
            )
            results.append({
                "emp": emp, "box1_ok": checks[0], "box3_ok": checks[1],
                "box5_ok": checks[2], "box12_ok": checks[3],
                "ok": bool(checks[0] and checks[1] and checks[2] and checks[3]),
            })
        return {
            "task_id": tid, "status": "valid", "rows": results,
            "all_ok": all(x["ok"] for x in results),
        }

    def fn_check_dd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        plan_set = {"medical", "dental_standalone", "hsa", "fsa"}
        cols = ("emp", "plan_type", "employee_cents", "employer_cents")
        jr = d.get("rows") if "rows" in d else None
        rc = d.get("rows_csv") if "rows_csv" in d else None
        if jr is not None and rc is not None:
            return u.inv(tid, "bad_shape")
        if jr is None and rc is None:
            return u.need(tid, ["rows"])
        table = []
        if rc is not None:
            grid = u.parse_csv(rc, cols, 50)
            if grid is None or len(grid) == 0:
                return u.inv(tid, "bad_csv")
            for r in grid:
                table.append((r[0], r[1], u.csv_int(r[2], 0, 100000000000),
                              u.csv_int(r[3], 0, 100000000000)))
        else:
            if type(jr) is not list or len(jr) == 0 or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            for r in jr:
                if type(r) is not dict or set(r.keys()) != set(cols):
                    return u.inv(tid, "bad_row")
                table.append((r["emp"], r["plan_type"], r["employee_cents"], r["employer_cents"]))
        sums = {}
        for emp, plan, ee, er in table:
            e = u.str_id(emp, 80)
            p = u.str_id(plan, 32)
            if e is None or p is None or p not in plan_set:
                return u.inv(tid, "bad_plan")
            a = u.int_in(ee, 0, 100000000000)
            b = u.int_in(er, 0, 100000000000)
            if a is None or b is None:
                return u.inv(tid, "bad_row")
            if e not in sums:
                sums[e] = 0
            if p == "medical":
                sums[e] += a + b
        out = [{"emp": emp, "dd_cents": sums[emp]} for emp in sorted(sums)]
        return {
            "task_id": tid, "status": "valid", "employees": out,
            "total_dd_cents": sum(x["dd_cents"] for x in out),
        }

    CHECK_FNS = {
        "hr-tax-state-pfml-sdi-rates": fn_check_pfml,
        "hr-tax-state-reciprocity-qa": fn_check_recip,
        "hr-tax-traveling-workday-split": fn_check_travel,
        "hr-tax-w2-box-reconcile": fn_check_w2rec,
        "hr-tax-w2-box12-dd-health-cost": fn_check_dd,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "EE pre-tax/Roth/after-tax + ER match YTD CSV to IRC §415(c) total limit": "hr-401k-415c-annual-additions",
  "Eligible hire cohort + opt-out log to auto-enroll & 1% annual escalate": "hr-401k-auto-escalate-eaca",
  "YTD 401(k) contributions + employee DOB to §402(g) & age 60-63 cap": "hr-401k-deferral-super-catchup",
  "401(k) plan loan payoff & amortization feed to payroll deduction sync": "hr-401k-loan-repayment-sched",
  "Mid-year hire prior-job W-2 Box 12 D + current YTD 401(k) to §402(g) cap": "hr-401k-prior-employer-402g",
  "Variable-hour/seasonal punch CSV to 12-mo measurement & stability status": "hr-aca-lookback-stability-calc",
  "FMLA/USERRA/jury-duty unpaid leave hours during ACA lookback to average": "hr-aca-special-unpaid-leave-501h",
  "Employee residence states (CA/NJ/MA/RI/DC) to state 1095 & MA 1099-HC": "hr-aca-state-mandate-ca-nj-ma",
  "IRS AIR 1095-C TIN-mismatch error XML to solicitation-log & 972CG audit": "hr-aca-tin-mismatch-972cg-fix",
  "Year-end W-2 Box 1 wages + mid-year hire months to ACA 2F affordability": "hr-aca-w2-box1-safe-harbor-qa",
  "Small-employer (<20 EE) & CA separations to state mini-COBRA / Cal-COBRA": "hr-cobra-state-mini-calcobra",
  "Remote-work ergonomic/internet allowance plans to taxable vs accountable": "hr-comp-col-stipend-tax-grossup",
  "Recent hire salaries vs incumbent team CSV to inversion/compression QA": "hr-comp-compression-new-vs-vet",
  "Salaried exempt employees CSV + new-year state salary tests to flip/bump": "hr-comp-exempt-floor-jan1-audit",
  "Multi-city/state hourly payroll roster + Jan 1 min-wage table to bump CSV": "hr-comp-minimum-wage-jan1-bump",
  "Employee state wages CSV to CA SDI / NY PFL / WA PFML / MA PFML / CO FAMLI": "hr-tax-state-pfml-sdi-rates",
  "Employee live/work state pairs + non-res certs to reciprocity withholding": "hr-tax-state-reciprocity-qa",
  "Traveling consultant state-day travel log to multi-state wage allocation": "hr-tax-traveling-workday-split",
  "Year-end YTD payroll register CSV to W-2 Box 1/3/5/12/14 accuracy QA": "hr-tax-w2-box-reconcile",
  "Annualized benefit enrollment + payroll CSV to W-2 Box 12 Code DD": "hr-tax-w2-box12-dd-health-cost"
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
