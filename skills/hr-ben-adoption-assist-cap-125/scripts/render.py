#!/usr/bin/env python3
"""Deterministic renderer for hr-ben-adoption-assist-cap-125."""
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
  "hr-ben-adoption-assist-cap-125": "hr-ben-adoption-assist-cap-125",
  "hr-ben-beneficiary-100pct-check": "hr-ben-beneficiary-100pct-check",
  "hr-ben-dependent-age26-term": "hr-ben-dependent-age26-term",
  "hr-ben-dependent-verify-audit": "hr-ben-dependent-verify-audit",
  "hr-ben-hdhp-irs-hsa-floor-qa": "hr-ben-hdhp-irs-hsa-floor-qa",
  "hr-ben-std-ltd-tax-choice-qa": "hr-ben-std-ltd-tax-choice-qa",
  "hr-ben-tobacco-spousal-surcharge": "hr-ben-tobacco-spousal-surcharge",
  "hr-ben-voluntary-portability": "hr-ben-voluntary-portability",
  "hr-bgcheck-7yr-address-gaps": "hr-bgcheck-7yr-address-gaps",
  "hr-bgcheck-supervisor-ref-gate": "hr-bgcheck-supervisor-ref-gate",
  "hr-cv-academic-bib-grants": "hr-cv-academic-bib-grants",
  "hr-fmla-recert-30d-6mo-audit": "hr-fmla-recert-30d-6mo-audit",
  "hr-fmla-rolling-12mo-balance": "hr-fmla-rolling-12mo-balance",
  "hr-fmla-unpaid-benefit-collect": "hr-fmla-unpaid-benefit-collect",
  "hr-fsa-health-depcare-caps": "hr-fsa-health-depcare-caps",
  "hr-global-in-pf-gratuity-calc": "hr-global-in-pf-gratuity-calc",
  "hr-global-latam-aguinaldo-13mo": "hr-global-latam-aguinaldo-13mo",
  "hr-global-posted-worker-a1-cert": "hr-global-posted-worker-a1-cert",
  "hr-global-sg-cpf-age-tier-calc": "hr-global-sg-cpf-age-tier-calc",
  "hr-global-statutory-severance": "hr-global-statutory-severance"
}
REQ_FIELDS = {
  "hr-ben-adoption-assist-cap-125": [
    "claims"
  ],
  "hr-ben-beneficiary-100pct-check": [
    "as_of",
    "beneficiaries"
  ],
  "hr-ben-dependent-age26-term": [
    "as_of",
    "plan_rule",
    "dependents"
  ],
  "hr-ben-dependent-verify-audit": [
    "as_of",
    "roster",
    "audit_log"
  ],
  "hr-ben-hdhp-irs-hsa-floor-qa": [
    "plan_year",
    "self_only_deductible",
    "family_deductible",
    "self_only_oop",
    "family_oop",
    "deductible_type"
  ],
  "hr-ben-std-ltd-tax-choice-qa": [
    "employee_id",
    "std_plan_type",
    "ltd_plan_type",
    "std_payroll_code",
    "ltd_payroll_code"
  ],
  "hr-ben-tobacco-spousal-surcharge": [
    "pay_periods_per_year"
  ],
  "hr-ben-voluntary-portability": [
    "employee_id",
    "termination_date",
    "policy_lines"
  ],
  "hr-bgcheck-7yr-address-gaps": [
    "report_date",
    "address_ranges",
    "employment_ranges"
  ],
  "hr-bgcheck-supervisor-ref-gate": [
    "policy_min_refs"
  ],
  "hr-cv-academic-bib-grants": [
    "cv_text"
  ],
  "hr-fmla-recert-30d-6mo-audit": [
    "rows"
  ],
  "hr-fmla-rolling-12mo-balance": [
    "policy",
    "request_date",
    "entitlement_hours",
    "usage"
  ],
  "hr-fmla-unpaid-benefit-collect": [
    "monthly_premium_cents",
    "leave_start",
    "leave_end",
    "method"
  ],
  "hr-fsa-health-depcare-caps": [
    "hc_fsa_cents",
    "lpfsa_cents",
    "dcfsa_cents",
    "hsa",
    "mfs"
  ],
  "hr-global-in-pf-gratuity-calc": [
    "as_of"
  ],
  "hr-global-latam-aguinaldo-13mo": [
    "as_of"
  ],
  "hr-global-posted-worker-a1-cert": [
    "home_country",
    "host_country",
    "a1_from",
    "a1_to",
    "deploy_start",
    "deploy_end",
    "pwd_notice_date"
  ],
  "hr-global-sg-cpf-age-tier-calc": [
    "dob",
    "as_of",
    "citizenship",
    "pr_year",
    "ordinary_wage_paise",
    "additional_wage_paise"
  ],
  "hr-global-statutory-severance": [
    "country",
    "monthly_salary_paise",
    "years",
    "age"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-ben-adoption-assist-cap-125": [
    "claims",
    "claims_csv"
  ],
  "hr-ben-beneficiary-100pct-check": [
    "as_of",
    "beneficiaries"
  ],
  "hr-ben-dependent-age26-term": [
    "as_of",
    "dependents",
    "dependents_csv",
    "plan_rule"
  ],
  "hr-ben-dependent-verify-audit": [
    "as_of",
    "audit_log",
    "roster"
  ],
  "hr-ben-hdhp-irs-hsa-floor-qa": [
    "deductible_type",
    "embedded_individual_deductible",
    "family_deductible",
    "family_oop",
    "plan_year",
    "self_only_deductible",
    "self_only_oop"
  ],
  "hr-ben-std-ltd-tax-choice-qa": [
    "employee_id",
    "ltd_payroll_code",
    "ltd_plan_type",
    "std_payroll_code",
    "std_plan_type"
  ],
  "hr-ben-tobacco-spousal-surcharge": [
    "attestations",
    "attestations_csv",
    "pay_periods_per_year"
  ],
  "hr-ben-voluntary-portability": [
    "employee_id",
    "policy_lines",
    "termination_date"
  ],
  "hr-bgcheck-7yr-address-gaps": [
    "address_ranges",
    "employment_ranges",
    "report_date"
  ],
  "hr-bgcheck-supervisor-ref-gate": [
    "policy_min_refs",
    "references",
    "references_csv"
  ],
  "hr-cv-academic-bib-grants": [
    "cv_text"
  ],
  "hr-fmla-recert-30d-6mo-audit": [
    "rows",
    "rows_csv"
  ],
  "hr-fmla-rolling-12mo-balance": [
    "entitlement_hours",
    "policy",
    "request_date",
    "usage"
  ],
  "hr-fmla-unpaid-benefit-collect": [
    "leave_end",
    "leave_start",
    "method",
    "monthly_premium_cents"
  ],
  "hr-fsa-health-depcare-caps": [
    "carryover_cents",
    "dcfsa_cents",
    "hc_fsa_cents",
    "hsa",
    "lpfsa_cents",
    "mfs"
  ],
  "hr-global-in-pf-gratuity-calc": [
    "as_of",
    "employees",
    "employees_csv"
  ],
  "hr-global-latam-aguinaldo-13mo": [
    "as_of",
    "employees",
    "employees_csv"
  ],
  "hr-global-posted-worker-a1-cert": [
    "a1_from",
    "a1_to",
    "deploy_end",
    "deploy_start",
    "home_country",
    "host_country",
    "pwd_notice_date"
  ],
  "hr-global-sg-cpf-age-tier-calc": [
    "additional_wage_paise",
    "as_of",
    "citizenship",
    "dob",
    "ordinary_wage_paise",
    "pr_year"
  ],
  "hr-global-statutory-severance": [
    "age",
    "country",
    "monthly_salary_paise",
    "years"
  ]
}.items()}
CSV_MODES = {
  "hr-ben-adoption-assist-cap-125": [
    "claims",
    "claims_csv"
  ],
  "hr-ben-dependent-age26-term": [
    "dependents",
    "dependents_csv"
  ],
  "hr-ben-tobacco-spousal-surcharge": [
    "attestations",
    "attestations_csv"
  ],
  "hr-bgcheck-supervisor-ref-gate": [
    "references",
    "references_csv"
  ],
  "hr-fmla-recert-30d-6mo-audit": [
    "rows",
    "rows_csv"
  ],
  "hr-global-in-pf-gratuity-calc": [
    "employees",
    "employees_csv"
  ],
  "hr-global-latam-aguinaldo-13mo": [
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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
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
    def render_adoption(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        csv_raw = d.get("claims_csv")
        json_claims = d.get("claims")
        if csv_raw is None and json_claims is None:
            return u.need(tid, ["claims"])
        parsed = []
        if csv_raw is not None:
            if not isinstance(csv_raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(csv_raw, ("employee_id", "claim_date", "amount_cents", "receipt_ok"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            if len(rows) == 0:
                return u.inv(tid, "empty_claims")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                emp = u.str_id(row[0], 80)
                dt = u.parse_date(row[1])
                amt = u.csv_int(row[2], 0, 1000000000)
                rc = u.csv_bool(row[3])
                if emp is None or dt is None or amt is None or rc is None:
                    return u.inv(tid, "bad_row")
                if rc is not True:
                    return u.inv(tid, "missing_receipt")
                parsed.append((emp, amt))
        else:
            if not isinstance(json_claims, list):
                return u.inv(tid, "bad_input")
            if len(json_claims) == 0:
                return u.inv(tid, "empty_claims")
            for it in json_claims:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                emp = u.str_id(it.get("employee_id"), 80)
                dt = u.parse_date(it.get("claim_date"))
                amt = u.int_in(it.get("amount_cents"), 0, 1000000000)
                rc = it.get("receipt_ok")
                if emp is None or dt is None or amt is None or type(rc) is not bool:
                    return u.inv(tid, "bad_row")
                if rc is not True:
                    return u.inv(tid, "missing_receipt")
                parsed.append((emp, amt))
        by_emp = {}
        for emp, amt in parsed:
            if emp in by_emp:
                by_emp[emp] = by_emp[emp] + amt
            else:
                by_emp[emp] = amt
        cap = 1767000
        total = 0
        excluded = 0
        for amt in by_emp.values():
            total = total + amt
            excluded = excluded + (amt if amt < cap else cap)
        return {
            "task_id": tid,
            "status": "valid",
            "employee_count": len(by_emp),
            "qualified_claim_count": len(parsed),
            "total_qualified_cents": total,
            "excluded_cents": excluded,
            "excess_cents": total - excluded,
            "w2_box12_code": "T",
            "w2_box12_cents": total,
            "fica_taxable": True,
            "fit_exempt": True,
        }

    def render_beneficiary(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("as_of") is None:
            missing.append("as_of")
        if d.get("beneficiaries") is None:
            missing.append("beneficiaries")
        if missing:
            return u.need(tid, missing)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_date")
        bens = d.get("beneficiaries")
        if not isinstance(bens, list) or len(bens) == 0:
            return u.inv(tid, "bad_input")
        ptotal = 0
        ctotal = 0
        minors = 0
        for b in bens:
            if not isinstance(b, dict):
                return u.inv(tid, "bad_beneficiary")
            tier = b.get("tier")
            if tier != "primary" and tier != "contingent":
                return u.inv(tid, "bad_tier")
            pct = u.int_in(b.get("pct"), 0, 100)
            if pct is None:
                return u.inv(tid, "bad_share")
            ssn = b.get("ssn")
            if not isinstance(ssn, str) or len(ssn) != 11 or ssn[3] != "-" or ssn[6] != "-":
                return u.inv(tid, "bad_ssn")
            digits = ssn[0:3] + ssn[4:6] + ssn[7:11]
            for ch in digits:
                if ch not in "0123456789":
                    return u.inv(tid, "bad_ssn")
            dob = u.parse_date(b.get("dob"))
            if dob is None or dob > as_of:
                return u.inv(tid, "bad_dob")
            trust = b.get("trust")
            if type(trust) is not bool:
                return u.inv(tid, "bad_beneficiary")
            age = as_of.year - dob.year
            if (as_of.month, as_of.day) < (dob.month, dob.day):
                age = age - 1
            if age < 18 and trust is False:
                minors = minors + 1
            if tier == "primary":
                ptotal = ptotal + pct
            else:
                ctotal = ctotal + pct
        if ptotal != 100 or ctotal != 100:
            return u.inv(tid, "shares_not_100")
        return {
            "task_id": tid,
            "status": "valid",
            "primary_total_pct": ptotal,
            "contingent_total_pct": ctotal,
            "beneficiary_count": len(bens),
            "minor_without_trust": minors,
            "minor_flag": minors > 0,
        }

    def render_age26(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("as_of") is None:
            missing.append("as_of")
        if d.get("plan_rule") is None:
            missing.append("plan_rule")
        if d.get("dependents") is None and d.get("dependents_csv") is None:
            missing.append("dependents")
        if missing:
            return u.need(tid, missing)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_date")
        rule = d.get("plan_rule")
        if rule != "dob" and rule != "eom":
            return u.inv(tid, "bad_plan_rule")
        raw = d.get("dependents_csv")
        deps = d.get("dependents")
        rows = []
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("emp", "dep", "dob"), 50)
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) == 0:
                return u.inv(tid, "empty_dependents")
            for r in table:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "bad_row")
                e = u.str_id(r[0], 80)
                dp = u.str_id(r[1], 80)
                dob = u.parse_date(r[2])
                if e is None or dp is None or dob is None:
                    return u.inv(tid, "bad_row")
                rows.append((e, dp, dob))
        else:
            if not isinstance(deps, list):
                return u.inv(tid, "bad_input")
            if len(deps) == 0:
                return u.inv(tid, "empty_dependents")
            for it in deps:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                e = u.str_id(it.get("emp"), 80)
                dp = u.str_id(it.get("dep"), 80)
                dob = u.parse_date(it.get("dob"))
                if e is None or dp is None or dob is None:
                    return u.inv(tid, "bad_row")
                rows.append((e, dp, dob))
        y = as_of.year + (1 if as_of.month == 12 else 0)
        m = 1 if as_of.month == 12 else as_of.month + 1
        if m == 2:
            leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
            last = 29 if leap else 28
        elif m in (4, 6, 9, 11):
            last = 30
        else:
            last = 31
        days = []
        for e, dp, dob in rows:
            if dob.year == y - 26 and dob.month == m:
                days.append(dob.day if rule == "dob" else last)
        days.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "plan_rule": rule,
            "dependent_count": len(rows),
            "flagged_count": len(days),
            "cobra_packet": len(days) > 0,
            "cobra_months": 36,
            "termination_year": y,
            "termination_month": m,
            "termination_days": days,
        }

    def render_audit(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gaps = [k for k in ("as_of", "roster", "audit_log") if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_date")
        roster = d.get("roster")
        log = d.get("audit_log")
        if not isinstance(roster, list) or len(roster) == 0 or not isinstance(log, list):
            return u.inv(tid, "bad_input")
        rel_by_id = {}
        ev_by_id = {}
        for item in roster:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_roster")
            e = u.str_id(item.get("employee_id"), 80)
            dep = u.str_id(item.get("dependent_id"), 80)
            rel = item.get("relation")
            ev = u.parse_date(item.get("event_date"))
            if e is None or dep is None or ev is None or (rel != "spouse" and rel != "child"):
                return u.inv(tid, "bad_roster")
            if dep in rel_by_id:
                return u.inv(tid, "duplicate_dependent")
            rel_by_id[dep] = rel
            ev_by_id[dep] = ev
        verified = {}
        for item in log:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_audit")
            dep = u.str_id(item.get("dependent_id"), 80)
            doc = item.get("doc_type")
            ver = item.get("verified")
            if dep is None or (doc != "marriage" and doc != "birth") or type(ver) is not bool:
                return u.inv(tid, "bad_audit")
            if dep in verified:
                return u.inv(tid, "duplicate_dependent")
            expected = "marriage" if rel_by_id.get(dep) == "spouse" else "birth"
            if dep not in rel_by_id or doc != expected:
                return u.inv(tid, "doc_mismatch" if dep in rel_by_id else "audit_mismatch")
            verified[dep] = ver
        if len(verified) != len(rel_by_id):
            return u.inv(tid, "audit_mismatch")
        pending = 0
        flagged = 0
        vcount = 0
        for dep, rel in rel_by_id.items():
            if verified[dep]:
                vcount = vcount + 1
            else:
                deadline = ev_by_id[dep] + datetime.timedelta(days=60)
                if as_of > deadline:
                    flagged = flagged + 1
                else:
                    pending = pending + 1
        return {
            "task_id": tid,
            "status": "valid",
            "enrolled_count": len(rel_by_id),
            "verified_count": vcount,
            "pending_count": pending,
            "flagged_count": flagged,
            "cobra_ineligible_count": flagged,
            "drop_queue_count": flagged,
        }

    def render_hdhp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = (
            "plan_year",
            "self_only_deductible",
            "family_deductible",
            "self_only_oop",
            "family_oop",
            "deductible_type",
        )
        gaps = [k for k in required if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        year = u.int_in(d.get("plan_year"), 2024, 2026)
        if year is None:
            return u.inv(tid, "bad_year")
        sd = u.int_in(d.get("self_only_deductible"), 0, 1000000000)
        fd = u.int_in(d.get("family_deductible"), 0, 1000000000)
        so = u.int_in(d.get("self_only_oop"), 0, 1000000000)
        fo = u.int_in(d.get("family_oop"), 0, 1000000000)
        if sd is None or fd is None or so is None or fo is None:
            return u.inv(tid, "bad_number")
        dtype = d.get("deductible_type")
        if dtype != "aggregate" and dtype != "embedded":
            return u.inv(tid, "bad_deductible_type")
        if year == 2024:
            min_s, min_f, max_s, max_f = 1600, 3200, 8050, 16100
        elif year == 2025:
            min_s, min_f, max_s, max_f = 1650, 3300, 8300, 16600
        else:
            min_s, min_f, max_s, max_f = 1700, 3400, 8500, 17000
        emb = d.get("embedded_individual_deductible")
        if dtype == "embedded":
            if emb is None:
                return u.need(tid, ["embedded_individual_deductible"])
            emb_v = u.int_in(emb, 0, 1000000000)
            if emb_v is None:
                return u.inv(tid, "bad_number")
            trap = emb_v < min_f
        else:
            if emb is not None:
                return u.inv(tid, "bad_deductible_type")
            trap = False
        sd_ok = sd >= min_s
        fd_ok = fd >= min_f
        so_ok = so <= max_s
        fo_ok = fo <= max_f
        return {
            "task_id": tid,
            "status": "valid",
            "plan_year": year,
            "hdhp_compliant": sd_ok and fd_ok and so_ok and fo_ok and not trap,
            "self_only_deductible_ok": sd_ok,
            "family_deductible_ok": fd_ok,
            "embedded_trap": trap,
            "self_only_oop_ok": so_ok,
            "family_oop_ok": fo_ok,
            "min_self_only_deductible": min_s,
            "min_family_deductible": min_f,
            "max_self_only_oop": max_s,
            "max_family_oop": max_f,
        }

    RENDER_FNS = {
        "hr-ben-adoption-assist-cap-125": render_adoption,
        "hr-ben-beneficiary-100pct-check": render_beneficiary,
        "hr-ben-dependent-age26-term": render_age26,
        "hr-ben-dependent-verify-audit": render_audit,
        "hr-ben-hdhp-irs-hsa-floor-qa": render_hdhp,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_std_ltd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("employee_id", "std_plan_type", "ltd_plan_type", "std_payroll_code", "ltd_payroll_code")
        missing = [k for k in req if k not in d or d.get(k) is None or (isinstance(d.get(k), str) and not d.get(k).strip())]
        if missing:
            return u.need(tid, missing)
        eid = u.str_id(d.get("employee_id"))
        if eid is None:
            return u.inv(tid, "employee_id")
        plans = ("employer_paid", "employee_posttax")
        codes = ("pretax", "posttax")
        sp = d.get("std_plan_type")
        lp = d.get("ltd_plan_type")
        sc = d.get("std_payroll_code")
        lc = d.get("ltd_payroll_code")
        if not isinstance(sp, str) or sp not in plans:
            return u.inv(tid, "std_plan_type")
        if not isinstance(lp, str) or lp not in plans:
            return u.inv(tid, "ltd_plan_type")
        if not isinstance(sc, str) or sc not in codes:
            return u.inv(tid, "std_payroll_code")
        if not isinstance(lc, str) or lc not in codes:
            return u.inv(tid, "ltd_payroll_code")
        exp = {"employer_paid": "pretax", "employee_posttax": "posttax"}
        sp_ok = sc == exp[sp]
        lp_ok = lc == exp[lp]
        return {
            "task_id": tid, "status": "valid", "employee_id": eid,
            "std_parity": sp_ok, "ltd_parity": lp_ok,
            "std_payout_taxable": sp == "employer_paid",
            "ltd_payout_taxable": lp == "employer_paid",
            "compliant": sp_ok and lp_ok,
        }

    def fn_render_surcharge(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        if "pay_periods_per_year" not in d or d.get("pay_periods_per_year") is None or (isinstance(d.get("pay_periods_per_year"), str) and not d.get("pay_periods_per_year").strip()):
            return u.need(tid, ["pay_periods_per_year"])
        periods = u.int_in(d.get("pay_periods_per_year"), 1, 52)
        if periods is None:
            return u.inv(tid, "pay_periods_per_year")
        has_json = "attestations" in d and d.get("attestations") is not None
        has_csv = "attestations_csv" in d and d.get("attestations_csv") is not None and not (isinstance(d.get("attestations_csv"), str) and not d.get("attestations_csv").strip())
        if not has_json and not has_csv:
            return u.need(tid, ["attestations"])
        parsed = []
        if has_json:
            raw = d.get("attestations")
            if not isinstance(raw, list) or not raw or len(raw) > 50:
                return u.inv(tid, "attestations")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "attestations")
                eid = u.str_id(r.get("employee_id"))
                tob = r.get("tobacco_use")
                wv = r.get("cessation_waiver")
                spv = r.get("spouse_employer_coverage")
                mon = u.int_in(r.get("monthly_surcharge_cents"), 0, 1000000)
                if eid is None or not isinstance(tob, str) or tob not in ("user", "non_user"):
                    return u.inv(tid, "attestations")
                if isinstance(wv, bool):
                    wa = wv
                elif isinstance(wv, str) and wv in ("true", "false"):
                    wa = wv == "true"
                else:
                    return u.inv(tid, "attestations")
                if isinstance(spv, bool):
                    scov = spv
                elif isinstance(spv, str) and spv in ("true", "false"):
                    scov = spv == "true"
                else:
                    return u.inv(tid, "attestations")
                if mon is None:
                    return u.inv(tid, "attestations")
                parsed.append((eid, tob, wa, scov, mon))
        else:
            raw = d.get("attestations_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "attestations_csv")
            rows = u.parse_csv(raw, ("employee_id", "tobacco_use", "cessation_waiver", "spouse_employer_coverage", "monthly_surcharge_cents"), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "attestations_csv")
            for r in rows:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "attestations_csv")
                eid = u.str_id(r[0])
                if eid is None or not isinstance(r[1], str) or r[1] not in ("user", "non_user"):
                    return u.inv(tid, "attestations_csv")
                wa = u.csv_bool(r[2])
                scov = u.csv_bool(r[3])
                mon = u.csv_int(r[4], 0, 1000000)
                if wa is None or scov is None or mon is None:
                    return u.inv(tid, "attestations_csv")
                parsed.append((eid, r[1], wa, scov, mon))
        out_rows = []
        total_monthly = 0
        total_check = 0
        all_match = True
        for eid, tob, wa, scov, mon in parsed:
            tob_ap = tob == "user" and not wa
            sp_ap = scov
            comp = (5000 if tob_ap else 0) + (10000 if sp_ap else 0)
            pc = u.div_he(comp * 12, periods)
            match = mon == comp
            all_match = all_match and match
            total_monthly += comp
            total_check += pc
            out_rows.append({
                "employee_id": eid, "tobacco_surcharge_applies": tob_ap,
                "spousal_surcharge_applies": sp_ap, "computed_monthly_cents": comp,
                "declared_monthly_cents": mon, "monthly_match": match,
                "per_paycheck_cents": pc,
            })
        return {
            "task_id": tid, "status": "valid", "rows": out_rows,
            "total_computed_monthly_cents": total_monthly,
            "total_per_paycheck_cents": total_check, "all_monthly_match": all_match,
        }

    def fn_render_portability(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("employee_id", "termination_date", "policy_lines")
        missing = [k for k in req if k not in d or d.get(k) is None or (isinstance(d.get(k), str) and not d.get(k).strip())]
        if missing:
            return u.need(tid, missing)
        eid = u.str_id(d.get("employee_id"))
        if eid is None:
            return u.inv(tid, "employee_id")
        term = u.parse_date(d.get("termination_date"))
        if term is None:
            return u.inv(tid, "termination_date")
        lines = d.get("policy_lines")
        if not isinstance(lines, list):
            return u.inv(tid, "policy_lines")
        allowed = {"life", "ci", "accident", "medical", "dental", "vision"}
        seen = set()
        for item in lines:
            if not isinstance(item, str) or item not in allowed:
                return u.inv(tid, "policy_lines")
            seen.add(item)
        portable = sorted(x for x in seen if x in {"life", "ci", "accident"})
        deadline = term + datetime.timedelta(days=31)
        return {
            "task_id": tid, "status": "valid", "employee_id": eid,
            "termination_date": term.isoformat(), "portable_lines": portable,
            "portable_count": len(portable), "flagged": len(portable) > 0,
            "deadline_date": deadline.isoformat(),
        }

    def fn_render_bg_gaps(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("report_date", "address_ranges", "employment_ranges")
        missing = [k for k in req if k not in d or d.get(k) is None or (isinstance(d.get(k), str) and not d.get(k).strip())]
        if missing:
            return u.need(tid, missing)
        end_d = u.parse_date(d.get("report_date"))
        if end_d is None:
            return u.inv(tid, "report_date")

        def minus_months(day, months):
            total = day.year * 12 + (day.month - 1) - months
            y, m0 = divmod(total, 12)
            m = m0 + 1
            leap = (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
            dim = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
            return datetime.date(y, m, min(day.day, dim[m - 1]))

        start_d = minus_months(end_d, 84)

        def parse_ranges(field, key):
            raw = d.get(key)
            if not isinstance(raw, list):
                return None
            parsed = []
            for it in raw:
                if not isinstance(it, list) or len(it) != 2:
                    return None
                s = u.parse_date(it[0])
                e = u.parse_date(it[1])
                if s is None or e is None or e < s:
                    return None
                parsed.append((s, e))
            return parsed

        addr = parse_ranges("address_ranges", "address_ranges")
        if addr is None:
            return u.inv(tid, "address_ranges")
        emp = parse_ranges("employment_ranges", "employment_ranges")
        if emp is None:
            return u.inv(tid, "employment_ranges")

        def max_gap(ranges):
            clipped = []
            for s, e in ranges:
                if e < start_d or s > end_d:
                    continue
                cs = s if s > start_d else start_d
                ce = e if e < end_d else end_d
                clipped.append((cs, ce))
            if not clipped:
                return (end_d - start_d).days + 1
            clipped.sort()
            best = (clipped[0][0] - start_d).days
            cs, ce = clipped[0]
            for s, e in clipped[1:]:
                if (s - ce).days <= 1:
                    if e > ce:
                        ce = e
                else:
                    gap = (s - ce).days - 1
                    if gap > best:
                        best = gap
                    cs, ce = s, e
            tail = (end_d - ce).days
            if tail > best:
                best = tail
            return best

        ag = max_gap(addr)
        eg = max_gap(emp)
        aok = ag <= 30
        eok = eg <= 30
        return {
            "task_id": tid, "status": "valid",
            "window_start": start_d.isoformat(), "window_end": end_d.isoformat(),
            "address_max_gap_days": ag, "employment_max_gap_days": eg,
            "address_ok": aok, "employment_ok": eok, "compliant": aok and eok,
        }

    def fn_render_ref_gate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        if "policy_min_refs" not in d or d.get("policy_min_refs") is None or (isinstance(d.get("policy_min_refs"), str) and not d.get("policy_min_refs").strip()):
            return u.need(tid, ["policy_min_refs"])
        min_refs = u.int_in(d.get("policy_min_refs"), 1, 20)
        if min_refs is None:
            return u.inv(tid, "policy_min_refs")
        has_json = "references" in d and d.get("references") is not None
        has_csv = "references_csv" in d and d.get("references_csv") is not None and not (isinstance(d.get("references_csv"), str) and not d.get("references_csv").strip())
        if not has_json and not has_csv:
            return u.need(tid, ["references"])
        rel_set = {"direct_supervisor", "manager_other", "peer", "personal", "friend"}
        parsed = []
        if has_json:
            raw = d.get("references")
            if not isinstance(raw, list) or not raw or len(raw) > 50:
                return u.inv(tid, "references")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "references")
                cid = u.str_id(r.get("candidate_id"))
                rel = r.get("relationship")
                vv = r.get("verified")
                cv = r.get("completed")
                if cid is None or not isinstance(rel, str) or rel not in rel_set:
                    return u.inv(tid, "references")
                if isinstance(vv, bool):
                    ver = vv
                elif isinstance(vv, str) and vv in ("true", "false"):
                    ver = vv == "true"
                else:
                    return u.inv(tid, "references")
                if isinstance(cv, bool):
                    comp = cv
                elif isinstance(cv, str) and cv in ("true", "false"):
                    comp = cv == "true"
                else:
                    return u.inv(tid, "references")
                parsed.append((cid, rel, ver, comp))
        else:
            raw = d.get("references_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "references_csv")
            rows = u.parse_csv(raw, ("candidate_id", "relationship", "verified", "completed"), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "references_csv")
            for r in rows:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "references_csv")
                cid = u.str_id(r[0])
                rel = r[1]
                if cid is None or not isinstance(rel, str) or rel not in rel_set:
                    return u.inv(tid, "references_csv")
                ver = u.csv_bool(r[2])
                comp = u.csv_bool(r[3])
                if ver is None or comp is None:
                    return u.inv(tid, "references_csv")
                parsed.append((cid, rel, ver, comp))
        completed = 0
        sup_verified = 0
        personal_friend = 0
        for cid, rel, ver, comp in parsed:
            if comp:
                completed += 1
                if rel == "direct_supervisor" and ver:
                    sup_verified += 1
                if rel in ("personal", "friend"):
                    personal_friend += 1
        passed = completed >= min_refs and sup_verified >= 1 and personal_friend == 0
        return {
            "task_id": tid, "status": "valid", "policy_min_refs": min_refs,
            "completed_count": completed, "verified_supervisor_count": sup_verified,
            "personal_friend_count": personal_friend, "passed": passed,
        }

    RENDER_FNS = {
        "hr-ben-std-ltd-tax-choice-qa": fn_render_std_ltd,
        "hr-ben-tobacco-spousal-surcharge": fn_render_surcharge,
        "hr-ben-voluntary-portability": fn_render_portability,
        "hr-bgcheck-7yr-address-gaps": fn_render_bg_gaps,
        "hr-bgcheck-supervisor-ref-gate": fn_render_ref_gate,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_cv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "cv_text" not in d or d["cv_text"] is None:
            return u.need(tid, ["cv_text"])
        cv = d["cv_text"]
        if not isinstance(cv, str) or len(cv) > 4000 or not cv.strip():
            return u.inv(tid, "bad_cv_text")
        import re
        pubs = []
        grants = []
        courses = []
        total = 0
        for raw in cv.splitlines():
            line = raw.strip()
            if line.startswith("PUB:"):
                body = line[4:].strip()
                my = re.search(r"\((\d{4})\)", body)
                md = re.search(r"10\.\d{4,9}/[^\s;,]+", body)
                doi = md.group(0).rstrip(".") if md else None
                pubs.append({"citation": body, "year": int(my.group(1)) if my else None, "doi": doi})
            elif line.startswith("GRANT:"):
                body = line[6:].strip()
                ma = re.search(r"\$([0-9][0-9,]*)", body)
                cents = int(ma.group(1).replace(",", "")) * 100 if ma else None
                mt = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", body)
                gdate = None
                if mt:
                    pd = u.parse_date(mt.group(1))
                    if pd is not None:
                        gdate = pd.isoformat()
                grants.append({"text": body, "amount_cents": cents, "date": gdate})
                if cents is not None:
                    total += cents
            elif line.startswith("COURSE:"):
                body = line[7:].strip()
                mc = re.search(r"\b([A-Z]{2,5})\s?(\d{3,4}[A-Z]?)\b", body)
                if mc:
                    courses.append(mc.group(1) + mc.group(2))
        if not (pubs or grants or courses):
            return u.inv(tid, "no_records")
        return {"task_id": tid, "status": "valid", "publications": pubs, "grants": grants, "courses": courses, "total_grant_cents": total}

    def fn_render_recert(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        srcj = "rows" in d and d["rows"] is not None
        srcc = "rows_csv" in d and d["rows_csv"] is not None
        if not srcj and not srcc:
            return u.need(tid, ["rows"])
        import datetime
        header = ("employee", "cert_date", "min_duration_days", "request_date")
        rows = []
        if srcj:
            rawrows = d["rows"]
            if not isinstance(rawrows, list) or len(rawrows) < 1 or len(rawrows) > 50:
                return u.inv(tid, "bad_rows")
            for r in rawrows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                ev, cdv, mdv, rdv = r.get("employee"), r.get("cert_date"), r.get("min_duration_days"), r.get("request_date")
                emp = u.str_id(ev) if isinstance(ev, str) else None
                cd = u.parse_date(cdv) if isinstance(cdv, str) else None
                md = u.int_in(mdv, 1, 365) if type(mdv) is int else None
                rd = u.parse_date(rdv) if isinstance(rdv, str) else None
                if emp is None or cd is None or md is None or rd is None:
                    return u.inv(tid, "bad_row")
                rows.append((emp, cd, md, rd))
        else:
            raw = d["rows_csv"]
            if not isinstance(raw, str) or not raw.strip():
                return u.inv(tid, "bad_csv")
            p = u.parse_csv(raw, header, max_rows=50)
            if p is None or not isinstance(p, list) or len(p) < 1:
                return u.inv(tid, "bad_csv")
            if isinstance(p[0], list) and len(p[0]) >= 2 and p[0][0] == "employee" and p[0][1] == "cert_date":
                p = p[1:]
            if len(p) < 1:
                return u.inv(tid, "bad_rows")
            for r in p:
                if not isinstance(r, list) or len(r) < 4:
                    return u.inv(tid, "bad_row")
                emp = u.str_id(r[0]) if isinstance(r[0], str) else None
                cd = u.parse_date(r[1]) if isinstance(r[1], str) else None
                md = u.csv_int(r[2], 1, 365) if isinstance(r[2], str) else None
                rd = u.parse_date(r[3]) if isinstance(r[3], str) else None
                if emp is None or cd is None or md is None or rd is None:
                    return u.inv(tid, "bad_row")
                rows.append((emp, cd, md, rd))
        items = []
        prem = 0
        for emp, cd, md, rd in rows:
            gap = md
            if gap < 30:
                gap = 30
            if gap > 180:
                gap = 180
            earliest = cd + datetime.timedelta(days=gap)
            is_prem = rd < earliest
            if is_prem:
                prem += 1
            items.append({"employee": emp, "cert_date": cd.isoformat(), "earliest_recert_date": earliest.isoformat(), "request_date": rd.isoformat(), "gap_days": gap, "premature": is_prem})
        return {"task_id": tid, "status": "valid", "items": items, "premature_count": prem}

    def fn_render_rolling(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("policy", "request_date", "entitlement_hours", "usage")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        import datetime
        pol = d["policy"]
        if not isinstance(pol, str) or pol not in ("rolling_backward", "calendar_year", "forward_12mo"):
            return u.inv(tid, "bad_policy")
        rv = d["request_date"]
        if not isinstance(rv, str):
            return u.inv(tid, "bad_request_date")
        rd = u.parse_date(rv)
        if rd is None:
            return u.inv(tid, "bad_request_date")
        ev = d["entitlement_hours"]
        if type(ev) is not int:
            return u.inv(tid, "bad_entitlement")
        ent = u.int_in(ev, 0, 2080)
        if ent is None:
            return u.inv(tid, "bad_entitlement")
        usage = d["usage"]
        if not isinstance(usage, list) or len(usage) > 200:
            return u.inv(tid, "bad_usage")
        ents = []
        for it in usage:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_usage")
            dv, hv = it.get("date"), it.get("hours")
            if not isinstance(dv, str) or type(hv) is not int:
                return u.inv(tid, "bad_usage")
            dd = u.parse_date(dv)
            hh = u.int_in(hv, 0, 2080)
            if dd is None or hh is None:
                return u.inv(tid, "bad_usage")
            ents.append((dd, hh))
        if pol == "rolling_backward":
            ws = rd - datetime.timedelta(days=365)
            we = rd
            def inside(x):
                return ws < x <= we
        elif pol == "calendar_year":
            ws = datetime.date(rd.year, 1, 1)
            we = rd
            def inside(x):
                return ws <= x <= we
        else:
            ws = rd
            we = rd + datetime.timedelta(days=365)
            def inside(x):
                return ws <= x < we
        used = 0
        for dd, hh in ents:
            if inside(dd):
                used += hh
        rem = ent - used
        if rem < 0:
            rem = 0
        return {"task_id": tid, "status": "valid", "policy": pol, "window_start": ws.isoformat(), "window_end": we.isoformat(), "used_hours": used, "remaining_hours": rem}

    def fn_render_unpaid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("monthly_premium_cents", "leave_start", "leave_end", "method")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        import datetime
        mv = d["monthly_premium_cents"]
        if type(mv) is not int:
            return u.inv(tid, "bad_premium")
        monthly = u.int_in(mv, 1, 100000000)
        if monthly is None:
            return u.inv(tid, "bad_premium")
        lsv = d["leave_start"]
        if not isinstance(lsv, str):
            return u.inv(tid, "bad_leave_start")
        ls = u.parse_date(lsv)
        if ls is None:
            return u.inv(tid, "bad_leave_start")
        lev = d["leave_end"]
        if not isinstance(lev, str):
            return u.inv(tid, "bad_leave_end")
        le = u.parse_date(lev)
        if le is None:
            return u.inv(tid, "bad_leave_end")
        if le < ls:
            return u.inv(tid, "bad_leave_range")
        method = d["method"]
        if not isinstance(method, str) or method not in ("prepay", "pay_as_you_go", "catch_up"):
            return u.inv(tid, "bad_method")
        months = (le.year - ls.year) * 12 + (le.month - ls.month) + 1
        total = monthly * months
        sched = []
        if method == "prepay":
            due = ls - datetime.timedelta(days=30)
            sched.append({"due_date": due.isoformat(), "amount_cents": total})
        elif method == "pay_as_you_go":
            base = ls.year * 12 + (ls.month - 1)
            for i in range(months):
                idx = base + i
                y = idx // 12
                m = idx % 12 + 1
                sched.append({"due_date": datetime.date(y, m, 1).isoformat(), "amount_cents": monthly})
        else:
            due = le + datetime.timedelta(days=30)
            sched.append({"due_date": due.isoformat(), "amount_cents": total})
        return {"task_id": tid, "status": "valid", "method": method, "months_covered": months, "total_cents": total, "schedule": sched}

    def fn_render_fsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("hc_fsa_cents", "lpfsa_cents", "dcfsa_cents", "hsa", "mfs")
        miss = sorted([k for k in req if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in ("hc_fsa_cents", "lpfsa_cents", "dcfsa_cents"):
            v = d[k]
            if type(v) is not int:
                return u.inv(tid, "bad_amount")
            n = u.int_in(v, 0, 100000000)
            if n is None:
                return u.inv(tid, "bad_amount")
            vals[k] = n
        hsa = d["hsa"]
        mfs = d["mfs"]
        if type(hsa) is not bool or type(mfs) is not bool:
            return u.inv(tid, "bad_flag")
        carry = 0
        if "carryover_cents" in d and d["carryover_cents"] is not None:
            cv = d["carryover_cents"]
            if type(cv) is not int:
                return u.inv(tid, "bad_carryover")
            carry = u.int_in(cv, 0, 100000000)
            if carry is None:
                return u.inv(tid, "bad_carryover")
        hc = vals["hc_fsa_cents"]
        lp = vals["lpfsa_cents"]
        dc = vals["dcfsa_cents"]
        if hsa and hc > 0:
            return u.inv(tid, "hsa_gpfsa_conflict")
        if lp > 0 and not hsa:
            return u.inv(tid, "lpfsa_requires_hsa")
        if hc > 330000:
            return u.inv(tid, "hc_fsa_over_cap")
        if lp > 330000:
            return u.inv(tid, "lpfsa_over_cap")
        dcap = 250000 if mfs else 500000
        if dc > dcap:
            return u.inv(tid, "dcfsa_over_cap")
        if carry > 66000:
            return u.inv(tid, "carryover_over_cap")
        return {"task_id": tid, "status": "valid", "hc_fsa_cents": hc, "lpfsa_cents": lp, "dcfsa_cents": dc, "dcfsa_cap_cents": dcap, "carryover_cents": carry, "carryover_allowed_cents": min(carry, 66000), "total_election_cents": hc + lp + dc, "hsa_compatible": not (hsa and hc > 0)}

    RENDER_FNS = {
        "hr-cv-academic-bib-grants": fn_render_cv,
        "hr-fmla-recert-30d-6mo-audit": fn_render_recert,
        "hr-fmla-rolling-12mo-balance": fn_render_rolling,
        "hr-fmla-unpaid-benefit-collect": fn_render_unpaid,
        "hr-fsa-health-depcare-caps": fn_render_fsa,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_in_pf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        miss = sorted([f for f in ("as_of",) if d.get(f) is None])
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_data")
        cv = d.get("employees_csv")
        jv = d.get("employees")
        if cv is None and jv is None:
            return u.need(tid, ["employees"])
        items = []
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_data")
            rows = u.parse_csv(cv, ("name", "basic_da_paise", "gross_paise", "join_date", "active"), 50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "bad_data")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_data")
                b = u.csv_int(row[1], 0, 10 ** 15)
                g = u.csv_int(row[2], 0, 10 ** 15)
                jd = u.parse_date(row[3])
                ac = u.csv_bool(row[4])
                if b is None or g is None or jd is None or ac is None:
                    return u.inv(tid, "bad_data")
                items.append((b, g, jd, ac))
        else:
            if not isinstance(jv, list) or len(jv) == 0 or len(jv) > 50:
                return u.inv(tid, "bad_data")
            for it in jv:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_data")
                b = u.int_in(it.get("basic_da_paise"), 0, 10 ** 15)
                g = u.int_in(it.get("gross_paise"), 0, 10 ** 15)
                jd = u.parse_date(it.get("join_date"))
                ac = it.get("active", True)
                if b is None or g is None or jd is None or not isinstance(ac, bool):
                    return u.inv(tid, "bad_data")
                items.append((b, g, jd, ac))
        out = []
        tot_e = 0
        tot_g = 0
        for b, g, jd, ac in items:
            if jd > as_of:
                return u.inv(tid, "bad_data")
            if not ac:
                out.append({"employee_epf_paise": 0, "eps_paise": 0, "employer_epf_paise": 0, "esi_eligible": False, "gratuity_paise": 0})
                continue
            emp = u.div_he(b * 12, 100)
            cap = b if b <= 1500000 else 1500000
            eps = u.div_he(cap * 833, 10000)
            er = emp - eps
            esi = g <= 2100000
            m = (as_of.year - jd.year) * 12 + (as_of.month - jd.month)
            if as_of.day < jd.day:
                m -= 1
            if m < 0:
                return u.inv(tid, "bad_data")
            gr = u.div_he(b * 15 * m, 312) if m >= 56 else 0
            out.append({"employee_epf_paise": emp, "eps_paise": eps, "employer_epf_paise": er, "esi_eligible": esi, "gratuity_paise": gr})
            tot_e += emp
            tot_g += gr
        return {"task_id": tid, "status": "valid", "rows": out, "total_employee_epf_paise": tot_e, "total_gratuity_paise": tot_g}

    def fn_render_latam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        miss = sorted([f for f in ("as_of",) if d.get(f) is None])
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_data")
        cv = d.get("employees_csv")
        jv = d.get("employees")
        if cv is None and jv is None:
            return u.need(tid, ["employees"])
        items = []
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_data")
            rows = u.parse_csv(cv, ("name", "country", "salary_paise", "hire_date", "active"), 50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "bad_data")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_data")
                c = u.str_id(row[1], 2)
                s = u.csv_int(row[2], 0, 10 ** 15)
                h = u.parse_date(row[3])
                a = u.csv_bool(row[4])
                if c is None or c not in ("BR", "MX", "PH") or s is None or h is None or a is None:
                    return u.inv(tid, "bad_data")
                items.append((c, s, h, a))
        else:
            if not isinstance(jv, list) or len(jv) == 0 or len(jv) > 50:
                return u.inv(tid, "bad_data")
            for it in jv:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_data")
                c = u.str_id(it.get("country"), 2)
                s = u.int_in(it.get("salary_paise"), 0, 10 ** 15)
                h = u.parse_date(it.get("hire_date"))
                a = it.get("active", True)
                if c is None or c not in ("BR", "MX", "PH") or s is None or h is None or not isinstance(a, bool):
                    return u.inv(tid, "bad_data")
                items.append((c, s, h, a))
        out = []
        tot = 0
        for c, s, h, a in items:
            if h > as_of:
                return u.inv(tid, "bad_data")
            if not a:
                out.append({"monthly_accrual_paise": 0, "ytd_accrual_paise": 0, "months": 0})
                continue
            if h.year == as_of.year:
                m = as_of.month - h.month + 1
                if as_of.day < h.day:
                    m -= 1
            else:
                m = as_of.month
            if m > 12:
                m = 12
            if m < 0:
                return u.inv(tid, "bad_data")
            den = 24 if c == "MX" else 12
            ma = u.div_he(s, den)
            yt = u.div_he(s * m, den)
            out.append({"monthly_accrual_paise": ma, "ytd_accrual_paise": yt, "months": m})
            tot += yt
        return {"task_id": tid, "status": "valid", "rows": out, "total_accrued_paise": tot}

    def fn_render_a1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        req = ("home_country", "host_country", "a1_from", "a1_to", "deploy_start", "deploy_end", "pwd_notice_date")
        miss = sorted([f for f in req if d.get(f) is None])
        if miss:
            return u.need(tid, miss)
        hc = u.str_id(d.get("home_country"), 2)
        tc = u.str_id(d.get("host_country"), 2)
        if hc is None or tc is None or not (len(hc) == 2 and hc.isascii() and hc.isalpha() and hc.isupper()):
            return u.inv(tid, "bad_data")
        if not (len(tc) == 2 and tc.isascii() and tc.isalpha() and tc.isupper()):
            return u.inv(tid, "bad_data")
        a1f = u.parse_date(d.get("a1_from"))
        a1t = u.parse_date(d.get("a1_to"))
        ds = u.parse_date(d.get("deploy_start"))
        de = u.parse_date(d.get("deploy_end"))
        nd = u.parse_date(d.get("pwd_notice_date"))
        if a1f is None or a1t is None or ds is None or de is None or nd is None:
            return u.inv(tid, "bad_data")
        if hc == tc or a1f > a1t or ds > de:
            return u.inv(tid, "bad_data")
        if ds < a1f or de > a1t:
            return u.inv(tid, "bad_data")
        if nd >= ds:
            return u.inv(tid, "bad_data")
        return {"task_id": tid, "status": "valid", "a1_covers": True, "pwd_prior": True, "deployment_days": (de - ds).days + 1}

    def fn_render_cpf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        req = ("dob", "as_of", "citizenship", "pr_year", "ordinary_wage_paise", "additional_wage_paise")
        miss = sorted([f for f in req if d.get(f) is None])
        if miss:
            return u.need(tid, miss)
        dob = u.parse_date(d.get("dob"))
        as_of = u.parse_date(d.get("as_of"))
        cit = u.str_id(d.get("citizenship"), 2)
        pr = u.int_in(d.get("pr_year"), 0, 60)
        ow = u.int_in(d.get("ordinary_wage_paise"), 0, 10 ** 15)
        aw = u.int_in(d.get("additional_wage_paise"), 0, 10 ** 15)
        if dob is None or as_of is None or cit is None or cit not in ("SC", "PR") or pr is None or ow is None or aw is None:
            return u.inv(tid, "bad_data")
        if as_of < dob:
            return u.inv(tid, "bad_data")
        age = as_of.year - dob.year
        if (as_of.month, as_of.day) < (dob.month, dob.day):
            age -= 1
        if age < 0 or age > 120:
            return u.inv(tid, "bad_data")
        cow = ow if ow <= 740000 else 740000
        caw = aw if aw <= 1320000 else 1320000
        if cit == "PR" and pr == 1:
            ee, er = 500, 400
        elif cit == "PR" and pr == 2:
            ee, er = 1500, 900
        elif age <= 55:
            ee, er = 2000, 1700
        elif age <= 60:
            ee, er = 1500, 1550
        elif age <= 65:
            ee, er = 950, 1200
        elif age <= 70:
            ee, er = 500, 900
        else:
            ee, er = 500, 750
        base = cow + caw
        ec = u.div_he(base * ee, 10000)
        rc = u.div_he(base * er, 10000)
        return {"task_id": tid, "status": "valid", "age": age, "capped_ow_paise": cow, "capped_aw_paise": caw, "employee_bp": ee, "employer_bp": er, "employee_cpf_paise": ec, "employer_cpf_paise": rc, "total_cpf_paise": ec + rc}

    def fn_render_sev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        req = ("country", "monthly_salary_paise", "years", "age")
        miss = sorted([f for f in req if d.get(f) is None])
        if miss:
            return u.need(tid, miss)
        c = u.str_id(d.get("country"), 2)
        sal = u.int_in(d.get("monthly_salary_paise"), 0, 10 ** 15)
        yrs = u.int_in(d.get("years"), 0, 60)
        age = u.int_in(d.get("age"), 15, 100)
        if c is None or c not in ("UK", "IN", "BR", "MX") or sal is None or yrs is None or age is None:
            return u.inv(tid, "bad_data")
        if c == "UK":
            if yrs > age - 15:
                return u.inv(tid, "bad_data")
            ycap = yrs if yrs <= 20 else 20
            wp = u.div_he(sal * 12, 52)
            if wp > 70000:
                wp = 70000
            start = age - ycap
            hw = 0
            for i in range(ycap):
                ay = start + i
                if ay < 22:
                    hw += 1
                elif ay <= 40:
                    hw += 2
                else:
                    hw += 3
            sev = u.div_he(wp * hw, 2)
        elif c == "IN":
            sev = u.div_he(sal * 15 * yrs, 30)
        elif c == "BR":
            bal = u.div_he(sal * 13 * yrs * 8, 100)
            sev = u.div_he(bal * 40, 100)
        else:
            sev = u.div_he(sal * (90 + 20 * yrs), 30)
        return {"task_id": tid, "status": "valid", "severance_paise": sev}

    RENDER_FNS = {
        "hr-global-in-pf-gratuity-calc": fn_render_in_pf,
        "hr-global-latam-aguinaldo-13mo": fn_render_latam,
        "hr-global-posted-worker-a1-cert": fn_render_a1,
        "hr-global-sg-cpf-age-tier-calc": fn_render_cpf,
        "hr-global-statutory-severance": fn_render_sev,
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
