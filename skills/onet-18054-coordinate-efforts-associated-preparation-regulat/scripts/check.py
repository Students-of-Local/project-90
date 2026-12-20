#!/usr/bin/env python3
"""Clean-room independent verifier for onet-18054-coordinate-efforts-associated-preparation-regulat."""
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
  "onet-18054-coordinate-efforts-associated-preparation-regulat": "onet-18054-coordinate-efforts-associated-preparation-regulat",
  "onet-18055-types-regulatory-submissions-internal-documentati": "onet-18055-types-regulatory-submissions-internal-documentati",
  "onet-18058-maintain-current-knowledge-base-existing": "onet-18058-maintain-current-knowledge-base-existing",
  "onet-18062-prepare-maintain-technical-files-obtain": "onet-18062-prepare-maintain-technical-files-obtain",
  "onet-18065-review-clinical-protocols-collection-data": "onet-18065-review-clinical-protocols-collection-data",
  "onet-19011-research-hardware-software-products-meet": "onet-19011-research-hardware-software-products-meet",
  "onet-19534-conduct-environmental-audits-adherence-environmen": "onet-19534-conduct-environmental-audits-adherence-environmen",
  "onet-19537-evaluate-testing-meet-specifications-environmenta": "onet-19537-evaluate-testing-meet-specifications-environmenta",
  "onet-19553-requirements-applying-treatment-storage-shipment": "onet-19553-requirements-applying-treatment-storage-shipment",
  "onet-20473-prepare-data-calculate-sewer-service": "onet-20473-prepare-data-calculate-sewer-service",
  "onet-21092-develop-risk-management-strategies-assessment": "onet-21092-develop-risk-management-strategies-assessment",
  "onet-21094-identify-relevant-guidance-documents-internationa": "onet-21094-identify-relevant-guidance-documents-internationa",
  "onet-21269-read-contracts-regulations-procedural-guidelines": "onet-21269-read-contracts-regulations-procedural-guidelines",
  "onet-21300-monitor-security-policies-programs-compliance": "onet-21300-monitor-security-policies-programs-compliance",
  "onet-21335-maintain-records-demonstrate-compliance-safety": "onet-21335-maintain-records-demonstrate-compliance-safety",
  "onet-21772-develop-implement-software-tools-assist": "onet-21772-develop-implement-software-tools-assist",
  "onet-21773-develop-install-software-firewalls-data": "onet-21773-develop-install-software-firewalls-data",
  "onet-21781-review-security-assessments-computing-environment": "onet-21781-review-security-assessments-computing-environment",
  "onet-21785-write-reports-regarding-investigations-security": "onet-21785-write-reports-regarding-investigations-security",
  "onet-21787-analyze-log-files-digital-identify": "onet-21787-analyze-log-files-digital-identify"
}
REQ_FIELDS = {
  "onet-18054-coordinate-efforts-associated-preparation-regulat": [
    "documents",
    "reviewers",
    "hours_per_doc",
    "priority_bps"
  ],
  "onet-18055-types-regulatory-submissions-internal-documentati": [
    "base_docs",
    "markets",
    "product_class",
    "risk_bps"
  ],
  "onet-18058-maintain-current-knowledge-base-existing": [
    "regulations",
    "standards",
    "guidance",
    "review_days",
    "update_bps"
  ],
  "onet-18062-prepare-maintain-technical-files-obtain": [
    "file_count",
    "pages_per_file",
    "revision_bps",
    "approval_days"
  ],
  "onet-18065-review-clinical-protocols-collection-data": [
    "protocols",
    "subjects_per_protocol",
    "data_points",
    "review_bps"
  ],
  "onet-19011-research-hardware-software-products-meet": [
    "product_id",
    "unit_cost_cents",
    "quantity",
    "discount_bps",
    "tax_bps"
  ],
  "onet-19534-conduct-environmental-audits-adherence-environmen": [
    "audit_id",
    "audit_date",
    "findings_count",
    "critical_findings",
    "remediation_days",
    "penalty_per_day_cents"
  ],
  "onet-19537-evaluate-testing-meet-specifications-environmenta": [
    "procedure_id",
    "sample_count",
    "passed_count",
    "tolerance_bps",
    "test_date"
  ],
  "onet-19553-requirements-applying-treatment-storage-shipment": [
    "waste_code",
    "quantity_kg",
    "storage_days",
    "shipment_required",
    "treatment_bps"
  ],
  "onet-20473-prepare-data-calculate-sewer-service": [
    "account_id",
    "usage_gallons",
    "rate_cents_per_1000gal",
    "capacity_fee_cents",
    "billing_days"
  ],
  "onet-21092-develop-risk-management-strategies-assessment": [
    "likelihood",
    "impact",
    "mitigation_cost_cents",
    "budget_cents"
  ],
  "onet-21094-identify-relevant-guidance-documents-internationa": [
    "doc_count",
    "applicable_count",
    "review_hours",
    "max_hours"
  ],
  "onet-21269-read-contracts-regulations-procedural-guidelines": [
    "pages_read",
    "total_pages",
    "comprehension_score",
    "required_score"
  ],
  "onet-21300-monitor-security-policies-programs-compliance": [
    "checks_passed",
    "checks_total",
    "critical_failures",
    "max_critical"
  ],
  "onet-21335-maintain-records-demonstrate-compliance-safety": [
    "records_required",
    "records_present",
    "audit_days",
    "retention_days"
  ],
  "onet-21772-develop-implement-software-tools-assist": [
    "tool_name",
    "threat_type",
    "detect_count",
    "false_pos",
    "deploy_date"
  ],
  "onet-21773-develop-install-software-firewalls-data": [
    "asset_id",
    "control_type",
    "cipher_bps",
    "port_count",
    "install_date"
  ],
  "onet-21781-review-security-assessments-computing-environment": [
    "env_id",
    "assess_date",
    "control_total",
    "control_pass",
    "risk_level"
  ],
  "onet-21785-write-reports-regarding-investigations-security": [
    "case_id",
    "breach_date",
    "severity",
    "affected_hosts",
    "report_days"
  ],
  "onet-21787-analyze-log-files-digital-identify": [
    "log_id",
    "event_date",
    "event_count",
    "alert_count",
    "source_kind"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-18054-coordinate-efforts-associated-preparation-regulat": [
    "documents",
    "hours_per_doc",
    "priority_bps",
    "reviewers"
  ],
  "onet-18055-types-regulatory-submissions-internal-documentati": [
    "base_docs",
    "markets",
    "product_class",
    "risk_bps"
  ],
  "onet-18058-maintain-current-knowledge-base-existing": [
    "guidance",
    "regulations",
    "review_days",
    "standards",
    "update_bps"
  ],
  "onet-18062-prepare-maintain-technical-files-obtain": [
    "approval_days",
    "file_count",
    "pages_per_file",
    "revision_bps"
  ],
  "onet-18065-review-clinical-protocols-collection-data": [
    "data_points",
    "protocols",
    "review_bps",
    "subjects_per_protocol"
  ],
  "onet-19011-research-hardware-software-products-meet": [
    "discount_bps",
    "product_id",
    "quantity",
    "tax_bps",
    "unit_cost_cents"
  ],
  "onet-19534-conduct-environmental-audits-adherence-environmen": [
    "audit_date",
    "audit_id",
    "critical_findings",
    "findings_count",
    "penalty_per_day_cents",
    "remediation_days"
  ],
  "onet-19537-evaluate-testing-meet-specifications-environmenta": [
    "passed_count",
    "procedure_id",
    "sample_count",
    "test_date",
    "tolerance_bps"
  ],
  "onet-19553-requirements-applying-treatment-storage-shipment": [
    "quantity_kg",
    "shipment_required",
    "storage_days",
    "treatment_bps",
    "waste_code"
  ],
  "onet-20473-prepare-data-calculate-sewer-service": [
    "account_id",
    "billing_days",
    "capacity_fee_cents",
    "rate_cents_per_1000gal",
    "usage_gallons"
  ],
  "onet-21092-develop-risk-management-strategies-assessment": [
    "budget_cents",
    "impact",
    "likelihood",
    "mitigation_cost_cents"
  ],
  "onet-21094-identify-relevant-guidance-documents-internationa": [
    "applicable_count",
    "doc_count",
    "max_hours",
    "review_hours"
  ],
  "onet-21269-read-contracts-regulations-procedural-guidelines": [
    "comprehension_score",
    "pages_read",
    "required_score",
    "total_pages"
  ],
  "onet-21300-monitor-security-policies-programs-compliance": [
    "checks_passed",
    "checks_total",
    "critical_failures",
    "max_critical"
  ],
  "onet-21335-maintain-records-demonstrate-compliance-safety": [
    "audit_days",
    "records_present",
    "records_required",
    "retention_days"
  ],
  "onet-21772-develop-implement-software-tools-assist": [
    "deploy_date",
    "detect_count",
    "false_pos",
    "threat_type",
    "tool_name"
  ],
  "onet-21773-develop-install-software-firewalls-data": [
    "asset_id",
    "cipher_bps",
    "control_type",
    "install_date",
    "port_count"
  ],
  "onet-21781-review-security-assessments-computing-environment": [
    "assess_date",
    "control_pass",
    "control_total",
    "env_id",
    "risk_level"
  ],
  "onet-21785-write-reports-regarding-investigations-security": [
    "affected_hosts",
    "breach_date",
    "case_id",
    "report_days",
    "severity"
  ],
  "onet-21787-analyze-log-files-digital-identify": [
    "alert_count",
    "event_count",
    "event_date",
    "log_id",
    "source_kind"
  ]
}.items()}
CSV_MODES = {}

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
    def fn_check_coord(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("documents", "reviewers", "hours_per_doc", "priority_bps")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        bounds = ((1, 500), (1, 200), (1, 1000), (0, 10000))
        vals = []
        for f, (lo, hi) in zip(fields, bounds):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        a, b, c, e = vals
        base = a * c
        adj = u.div_he(base * (10000 + e), 10000)
        share = u.div_he(adj, b)
        return {"task_id": tid, "status": "valid", "total_hours": base, "weighted_hours": adj, "per_reviewer_hours": share}

    def fn_check_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("base_docs", "markets", "product_class", "risk_bps")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        bounds = ((1, 500), (1, 100), (1, 5), (0, 10000))
        vals = []
        for f, (lo, hi) in zip(fields, bounds):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        a, b, c, e = vals
        req = u.div_he(a * b * (10000 + e), 10000)
        inner = req + c * b
        whole = req + inner
        return {"task_id": tid, "status": "valid", "required_submissions": req, "internal_documents": inner, "total_documents": whole}

    def fn_check_kb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("regulations", "standards", "guidance", "review_days", "update_bps")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        bounds = ((1, 10000), (0, 10000), (0, 10000), (1, 365), (0, 10000))
        vals = []
        for f, (lo, hi) in zip(fields, bounds):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        a, b, c, e, g = vals
        count = a + b + c
        yearly = u.div_he(count * 365, e)
        work = u.div_he(count * g, 10000)
        return {"task_id": tid, "status": "valid", "knowledge_items": count, "annual_reviews": yearly, "update_effort": work}

    def fn_check_tech(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("file_count", "pages_per_file", "revision_bps", "approval_days")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        bounds = ((1, 1000), (1, 10000), (0, 10000), (1, 3650))
        vals = []
        for f, (lo, hi) in zip(fields, bounds):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        a, b, c, e = vals
        base = a * b
        extra = u.div_he(base * c, 10000)
        kept = base + extra
        rate = u.div_he(kept, e)
        return {"task_id": tid, "status": "valid", "total_pages": base, "revision_pages": extra, "maintained_pages": kept, "pages_per_day": rate}

    def fn_check_clin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("protocols", "subjects_per_protocol", "data_points", "review_bps")
        absent = [f for f in fields if f not in d or d[f] is None]
        if absent:
            return u.need(tid, absent)
        bounds = ((1, 500), (1, 100000), (1, 1000), (0, 10000))
        vals = []
        for f, (lo, hi) in zip(fields, bounds):
            v = u.int_in(d[f], lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        a, b, c, e = vals
        people = a * b
        need = people * c
        reviewed = u.div_he(need * (10000 + e), 10000)
        per = u.div_he(reviewed, a)
        return {"task_id": tid, "status": "valid", "total_subjects": people, "required_data_points": need, "reviewed_points": reviewed, "points_per_protocol": per}

    CHECK_FNS = {
        "onet-18054-coordinate-efforts-associated-preparation-regulat": fn_check_coord,
        "onet-18055-types-regulatory-submissions-internal-documentati": fn_check_sub,
        "onet-18058-maintain-current-knowledge-base-existing": fn_check_kb,
        "onet-18062-prepare-maintain-technical-files-obtain": fn_check_tech,
        "onet-18065-review-clinical-protocols-collection-data": fn_check_clin,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_research(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("product_id", None, None), ("unit_cost_cents", 0, 10**9), ("quantity", 1, 10000), ("discount_bps", 0, 10000), ("tax_bps", 0, 5000))
        missing = [n for n, _, _ in spec if n not in d]
        if missing: return u.need(tid, missing)
        vals = {}
        for n, lo, hi in spec:
            if lo is None:
                if u.str_id(d[n]) is None: return u.inv(tid, "bad_input")
            else:
                v = u.int_in(d[n], lo, hi)
                if v is None: return u.inv(tid, "bad_input")
                vals[n] = v
        sub = vals["unit_cost_cents"] * vals["quantity"]
        disc = u.div_he(sub * vals["discount_bps"], 10000)
        tax = u.div_he((sub - disc) * vals["tax_bps"], 10000)
        return {"task_id": tid, "status": "valid", "subtotal_cents": sub, "discount_cents": disc, "tax_cents": tax, "total_cents": sub - disc + tax}

    def fn_check_env(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("audit_id", "s", None, None), ("audit_date", "d", None, None), ("findings_count", "i", 0, 10000), ("critical_findings", "i", 0, 10000), ("remediation_days", "i", 0, 3650), ("penalty_per_day_cents", "i", 0, 10**7))
        absent = [n for n, _, _, _ in spec if n not in d]
        if absent: return u.need(tid, absent)
        got = {}
        for n, kind, lo, hi in spec:
            if kind == "s":
                if u.str_id(d[n]) is None: return u.inv(tid, "bad_input")
            elif kind == "d":
                if u.parse_date(d[n]) is None: return u.inv(tid, "bad_input")
            else:
                v = u.int_in(d[n], lo, hi)
                if v is None: return u.inv(tid, "bad_input")
                got[n] = v
        if got["critical_findings"] > got["findings_count"]: return u.inv(tid, "bad_input")
        sc = 10000 - got["critical_findings"] * 1000 - got["findings_count"] * 100
        return {"task_id": tid, "status": "valid", "penalty_cents": got["critical_findings"] * got["remediation_days"] * got["penalty_per_day_cents"], "score_bps": sc if sc > 0 else 0}

    def fn_check_testing(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("procedure_id", "s", None, None), ("sample_count", "i", 1, 100000), ("passed_count", "i", 0, 100000), ("tolerance_bps", "i", 0, 10000), ("test_date", "d", None, None))
        missing = [n for n, _, _, _ in spec if n not in d]
        if missing: return u.need(tid, missing)
        got = {}
        for n, kind, lo, hi in spec:
            if kind == "s":
                if u.str_id(d[n]) is None: return u.inv(tid, "bad_input")
            elif kind == "d":
                if u.parse_date(d[n]) is None: return u.inv(tid, "bad_input")
            else:
                v = u.int_in(d[n], lo, hi)
                if v is None: return u.inv(tid, "bad_input")
                got[n] = v
        if got["passed_count"] > got["sample_count"]: return u.inv(tid, "bad_input")
        rate = u.div_he(got["passed_count"] * 10000, got["sample_count"])
        return {"task_id": tid, "status": "valid", "pass_rate_bps": rate, "meets_spec": 1 if rate >= 10000 - got["tolerance_bps"] else 0}

    def fn_check_treatment(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("waste_code", "s", None, None), ("quantity_kg", "i", 0, 10**9), ("storage_days", "i", 0, 3650), ("shipment_required", "i", 0, 1), ("treatment_bps", "i", 0, 10000))
        missing = [n for n, _, _, _ in spec if n not in d]
        if missing: return u.need(tid, missing)
        got = {}
        for n, kind, lo, hi in spec:
            if kind == "s":
                if u.str_id(d[n]) is None: return u.inv(tid, "bad_input")
            else:
                v = u.int_in(d[n], lo, hi)
                if v is None: return u.inv(tid, "bad_input")
                got[n] = v
        tkg = u.div_he(got["quantity_kg"] * got["treatment_bps"], 10000)
        res = got["quantity_kg"] - tkg
        return {"task_id": tid, "status": "valid", "treatment_kg": tkg, "residual_kg": res, "shipment_units": u.div_he(res + 999, 1000)}

    def fn_check_sewer(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        spec = (("account_id", "s", None, None), ("usage_gallons", "i", 0, 10**9), ("rate_cents_per_1000gal", "i", 0, 10**7), ("capacity_fee_cents", "i", 0, 10**9), ("billing_days", "i", 1, 366))
        missing = [n for n, _, _, _ in spec if n not in d]
        if missing: return u.need(tid, missing)
        got = {}
        for n, kind, lo, hi in spec:
            if kind == "s":
                if u.str_id(d[n]) is None: return u.inv(tid, "bad_input")
            else:
                v = u.int_in(d[n], lo, hi)
                if v is None: return u.inv(tid, "bad_input")
                got[n] = v
        usage = u.div_he(got["usage_gallons"] * got["rate_cents_per_1000gal"], 1000)
        total = usage + got["capacity_fee_cents"]
        return {"task_id": tid, "status": "valid", "usage_charge_cents": usage, "total_cents": total, "daily_cents": u.div_he(total, got["billing_days"])}

    CHECK_FNS = {
        "onet-19011-research-hardware-software-products-meet": fn_check_research,
        "onet-19534-conduct-environmental-audits-adherence-environmen": fn_check_env,
        "onet-19537-evaluate-testing-meet-specifications-environmenta": fn_check_testing,
        "onet-19553-requirements-applying-treatment-storage-shipment": fn_check_treatment,
        "onet-20473-prepare-data-calculate-sewer-service": fn_check_sewer,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_21092(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("likelihood", "impact", "mitigation_cost_cents", "budget_cents")
        for k in d:
            if k not in keys: return u.inv(tid, "bad_input")
        absent = [k for k in keys if k not in d]
        if absent: return u.need(tid, absent)
        got = {}
        for k, lo, hi in (("likelihood", 1, 5), ("impact", 1, 5), ("mitigation_cost_cents", 0, 10**12), ("budget_cents", 0, 10**12)):
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            got[k] = v
        risk = got["likelihood"] * got["impact"] * 4
        bc = got["budget_cents"]
        cov = 0 if bc == 0 else u.div_he(got["mitigation_cost_cents"] * 10000, bc)
        if cov > 10000: cov = 10000
        res = risk - u.div_he(risk * cov, 10000)
        if res < 0: res = 0
        return {"task_id": tid, "status": "valid", "risk_score": risk, "coverage_bps": cov, "residual_score": res}

    def fn_check_21094(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("doc_count", "applicable_count", "review_hours", "max_hours")
        for k in d:
            if k not in keys: return u.inv(tid, "bad_input")
        absent = [k for k in keys if k not in d]
        if absent: return u.need(tid, absent)
        got = {}
        for k in keys:
            v = u.int_in(d[k], 0, 10**9)
            if v is None: return u.inv(tid, "bad_input")
            got[k] = v
        if got["applicable_count"] > got["doc_count"]: return u.inv(tid, "bad_input")
        dc = got["doc_count"]
        cov = 0 if dc == 0 else u.div_he(got["applicable_count"] * 10000, dc)
        if cov > 10000: cov = 10000
        mh = got["max_hours"]
        util = 0 if mh == 0 else u.div_he(got["review_hours"] * 10000, mh)
        if util > 10000: util = 10000
        return {"task_id": tid, "status": "valid", "coverage_bps": cov, "time_util_bps": util, "gap": dc - got["applicable_count"]}

    def fn_check_21269(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("pages_read", "total_pages", "comprehension_score", "required_score")
        for k in d:
            if k not in keys: return u.inv(tid, "bad_input")
        absent = [k for k in keys if k not in d]
        if absent: return u.need(tid, absent)
        got = {}
        for k, hi in (("pages_read", 10**9), ("total_pages", 10**9), ("comprehension_score", 100), ("required_score", 100)):
            v = u.int_in(d[k], 0, hi)
            if v is None: return u.inv(tid, "bad_input")
            got[k] = v
        if got["pages_read"] > got["total_pages"]: return u.inv(tid, "bad_input")
        tp = got["total_pages"]
        comp = 0 if tp == 0 else u.div_he(got["pages_read"] * 10000, tp)
        if comp > 10000: comp = 10000
        gap = got["required_score"] - got["comprehension_score"]
        if gap < 0: gap = 0
        ok = 1 if (got["comprehension_score"] >= got["required_score"] and got["pages_read"] >= tp) else 0
        return {"task_id": tid, "status": "valid", "completion_bps": comp, "score_gap": gap, "compliant": ok}

    def fn_check_21300(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("checks_passed", "checks_total", "critical_failures", "max_critical")
        for k in d:
            if k not in keys: return u.inv(tid, "bad_input")
        absent = [k for k in keys if k not in d]
        if absent: return u.need(tid, absent)
        got = {}
        for k in keys:
            v = u.int_in(d[k], 0, 10**9)
            if v is None: return u.inv(tid, "bad_input")
            got[k] = v
        if got["checks_passed"] > got["checks_total"]: return u.inv(tid, "bad_input")
        ct = got["checks_total"]
        pb = 0 if ct == 0 else u.div_he(got["checks_passed"] * 10000, ct)
        if pb > 10000: pb = 10000
        ex = got["critical_failures"] - got["max_critical"]
        if ex < 0: ex = 0
        ok = 1 if (got["critical_failures"] <= got["max_critical"] and pb >= 9500) else 0
        return {"task_id": tid, "status": "valid", "pass_bps": pb, "critical_excess": ex, "compliant": ok}

    def fn_check_21335(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        keys = ("records_required", "records_present", "audit_days", "retention_days")
        for k in d:
            if k not in keys: return u.inv(tid, "bad_input")
        absent = [k for k in keys if k not in d]
        if absent: return u.need(tid, absent)
        got = {}
        for k in keys:
            v = u.int_in(d[k], 0, 10**9)
            if v is None: return u.inv(tid, "bad_input")
            got[k] = v
        rr = got["records_required"]
        comp = 0 if rr == 0 else u.div_he(got["records_present"] * 10000, rr)
        if comp > 10000: comp = 10000
        ret_ok = 1 if got["retention_days"] >= got["audit_days"] else 0
        missing = rr - got["records_present"]
        if missing < 0: missing = 0
        ok = 1 if (comp >= 10000 and ret_ok == 1) else 0
        return {"task_id": tid, "status": "valid", "compliance_bps": comp, "retention_ok": ret_ok, "missing_records": missing, "compliant": ok}

    CHECK_FNS = {
        "onet-21092-develop-risk-management-strategies-assessment": fn_check_21092,
        "onet-21094-identify-relevant-guidance-documents-internationa": fn_check_21094,
        "onet-21269-read-contracts-regulations-procedural-guidelines": fn_check_21269,
        "onet-21300-monitor-security-policies-programs-compliance": fn_check_21300,
        "onet-21335-maintain-records-demonstrate-compliance-safety": fn_check_21335,
    }
    return CHECK_FNS


def _init_b3():
    import datetime

    def _c1(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        vals = {}
        for f in ("tool_name", "threat_type"):
            v = u.str_id(d[f])
            if v is None: return u.inv(tid, "bad_input")
            vals[f] = v
        a = u.int_in(d["detect_count"], 0, 1000000)
        b = u.int_in(d["false_pos"], 0, 1000000)
        if a is None or b is None or b > a: return u.inv(tid, "bad_input")
        day = u.parse_date(d["deploy_date"])
        if day is None: return u.inv(tid, "bad_input")
        bps = 0 if a == 0 else u.div_he((a - b) * 10000, a)
        return {"task_id": tid, "status": "valid", "tool_name": vals["tool_name"], "threat_type": vals["threat_type"], "precision_bps": bps, "deploy_date": day.isoformat()}

    def _c2(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d]
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        aid = u.str_id(d["asset_id"])
        ctype = u.str_id(d["control_type"])
        if aid is None or ctype is None: return u.inv(tid, "bad_input")
        if ctype != "firewall" and ctype != "cipher" and ctype != "proxy": return u.inv(tid, "bad_input")
        bps = u.int_in(d["cipher_bps"], 0, 100000)
        ports = u.int_in(d["port_count"], 0, 65535)
        day = u.parse_date(d["install_date"])
        if bps is None or ports is None or day is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "asset_id": aid, "control_type": ctype, "cipher_bps": bps, "port_count": ports, "install_date": day.isoformat()}

    def _c3(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d]
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        eid = u.str_id(d["env_id"])
        day = u.parse_date(d["assess_date"])
        risk = u.str_id(d["risk_level"])
        if eid is None or day is None or risk is None: return u.inv(tid, "bad_input")
        if risk not in ("low", "medium", "high"): return u.inv(tid, "bad_input")
        tot = u.int_in(d["control_total"], 1, 100000)
        pas = u.int_in(d["control_pass"], 0, 100000)
        if tot is None or pas is None or pas > tot: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "env_id": eid, "assess_date": day.isoformat(), "pass_bps": u.div_he(pas * 10000, tot), "risk_level": risk}

    def _c4(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d]
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        cid = u.str_id(d["case_id"])
        day = u.parse_date(d["breach_date"])
        sev = u.str_id(d["severity"])
        if cid is None or day is None or sev is None: return u.inv(tid, "bad_input")
        if sev not in ("low", "medium", "high"): return u.inv(tid, "bad_input")
        hosts = u.int_in(d["affected_hosts"], 0, 1000000)
        days = u.int_in(d["report_days"], 0, 3650)
        if hosts is None or days is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "case_id": cid, "breach_date": day.isoformat(), "severity": sev, "affected_hosts": hosts, "report_days": days}

    def _c5(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d]
        if missing: return u.need(tid, missing)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        lid = u.str_id(d["log_id"])
        day = u.parse_date(d["event_date"])
        sk = u.str_id(d["source_kind"])
        if lid is None or day is None or sk is None: return u.inv(tid, "bad_input")
        if sk not in ("auth", "flow", "dns"): return u.inv(tid, "bad_input")
        ec = u.int_in(d["event_count"], 0, 10000000)
        ac = u.int_in(d["alert_count"], 0, 10000000)
        if ec is None or ac is None or ac > ec: return u.inv(tid, "bad_input")
        rate = 0 if ec == 0 else u.div_he(ac * 10000, ec)
        return {"task_id": tid, "status": "valid", "log_id": lid, "event_date": day.isoformat(), "alert_bps": rate, "source_kind": sk}

    CHECK_FNS = {
        "onet-21772-develop-implement-software-tools-assist": _c1,
        "onet-21773-develop-install-software-firewalls-data": _c2,
        "onet-21781-review-security-assessments-computing-environment": _c3,
        "onet-21785-write-reports-regarding-investigations-security": _c4,
        "onet-21787-analyze-log-files-digital-identify": _c5,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Coordinate efforts associated with the preparation of regulatory documents or submissions": "onet-18054-coordinate-efforts-associated-preparation-regulat",
  "Determine the types of regulatory submissions or internal documentation that are required": "onet-18055-types-regulatory-submissions-internal-documentati",
  "Maintain current knowledge base of existing and emerging regulations, standards, or guidance documents": "onet-18058-maintain-current-knowledge-base-existing",
  "Prepare or maintain technical files as necessary to obtain and sustain product approval": "onet-18062-prepare-maintain-technical-files-obtain",
  "Review clinical protocols to ensure collection of data needed for regulatory submissions": "onet-18065-review-clinical-protocols-collection-data",
  "Research hardware or software products to meet technical networking or security needs": "onet-19011-research-hardware-software-products-meet",
  "Conduct environmental audits to ensure adherence to environmental standards": "onet-19534-conduct-environmental-audits-adherence-environmen",
  "Evaluate testing procedures to meet the specifications of environmental monitoring programs": "onet-19537-evaluate-testing-meet-specifications-environmenta",
  "Determine requirements applying to treatment, storage, shipment": "onet-19553-requirements-applying-treatment-storage-shipment",
  "Prepare data to calculate sewer service charges and capacity fees": "onet-20473-prepare-data-calculate-sewer-service",
  "Develop risk management strategies based on assessment of product, compliance, or operational risks": "onet-21092-develop-risk-management-strategies-assessment",
  "Identify relevant guidance documents, international standards, or consensus standards": "onet-21094-identify-relevant-guidance-documents-internationa",
  "Read through contracts, regulations, and procedural guidelines to ensure comprehension and compliance": "onet-21269-read-contracts-regulations-procedural-guidelines",
  "Monitor security policies, programs or procedures to ensure compliance with internal security policies": "onet-21300-monitor-security-policies-programs-compliance",
  "Maintain records to demonstrate compliance with safety and environmental laws, regulations, or policies": "onet-21335-maintain-records-demonstrate-compliance-safety",
  "Develop or implement software tools to assist in the detection, prevention, and analysis of security threats": "onet-21772-develop-implement-software-tools-assist",
  "Develop or install software, such as firewalls and data encryption programs, to protect sensitive information": "onet-21773-develop-install-software-firewalls-data",
  "Review security assessments for computing environments or check for compliance": "onet-21781-review-security-assessments-computing-environment",
  "Write reports regarding investigations of information security breaches or network evaluations": "onet-21785-write-reports-regarding-investigations-security",
  "Analyze log files or other digital information to identify the perpetrators of network intrusions": "onet-21787-analyze-log-files-digital-identify"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
