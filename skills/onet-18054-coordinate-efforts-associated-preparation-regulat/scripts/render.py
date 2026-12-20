#!/usr/bin/env python3
"""Deterministic renderer for onet-18054-coordinate-efforts-associated-preparation-regulat."""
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
    def fn_render_coord(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = ("documents", "reviewers", "hours_per_doc", "priority_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        docs = u.int_in(d["documents"], 1, 500)
        revs = u.int_in(d["reviewers"], 1, 200)
        hpd = u.int_in(d["hours_per_doc"], 1, 1000)
        prio = u.int_in(d["priority_bps"], 0, 10000)
        if docs is None or revs is None or hpd is None or prio is None:
            return u.inv(tid, "bad_input")
        total = docs * hpd
        weighted = u.div_he(total * (10000 + prio), 10000)
        per = u.div_he(weighted, revs)
        return {"task_id": tid, "status": "valid", "total_hours": total, "weighted_hours": weighted, "per_reviewer_hours": per}

    def fn_render_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = ("base_docs", "markets", "product_class", "risk_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        base = u.int_in(d["base_docs"], 1, 500)
        mk = u.int_in(d["markets"], 1, 100)
        pc = u.int_in(d["product_class"], 1, 5)
        risk = u.int_in(d["risk_bps"], 0, 10000)
        if base is None or mk is None or pc is None or risk is None:
            return u.inv(tid, "bad_input")
        required = u.div_he(base * mk * (10000 + risk), 10000)
        internal = required + pc * mk
        total = required + internal
        return {"task_id": tid, "status": "valid", "required_submissions": required, "internal_documents": internal, "total_documents": total}

    def fn_render_kb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = ("regulations", "standards", "guidance", "review_days", "update_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        regs = u.int_in(d["regulations"], 1, 10000)
        stds = u.int_in(d["standards"], 0, 10000)
        guid = u.int_in(d["guidance"], 0, 10000)
        days = u.int_in(d["review_days"], 1, 365)
        bps = u.int_in(d["update_bps"], 0, 10000)
        if regs is None or stds is None or guid is None or days is None or bps is None:
            return u.inv(tid, "bad_input")
        items = regs + stds + guid
        annual = u.div_he(items * 365, days)
        effort = u.div_he(items * bps, 10000)
        return {"task_id": tid, "status": "valid", "knowledge_items": items, "annual_reviews": annual, "update_effort": effort}

    def fn_render_tech(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = ("file_count", "pages_per_file", "revision_bps", "approval_days")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        files = u.int_in(d["file_count"], 1, 1000)
        ppf = u.int_in(d["pages_per_file"], 1, 10000)
        bps = u.int_in(d["revision_bps"], 0, 10000)
        days = u.int_in(d["approval_days"], 1, 3650)
        if files is None or ppf is None or bps is None or days is None:
            return u.inv(tid, "bad_input")
        total = files * ppf
        rev = u.div_he(total * bps, 10000)
        maint = total + rev
        per_day = u.div_he(maint, days)
        return {"task_id": tid, "status": "valid", "total_pages": total, "revision_pages": rev, "maintained_pages": maint, "pages_per_day": per_day}

    def fn_render_clin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = ("protocols", "subjects_per_protocol", "data_points", "review_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        protos = u.int_in(d["protocols"], 1, 500)
        spp = u.int_in(d["subjects_per_protocol"], 1, 100000)
        pts = u.int_in(d["data_points"], 1, 1000)
        bps = u.int_in(d["review_bps"], 0, 10000)
        if protos is None or spp is None or pts is None or bps is None:
            return u.inv(tid, "bad_input")
        subjects = protos * spp
        required = subjects * pts
        reviewed = u.div_he(required * (10000 + bps), 10000)
        per_proto = u.div_he(reviewed, protos)
        return {"task_id": tid, "status": "valid", "total_subjects": subjects, "required_data_points": required, "reviewed_points": reviewed, "points_per_protocol": per_proto}

    RENDER_FNS = {
        "onet-18054-coordinate-efforts-associated-preparation-regulat": fn_render_coord,
        "onet-18055-types-regulatory-submissions-internal-documentati": fn_render_sub,
        "onet-18058-maintain-current-knowledge-base-existing": fn_render_kb,
        "onet-18062-prepare-maintain-technical-files-obtain": fn_render_tech,
        "onet-18065-review-clinical-protocols-collection-data": fn_render_clin,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_research(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("product_id", "unit_cost_cents", "quantity", "discount_bps", "tax_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d.get("product_id"))
        uc = u.int_in(d.get("unit_cost_cents"), 0, 10**9)
        qty = u.int_in(d.get("quantity"), 1, 10000)
        db = u.int_in(d.get("discount_bps"), 0, 10000)
        tb = u.int_in(d.get("tax_bps"), 0, 5000)
        if pid is None or uc is None or qty is None or db is None or tb is None: return u.inv(tid, "bad_input")
        sub = uc * qty
        disc = u.div_he(sub * db, 10000)
        taxable = sub - disc
        tax = u.div_he(taxable * tb, 10000)
        return {"task_id": tid, "status": "valid", "subtotal_cents": sub, "discount_cents": disc, "tax_cents": tax, "total_cents": taxable + tax}

    def fn_render_env(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("audit_id", "audit_date", "findings_count", "critical_findings", "remediation_days", "penalty_per_day_cents")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        aid = u.str_id(d.get("audit_id"))
        ad = u.parse_date(d.get("audit_date"))
        fc = u.int_in(d.get("findings_count"), 0, 10000)
        cf = u.int_in(d.get("critical_findings"), 0, 10000)
        rd = u.int_in(d.get("remediation_days"), 0, 3650)
        ppd = u.int_in(d.get("penalty_per_day_cents"), 0, 10**7)
        if aid is None or ad is None or fc is None or cf is None or rd is None or ppd is None: return u.inv(tid, "bad_input")
        if cf > fc: return u.inv(tid, "bad_input")
        score = 10000 - cf * 1000 - fc * 100
        if score < 0: score = 0
        return {"task_id": tid, "status": "valid", "penalty_cents": cf * rd * ppd, "score_bps": score}

    def fn_render_testing(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("procedure_id", "sample_count", "passed_count", "tolerance_bps", "test_date")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d.get("procedure_id"))
        sc = u.int_in(d.get("sample_count"), 1, 100000)
        pc = u.int_in(d.get("passed_count"), 0, 100000)
        tol = u.int_in(d.get("tolerance_bps"), 0, 10000)
        td = u.parse_date(d.get("test_date"))
        if pid is None or sc is None or pc is None or tol is None or td is None: return u.inv(tid, "bad_input")
        if pc > sc: return u.inv(tid, "bad_input")
        rate = u.div_he(pc * 10000, sc)
        return {"task_id": tid, "status": "valid", "pass_rate_bps": rate, "meets_spec": 1 if rate >= 10000 - tol else 0}

    def fn_render_treatment(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("waste_code", "quantity_kg", "storage_days", "shipment_required", "treatment_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        wc = u.str_id(d.get("waste_code"))
        q = u.int_in(d.get("quantity_kg"), 0, 10**9)
        sd = u.int_in(d.get("storage_days"), 0, 3650)
        sr = u.int_in(d.get("shipment_required"), 0, 1)
        tb = u.int_in(d.get("treatment_bps"), 0, 10000)
        if wc is None or q is None or sd is None or sr is None or tb is None: return u.inv(tid, "bad_input")
        tkg = u.div_he(q * tb, 10000)
        res = q - tkg
        return {"task_id": tid, "status": "valid", "treatment_kg": tkg, "residual_kg": res, "shipment_units": u.div_he(res + 999, 1000)}

    def fn_render_sewer(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("account_id", "usage_gallons", "rate_cents_per_1000gal", "capacity_fee_cents", "billing_days")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        aid = u.str_id(d.get("account_id"))
        ug = u.int_in(d.get("usage_gallons"), 0, 10**9)
        rc = u.int_in(d.get("rate_cents_per_1000gal"), 0, 10**7)
        cf = u.int_in(d.get("capacity_fee_cents"), 0, 10**9)
        bd = u.int_in(d.get("billing_days"), 1, 366)
        if aid is None or ug is None or rc is None or cf is None or bd is None: return u.inv(tid, "bad_input")
        usage = u.div_he(ug * rc, 1000)
        total = usage + cf
        return {"task_id": tid, "status": "valid", "usage_charge_cents": usage, "total_cents": total, "daily_cents": u.div_he(total, bd)}

    RENDER_FNS = {
        "onet-19011-research-hardware-software-products-meet": fn_render_research,
        "onet-19534-conduct-environmental-audits-adherence-environmen": fn_render_env,
        "onet-19537-evaluate-testing-meet-specifications-environmenta": fn_render_testing,
        "onet-19553-requirements-applying-treatment-storage-shipment": fn_render_treatment,
        "onet-20473-prepare-data-calculate-sewer-service": fn_render_sewer,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_21092(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        F = ("likelihood", "impact", "mitigation_cost_cents", "budget_cents")
        if any(k not in F for k in d): return u.inv(tid, "bad_input")
        miss = [k for k in F if k not in d]
        if miss: return u.need(tid, miss)
        lh = u.int_in(d["likelihood"], 1, 5); im = u.int_in(d["impact"], 1, 5)
        mc = u.int_in(d["mitigation_cost_cents"], 0, 10**12); bc = u.int_in(d["budget_cents"], 0, 10**12)
        if None in (lh, im, mc, bc): return u.inv(tid, "bad_input")
        risk = lh * im * 4
        cov = 0 if bc == 0 else min(10000, u.div_he(mc * 10000, bc))
        res = max(0, risk - u.div_he(risk * cov, 10000))
        return {"task_id": tid, "status": "valid", "risk_score": risk, "coverage_bps": cov, "residual_score": res}

    def fn_render_21094(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        F = ("doc_count", "applicable_count", "review_hours", "max_hours")
        if any(k not in F for k in d): return u.inv(tid, "bad_input")
        miss = [k for k in F if k not in d]
        if miss: return u.need(tid, miss)
        dc = u.int_in(d["doc_count"], 0, 10**9); ac = u.int_in(d["applicable_count"], 0, 10**9)
        rh = u.int_in(d["review_hours"], 0, 10**9); mh = u.int_in(d["max_hours"], 0, 10**9)
        if None in (dc, ac, rh, mh) or ac > dc: return u.inv(tid, "bad_input")
        cov = 0 if dc == 0 else min(10000, u.div_he(ac * 10000, dc))
        util = 0 if mh == 0 else min(10000, u.div_he(rh * 10000, mh))
        return {"task_id": tid, "status": "valid", "coverage_bps": cov, "time_util_bps": util, "gap": dc - ac}

    def fn_render_21269(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        F = ("pages_read", "total_pages", "comprehension_score", "required_score")
        if any(k not in F for k in d): return u.inv(tid, "bad_input")
        miss = [k for k in F if k not in d]
        if miss: return u.need(tid, miss)
        pr = u.int_in(d["pages_read"], 0, 10**9); tp = u.int_in(d["total_pages"], 0, 10**9)
        cs = u.int_in(d["comprehension_score"], 0, 100); rs = u.int_in(d["required_score"], 0, 100)
        if None in (pr, tp, cs, rs) or pr > tp: return u.inv(tid, "bad_input")
        comp = 0 if tp == 0 else min(10000, u.div_he(pr * 10000, tp))
        gap = max(0, rs - cs)
        ok = 1 if (cs >= rs and pr >= tp) else 0
        return {"task_id": tid, "status": "valid", "completion_bps": comp, "score_gap": gap, "compliant": ok}

    def fn_render_21300(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        F = ("checks_passed", "checks_total", "critical_failures", "max_critical")
        if any(k not in F for k in d): return u.inv(tid, "bad_input")
        miss = [k for k in F if k not in d]
        if miss: return u.need(tid, miss)
        cp = u.int_in(d["checks_passed"], 0, 10**9); ct = u.int_in(d["checks_total"], 0, 10**9)
        cf = u.int_in(d["critical_failures"], 0, 10**9); mc = u.int_in(d["max_critical"], 0, 10**9)
        if None in (cp, ct, cf, mc) or cp > ct: return u.inv(tid, "bad_input")
        pb = 0 if ct == 0 else min(10000, u.div_he(cp * 10000, ct))
        ex = max(0, cf - mc)
        ok = 1 if (cf <= mc and pb >= 9500) else 0
        return {"task_id": tid, "status": "valid", "pass_bps": pb, "critical_excess": ex, "compliant": ok}

    def fn_render_21335(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        F = ("records_required", "records_present", "audit_days", "retention_days")
        if any(k not in F for k in d): return u.inv(tid, "bad_input")
        miss = [k for k in F if k not in d]
        if miss: return u.need(tid, miss)
        rr = u.int_in(d["records_required"], 0, 10**9); rp = u.int_in(d["records_present"], 0, 10**9)
        ad = u.int_in(d["audit_days"], 0, 10**9); rd = u.int_in(d["retention_days"], 0, 10**9)
        if None in (rr, rp, ad, rd): return u.inv(tid, "bad_input")
        comp = 0 if rr == 0 else min(10000, u.div_he(rp * 10000, rr))
        ret_ok = 1 if rd >= ad else 0
        missing = max(0, rr - rp)
        ok = 1 if (comp >= 10000 and ret_ok == 1) else 0
        return {"task_id": tid, "status": "valid", "compliance_bps": comp, "retention_ok": ret_ok, "missing_records": missing, "compliant": ok}

    RENDER_FNS = {
        "onet-21092-develop-risk-management-strategies-assessment": fn_render_21092,
        "onet-21094-identify-relevant-guidance-documents-internationa": fn_render_21094,
        "onet-21269-read-contracts-regulations-procedural-guidelines": fn_render_21269,
        "onet-21300-monitor-security-policies-programs-compliance": fn_render_21300,
        "onet-21335-maintain-records-demonstrate-compliance-safety": fn_render_21335,
    }
    return RENDER_FNS


def _init_b3():
    import datetime

    def _r1(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        name = u.str_id(d.get("tool_name"))
        ttype = u.str_id(d.get("threat_type"))
        dc = u.int_in(d.get("detect_count"), 0, 1000000)
        fp = u.int_in(d.get("false_pos"), 0, 1000000)
        dt = u.parse_date(d.get("deploy_date"))
        if None in (name, ttype, dc, fp, dt): return u.inv(tid, "bad_input")
        if fp > dc: return u.inv(tid, "bad_input")
        prec = u.div_he((dc - fp) * 10000, dc) if dc else 0
        return {"task_id": tid, "status": "valid", "tool_name": name, "threat_type": ttype, "precision_bps": prec, "deploy_date": dt.isoformat()}

    def _r2(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        aid = u.str_id(d.get("asset_id"))
        ctype = u.str_id(d.get("control_type"))
        bps = u.int_in(d.get("cipher_bps"), 0, 100000)
        ports = u.int_in(d.get("port_count"), 0, 65535)
        dt = u.parse_date(d.get("install_date"))
        if None in (aid, ctype, bps, ports, dt): return u.inv(tid, "bad_input")
        if ctype not in ("firewall", "cipher", "proxy"): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "asset_id": aid, "control_type": ctype, "cipher_bps": bps, "port_count": ports, "install_date": dt.isoformat()}

    def _r3(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        eid = u.str_id(d.get("env_id"))
        dt = u.parse_date(d.get("assess_date"))
        tot = u.int_in(d.get("control_total"), 1, 100000)
        pas = u.int_in(d.get("control_pass"), 0, 100000)
        risk = u.str_id(d.get("risk_level"))
        if None in (eid, dt, tot, pas, risk): return u.inv(tid, "bad_input")
        if pas > tot: return u.inv(tid, "bad_input")
        if risk not in ("low", "medium", "high"): return u.inv(tid, "bad_input")
        pct = u.div_he(pas * 10000, tot)
        return {"task_id": tid, "status": "valid", "env_id": eid, "assess_date": dt.isoformat(), "pass_bps": pct, "risk_level": risk}

    def _r4(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        cid = u.str_id(d.get("case_id"))
        dt = u.parse_date(d.get("breach_date"))
        sev = u.str_id(d.get("severity"))
        hosts = u.int_in(d.get("affected_hosts"), 0, 1000000)
        days = u.int_in(d.get("report_days"), 0, 3650)
        if None in (cid, dt, sev, hosts, days): return u.inv(tid, "bad_input")
        if sev not in ("low", "medium", "high"): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "case_id": cid, "breach_date": dt.isoformat(), "severity": sev, "affected_hosts": hosts, "report_days": days}

    def _r5(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        lid = u.str_id(d.get("log_id"))
        dt = u.parse_date(d.get("event_date"))
        ec = u.int_in(d.get("event_count"), 0, 10000000)
        ac = u.int_in(d.get("alert_count"), 0, 10000000)
        sk = u.str_id(d.get("source_kind"))
        if None in (lid, dt, ec, ac, sk): return u.inv(tid, "bad_input")
        if ac > ec: return u.inv(tid, "bad_input")
        if sk not in ("auth", "flow", "dns"): return u.inv(tid, "bad_input")
        rate = u.div_he(ac * 10000, ec) if ec else 0
        return {"task_id": tid, "status": "valid", "log_id": lid, "event_date": dt.isoformat(), "alert_bps": rate, "source_kind": sk}

    RENDER_FNS = {
        "onet-21772-develop-implement-software-tools-assist": _r1,
        "onet-21773-develop-install-software-firewalls-data": _r2,
        "onet-21781-review-security-assessments-computing-environment": _r3,
        "onet-21785-write-reports-regarding-investigations-security": _r4,
        "onet-21787-analyze-log-files-digital-identify": _r5,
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
