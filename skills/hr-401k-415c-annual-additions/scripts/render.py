#!/usr/bin/env python3
"""Deterministic renderer for hr-401k-415c-annual-additions."""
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
    def render_415c(tid, d, u):
        cap = 72000
        hdr = ("employee_id", "elective", "after_tax", "employer")
        recs = []
        if "rows_csv" in d:
            raw = d.get("rows_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, hdr, max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for r in table:
                eid = u.str_id(r[0])
                a = u.csv_int(r[1], 0, 100000000)
                b = u.csv_int(r[2], 0, 100000000)
                c = u.csv_int(r[3], 0, 100000000)
                if eid is None:
                    return u.inv(tid, "bad_id")
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_amt")
                recs.append((eid, a, b, c))
        else:
            rows = d.get("rows")
            if type(rows) is not list:
                return u.inv(tid, "bad_shape")
            if not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_rows")
            keys = {"employee_id", "elective", "after_tax", "employer"}
            for row in rows:
                if type(row) is not dict or set(row.keys()) != keys:
                    return u.inv(tid, "bad_shape")
                eid = u.str_id(row.get("employee_id"))
                a = u.int_in(row.get("elective"), 0, 100000000)
                b = u.int_in(row.get("after_tax"), 0, 100000000)
                c = u.int_in(row.get("employer"), 0, 100000000)
                if eid is None:
                    return u.inv(tid, "bad_id")
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_amt")
                recs.append((eid, a, b, c))
        ids = []
        total = 0
        for eid, a, b, c in recs:
            ids.append(eid)
            total += a + b + c
        if len(set(ids)) != len(ids):
            return u.inv(tid, "dup_id")
        if total > cap:
            return u.inv(tid, "over_cap")
        return {"task_id": tid, "status": "valid", "count": len(recs), "total": total, "remaining": cap - total}

    def render_escalate(tid, d, u):
        cap = u.int_in(d.get("cap"), 10, 15)
        as_of = u.parse_date(d.get("as_of"))
        if cap is None:
            return u.inv(tid, "bad_num")
        if as_of is None:
            return u.inv(tid, "bad_date")
        cohort = d.get("cohort")
        if type(cohort) is not list:
            return u.inv(tid, "bad_shape")
        if not (1 <= len(cohort) <= 50):
            return u.inv(tid, "bad_rows")
        ckeys = {"id", "hire", "start"}
        people = []
        seen = set()
        for row in cohort:
            if type(row) is not dict or set(row.keys()) != ckeys:
                return u.inv(tid, "bad_shape")
            eid = u.str_id(row.get("id"))
            hire = u.parse_date(row.get("hire"))
            start = u.int_in(row.get("start"), 3, 10)
            if eid is None:
                return u.inv(tid, "bad_id")
            if hire is None:
                return u.inv(tid, "bad_date")
            if start is None:
                return u.inv(tid, "bad_num")
            if hire > as_of:
                return u.inv(tid, "bad_date")
            if eid in seen:
                return u.inv(tid, "dup_id")
            seen.add(eid)
            people.append((eid, hire, start))
        opt = d.get("optouts", [])
        if opt is None:
            opt = []
        if type(opt) is not list or len(opt) > 50:
            return u.inv(tid, "bad_shape")
        okeys = {"id", "date"}
        opted = set()
        for row in opt:
            if type(row) is not dict or set(row.keys()) != okeys:
                return u.inv(tid, "bad_shape")
            oid = u.str_id(row.get("id"))
            od = u.parse_date(row.get("date"))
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
        wkeys = {"id", "date"}
        wrecs = []
        for row in wd:
            if type(row) is not dict or set(row.keys()) != wkeys:
                return u.inv(tid, "bad_shape")
            wid = u.str_id(row.get("id"))
            wdt = u.parse_date(row.get("date"))
            if wid is None:
                return u.inv(tid, "bad_id")
            if wdt is None:
                return u.inv(tid, "bad_date")
            wrecs.append((wid, wdt))
        active = {}
        skipped = 0
        for eid, hire, start in people:
            if eid in opted:
                skipped += 1
                continue
            pct = start + (as_of.year - hire.year)
            if pct > cap:
                pct = cap
            active[eid] = (hire, pct)
        refund_ids = set()
        for wid, wdt in wrecs:
            if wid in active:
                hire = active[wid][0]
                if hire <= wdt <= as_of and (wdt - hire).days <= 90:
                    refund_ids.add(wid)
        enrolled = []
        for eid in sorted(active.keys()):
            hire, pct = active[eid]
            enrolled.append({"id": eid, "pct": pct, "eff": hire.isoformat(), "refund": eid in refund_ids})
        return {"task_id": tid, "status": "valid", "enrolled": enrolled, "skipped": skipped, "refunds": len(refund_ids)}

    def render_catchup(tid, d, u):
        ytd = u.int_in(d.get("ytd"), 0, 1000000)
        dob = u.parse_date(d.get("dob"))
        year = u.int_in(d.get("year"), 2020, 2100)
        proposed = u.int_in(d.get("proposed"), 0, 100000)
        if ytd is None or proposed is None:
            return u.inv(tid, "bad_num")
        if dob is None:
            return u.inv(tid, "bad_date")
        if year is None:
            return u.inv(tid, "bad_year")
        age = year - dob.year
        if age < 0:
            return u.inv(tid, "bad_dob")
        if 60 <= age <= 63:
            add = 11250
            kind = "super60"
        elif age >= 50:
            add = 7500
            kind = "age50"
        else:
            add = 0
            kind = "none"
        limit = 23500 + add
        if ytd > limit:
            return u.inv(tid, "over_limit")
        remaining = limit - ytd
        allowed = proposed if proposed <= remaining else remaining
        new_ytd = ytd + allowed
        return {"task_id": tid, "status": "valid", "limit": limit, "allowed": allowed, "new_ytd": new_ytd, "remaining": limit - new_ytd, "catchup": kind}

    def render_loan(tid, d, u):
        lid = u.str_id(d.get("id"))
        principal = u.int_in(d.get("principal"), 1, 10000000)
        apr_bp = u.int_in(d.get("apr_bp"), 0, 3000)
        periods = u.int_in(d.get("periods"), 1, 600)
        paid = u.int_in(d.get("paid"), 0, 600)
        payment = u.int_in(d.get("payment"), 1, 10000000)
        missed = d.get("missed")
        due = u.parse_date(d.get("due"))
        if lid is None:
            return u.inv(tid, "bad_id")
        if principal is None or apr_bp is None or periods is None or paid is None or payment is None:
            return u.inv(tid, "bad_num")
        if type(missed) is not bool:
            return u.inv(tid, "bad_bool")
        if due is None:
            return u.inv(tid, "bad_date")
        if paid > periods:
            return u.inv(tid, "bad_paid")
        bal = principal
        applied = 0
        for _ in range(paid):
            if bal <= 0:
                break
            interest = u.div_he(bal * apr_bp, 120000)
            bal = bal + interest - payment
            applied += 1
            if bal < 0:
                bal = 0
        if bal > 0 and paid >= periods:
            return u.inv(tid, "short_term")
        state = "paid_off" if bal == 0 else "active"
        cure = None
        if missed:
            q = (due.month - 1) // 3 + 1
            nq = q % 4 + 1
            yy = due.year + (1 if nq == 1 else 0)
            mm = 3 * nq
            dd = 31 if nq in (1, 4) else 30
            cure = "%04d-%02d-%02d" % (yy, mm, dd)
        return {"task_id": tid, "status": "valid", "balance": bal, "payment": payment, "state": state, "applied": applied, "excess": paid - applied, "cure": cure}

    def render_prior(tid, d, u):
        prior = u.int_in(d.get("prior"), 0, 1000000)
        ytd = u.int_in(d.get("ytd"), 0, 1000000)
        year = u.int_in(d.get("year"), 2020, 2100)
        if prior is None or ytd is None:
            return u.inv(tid, "bad_num")
        if year is None:
            return u.inv(tid, "bad_year")
        limit = 24500 if year >= 2026 else 23500
        total = prior + ytd
        if total > limit:
            return u.inv(tid, "over_cap")
        return {"task_id": tid, "status": "valid", "limit": limit, "total": total, "remaining": limit - total}

    RENDER_FNS = {
        "hr-401k-415c-annual-additions": render_415c,
        "hr-401k-auto-escalate-eaca": render_escalate,
        "hr-401k-deferral-super-catchup": render_catchup,
        "hr-401k-loan-repayment-sched": render_loan,
        "hr-401k-prior-employer-402g": render_prior,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_lookback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("measurement_start", "measurement_end", "stability_start", "stability_end")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        vals = {}
        for k in req:
            v = d.get(k)
            if not isinstance(v, str):
                return u.inv(tid, "bad_input")
            dt = u.parse_date(v)
            if dt is None:
                return u.inv(tid, "bad_input")
            vals[k] = dt
        if vals["measurement_end"] < vals["measurement_start"] or vals["stability_end"] < vals["stability_start"]:
            return u.inv(tid, "bad_input")
        parsed = []
        if "hours_csv" in d and d.get("hours_csv") is not None:
            raw = d.get("hours_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("date", "hours"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) < 2:
                    return u.inv(tid, "bad_input")
                dv = u.parse_date(r[0]) if isinstance(r[0], str) else None
                hv = u.csv_int(r[1], 0, 100000)
                if dv is None or hv is None:
                    return u.inv(tid, "bad_input")
                parsed.append((dv, hv))
        elif "hours_rows" in d and d.get("hours_rows") is not None:
            raw_rows = d.get("hours_rows")
            if not isinstance(raw_rows, list):
                return u.inv(tid, "bad_input")
            for r in raw_rows:
                if not isinstance(r, (list, tuple)) or len(r) != 2:
                    return u.inv(tid, "bad_input")
                a, b = r[0], r[1]
                dv = u.parse_date(a) if isinstance(a, str) else None
                if dv is None:
                    return u.inv(tid, "bad_input")
                if isinstance(b, bool):
                    return u.inv(tid, "bad_input")
                if isinstance(b, int):
                    hv = u.int_in(b, 0, 100000)
                elif isinstance(b, str):
                    hv = u.csv_int(b, 0, 100000)
                else:
                    hv = None
                if hv is None:
                    return u.inv(tid, "bad_input")
                parsed.append((dv, hv))
        else:
            return u.need(tid, ["hours_rows"])
        start, end = vals["measurement_start"], vals["measurement_end"]
        total = sum(h for dt, h in parsed if start <= dt <= end)
        months = (end.year - start.year) * 12 + end.month - start.month + 1
        if months <= 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid", "total_hours": total,
            "monthly_avg_hours": u.div_he(total, months), "measurement_months": months,
            "full_time": "yes" if total >= 130 * months else "no",
        }

    def fn_render_unpaid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("measurement_weeks", "worked_hours", "leave_type", "leave_weeks", "leave_hours")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        weeks = u.int_in(d.get("measurement_weeks"), 1, 52)
        worked = u.int_in(d.get("worked_hours"), 0, 100000)
        lt_raw = d.get("leave_type")
        lt = u.str_id(lt_raw, cap=20) if isinstance(lt_raw, str) else None
        lweeks = u.int_in(d.get("leave_weeks"), 0, 52)
        lhours = u.int_in(d.get("leave_hours"), 0, 100000)
        if weeks is None or worked is None or lt is None or lweeks is None or lhours is None:
            return u.inv(tid, "bad_input")
        lt = lt.lower()
        if lt not in ("fmla", "userra", "jury", "none"):
            return u.inv(tid, "bad_input")
        if lweeks > weeks:
            return u.inv(tid, "bad_input")
        worked_weeks = weeks - lweeks
        if worked_weeks <= 0:
            return u.inv(tid, "bad_input")
        weekly = u.div_he(worked, worked_weeks)
        protected = lt in ("fmla", "userra", "jury")
        adjusted = worked + (weekly * lweeks if protected else 0)
        annualized = u.div_he(adjusted * 52, weeks)
        return {
            "task_id": tid, "status": "valid", "weekly_avg_hours": weekly,
            "adjusted_hours": adjusted, "annualized_hours": annualized,
            "monthly_avg_hours": u.div_he(annualized, 12),
            "protected_leave": "yes" if protected else "no",
            "full_time": "yes" if annualized >= 1560 else "no",
        }

    def fn_render_mandate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("residence_state", "employer_state", "full_time_employees", "coverage_offered")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        rs = d.get("residence_state")
        es = d.get("employer_state")
        rs = u.str_id(rs, cap=2) if isinstance(rs, str) else None
        es = u.str_id(es, cap=2) if isinstance(es, str) else None
        fte = u.int_in(d.get("full_time_employees"), 1, 1000000)
        cov_raw = d.get("coverage_offered")
        cov = u.str_id(cov_raw, cap=5) if isinstance(cov_raw, str) else None
        if rs is None or es is None or fte is None or cov is None:
            return u.inv(tid, "bad_input")
        rs, es, cov = rs.upper(), es.upper(), cov.lower()
        if len(rs) != 2 or not (rs.isascii() and rs.isalpha()) or len(es) != 2 or not (es.isascii() and es.isalpha()):
            return u.inv(tid, "bad_input")
        if cov not in ("yes", "no"):
            return u.inv(tid, "bad_input")
        state_1095 = rs in ("CA", "NJ", "RI", "DC")
        ma = rs == "MA"
        filing = "ma_1099_hc" if ma else ("state_1095" if state_1095 else "none")
        return {
            "task_id": tid, "status": "valid",
            "mandate_state": rs if rs in ("CA", "NJ", "MA", "RI", "DC") else "none",
            "filing": filing,
            "state_1095_required": "yes" if state_1095 else "no",
            "ma_1099hc_required": "yes" if ma else "no",
            "coverage_offered": cov,
        }

    def fn_render_tin(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("rejection_code", "tin_status", "first_solicitation_date", "second_solicitation_date", "notice_date")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        rcode_raw = d.get("rejection_code")
        rcode = u.str_id(rcode_raw, cap=30) if isinstance(rcode_raw, str) else None
        ts_raw = d.get("tin_status")
        ts = u.str_id(ts_raw, cap=10) if isinstance(ts_raw, str) else None
        if rcode is None or ts is None:
            return u.inv(tid, "bad_input")
        rcode, ts = rcode.upper(), ts.lower()
        if rcode not in ("TIN_MISMATCH", "TIN_INVALID", "TIN_MISSING", "NAME_MISMATCH"):
            return u.inv(tid, "bad_input")
        if ts not in ("valid", "missing", "invalid"):
            return u.inv(tid, "bad_input")
        parsed = {}
        for k in ("first_solicitation_date", "second_solicitation_date", "notice_date"):
            v = d.get(k)
            if not isinstance(v, str):
                return u.inv(tid, "bad_input")
            if v == "none" and k != "notice_date":
                parsed[k] = None
            else:
                dt = u.parse_date(v)
                if dt is None:
                    return u.inv(tid, "bad_input")
                parsed[k] = dt
        requires = "yes" if rcode in ("TIN_MISMATCH", "TIN_INVALID", "TIN_MISSING") or ts != "valid" else "no"
        f, s, n = parsed["first_solicitation_date"], parsed["second_solicitation_date"], parsed["notice_date"]
        if requires == "no":
            step = "none"
        elif f is None:
            step = "first"
        elif s is None:
            step = "second"
        else:
            step = "complete"
        if step == "first":
            due = (n + timedelta(days=15)).isoformat()
        elif step == "second" and f is not None:
            due = (f + timedelta(days=30)).isoformat()
        else:
            due = "none"
        penalty = "yes" if step == "second" and (n - f).days > 30 else "no"
        return {
            "task_id": tid, "status": "valid", "requires_solicitation": requires,
            "solicitation_step": step, "next_due_date": due, "penalty_972cg": penalty,
        }

    def fn_render_w2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("box1_wages_cents", "months_employed", "monthly_premium_cents", "rate_bp")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        wages = u.int_in(d.get("box1_wages_cents"), 0, 100000000000)
        months = u.int_in(d.get("months_employed"), 1, 12)
        premium = u.int_in(d.get("monthly_premium_cents"), 0, 100000000)
        rate = u.int_in(d.get("rate_bp"), 1, 10000)
        if wages is None or months is None or premium is None or rate is None:
            return u.inv(tid, "bad_input")
        annualized = u.div_he(wages * 12, months)
        max_annual = u.div_he(annualized * rate, 10000)
        max_prorated = u.div_he(max_annual * months, 12)
        required = u.div_he(premium * 12 * months, 12)
        ok = "yes" if required <= max_prorated else "no"
        return {
            "task_id": tid, "status": "valid", "annualized_box1_cents": annualized,
            "max_affordable_cents": max_prorated, "required_contribution_cents": required,
            "affordable": ok, "safe_harbor": ok,
        }

    RENDER_FNS = {
        "hr-aca-lookback-stability-calc": fn_render_lookback,
        "hr-aca-special-unpaid-leave-501h": fn_render_unpaid,
        "hr-aca-state-mandate-ca-nj-ma": fn_render_mandate,
        "hr-aca-tin-mismatch-972cg-fix": fn_render_tin,
        "hr-aca-w2-box1-safe-harbor-qa": fn_render_w2,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_mini(tid, d, u):
        st = u.str_id(d.get("state"), 8)
        ee = u.int_in(d.get("employees"), 1, 9999)
        mo = u.int_in(d.get("months"), 1, 60)
        if st not in ("NY", "CA", "TX") or ee is None or mo is None:
            return u.inv(tid, "bad_input")
        fed = ee >= 20
        mini = (not fed) and st in ("NY", "CA")
        mx = 18 if fed else (36 if mini else 0)
        return {
            "task_id": tid, "status": "valid", "federal_exempt": not fed,
            "federal_applies": fed, "mini_eligible": mini, "max_months": mx,
            "eligible": bool(mx > 0 and mo <= mx),
        }

    def fn_render_wfh(tid, d, u):
        pt = u.str_id(d.get("plan_type"), 16)
        m = u.int_in(d.get("monthly_cents"), 0, 10000000)
        r = u.int_in(d.get("receipt_cents"), 0, 10000000)
        if pt not in ("accountable", "flat") or m is None or r is None:
            return u.inv(tid, "bad_input")
        acct = pt == "accountable"
        sub = (r if r < m else m) if acct else 0
        taxable_cents = (m - sub) if acct else m
        return {
            "task_id": tid, "status": "valid", "accountable": acct,
            "monthly_cents": m, "substantiated_cents": sub,
            "taxable_cents": taxable_cents, "taxable": taxable_cents > 0,
        }

    def fn_render_compression(tid, d, u):
        rows = []
        if "employees_csv" in d:
            p = u.parse_csv(d.get("employees_csv"), ("team", "job", "geo", "tenure", "rating", "salary"), 50)
            if p is None:
                return u.inv(tid, "bad_input")
            for r in p:
                if type(r) is not list or len(r) != 6:
                    return u.inv(tid, "bad_input")
                a, b, c = u.str_id(r[0], 40), u.str_id(r[1], 40), u.str_id(r[2], 40)
                t, g, s = u.csv_int(r[3], 0, 60), u.csv_int(r[4], 1, 5), u.csv_int(r[5], 0, 1000000000)
                if a is None or b is None or c is None or t is None or g is None or s is None:
                    return u.inv(tid, "bad_input")
                rows.append((a, b, c, t, g, s))
        else:
            raw = d.get("employees")
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_input")
            for r in raw:
                if type(r) is not list or len(r) != 6:
                    return u.inv(tid, "bad_input")
                a, b, c = u.str_id(r[0], 40), u.str_id(r[1], 40), u.str_id(r[2], 40)
                t, g, s = u.int_in(r[3], 0, 60), u.int_in(r[4], 1, 5), u.int_in(r[5], 0, 1000000000)
                if a is None or b is None or c is None or t is None or g is None or s is None:
                    return u.inv(tid, "bad_input")
                rows.append((a, b, c, t, g, s))
        cnt = 0
        gap = 0
        teams = set()
        for x in rows:
            if x[3] > 1:
                continue
            for y in rows:
                if y[3] < 3 or y[4] < 4:
                    continue
                if x[1] == y[1] and x[2] == y[2] and x[5] > y[5]:
                    cnt += 1
                    dlt = x[5] - y[5]
                    if dlt > gap:
                        gap = dlt
                    teams.add(x[0])
        return {
            "task_id": tid, "status": "valid", "inversion_count": cnt,
            "max_gap": gap, "flagged_teams": sorted(teams),
        }

    def fn_render_exempt(tid, d, u):
        thr = {"CA": 68480, "NY": 62400, "WA": 78456, "CO": 62500, "ME": 61939, "AK": 60800}
        rows = []
        if "employees_csv" in d:
            p = u.parse_csv(d.get("employees_csv"), ("emp", "state", "salary"), 50)
            if p is None:
                return u.inv(tid, "bad_input")
            for r in p:
                if type(r) is not list or len(r) != 3:
                    return u.inv(tid, "bad_input")
                e, st, sal = u.str_id(r[0], 40), u.str_id(r[1], 8), u.csv_int(r[2], 0, 100000000)
                if e is None or st not in thr or sal is None:
                    return u.inv(tid, "bad_input")
                rows.append((e, st, sal))
        else:
            raw = d.get("employees")
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_input")
            for r in raw:
                if type(r) is not list or len(r) != 3:
                    return u.inv(tid, "bad_input")
                e, st, sal = u.str_id(r[0], 40), u.str_id(r[1], 8), u.int_in(r[2], 0, 100000000)
                if e is None or st not in thr or sal is None:
                    return u.inv(tid, "bad_input")
                rows.append((e, st, sal))
        below = raise_t = ot_t = cheaper = 0
        for _, st, sal in rows:
            if sal < thr[st]:
                below += 1
                raise_c = (thr[st] - sal) * 100
                ot_c = u.div_he(sal * 13000, 2080)
                raise_t += raise_c
                ot_t += ot_c
                if raise_c <= ot_c:
                    cheaper += 1
        return {
            "task_id": tid, "status": "valid", "employee_count": len(rows),
            "below_count": below, "raise_total_cents": raise_t,
            "reclassify_total_cents": ot_t, "raise_cheaper_count": cheaper,
        }

    def fn_render_minwage(tid, d, u):
        tbl = {"CA": 1660, "NYC": 1700, "NYS": 1600, "WA": 1666, "CO": 1520, "AK": 1195}
        rows = []
        if "roster_csv" in d:
            p = u.parse_csv(d.get("roster_csv"), ("emp", "loc", "rate_cents", "active"), 50)
            if p is None:
                return u.inv(tid, "bad_input")
            for r in p:
                if type(r) is not list or len(r) != 4:
                    return u.inv(tid, "bad_input")
                e, lc = u.str_id(r[0], 40), u.str_id(r[1], 8)
                rt, ac = u.csv_int(r[2], 0, 1000000), u.csv_bool(r[3])
                if e is None or lc not in tbl or rt is None or ac is None:
                    return u.inv(tid, "bad_input")
                rows.append((e, lc, rt, ac))
        else:
            raw = d.get("roster")
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_input")
            for r in raw:
                if type(r) is not list or len(r) != 4:
                    return u.inv(tid, "bad_input")
                e, lc = u.str_id(r[0], 40), u.str_id(r[1], 8)
                rt = u.int_in(r[2], 0, 1000000)
                ac = r[3] if type(r[3]) is bool else None
                if e is None or lc not in tbl or rt is None or ac is None:
                    return u.inv(tid, "bad_input")
                rows.append((e, lc, rt, ac))
        bumps = []
        tb = 0
        ta = 0
        for e, lc, rt, ac in rows:
            if ac and rt < tbl[lc]:
                b = tbl[lc] - rt
                ann = b * 2080
                bumps.append([e, b, ann])
                tb += b
                ta += ann
        bumps.sort()
        return {
            "task_id": tid, "status": "valid", "bump_count": len(bumps),
            "total_bump_cents": tb, "total_annual_cost_cents": ta, "bumps": bumps,
        }

    RENDER_FNS = {
        "hr-cobra-state-mini-calcobra": fn_render_mini,
        "hr-comp-col-stipend-tax-grossup": fn_render_wfh,
        "hr-comp-compression-new-vs-vet": fn_render_compression,
        "hr-comp-exempt-floor-jan1-audit": fn_render_exempt,
        "hr-comp-minimum-wage-jan1-bump": fn_render_minwage,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_pfml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        table = {
            "CA": (None, 1100, 0), "NY": (8993800, 373, 0), "WA": (6850000, 413, 327),
            "MA": (16860000, 460, 420), "CO": (16860000, 450, 450),
        }
        has_j = "rows" in d and d["rows"] is not None
        has_c = "rows_csv" in d and d["rows_csv"] is not None
        if has_j and has_c:
            return u.inv(tid, "bad_shape")
        if not has_j and not has_c:
            return u.need(tid, ["rows"])
        raw_rows = []
        if has_c:
            parsed = u.parse_csv(d["rows_csv"], ("emp", "state", "wages_cents"), 50)
            if parsed is None or not parsed:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                raw_rows.append((r[0], r[1], u.csv_int(r[2], 0, 100000000000)))
        else:
            jr = d["rows"]
            if type(jr) is not list or not jr or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            for r in jr:
                if type(r) is not dict or set(r.keys()) != {"emp", "state", "wages_cents"}:
                    return u.inv(tid, "bad_row")
                raw_rows.append((r["emp"], r["state"], r["wages_cents"]))
        out = []
        for emp, st, wages in raw_rows:
            e = u.str_id(emp, 80)
            s = u.str_id(st, 8)
            w = u.int_in(wages, 0, 100000000000)
            if e is None or s is None or s not in table or w is None:
                return u.inv(tid, "bad_row")
            cap, er_rate, ee_rate = table[s]
            base = w if cap is None or w < cap else cap
            ee = u.div_he(base * ee_rate, 100000)
            er = u.div_he(base * er_rate, 100000)
            out.append({"emp": e, "state": s, "employee_cents": ee, "employer_cents": er})
        return {
            "task_id": tid, "status": "valid", "rows": out,
            "total_employee_cents": sum(x["employee_cents"] for x in out),
            "total_employer_cents": sum(x["employer_cents"] for x in out),
        }

    def fn_render_recip(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        pairs = {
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
        states = {
            "CA", "NY", "WA", "MA", "CO", "PA", "NJ", "OH", "WV", "VA", "MD", "DC",
            "IN", "KY", "MI", "IL", "IA", "WI", "MN", "ND",
        }
        miss = [k for k in ("live_state", "work_state", "cert_valid", "work_withheld")
                if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ls = u.str_id(d["live_state"], 2)
        ws = u.str_id(d["work_state"], 2)
        if ls is None or ws is None or ls not in states or ws not in states:
            return u.inv(tid, "bad_state")
        cv = d["cert_valid"]
        wh = d["work_withheld"]
        if type(cv) is not bool or type(wh) is not bool:
            return u.inv(tid, "bad_bool")
        recip = frozenset((ls, ws)) in pairs
        applies = recip and cv
        return {
            "task_id": tid, "status": "valid", "live_state": ls, "work_state": ws,
            "reciprocal": recip, "exemption_applies": applies, "flag_mismatch": applies and wh,
        }

    def fn_render_travel(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        states = {
            "CA", "NY", "WA", "MA", "CO", "TX", "PA", "NJ", "OH", "IL", "VA", "MD",
            "DC", "FL", "GA", "AZ", "NC", "MI", "KY", "WI",
        }
        miss = [k for k in ("wages_cents", "days") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        wages = u.int_in(d["wages_cents"], 0, 100000000000)
        if wages is None:
            return u.inv(tid, "bad_int")
        log = d["days"]
        if type(log) is not list or not log or len(log) > 50:
            return u.inv(tid, "bad_days")
        counts = {}
        for item in log:
            if type(item) is not dict or set(item.keys()) != {"state", "days"}:
                return u.inv(tid, "bad_days")
            st = u.str_id(item["state"], 2)
            dd = u.int_in(item["days"], 0, 366)
            if st is None or st not in states or dd is None:
                return u.inv(tid, "bad_days")
            counts[st] = counts.get(st, 0) + dd
        total_days = sum(counts.values())
        if total_days <= 0:
            return u.inv(tid, "bad_days")
        qualified = []
        for st in sorted(counts):
            dd = counts[st]
            prelim = u.div_he(wages * dd, total_days)
            th_days, th_cents = (0, 0) if st == "TX" else (183, 1000000)
            if dd > th_days or prelim > th_cents:
                qualified.append(st)
        if not qualified:
            qualified = [sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]]
        q_days = sum(counts[s] for s in qualified)
        alloc = {}
        for s in qualified:
            alloc[s] = u.div_he(wages * counts[s], q_days)
        residual = wages - sum(alloc.values())
        if residual:
            best = sorted(qualified, key=lambda s: (-counts[s], s))[0]
            alloc[best] += residual
        return {
            "task_id": tid, "status": "valid", "wages_cents": wages,
            "allocations": [
                {"state": s, "days": counts[s], "wages_cents": alloc[s]}
                for s in sorted(qualified)
            ],
        }

    def fn_render_w2rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        codes = {
            "A", "B", "C", "D", "E", "F", "G", "H", "J", "K", "L", "M", "N", "P",
            "Q", "R", "S", "T", "U", "V", "W", "Y", "Z", "AA", "BB", "DD", "EE",
            "FF", "GG", "HH",
        }
        header = (
            "emp", "gross_cents", "pretax401_cents", "sec125_cents", "gtl_cents",
            "box1_cents", "box3_cents", "box5_cents", "box12",
        )
        has_j = "rows" in d and d["rows"] is not None
        has_c = "rows_csv" in d and d["rows_csv"] is not None
        if has_j and has_c:
            return u.inv(tid, "bad_shape")
        if not has_j and not has_c:
            return u.need(tid, ["rows"])
        raw = []
        if has_c:
            grid = u.parse_csv(d["rows_csv"], header, 50)
            if grid is None or not grid:
                return u.inv(tid, "bad_csv")
            for r in grid:
                raw.append([
                    r[0], u.csv_int(r[1], 0, 100000000000), u.csv_int(r[2], 0, 100000000000),
                    u.csv_int(r[3], 0, 100000000000), u.csv_int(r[4], 0, 100000000000),
                    u.csv_int(r[5], 0, 100000000000), u.csv_int(r[6], 0, 100000000000),
                    u.csv_int(r[7], 0, 100000000000), r[8],
                ])
        else:
            jr = d["rows"]
            if type(jr) is not list or not jr or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            for r in jr:
                if type(r) is not dict or set(r.keys()) != set(header):
                    return u.inv(tid, "bad_row")
                raw.append([r[k] for k in header])
        out = []
        for emp, gross, k401, s125, gtl, b1, b3, b5, b12 in raw:
            e = u.str_id(emp, 80)
            vals = [u.int_in(x, 0, 100000000000) for x in (gross, k401, s125, gtl, b1, b3, b5)]
            if e is None or any(x is None for x in vals):
                return u.inv(tid, "bad_row")
            if type(b12) is not str or len(b12) > 100:
                return u.inv(tid, "bad_box12")
            if b12 == "":
                code_list = []
            else:
                code_list = b12.split(";")
                if any(c not in codes for c in code_list):
                    return u.inv(tid, "bad_box12")
            gross, k401, s125, gtl, b1, b3, b5 = vals
            ok1 = b1 == gross - k401 - s125 + gtl
            ok3 = b3 <= 16860000
            ok5 = b5 == gross - s125
            ok12 = len(code_list) == len(set(code_list))
            out.append({
                "emp": e, "box1_ok": ok1, "box3_ok": ok3, "box5_ok": ok5,
                "box12_ok": ok12, "ok": bool(ok1 and ok3 and ok5 and ok12),
            })
        return {
            "task_id": tid, "status": "valid", "rows": out,
            "all_ok": all(x["ok"] for x in out),
        }

    def fn_render_dd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        plans = {"medical", "dental_standalone", "hsa", "fsa"}
        header = ("emp", "plan_type", "employee_cents", "employer_cents")
        has_j = "rows" in d and d["rows"] is not None
        has_c = "rows_csv" in d and d["rows_csv"] is not None
        if has_j and has_c:
            return u.inv(tid, "bad_shape")
        if not has_j and not has_c:
            return u.need(tid, ["rows"])
        raw = []
        if has_c:
            grid = u.parse_csv(d["rows_csv"], header, 50)
            if grid is None or not grid:
                return u.inv(tid, "bad_csv")
            for r in grid:
                raw.append((
                    r[0], r[1],
                    u.csv_int(r[2], 0, 100000000000),
                    u.csv_int(r[3], 0, 100000000000),
                ))
        else:
            jr = d["rows"]
            if type(jr) is not list or not jr or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            for r in jr:
                if type(r) is not dict or set(r.keys()) != set(header):
                    return u.inv(tid, "bad_row")
                raw.append((r["emp"], r["plan_type"], r["employee_cents"], r["employer_cents"]))
        totals = {}
        for emp, plan, ee, er in raw:
            e = u.str_id(emp, 80)
            p = u.str_id(plan, 32)
            if e is None or p is None or p not in plans:
                return u.inv(tid, "bad_plan")
            a = u.int_in(ee, 0, 100000000000)
            b = u.int_in(er, 0, 100000000000)
            if a is None or b is None:
                return u.inv(tid, "bad_row")
            totals[e] = totals.get(e, 0)
            if p == "medical":
                totals[e] += a + b
        rows = [{"emp": e, "dd_cents": totals[e]} for e in sorted(totals)]
        return {
            "task_id": tid, "status": "valid", "employees": rows,
            "total_dd_cents": sum(r["dd_cents"] for r in rows),
        }

    RENDER_FNS = {
        "hr-tax-state-pfml-sdi-rates": fn_render_pfml,
        "hr-tax-state-reciprocity-qa": fn_render_recip,
        "hr-tax-traveling-workday-split": fn_render_travel,
        "hr-tax-w2-box-reconcile": fn_render_w2rec,
        "hr-tax-w2-box12-dd-health-cost": fn_render_dd,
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
