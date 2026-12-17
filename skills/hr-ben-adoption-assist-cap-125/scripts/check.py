#!/usr/bin/env python3
"""Clean-room independent verifier for hr-ben-adoption-assist-cap-125."""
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
    def check_adoption(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        raw = d.get("claims_csv")
        claims = d.get("claims")
        if raw is None and claims is None:
            return u.need(tid, ["claims"])
        items = []
        if raw is not None:
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("employee_id", "claim_date", "amount_cents", "receipt_ok"), 50)
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) == 0:
                return u.inv(tid, "empty_claims")
            for r in table:
                if type(r) is not list or len(r) != 4:
                    return u.inv(tid, "bad_row")
                e = u.str_id(r[0], 80)
                t = u.parse_date(r[1])
                a = u.csv_int(r[2], 0, 1000000000)
                b = u.csv_bool(r[3])
                if e is None or t is None or a is None or b is None:
                    return u.inv(tid, "bad_row")
                if b is False:
                    return u.inv(tid, "missing_receipt")
                items.append((e, a))
        else:
            if type(claims) is not list:
                return u.inv(tid, "bad_input")
            if len(claims) == 0:
                return u.inv(tid, "empty_claims")
            for obj in claims:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_row")
                e = u.str_id(obj.get("employee_id"), 80)
                t = u.parse_date(obj.get("claim_date"))
                a = u.int_in(obj.get("amount_cents"), 0, 1000000000)
                b = obj.get("receipt_ok")
                if e is None or t is None or a is None or type(b) is not bool:
                    return u.inv(tid, "bad_row")
                if b is False:
                    return u.inv(tid, "missing_receipt")
                items.append((e, a))
        sums = {}
        for e, a in items:
            sums[e] = sums.get(e, 0) + a
        cap = 1767000
        total = sum(sums.values())
        excluded = sum(cap if v > cap else v for v in sums.values())
        return {
            "task_id": tid,
            "status": "valid",
            "employee_count": len(sums),
            "qualified_claim_count": len(items),
            "total_qualified_cents": total,
            "excluded_cents": excluded,
            "excess_cents": total - excluded,
            "w2_box12_code": "T",
            "w2_box12_cents": total,
            "fica_taxable": True,
            "fit_exempt": True,
        }

    def check_beneficiary(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        gaps = [k for k in ("as_of", "beneficiaries") if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        ref = u.parse_date(d.get("as_of"))
        if ref is None:
            return u.inv(tid, "bad_date")
        arr = d.get("beneficiaries")
        if type(arr) is not list or len(arr) == 0:
            return u.inv(tid, "bad_input")
        accum = {"primary": 0, "contingent": 0}
        flagged = 0
        for entry in arr:
            if type(entry) is not dict:
                return u.inv(tid, "bad_beneficiary")
            t = entry.get("tier")
            if not (t == "primary" or t == "contingent"):
                return u.inv(tid, "bad_tier")
            share = u.int_in(entry.get("pct"), 0, 100)
            if share is None:
                return u.inv(tid, "bad_share")
            ssn = entry.get("ssn")
            ok_ssn = (
                isinstance(ssn, str)
                and len(ssn) == 11
                and ssn[3] == "-"
                and ssn[6] == "-"
                and all(c in "0123456789" for c in (ssn[0:3] + ssn[4:6] + ssn[7:11]))
            )
            if not ok_ssn:
                return u.inv(tid, "bad_ssn")
            dob = u.parse_date(entry.get("dob"))
            if dob is None or dob > ref:
                return u.inv(tid, "bad_dob")
            trust = entry.get("trust")
            if type(trust) is not bool:
                return u.inv(tid, "bad_beneficiary")
            years = ref.year - dob.year - (1 if (ref.month, ref.day) < (dob.month, dob.day) else 0)
            if years < 18 and not trust:
                flagged = flagged + 1
            accum[t] = accum[t] + share
        if accum["primary"] != 100 or accum["contingent"] != 100:
            return u.inv(tid, "shares_not_100")
        return {
            "task_id": tid,
            "status": "valid",
            "primary_total_pct": accum["primary"],
            "contingent_total_pct": accum["contingent"],
            "beneficiary_count": len(arr),
            "minor_without_trust": flagged,
            "minor_flag": flagged > 0,
        }

    def check_age26(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        gaps = []
        for key in ("as_of", "plan_rule"):
            if d.get(key) is None:
                gaps.append(key)
        if d.get("dependents") is None and d.get("dependents_csv") is None:
            gaps.append("dependents")
        if gaps:
            return u.need(tid, gaps)
        ref = u.parse_date(d.get("as_of"))
        if ref is None:
            return u.inv(tid, "bad_date")
        rule = d.get("plan_rule")
        if rule not in ("dob", "eom"):
            return u.inv(tid, "bad_plan_rule")
        csv_text = d.get("dependents_csv")
        json_list = d.get("dependents")
        recs = []
        if csv_text is not None:
            if type(csv_text) is not str:
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(csv_text, ("emp", "dep", "dob"), 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) == 0:
                return u.inv(tid, "empty_dependents")
            for row in parsed:
                if type(row) is not list or len(row) != 3:
                    return u.inv(tid, "bad_row")
                a = u.str_id(row[0], 80)
                b = u.str_id(row[1], 80)
                c = u.parse_date(row[2])
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_row")
                recs.append((a, b, c))
        else:
            if type(json_list) is not list:
                return u.inv(tid, "bad_input")
            if len(json_list) == 0:
                return u.inv(tid, "empty_dependents")
            for obj in json_list:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_row")
                a = u.str_id(obj.get("emp"), 80)
                b = u.str_id(obj.get("dep"), 80)
                c = u.parse_date(obj.get("dob"))
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_row")
                recs.append((a, b, c))
        ny = ref.year + (1 if ref.month == 12 else 0)
        nm = 1 if ref.month == 12 else ref.month + 1
        if nm == 2:
            last = 29 if (ny % 4 == 0 and (ny % 100 != 0 or ny % 400 == 0)) else 28
        elif nm == 4 or nm == 6 or nm == 9 or nm == 11:
            last = 30
        else:
            last = 31
        out_days = []
        for a, b, c in recs:
            if c.year + 26 == ny and c.month == nm:
                out_days.append(c.day if rule == "dob" else last)
        out_days = sorted(out_days)
        return {
            "task_id": tid,
            "status": "valid",
            "plan_rule": rule,
            "dependent_count": len(recs),
            "flagged_count": len(out_days),
            "cobra_packet": len(out_days) > 0,
            "cobra_months": 36,
            "termination_year": ny,
            "termination_month": nm,
            "termination_days": out_days,
        }

    def check_audit(tid, d, u):
        import datetime
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        gaps = [k for k in ("as_of", "roster", "audit_log") if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        ref = u.parse_date(d.get("as_of"))
        if ref is None:
            return u.inv(tid, "bad_date")
        roster = d.get("roster")
        log = d.get("audit_log")
        if type(roster) is not list or len(roster) == 0 or type(log) is not list:
            return u.inv(tid, "bad_input")
        relations = {}
        events = {}
        for row in roster:
            if type(row) is not dict:
                return u.inv(tid, "bad_roster")
            emp = u.str_id(row.get("employee_id"), 80)
            dep = u.str_id(row.get("dependent_id"), 80)
            rel = row.get("relation")
            ev = u.parse_date(row.get("event_date"))
            if emp is None or dep is None or ev is None or rel not in ("spouse", "child"):
                return u.inv(tid, "bad_roster")
            if dep in relations:
                return u.inv(tid, "duplicate_dependent")
            relations[dep] = rel
            events[dep] = ev
        checked = {}
        for row in log:
            if type(row) is not dict:
                return u.inv(tid, "bad_audit")
            dep = u.str_id(row.get("dependent_id"), 80)
            doc = row.get("doc_type")
            ver = row.get("verified")
            if dep is None or doc not in ("marriage", "birth") or type(ver) is not bool:
                return u.inv(tid, "bad_audit")
            if dep in checked:
                return u.inv(tid, "duplicate_dependent")
            if dep not in relations:
                return u.inv(tid, "audit_mismatch")
            want = "marriage" if relations[dep] == "spouse" else "birth"
            if doc != want:
                return u.inv(tid, "doc_mismatch")
            checked[dep] = ver
        if len(checked) != len(relations):
            return u.inv(tid, "audit_mismatch")
        n_verified = sum(1 for v in checked.values() if v)
        n_flagged = 0
        n_pending = 0
        for dep, ver in checked.items():
            if not ver:
                limit = events[dep] + datetime.timedelta(days=60)
                if ref > limit:
                    n_flagged = n_flagged + 1
                else:
                    n_pending = n_pending + 1
        return {
            "task_id": tid,
            "status": "valid",
            "enrolled_count": len(relations),
            "verified_count": n_verified,
            "pending_count": n_pending,
            "flagged_count": n_flagged,
            "cobra_ineligible_count": n_flagged,
            "drop_queue_count": n_flagged,
        }

    def check_hdhp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        needed = (
            "plan_year",
            "self_only_deductible",
            "family_deductible",
            "self_only_oop",
            "family_oop",
            "deductible_type",
        )
        missing = [k for k in needed if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        year = u.int_in(d.get("plan_year"), 2024, 2026)
        if year is None:
            return u.inv(tid, "bad_year")
        nums = []
        for k in ("self_only_deductible", "family_deductible", "self_only_oop", "family_oop"):
            v = u.int_in(d.get(k), 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_number")
            nums.append(v)
        sd, fd, so, fo = nums
        dtype = d.get("deductible_type")
        if dtype not in ("aggregate", "embedded"):
            return u.inv(tid, "bad_deductible_type")
        table = {
            2024: (1600, 3200, 8050, 16100),
            2025: (1650, 3300, 8300, 16600),
            2026: (1700, 3400, 8500, 17000),
        }
        min_s, min_f, max_s, max_f = table[year]
        emb_raw = d.get("embedded_individual_deductible")
        if dtype == "embedded":
            if emb_raw is None:
                return u.need(tid, ["embedded_individual_deductible"])
            emb = u.int_in(emb_raw, 0, 1000000000)
            if emb is None:
                return u.inv(tid, "bad_number")
            embedded_trap = emb < min_f
        else:
            if emb_raw is not None:
                return u.inv(tid, "bad_deductible_type")
            embedded_trap = False
        flags = {
            "self_only_deductible_ok": sd >= min_s,
            "family_deductible_ok": fd >= min_f,
            "self_only_oop_ok": so <= max_s,
            "family_oop_ok": fo <= max_f,
        }
        compliant = all(flags.values()) and not embedded_trap
        return {
            "task_id": tid,
            "status": "valid",
            "plan_year": year,
            "hdhp_compliant": compliant,
            "self_only_deductible_ok": flags["self_only_deductible_ok"],
            "family_deductible_ok": flags["family_deductible_ok"],
            "embedded_trap": embedded_trap,
            "self_only_oop_ok": flags["self_only_oop_ok"],
            "family_oop_ok": flags["family_oop_ok"],
            "min_self_only_deductible": min_s,
            "min_family_deductible": min_f,
            "max_self_only_oop": max_s,
            "max_family_oop": max_f,
        }

    CHECK_FNS = {
        "hr-ben-adoption-assist-cap-125": check_adoption,
        "hr-ben-beneficiary-100pct-check": check_beneficiary,
        "hr-ben-dependent-age26-term": check_age26,
        "hr-ben-dependent-verify-audit": check_audit,
        "hr-ben-hdhp-irs-hsa-floor-qa": check_hdhp,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_std_ltd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        need_names = ["employee_id", "std_plan_type", "ltd_plan_type", "std_payroll_code", "ltd_payroll_code"]
        absent = []
        for name in need_names:
            v = d.get(name)
            if name not in d or v is None or (isinstance(v, str) and v.strip() == ""):
                absent.append(name)
        if absent:
            return u.need(tid, sorted(absent))
        emp = u.str_id(d.get("employee_id"))
        if emp is None:
            return u.inv(tid, "employee_id")
        plan_set = {"employer_paid", "employee_posttax"}
        code_set = {"pretax", "posttax"}
        sp = d.get("std_plan_type")
        lp = d.get("ltd_plan_type")
        sc = d.get("std_payroll_code")
        lc = d.get("ltd_payroll_code")
        if not (isinstance(sp, str) and sp in plan_set):
            return u.inv(tid, "std_plan_type")
        if not (isinstance(lp, str) and lp in plan_set):
            return u.inv(tid, "ltd_plan_type")
        if not (isinstance(sc, str) and sc in code_set):
            return u.inv(tid, "std_payroll_code")
        if not (isinstance(lc, str) and lc in code_set):
            return u.inv(tid, "ltd_payroll_code")
        want_std = "pretax" if sp == "employer_paid" else "posttax"
        want_ltd = "pretax" if lp == "employer_paid" else "posttax"
        std_ok = sc == want_std
        ltd_ok = lc == want_ltd
        return {
            "task_id": tid, "status": "valid", "employee_id": emp,
            "std_parity": std_ok, "ltd_parity": ltd_ok,
            "std_payout_taxable": sp == "employer_paid",
            "ltd_payout_taxable": lp == "employer_paid",
            "compliant": std_ok and ltd_ok,
        }

    def fn_check_surcharge(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        pv = d.get("pay_periods_per_year")
        if "pay_periods_per_year" not in d or pv is None or (isinstance(pv, str) and pv.strip() == ""):
            return u.need(tid, ["pay_periods_per_year"])
        periods = u.int_in(pv, 1, 52)
        if periods is None:
            return u.inv(tid, "pay_periods_per_year")
        jv = d.get("attestations")
        cv = d.get("attestations_csv")
        has_json = "attestations" in d and jv is not None
        has_csv = "attestations_csv" in d and cv is not None and not (isinstance(cv, str) and cv.strip() == "")
        if not has_json and not has_csv:
            return u.need(tid, ["attestations"])
        parsed = []
        if has_json:
            if not isinstance(jv, list) or len(jv) == 0 or len(jv) > 50:
                return u.inv(tid, "attestations")
            for item in jv:
                if not isinstance(item, dict):
                    return u.inv(tid, "attestations")
                emp = u.str_id(item.get("employee_id"))
                tob = item.get("tobacco_use")
                wv = item.get("cessation_waiver")
                spc = item.get("spouse_employer_coverage")
                mon = u.int_in(item.get("monthly_surcharge_cents"), 0, 1000000)
                if emp is None or not (isinstance(tob, str) and tob in {"user", "non_user"}):
                    return u.inv(tid, "attestations")
                if isinstance(wv, bool):
                    waiver = wv
                elif isinstance(wv, str) and wv in {"true", "false"}:
                    waiver = wv == "true"
                else:
                    return u.inv(tid, "attestations")
                if isinstance(spc, bool):
                    spouse = spc
                elif isinstance(spc, str) and spc in {"true", "false"}:
                    spouse = spc == "true"
                else:
                    return u.inv(tid, "attestations")
                if mon is None:
                    return u.inv(tid, "attestations")
                parsed.append((emp, tob, waiver, spouse, mon))
        else:
            if not isinstance(cv, str):
                return u.inv(tid, "attestations_csv")
            table = u.parse_csv(cv, ("employee_id", "tobacco_use", "cessation_waiver", "spouse_employer_coverage", "monthly_surcharge_cents"), max_rows=50)
            if table is None or len(table) == 0:
                return u.inv(tid, "attestations_csv")
            for line in table:
                if not isinstance(line, list) or len(line) != 5:
                    return u.inv(tid, "attestations_csv")
                emp = u.str_id(line[0])
                tob = line[1]
                if emp is None or not (isinstance(tob, str) and tob in {"user", "non_user"}):
                    return u.inv(tid, "attestations_csv")
                waiver = u.csv_bool(line[2])
                spouse = u.csv_bool(line[3])
                mon = u.csv_int(line[4], 0, 1000000)
                if waiver is None or spouse is None or mon is None:
                    return u.inv(tid, "attestations_csv")
                parsed.append((emp, tob, waiver, spouse, mon))
        out_rows = []
        tot_m = 0
        tot_p = 0
        all_ok = True
        for emp, tob, waiver, spouse, mon in parsed:
            tob_ap = tob == "user" and waiver is False
            sp_ap = spouse is True
            comp = (5000 if tob_ap else 0) + (10000 if sp_ap else 0)
            per = u.div_he(comp * 12, periods)
            ok = mon == comp
            if not ok:
                all_ok = False
            tot_m += comp
            tot_p += per
            out_rows.append({
                "employee_id": emp, "tobacco_surcharge_applies": tob_ap,
                "spousal_surcharge_applies": sp_ap, "computed_monthly_cents": comp,
                "declared_monthly_cents": mon, "monthly_match": ok,
                "per_paycheck_cents": per,
            })
        return {
            "task_id": tid, "status": "valid", "rows": out_rows,
            "total_computed_monthly_cents": tot_m,
            "total_per_paycheck_cents": tot_p, "all_monthly_match": all_ok,
        }

    def fn_check_portability(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        absent = []
        for k in ("employee_id", "termination_date", "policy_lines"):
            v = d.get(k)
            if k not in d or v is None or (isinstance(v, str) and v.strip() == ""):
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        emp = u.str_id(d.get("employee_id"))
        if emp is None:
            return u.inv(tid, "employee_id")
        term = u.parse_date(d.get("termination_date"))
        if term is None:
            return u.inv(tid, "termination_date")
        raw_lines = d.get("policy_lines")
        if not isinstance(raw_lines, list):
            return u.inv(tid, "policy_lines")
        allowed = {"life", "ci", "accident", "medical", "dental", "vision"}
        portable_set = {"life", "ci", "accident"}
        uniq = set()
        for entry in raw_lines:
            if not isinstance(entry, str):
                return u.inv(tid, "policy_lines")
            if entry not in allowed:
                return u.inv(tid, "policy_lines")
            uniq.add(entry)
        portable = sorted(uniq & portable_set)
        due = term + datetime.timedelta(days=31)
        return {
            "task_id": tid, "status": "valid", "employee_id": emp,
            "termination_date": term.isoformat(), "portable_lines": portable,
            "portable_count": len(portable), "flagged": bool(portable),
            "deadline_date": due.isoformat(),
        }

    def fn_check_bg_gaps(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        absent = []
        for k in ("report_date", "address_ranges", "employment_ranges"):
            v = d.get(k)
            if k not in d or v is None or (isinstance(v, str) and v.strip() == ""):
                absent.append(k)
        if absent:
            return u.need(tid, sorted(absent))
        end_d = u.parse_date(d.get("report_date"))
        if end_d is None:
            return u.inv(tid, "report_date")

        def back_months(day, n):
            idx = day.year * 12 + (day.month - 1) - n
            ny, nm0 = divmod(idx, 12)
            nm = nm0 + 1
            leap = (ny % 400 == 0) or (ny % 4 == 0 and ny % 100 != 0)
            lens = [31, 28 + (1 if leap else 0), 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
            return datetime.date(ny, nm, min(day.day, lens[nm - 1]))

        win_s = back_months(end_d, 84)
        win_e = end_d

        def get_ranges(key, code):
            raw = d.get(key)
            if not isinstance(raw, list):
                return None, code
            out = []
            for pair in raw:
                if not isinstance(pair, list) or len(pair) != 2:
                    return None, code
                a = u.parse_date(pair[0])
                b = u.parse_date(pair[1])
                if a is None or b is None or b < a:
                    return None, code
                out.append((a, b))
            return out, None

        addr, aerr = get_ranges("address_ranges", "address_ranges")
        if aerr is not None:
            return u.inv(tid, aerr)
        emp, eerr = get_ranges("employment_ranges", "employment_ranges")
        if eerr is not None:
            return u.inv(tid, eerr)

        def gap_limit(ranges):
            segs = []
            for a, b in ranges:
                if b < win_s or a > win_e:
                    continue
                lo = max(a, win_s)
                hi = min(b, win_e)
                segs.append((lo, hi))
            if not segs:
                return (win_e - win_s).days + 1
            segs.sort()
            worst = (segs[0][0] - win_s).days
            cur_lo, cur_hi = segs[0]
            for lo, hi in segs[1:]:
                if (lo - cur_hi).days <= 1:
                    cur_hi = max(cur_hi, hi)
                else:
                    hole = (lo - cur_hi).days - 1
                    if hole > worst:
                        worst = hole
                    cur_lo, cur_hi = lo, hi
            end_hole = (win_e - cur_hi).days
            if end_hole > worst:
                worst = end_hole
            return worst

        ag = gap_limit(addr)
        eg = gap_limit(emp)
        aok = ag <= 30
        eok = eg <= 30
        return {
            "task_id": tid, "status": "valid",
            "window_start": win_s.isoformat(), "window_end": win_e.isoformat(),
            "address_max_gap_days": ag, "employment_max_gap_days": eg,
            "address_ok": aok, "employment_ok": eok, "compliant": aok and eok,
        }

    def fn_check_ref_gate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        mv = d.get("policy_min_refs")
        if "policy_min_refs" not in d or mv is None or (isinstance(mv, str) and mv.strip() == ""):
            return u.need(tid, ["policy_min_refs"])
        min_refs = u.int_in(mv, 1, 20)
        if min_refs is None:
            return u.inv(tid, "policy_min_refs")
        jv = d.get("references")
        cv = d.get("references_csv")
        has_json = "references" in d and jv is not None
        has_csv = "references_csv" in d and cv is not None and not (isinstance(cv, str) and cv.strip() == "")
        if not has_json and not has_csv:
            return u.need(tid, ["references"])
        rel_set = {"direct_supervisor", "manager_other", "peer", "personal", "friend"}
        parsed = []
        if has_json:
            if not isinstance(jv, list) or len(jv) == 0 or len(jv) > 50:
                return u.inv(tid, "references")
            for item in jv:
                if not isinstance(item, dict):
                    return u.inv(tid, "references")
                cid = u.str_id(item.get("candidate_id"))
                rel = item.get("relationship")
                ver_raw = item.get("verified")
                comp_raw = item.get("completed")
                if cid is None or not (isinstance(rel, str) and rel in rel_set):
                    return u.inv(tid, "references")
                if isinstance(ver_raw, bool):
                    ver = ver_raw
                elif isinstance(ver_raw, str) and ver_raw in {"true", "false"}:
                    ver = ver_raw == "true"
                else:
                    return u.inv(tid, "references")
                if isinstance(comp_raw, bool):
                    comp = comp_raw
                elif isinstance(comp_raw, str) and comp_raw in {"true", "false"}:
                    comp = comp_raw == "true"
                else:
                    return u.inv(tid, "references")
                parsed.append((cid, rel, ver, comp))
        else:
            if not isinstance(cv, str):
                return u.inv(tid, "references_csv")
            table = u.parse_csv(cv, ("candidate_id", "relationship", "verified", "completed"), max_rows=50)
            if table is None or len(table) == 0:
                return u.inv(tid, "references_csv")
            for line in table:
                if not isinstance(line, list) or len(line) != 4:
                    return u.inv(tid, "references_csv")
                cid = u.str_id(line[0])
                rel = line[1]
                if cid is None or not (isinstance(rel, str) and rel in rel_set):
                    return u.inv(tid, "references_csv")
                ver = u.csv_bool(line[2])
                comp = u.csv_bool(line[3])
                if ver is None or comp is None:
                    return u.inv(tid, "references_csv")
                parsed.append((cid, rel, ver, comp))
        completed = 0
        supervisors = 0
        bad_refs = 0
        for cid, rel, ver, comp in parsed:
            if not comp:
                continue
            completed += 1
            if rel == "direct_supervisor" and ver:
                supervisors += 1
            if rel == "personal" or rel == "friend":
                bad_refs += 1
        passed = completed >= min_refs and supervisors >= 1 and bad_refs == 0
        return {
            "task_id": tid, "status": "valid", "policy_min_refs": min_refs,
            "completed_count": completed, "verified_supervisor_count": supervisors,
            "personal_friend_count": bad_refs, "passed": passed,
        }

    CHECK_FNS = {
        "hr-ben-std-ltd-tax-choice-qa": fn_check_std_ltd,
        "hr-ben-tobacco-spousal-surcharge": fn_check_surcharge,
        "hr-ben-voluntary-portability": fn_check_portability,
        "hr-bgcheck-7yr-address-gaps": fn_check_bg_gaps,
        "hr-bgcheck-supervisor-ref-gate": fn_check_ref_gate,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_cv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "cv_text" not in d or d["cv_text"] is None:
            return u.need(tid, ["cv_text"])
        cv = d["cv_text"]
        if not isinstance(cv, str) or len(cv) > 4000 or not cv.strip():
            return u.inv(tid, "bad_cv_text")
        import re
        publications = []
        grant_rows = []
        course_list = []
        grant_sum = 0
        for raw_line in cv.splitlines():
            s = raw_line.strip()
            if s.startswith("PUB:"):
                txt = s[4:].strip()
                ym = re.search(r"\((\d{4})\)", txt)
                dm = re.search(r"10\.\d{4,9}/[^\s;,]+", txt)
                doi_val = dm.group(0).rstrip(".") if dm else None
                publications.append({"citation": txt, "year": int(ym.group(1)) if ym else None, "doi": doi_val})
            elif s.startswith("GRANT:"):
                txt = s[6:].strip()
                am = re.search(r"\$([0-9][0-9,]*)", txt)
                cents_val = int(am.group(1).replace(",", "")) * 100 if am else None
                dtm = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", txt)
                date_val = None
                if dtm:
                    parsed = u.parse_date(dtm.group(1))
                    if parsed is not None:
                        date_val = parsed.isoformat()
                grant_rows.append({"text": txt, "amount_cents": cents_val, "date": date_val})
                if cents_val is not None:
                    grant_sum += cents_val
            elif s.startswith("COURSE:"):
                txt = s[7:].strip()
                cm = re.search(r"\b([A-Z]{2,5})\s?(\d{3,4}[A-Z]?)\b", txt)
                if cm:
                    course_list.append(cm.group(1) + cm.group(2))
        if len(publications) + len(grant_rows) + len(course_list) == 0:
            return u.inv(tid, "no_records")
        return {"task_id": tid, "status": "valid", "publications": publications, "grants": grant_rows, "courses": course_list, "total_grant_cents": grant_sum}

    def fn_check_recert(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        has_json = d.get("rows") is not None if "rows" in d else False
        has_csv = d.get("rows_csv") is not None if "rows_csv" in d else False
        if not has_json and not has_csv:
            return u.need(tid, ["rows"])
        import datetime
        hdr = ("employee", "cert_date", "min_duration_days", "request_date")
        parsed_rows = []
        if has_json:
            raw_rows = d["rows"]
            if not isinstance(raw_rows, list) or len(raw_rows) < 1 or len(raw_rows) > 50:
                return u.inv(tid, "bad_rows")
            for rec in raw_rows:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_row")
                a, b, c, e = rec.get("employee"), rec.get("cert_date"), rec.get("min_duration_days"), rec.get("request_date")
                pe = u.str_id(a) if isinstance(a, str) else None
                pc = u.parse_date(b) if isinstance(b, str) else None
                pm = u.int_in(c, 1, 365) if type(c) is int else None
                pr = u.parse_date(e) if isinstance(e, str) else None
                if pe is None or pc is None or pm is None or pr is None:
                    return u.inv(tid, "bad_row")
                parsed_rows.append((pe, pc, pm, pr))
        else:
            csv_raw = d["rows_csv"]
            if not isinstance(csv_raw, str) or not csv_raw.strip():
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(csv_raw, hdr, max_rows=50)
            if table is None or not isinstance(table, list) or len(table) < 1:
                return u.inv(tid, "bad_csv")
            if isinstance(table[0], list) and len(table[0]) >= 2 and table[0][0] == "employee" and table[0][1] == "cert_date":
                table = table[1:]
            if len(table) < 1:
                return u.inv(tid, "bad_rows")
            for rec in table:
                if not isinstance(rec, list) or len(rec) < 4:
                    return u.inv(tid, "bad_row")
                pe = u.str_id(rec[0]) if isinstance(rec[0], str) else None
                pc = u.parse_date(rec[1]) if isinstance(rec[1], str) else None
                pm = u.csv_int(rec[2], 1, 365) if isinstance(rec[2], str) else None
                pr = u.parse_date(rec[3]) if isinstance(rec[3], str) else None
                if pe is None or pc is None or pm is None or pr is None:
                    return u.inv(tid, "bad_row")
                parsed_rows.append((pe, pc, pm, pr))
        out_items = []
        cnt = 0
        for pe, pc, pm, pr in parsed_rows:
            g = pm
            if g < 30:
                g = 30
            if g > 180:
                g = 180
            earliest = pc + datetime.timedelta(days=g)
            flag = pr < earliest
            if flag:
                cnt += 1
            out_items.append({"employee": pe, "cert_date": pc.isoformat(), "earliest_recert_date": earliest.isoformat(), "request_date": pr.isoformat(), "gap_days": g, "premature": flag})
        return {"task_id": tid, "status": "valid", "items": out_items, "premature_count": cnt}

    def fn_check_rolling(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("policy", "request_date", "entitlement_hours", "usage")
        missing = sorted([k for k in names if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        import datetime
        policy = d["policy"]
        if not isinstance(policy, str) or policy not in ("rolling_backward", "calendar_year", "forward_12mo"):
            return u.inv(tid, "bad_policy")
        raw_date = d["request_date"]
        if not isinstance(raw_date, str):
            return u.inv(tid, "bad_request_date")
        req_date = u.parse_date(raw_date)
        if req_date is None:
            return u.inv(tid, "bad_request_date")
        raw_ent = d["entitlement_hours"]
        if type(raw_ent) is not int:
            return u.inv(tid, "bad_entitlement")
        entitlement = u.int_in(raw_ent, 0, 2080)
        if entitlement is None:
            return u.inv(tid, "bad_entitlement")
        usage = d["usage"]
        if not isinstance(usage, list) or len(usage) > 200:
            return u.inv(tid, "bad_usage")
        ledger = []
        for entry in usage:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_usage")
            raw_d, raw_h = entry.get("date"), entry.get("hours")
            if not isinstance(raw_d, str) or type(raw_h) is not int:
                return u.inv(tid, "bad_usage")
            day = u.parse_date(raw_d)
            hrs = u.int_in(raw_h, 0, 2080)
            if day is None or hrs is None:
                return u.inv(tid, "bad_usage")
            ledger.append((day, hrs))
        if policy == "rolling_backward":
            start = req_date - datetime.timedelta(days=365)
            end = req_date
        elif policy == "calendar_year":
            start = datetime.date(req_date.year, 1, 1)
            end = req_date
        else:
            start = req_date
            end = req_date + datetime.timedelta(days=365)
        total_used = 0
        for day, hrs in ledger:
            if policy == "rolling_backward":
                keep = start < day <= end
            elif policy == "calendar_year":
                keep = start <= day <= end
            else:
                keep = start <= day < end
            if keep:
                total_used += hrs
        remaining = entitlement - total_used
        if remaining < 0:
            remaining = 0
        return {"task_id": tid, "status": "valid", "policy": policy, "window_start": start.isoformat(), "window_end": end.isoformat(), "used_hours": total_used, "remaining_hours": remaining}

    def fn_check_unpaid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("monthly_premium_cents", "leave_start", "leave_end", "method")
        missing = sorted([k for k in names if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        import datetime
        raw_m = d["monthly_premium_cents"]
        if type(raw_m) is not int:
            return u.inv(tid, "bad_premium")
        premium = u.int_in(raw_m, 1, 100000000)
        if premium is None:
            return u.inv(tid, "bad_premium")
        raw_ls = d["leave_start"]
        if not isinstance(raw_ls, str):
            return u.inv(tid, "bad_leave_start")
        start = u.parse_date(raw_ls)
        if start is None:
            return u.inv(tid, "bad_leave_start")
        raw_le = d["leave_end"]
        if not isinstance(raw_le, str):
            return u.inv(tid, "bad_leave_end")
        end = u.parse_date(raw_le)
        if end is None:
            return u.inv(tid, "bad_leave_end")
        if end < start:
            return u.inv(tid, "bad_leave_range")
        method = d["method"]
        if not isinstance(method, str) or method not in ("prepay", "pay_as_you_go", "catch_up"):
            return u.inv(tid, "bad_method")
        count = (end.year - start.year) * 12 + (end.month - start.month) + 1
        total = premium * count
        schedule = []
        if method == "prepay":
            due = start - datetime.timedelta(days=30)
            schedule.append({"due_date": due.isoformat(), "amount_cents": total})
        elif method == "pay_as_you_go":
            base = start.year * 12 + (start.month - 1)
            for i in range(count):
                k = base + i
                yy = k // 12
                mm = k % 12 + 1
                schedule.append({"due_date": datetime.date(yy, mm, 1).isoformat(), "amount_cents": premium})
        else:
            due = end + datetime.timedelta(days=30)
            schedule.append({"due_date": due.isoformat(), "amount_cents": total})
        return {"task_id": tid, "status": "valid", "method": method, "months_covered": count, "total_cents": total, "schedule": schedule}

    def fn_check_fsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("hc_fsa_cents", "lpfsa_cents", "dcfsa_cents", "hsa", "mfs")
        missing = sorted([k for k in names if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        nums = {}
        for k in ("hc_fsa_cents", "lpfsa_cents", "dcfsa_cents"):
            raw = d[k]
            if type(raw) is not int:
                return u.inv(tid, "bad_amount")
            val = u.int_in(raw, 0, 100000000)
            if val is None:
                return u.inv(tid, "bad_amount")
            nums[k] = val
        has_hsa = d["hsa"]
        is_mfs = d["mfs"]
        if type(has_hsa) is not bool or type(is_mfs) is not bool:
            return u.inv(tid, "bad_flag")
        carryover = 0
        if "carryover_cents" in d and d["carryover_cents"] is not None:
            raw_c = d["carryover_cents"]
            if type(raw_c) is not int:
                return u.inv(tid, "bad_carryover")
            carryover = u.int_in(raw_c, 0, 100000000)
            if carryover is None:
                return u.inv(tid, "bad_carryover")
        hc = nums["hc_fsa_cents"]
        lp = nums["lpfsa_cents"]
        dc = nums["dcfsa_cents"]
        if has_hsa and hc > 0:
            return u.inv(tid, "hsa_gpfsa_conflict")
        if lp > 0 and not has_hsa:
            return u.inv(tid, "lpfsa_requires_hsa")
        if hc > 330000:
            return u.inv(tid, "hc_fsa_over_cap")
        if lp > 330000:
            return u.inv(tid, "lpfsa_over_cap")
        dc_cap = 250000 if is_mfs else 500000
        if dc > dc_cap:
            return u.inv(tid, "dcfsa_over_cap")
        if carryover > 66000:
            return u.inv(tid, "carryover_over_cap")
        allowed_carry = carryover if carryover < 66000 else 66000
        return {"task_id": tid, "status": "valid", "hc_fsa_cents": hc, "lpfsa_cents": lp, "dcfsa_cents": dc, "dcfsa_cap_cents": dc_cap, "carryover_cents": carryover, "carryover_allowed_cents": allowed_carry, "total_election_cents": hc + lp + dc, "hsa_compatible": not (has_hsa and hc > 0)}

    CHECK_FNS = {
        "hr-cv-academic-bib-grants": fn_check_cv,
        "hr-fmla-recert-30d-6mo-audit": fn_check_recert,
        "hr-fmla-rolling-12mo-balance": fn_check_rolling,
        "hr-fmla-unpaid-benefit-collect": fn_check_unpaid,
        "hr-fsa-health-depcare-caps": fn_check_fsa,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_in_pf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        if d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_data")
        cv = d.get("employees_csv")
        jv = d.get("employees")
        if cv is None and jv is None:
            return u.need(tid, ["employees"])
        recs = []
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_data")
            rows = u.parse_csv(cv, ("name", "basic_da_paise", "gross_paise", "join_date", "active"), 50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_data")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_data")
                x1 = u.csv_int(r[1], 0, 10 ** 15)
                x2 = u.csv_int(r[2], 0, 10 ** 15)
                x3 = u.parse_date(r[3])
                x4 = u.csv_bool(r[4])
                if x1 is None or x2 is None or x3 is None or x4 is None:
                    return u.inv(tid, "bad_data")
                recs.append((x1, x2, x3, x4))
        else:
            if not isinstance(jv, list) or not jv or len(jv) > 50:
                return u.inv(tid, "bad_data")
            for r in jv:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_data")
                x1 = u.int_in(r.get("basic_da_paise"), 0, 10 ** 15)
                x2 = u.int_in(r.get("gross_paise"), 0, 10 ** 15)
                x3 = u.parse_date(r.get("join_date"))
                x4 = r.get("active", True)
                if x1 is None or x2 is None or x3 is None or not isinstance(x4, bool):
                    return u.inv(tid, "bad_data")
                recs.append((x1, x2, x3, x4))
        rows_out = []
        sum_e = 0
        sum_g = 0
        for x1, x2, x3, x4 in recs:
            if x3 > as_of:
                return u.inv(tid, "bad_data")
            if x4 is False:
                rows_out.append({"employee_epf_paise": 0, "eps_paise": 0, "employer_epf_paise": 0, "esi_eligible": False, "gratuity_paise": 0})
                continue
            e = u.div_he(x1 * 12, 100)
            capped = x1 if x1 <= 1500000 else 1500000
            p = u.div_he(capped * 833, 10000)
            er = e - p
            elig = x2 <= 2100000
            months = (as_of.year - x3.year) * 12 + (as_of.month - x3.month)
            if as_of.day < x3.day:
                months = months - 1
            if months < 0:
                return u.inv(tid, "bad_data")
            gr = u.div_he(x1 * 15 * months, 312) if months >= 56 else 0
            rows_out.append({"employee_epf_paise": e, "eps_paise": p, "employer_epf_paise": er, "esi_eligible": elig, "gratuity_paise": gr})
            sum_e = sum_e + e
            sum_g = sum_g + gr
        return {"task_id": tid, "status": "valid", "rows": rows_out, "total_employee_epf_paise": sum_e, "total_gratuity_paise": sum_g}

    def fn_check_latam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        if d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_data")
        cv = d.get("employees_csv")
        jv = d.get("employees")
        if cv is None and jv is None:
            return u.need(tid, ["employees"])
        recs = []
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_data")
            rows = u.parse_csv(cv, ("name", "country", "salary_paise", "hire_date", "active"), 50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_data")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_data")
                cn = u.str_id(r[1], 2)
                sal = u.csv_int(r[2], 0, 10 ** 15)
                hd = u.parse_date(r[3])
                act = u.csv_bool(r[4])
                if cn is None or cn not in ("BR", "MX", "PH") or sal is None or hd is None or act is None:
                    return u.inv(tid, "bad_data")
                recs.append((cn, sal, hd, act))
        else:
            if not isinstance(jv, list) or not jv or len(jv) > 50:
                return u.inv(tid, "bad_data")
            for r in jv:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_data")
                cn = u.str_id(r.get("country"), 2)
                sal = u.int_in(r.get("salary_paise"), 0, 10 ** 15)
                hd = u.parse_date(r.get("hire_date"))
                act = r.get("active", True)
                if cn is None or cn not in ("BR", "MX", "PH") or sal is None or hd is None or not isinstance(act, bool):
                    return u.inv(tid, "bad_data")
                recs.append((cn, sal, hd, act))
        rows_out = []
        total = 0
        for cn, sal, hd, act in recs:
            if hd > as_of:
                return u.inv(tid, "bad_data")
            if act is False:
                rows_out.append({"monthly_accrual_paise": 0, "ytd_accrual_paise": 0, "months": 0})
                continue
            if hd.year == as_of.year:
                months = as_of.month - hd.month + 1
                if as_of.day < hd.day:
                    months = months - 1
            else:
                months = as_of.month
            if months > 12:
                months = 12
            if months < 0:
                return u.inv(tid, "bad_data")
            div = 24 if cn == "MX" else 12
            macc = u.div_he(sal, div)
            yacc = u.div_he(sal * months, div)
            rows_out.append({"monthly_accrual_paise": macc, "ytd_accrual_paise": yacc, "months": months})
            total = total + yacc
        return {"task_id": tid, "status": "valid", "rows": rows_out, "total_accrued_paise": total}

    def fn_check_a1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        req = ("home_country", "host_country", "a1_from", "a1_to", "deploy_start", "deploy_end", "pwd_notice_date")
        missing = sorted([x for x in req if d.get(x) is None])
        if missing:
            return u.need(tid, missing)
        a = u.str_id(d.get("home_country"), 2)
        b = u.str_id(d.get("host_country"), 2)
        if a is None or b is None:
            return u.inv(tid, "bad_data")
        if len(a) != 2 or len(b) != 2 or not a.isascii() or not b.isascii() or not a.isalpha() or not b.isalpha() or not a.isupper() or not b.isupper():
            return u.inv(tid, "bad_data")
        x1 = u.parse_date(d.get("a1_from"))
        x2 = u.parse_date(d.get("a1_to"))
        x3 = u.parse_date(d.get("deploy_start"))
        x4 = u.parse_date(d.get("deploy_end"))
        x5 = u.parse_date(d.get("pwd_notice_date"))
        if x1 is None or x2 is None or x3 is None or x4 is None or x5 is None:
            return u.inv(tid, "bad_data")
        if a == b:
            return u.inv(tid, "bad_data")
        if x1 > x2 or x3 > x4 or x3 < x1 or x4 > x2 or x5 >= x3:
            return u.inv(tid, "bad_data")
        return {"task_id": tid, "status": "valid", "a1_covers": True, "pwd_prior": True, "deployment_days": (x4 - x3).days + 1}

    def fn_check_cpf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        req = ("dob", "as_of", "citizenship", "pr_year", "ordinary_wage_paise", "additional_wage_paise")
        missing = sorted([x for x in req if d.get(x) is None])
        if missing:
            return u.need(tid, missing)
        x1 = u.parse_date(d.get("dob"))
        x2 = u.parse_date(d.get("as_of"))
        x3 = u.str_id(d.get("citizenship"), 2)
        x4 = u.int_in(d.get("pr_year"), 0, 60)
        x5 = u.int_in(d.get("ordinary_wage_paise"), 0, 10 ** 15)
        x6 = u.int_in(d.get("additional_wage_paise"), 0, 10 ** 15)
        if x1 is None or x2 is None or x3 is None or x3 not in ("SC", "PR") or x4 is None or x5 is None or x6 is None:
            return u.inv(tid, "bad_data")
        if x2 < x1:
            return u.inv(tid, "bad_data")
        a = x2.year - x1.year
        if (x2.month, x2.day) < (x1.month, x1.day):
            a = a - 1
        if a < 0 or a > 120:
            return u.inv(tid, "bad_data")
        cow = x5 if x5 <= 740000 else 740000
        caw = x6 if x6 <= 1320000 else 1320000
        if x3 == "PR" and x4 == 1:
            eb, rb = 500, 400
        elif x3 == "PR" and x4 == 2:
            eb, rb = 1500, 900
        elif a <= 55:
            eb, rb = 2000, 1700
        elif a <= 60:
            eb, rb = 1500, 1550
        elif a <= 65:
            eb, rb = 950, 1200
        elif a <= 70:
            eb, rb = 500, 900
        else:
            eb, rb = 500, 750
        tot = cow + caw
        ec = u.div_he(tot * eb, 10000)
        rc = u.div_he(tot * rb, 10000)
        return {"task_id": tid, "status": "valid", "age": a, "capped_ow_paise": cow, "capped_aw_paise": caw, "employee_bp": eb, "employer_bp": rb, "employee_cpf_paise": ec, "employer_cpf_paise": rc, "total_cpf_paise": ec + rc}

    def fn_check_sev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_data")
        req = ("country", "monthly_salary_paise", "years", "age")
        missing = sorted([x for x in req if d.get(x) is None])
        if missing:
            return u.need(tid, missing)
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
                    hw = hw + 1
                elif ay <= 40:
                    hw = hw + 2
                else:
                    hw = hw + 3
            sev = u.div_he(wp * hw, 2)
        elif c == "IN":
            sev = u.div_he(sal * 15 * yrs, 30)
        elif c == "BR":
            bal = u.div_he(sal * 13 * yrs * 8, 100)
            sev = u.div_he(bal * 40, 100)
        else:
            sev = u.div_he(sal * (90 + 20 * yrs), 30)
        return {"task_id": tid, "status": "valid", "severance_paise": sev}

    CHECK_FNS = {
        "hr-global-in-pf-gratuity-calc": fn_check_in_pf,
        "hr-global-latam-aguinaldo-13mo": fn_check_latam,
        "hr-global-posted-worker-a1-cert": fn_check_a1,
        "hr-global-sg-cpf-age-tier-calc": fn_check_cpf,
        "hr-global-statutory-severance": fn_check_sev,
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
