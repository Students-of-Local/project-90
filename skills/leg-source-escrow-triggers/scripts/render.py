#!/usr/bin/env python3
"""Deterministic renderer for leg-source-escrow-triggers."""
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
  "leg-source-escrow-triggers": "leg-source-escrow-triggers",
  "leg-sow-change-order-tieout": "leg-sow-change-order-tieout",
  "leg-sow-deliverable-tieout": "leg-sow-deliverable-tieout",
  "leg-state-breach-matrix-calc": "leg-state-breach-matrix-calc",
  "leg-step-in-rights-checklist": "leg-step-in-rights-checklist",
  "leg-supply-modern-slavery-check": "leg-supply-modern-slavery-check",
  "leg-support-tier-eol-extract": "leg-support-tier-eol-extract",
  "leg-survival-clause-audit": "leg-survival-clause-audit",
  "leg-take-or-pay-trueup": "leg-take-or-pay-trueup",
  "leg-talent-release-rights-qa": "leg-talent-release-rights-qa",
  "leg-transition-assistance-terms": "leg-transition-assistance-terms",
  "leg-trial-exhibit-status-tie": "leg-trial-exhibit-status-tie",
  "leg-ucc1-name-continuation-qa": "leg-ucc1-name-continuation-qa",
  "leg-udrp-badfaith-evidence": "leg-udrp-badfaith-evidence",
  "leg-uk-idta-addendum-parity": "leg-uk-idta-addendum-parity",
  "leg-warrant-cashless-net-calc": "leg-warrant-cashless-net-calc",
  "leg-warranty-period-audit": "leg-warranty-period-audit",
  "leg-whistleblower-eu-sla-audit": "leg-whistleblower-eu-sla-audit",
  "leg-words-vs-numerals-audit": "leg-words-vs-numerals-audit",
  "leg-work-for-hire-ip-check": "leg-work-for-hire-ip-check"
}
REQ_FIELDS = {
  "leg-source-escrow-triggers": [
    "escrow_agent",
    "deposit_days",
    "verify_tier",
    "rel_bankrupt",
    "rel_support",
    "post_license",
    "section"
  ],
  "leg-sow-change-order-tieout": [
    "base_value_cents",
    "base_date",
    "change_orders"
  ],
  "leg-sow-deliverable-tieout": [
    "deliverables",
    "accept_days",
    "deemed",
    "fee_mode",
    "total_cents",
    "section"
  ],
  "leg-state-breach-matrix-calc": [
    "breach_date",
    "residents",
    "data_types"
  ],
  "leg-step-in-rights-checklist": [
    "sla_trigger",
    "insolvency_trigger",
    "advance_hours",
    "handover_required",
    "cost_offset",
    "section"
  ],
  "leg-supply-modern-slavery-check": [
    "clause_text"
  ],
  "leg-support-tier-eol-extract": [
    "p1r",
    "p1w",
    "p2r",
    "p2w",
    "p3r",
    "p3w",
    "p4r",
    "p4w",
    "tz",
    "eol_m"
  ],
  "leg-survival-clause-audit": [
    "sections",
    "survival_text",
    "conf_sec",
    "ind_sec",
    "liab_sec"
  ],
  "leg-take-or-pay-trueup": [
    "min_floor_cents"
  ],
  "leg-talent-release-rights-qa": [
    "release_id"
  ],
  "leg-transition-assistance-terms": [
    "retention_days",
    "export_formats",
    "cooperation_hours_cap",
    "tm_rate_lock_cents"
  ],
  "leg-trial-exhibit-status-tie": [
    "case_id"
  ],
  "leg-ucc1-name-continuation-qa": [
    "charter_name"
  ],
  "leg-udrp-badfaith-evidence": [
    "domain_name",
    "domain_created",
    "evidence_dates"
  ],
  "leg-uk-idta-addendum-parity": [
    "eu_scc_date",
    "addendum_scc_date",
    "exporter",
    "importer",
    "table1_exporter",
    "table1_importer",
    "scc_module",
    "ico_ref"
  ],
  "leg-warrant-cashless-net-calc": [
    "as_of",
    "notice_days",
    "warrants"
  ],
  "leg-warranty-period-audit": [
    "disclaimer",
    "exclusive",
    "remedy",
    "warranty_days"
  ],
  "leg-whistleblower-eu-sla-audit": [
    "reports"
  ],
  "leg-words-vs-numerals-audit": [
    "text"
  ],
  "leg-work-for-hire-ip-check": [
    "clause",
    "license_scope"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-source-escrow-triggers": [
    "deposit_days",
    "escrow_agent",
    "post_license",
    "rel_bankrupt",
    "rel_support",
    "section",
    "verify_tier"
  ],
  "leg-sow-change-order-tieout": [
    "base_date",
    "base_value_cents",
    "change_orders"
  ],
  "leg-sow-deliverable-tieout": [
    "accept_days",
    "deemed",
    "deliverables",
    "fee_mode",
    "section",
    "total_cents"
  ],
  "leg-state-breach-matrix-calc": [
    "breach_date",
    "data_types",
    "residents"
  ],
  "leg-step-in-rights-checklist": [
    "advance_hours",
    "cost_offset",
    "handover_required",
    "insolvency_trigger",
    "section",
    "sla_trigger"
  ],
  "leg-supply-modern-slavery-check": [
    "annual_certification",
    "audit_inspection_right",
    "clause_text",
    "compliant",
    "error",
    "forced_labor_warranty",
    "missing",
    "status",
    "supplier",
    "task_id",
    "tier1_flow_down"
  ],
  "leg-support-tier-eol-extract": [
    "eol_m",
    "error",
    "missing",
    "monotonic",
    "p1r",
    "p1w",
    "p2r",
    "p2w",
    "p3r",
    "p3w",
    "p4r",
    "p4w",
    "status",
    "task_id",
    "tz"
  ],
  "leg-survival-clause-audit": [
    "all_sections_exist",
    "audit_ok",
    "conf_sec",
    "confidentiality_survives",
    "error",
    "ind_sec",
    "indemnity_survives",
    "liab_sec",
    "liability_survives",
    "listed_sections",
    "missing",
    "missing_required_refs",
    "sections",
    "status",
    "survival_text",
    "task_id",
    "unknown_sections"
  ],
  "leg-take-or-pay-trueup": [
    "error",
    "floor_cents",
    "invoice_cents",
    "met_floor",
    "min_floor_cents",
    "missing",
    "months_counted",
    "shortfall_cents",
    "status",
    "task_id",
    "total_usage_cents",
    "usage_cents",
    "usage_csv"
  ],
  "leg-talent-release-rights-qa": [
    "all_ai_consent",
    "all_minor_guardian",
    "all_term_valid",
    "all_territories_valid",
    "blocked",
    "cleared",
    "error",
    "missing",
    "project",
    "release_id",
    "rights_status",
    "status",
    "talent_csv",
    "talent_rows",
    "task_id",
    "total"
  ],
  "leg-transition-assistance-terms": [
    "cooperation_hours_cap",
    "export_formats",
    "retention_days",
    "tm_rate_lock_cents"
  ],
  "leg-trial-exhibit-status-tie": [
    "case_id",
    "exhibits",
    "exhibits_csv"
  ],
  "leg-ucc1-name-continuation-qa": [
    "charter_name",
    "filings",
    "filings_csv"
  ],
  "leg-udrp-badfaith-evidence": [
    "domain_created",
    "domain_name",
    "evidence_dates",
    "marks",
    "marks_csv"
  ],
  "leg-uk-idta-addendum-parity": [
    "addendum_scc_date",
    "eu_scc_date",
    "exporter",
    "ico_ref",
    "importer",
    "scc_module",
    "table1_exporter",
    "table1_importer"
  ],
  "leg-warrant-cashless-net-calc": [
    "as_of",
    "notice_days",
    "warrants",
    "warrants_csv"
  ],
  "leg-warranty-period-audit": [
    "disclaimer",
    "exclusive",
    "remedy",
    "warranty_days"
  ],
  "leg-whistleblower-eu-sla-audit": [
    "reports",
    "reports_csv"
  ],
  "leg-words-vs-numerals-audit": [
    "text"
  ],
  "leg-work-for-hire-ip-check": [
    "clause",
    "license_scope"
  ]
}.items()}
CSV_MODES = {
  "leg-take-or-pay-trueup": [
    "usage_cents",
    "usage_csv"
  ],
  "leg-talent-release-rights-qa": [
    "talent_rows",
    "talent_csv"
  ],
  "leg-trial-exhibit-status-tie": [
    "exhibits",
    "exhibits_csv"
  ],
  "leg-ucc1-name-continuation-qa": [
    "filings",
    "filings_csv"
  ],
  "leg-udrp-badfaith-evidence": [
    "marks",
    "marks_csv"
  ],
  "leg-warrant-cashless-net-calc": [
    "warrants",
    "warrants_csv"
  ],
  "leg-whistleblower-eu-sla-audit": [
    "reports",
    "reports_csv"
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
    def render_escrow(tid, d, u):
        req = ("escrow_agent", "deposit_days", "verify_tier", "rel_bankrupt", "rel_support", "post_license", "section")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        agent = u.str_id(d["escrow_agent"], 40)
        if agent is None:
            return u.inv(tid, "bad_agent")
        days = u.int_in(d["deposit_days"], 1, 365)
        if days is None:
            return u.inv(tid, "bad_deposit_days")
        tier = d["verify_tier"]
        if not isinstance(tier, str) or tier not in ("none", "build", "test", "full"):
            return u.inv(tid, "bad_verify_tier")
        rb = d["rel_bankrupt"]
        if not isinstance(rb, bool):
            return u.inv(tid, "bad_rel_bankrupt")
        rs = d["rel_support"]
        if not isinstance(rs, bool):
            return u.inv(tid, "bad_rel_support")
        lic = d["post_license"]
        if not isinstance(lic, str) or lic not in ("none", "perpetual", "source", "limited"):
            return u.inv(tid, "bad_post_license")
        sec = u.str_id(d["section"], 16)
        if sec is None:
            return u.inv(tid, "bad_section")
        return {"task_id": tid, "status": "valid", "escrow_agent": agent, "deposit_days": days, "verify_tier": tier, "rel_bankrupt": rb, "rel_support": rs, "post_license": lic, "section": sec}

    def render_co(tid, d, u):
        import datetime
        req = ("base_value_cents", "base_date", "change_orders")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        base = u.int_in(d["base_value_cents"], 0, 1000000000000)
        if base is None:
            return u.inv(tid, "bad_base_value")
        bd = u.parse_date(d["base_date"])
        if bd is None:
            return u.inv(tid, "bad_base_date")
        orders = d["change_orders"]
        if not isinstance(orders, list) or len(orders) > 50:
            return u.inv(tid, "bad_change_orders")
        delta_sum = 0
        delay_sum = 0
        for item in orders:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_order")
            for k in item:
                if k not in ("id", "delta_cents", "delay_days"):
                    return u.inv(tid, "bad_order")
            if "id" not in item or "delta_cents" not in item or "delay_days" not in item:
                return u.inv(tid, "bad_order")
            if u.str_id(item["id"], 40) is None:
                return u.inv(tid, "bad_order_id")
            dc = u.int_in(item["delta_cents"], -1000000000000, 1000000000000)
            if dc is None:
                return u.inv(tid, "bad_order_delta")
            dd = u.int_in(item["delay_days"], 0, 3650)
            if dd is None:
                return u.inv(tid, "bad_order_delay")
            delta_sum += dc
            delay_sum += dd
        if delay_sum > 36500:
            return u.inv(tid, "delay_overflow")
        revised = base + delta_sum
        if revised < 0:
            return u.inv(tid, "negative_total")
        try:
            rd = bd + datetime.timedelta(days=delay_sum)
        except (OverflowError, ValueError):
            return u.inv(tid, "date_overflow")
        return {"task_id": tid, "status": "valid", "base_value_cents": base, "base_date": bd.isoformat(), "total_delta_cents": delta_sum, "revised_value_cents": revised, "total_delay_days": delay_sum, "revised_date": rd.isoformat(), "order_count": len(orders), "reconciled": True}

    def render_deliv(tid, d, u):
        req = ("deliverables", "accept_days", "deemed", "fee_mode", "total_cents", "section")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        items = d["deliverables"]
        if not isinstance(items, list) or len(items) < 1 or len(items) > 50:
            return u.inv(tid, "bad_deliverables")
        ids = []
        total = 0
        for item in items:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_deliverable")
            for k in item:
                if k not in ("id", "cents"):
                    return u.inv(tid, "bad_deliverable")
            if "id" not in item or "cents" not in item:
                return u.inv(tid, "bad_deliverable")
            did = u.str_id(item["id"], 40)
            if did is None:
                return u.inv(tid, "bad_deliverable_id")
            if did in ids:
                return u.inv(tid, "duplicate_deliverable")
            c = u.int_in(item["cents"], 0, 1000000000000)
            if c is None:
                return u.inv(tid, "bad_deliverable_cents")
            ids.append(did)
            total += c
        accept = u.int_in(d["accept_days"], 1, 180)
        if accept is None:
            return u.inv(tid, "bad_accept_days")
        deemed = d["deemed"]
        if not isinstance(deemed, bool):
            return u.inv(tid, "bad_deemed")
        fm = d["fee_mode"]
        if not isinstance(fm, str) or fm not in ("tm", "fixed"):
            return u.inv(tid, "bad_fee_mode")
        total_fee = u.int_in(d["total_cents"], 0, 1000000000000)
        if total_fee is None:
            return u.inv(tid, "bad_total")
        sec = u.str_id(d["section"], 16)
        if sec is None:
            return u.inv(tid, "bad_section")
        if total != total_fee:
            return u.inv(tid, "milestone_mismatch")
        return {"task_id": tid, "status": "valid", "deliverable_ids": ids, "milestone_total_cents": total, "total_cents": total_fee, "reconciled": True, "accept_days": accept, "deemed": deemed, "fee_mode": fm, "section": sec}

    def render_breach(tid, d, u):
        import datetime
        req = ("breach_date", "residents", "data_types")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        bdt = u.parse_date(d["breach_date"])
        if bdt is None:
            return u.inv(tid, "bad_breach_date")
        residents = d["residents"]
        if not isinstance(residents, list) or len(residents) < 1 or len(residents) > 50:
            return u.inv(tid, "bad_residents")
        seen = []
        pairs = []
        for item in residents:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_resident")
            for k in item:
                if k not in ("state", "count"):
                    return u.inv(tid, "bad_resident")
            if "state" not in item or "count" not in item:
                return u.inv(tid, "bad_resident")
            st = u.str_id(item["state"], 8)
            if st is None or len(st) != 2 or not ("A" <= st[0] <= "Z" and "A" <= st[1] <= "Z"):
                return u.inv(tid, "bad_state")
            if st in seen:
                return u.inv(tid, "duplicate_state")
            cnt = u.int_in(item["count"], 0, 1000000000)
            if cnt is None:
                return u.inv(tid, "bad_count")
            seen.append(st)
            pairs.append((st, cnt))
        dts = d["data_types"]
        if not isinstance(dts, list) or len(dts) < 1 or len(dts) > 8:
            return u.inv(tid, "bad_data_types")
        allowed_dt = ("ssn", "financial", "medical", "biometric", "credentials")
        dt_out = []
        for x in dts:
            if not isinstance(x, str) or x not in allowed_dt:
                return u.inv(tid, "bad_data_type")
            dt_out.append(x)
        dt_out = sorted(set(dt_out))
        table = {"CA": (500, 30, True), "TX": (250, 45, True), "NY": (500, 30, False), "FL": (500, 30, False), "WA": (500, 30, False)}
        notes = []
        cm = []
        for st, cnt in pairs:
            th, nd, cmf = table.get(st, (1000, 60, False))
            if cnt > th:
                try:
                    dl = bdt + datetime.timedelta(days=nd)
                except (OverflowError, ValueError):
                    return u.inv(tid, "date_overflow")
                notes.append({"state": st, "count": cnt, "threshold": th, "notice_days": nd, "deadline": dl.isoformat(), "credit_monitoring": cmf})
                if cmf:
                    cm.append(st)
        notes.sort(key=lambda r: (r["deadline"], r["state"]))
        cm = sorted(set(cm))
        return {"task_id": tid, "status": "valid", "breach_date": bdt.isoformat(), "data_types": dt_out, "notifications": notes, "credit_monitoring_states": cm}

    def render_stepin(tid, d, u):
        req = ("sla_trigger", "insolvency_trigger", "advance_hours", "handover_required", "cost_offset", "section")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        sla = d["sla_trigger"]
        if not isinstance(sla, bool):
            return u.inv(tid, "bad_sla_trigger")
        ins = d["insolvency_trigger"]
        if not isinstance(ins, bool):
            return u.inv(tid, "bad_insolvency_trigger")
        hours = u.int_in(d["advance_hours"], 0, 720)
        if hours is None:
            return u.inv(tid, "bad_advance_hours")
        hand = d["handover_required"]
        if not isinstance(hand, bool):
            return u.inv(tid, "bad_handover_required")
        co = d["cost_offset"]
        if not isinstance(co, str) or co not in ("none", "actual", "capped", "pro_rata"):
            return u.inv(tid, "bad_cost_offset")
        sec = u.str_id(d["section"], 16)
        if sec is None:
            return u.inv(tid, "bad_section")
        return {"task_id": tid, "status": "valid", "sla_trigger": sla, "insolvency_trigger": ins, "advance_hours": hours, "handover_required": hand, "cost_offset": co, "section": sec, "step_in_available": bool(sla or ins)}

    RENDER_FNS = {
        "leg-source-escrow-triggers": render_escrow,
        "leg-sow-change-order-tieout": render_co,
        "leg-sow-deliverable-tieout": render_deliv,
        "leg-state-breach-matrix-calc": render_breach,
        "leg-step-in-rights-checklist": render_stepin,
    }
    return RENDER_FNS


def _init_b1():
    def fn_r_supply(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("clause_text",) if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        t = d.get("clause_text")
        if not isinstance(t, str) or not t.strip():
            return u.inv(tid, "bad_clause_text")
        low = t.lower()
        fl = ("forced labor" in low or "forced labour" in low or "modern slavery" in low) and ("warrant" in low or "represent" in low or "prohibit" in low or "shall not" in low or "must not" in low)
        fd = ("supplier" in low) and ("flow down" in low or "flow-down" in low or "flowdown" in low or ("flow" in low and "down" in low)) and ("tier" in low)
        au = ("audit" in low) and ("inspect" in low or "inspection" in low) and ("right" in low or "access" in low or "records" in low or "books" in low)
        ce = ("annual" in low or "annually" in low or "yearly" in low) and ("certif" in low)
        fl = bool(fl); fd = bool(fd); au = bool(au); ce = bool(ce)
        return {"task_id": tid, "status": "valid", "forced_labor_warranty": fl, "tier1_flow_down": fd, "audit_inspection_right": au, "annual_certification": ce, "compliant": fl and fd and au and ce}

    def fn_r_support(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("p1r", "p1w", "p2r", "p2w", "p3r", "p3w", "p4r", "p4w", "tz", "eol_m")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        vals = []
        for k in ("p1r", "p1w", "p2r", "p2w", "p3r", "p3w", "p4r", "p4w"):
            n = u.int_in(d.get(k), 1, 1000000000)
            if n is None:
                return u.inv(tid, "bad_sla")
            vals.append(n)
        tz = d.get("tz")
        if not isinstance(tz, str) or tz not in ("UTC", "America/New_York", "Europe/London", "Asia/Tokyo"):
            return u.inv(tid, "bad_tz")
        eol = u.int_in(d.get("eol_m"), 1, 120)
        if eol is None:
            return u.inv(tid, "bad_eol")
        p1r, p1w, p2r, p2w, p3r, p3w, p4r, p4w = vals
        if not (p1r <= p2r <= p3r <= p4r and p1w <= p2w <= p3w <= p4w and p1r <= p1w and p2r <= p2w and p3r <= p3w and p4r <= p4w):
            return u.inv(tid, "non_monotonic_sla")
        return {"task_id": tid, "status": "valid", "p1r": p1r, "p1w": p1w, "p2r": p2r, "p2w": p2w, "p3r": p3r, "p3w": p3w, "p4r": p4r, "p4w": p4w, "tz": tz, "eol_m": eol, "monotonic": True}

    def fn_r_survival(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sections", "survival_text", "conf_sec", "ind_sec", "liab_sec")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        secs = d.get("sections")
        if not isinstance(secs, list):
            return u.inv(tid, "bad_section_ref")
        sec_vals = []
        for x in secs:
            n = u.int_in(x, 1, 9999)
            if n is None:
                return u.inv(tid, "bad_section_ref")
            sec_vals.append(n)
        if not sec_vals:
            return u.inv(tid, "bad_section_ref")
        txt = d.get("survival_text")
        if not isinstance(txt, str) or not txt.strip():
            return u.inv(tid, "bad_survival_text")
        conf = u.int_in(d.get("conf_sec"), 1, 9999)
        ind = u.int_in(d.get("ind_sec"), 1, 9999)
        liab = u.int_in(d.get("liab_sec"), 1, 9999)
        if conf is None or ind is None or liab is None:
            return u.inv(tid, "bad_required_ref")
        raw = []
        num = 0
        in_num = False
        for ch in txt:
            if "0" <= ch <= "9":
                num = num * 10 + (ord(ch) - 48)
                in_num = True
            elif in_num:
                raw.append(num)
                num = 0
                in_num = False
        if in_num:
            raw.append(num)
        if not raw:
            return u.inv(tid, "no_sections_listed")
        listed = []
        for n in raw:
            if n not in listed:
                listed.append(n)
        listed.sort()
        unknown = []
        for n in listed:
            if n not in sec_vals:
                unknown.append(n)
        c_ok = (conf in listed) and (conf in sec_vals)
        i_ok = (ind in listed) and (ind in sec_vals)
        l_ok = (liab in listed) and (liab in sec_vals)
        miss_req = []
        if not c_ok:
            miss_req.append(conf)
        if not i_ok:
            miss_req.append(ind)
        if not l_ok:
            miss_req.append(liab)
        all_exist = len(unknown) == 0
        return {"task_id": tid, "status": "valid", "listed_sections": listed, "unknown_sections": unknown, "all_sections_exist": all_exist, "confidentiality_survives": c_ok, "indemnity_survives": i_ok, "liability_survives": l_ok, "missing_required_refs": miss_req, "audit_ok": bool(all_exist and not miss_req)}

    def fn_r_trueup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("min_floor_cents",) if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        floor = u.int_in(d.get("min_floor_cents"), 0, 1000000000000000)
        if floor is None:
            return u.inv(tid, "bad_floor")
        total = 0
        months = 0
        raw = d.get("usage_csv") if "usage_csv" in d else None
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("month", "cents"), max_rows=12)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) < 2:
                    return u.inv(tid, "bad_csv")
                m = u.csv_int(row[0], 1, 12)
                c = u.csv_int(row[1], 0, 1000000000000)
                if m is None or c is None:
                    return u.inv(tid, "bad_csv")
                total += c
                months += 1
        else:
            arr = d.get("usage_cents")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 12:
                return u.inv(tid, "bad_usage")
            for x in arr:
                c = u.int_in(x, 0, 1000000000000)
                if c is None:
                    return u.inv(tid, "bad_usage")
                total += c
                months += 1
        shortfall = floor - total if floor > total else 0
        return {"task_id": tid, "status": "valid", "total_usage_cents": total, "floor_cents": floor, "shortfall_cents": shortfall, "invoice_cents": shortfall, "met_floor": shortfall == 0, "months_counted": months}

    def fn_r_talent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("release_id",) if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("release_id"), 80) is None:
            return u.inv(tid, "bad_release_id")
        rows_data = []
        raw = d.get("talent_csv") if "talent_csv" in d else None
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("name", "age", "terr", "perp", "exp", "ai", "guard"), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) < 7:
                    return u.inv(tid, "bad_row")
                name = row[0]; terr = row[2]; exp = row[4]
                if not isinstance(name, str) or not name.strip() or not isinstance(terr, str) or not isinstance(exp, str):
                    return u.inv(tid, "bad_row")
                age = u.csv_int(row[1], 0, 120)
                perp = u.csv_bool(row[3])
                ai = u.csv_bool(row[5])
                guard = u.csv_bool(row[6])
                if age is None or perp is None or ai is None or guard is None:
                    return u.inv(tid, "bad_row")
                rows_data.append((age, terr, perp, exp, ai, guard))
        else:
            arr = d.get("talent_rows")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_talent")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_talent")
                name = item.get("name"); terr = item.get("terr"); exp = item.get("exp")
                if not isinstance(name, str) or not name.strip() or not isinstance(terr, str) or not isinstance(exp, str):
                    return u.inv(tid, "bad_talent")
                age = u.int_in(item.get("age"), 0, 120)
                perp = item.get("perp"); ai = item.get("ai"); guard = item.get("guard")
                if age is None or not isinstance(perp, bool) or not isinstance(ai, bool) or not isinstance(guard, bool):
                    return u.inv(tid, "bad_talent")
                rows_data.append((age, terr, perp, exp, ai, guard))
        total = 0; cleared = 0
        terr_all = True; minor_all = True; ai_all = True; term_all = True
        for age, terr, perp, exp, ai, guard in rows_data:
            total += 1
            terr_ok = terr in ("US", "EU", "UK", "WORLD")
            term_ok = perp or (u.parse_date(exp) is not None)
            ai_ok = ai is True
            guard_ok = (age >= 18) or (guard is True)
            if not terr_ok:
                terr_all = False
            if not guard_ok:
                minor_all = False
            if not ai_ok:
                ai_all = False
            if not term_ok:
                term_all = False
            if terr_ok and term_ok and ai_ok and guard_ok:
                cleared += 1
        blocked = total - cleared
        return {"task_id": tid, "status": "valid", "total": total, "cleared": cleared, "blocked": blocked, "rights_status": ("clear" if blocked == 0 else "blocked"), "all_territories_valid": terr_all, "all_minor_guardian": minor_all, "all_ai_consent": ai_all, "all_term_valid": term_all}

    RENDER_FNS = {
        "leg-supply-modern-slavery-check": fn_r_supply,
        "leg-support-tier-eol-extract": fn_r_support,
        "leg-survival-clause-audit": fn_r_survival,
        "leg-take-or-pay-trueup": fn_r_trueup,
        "leg-talent-release-rights-qa": fn_r_talent,
    }
    return RENDER_FNS


def _init_b2():
    def fn_transition_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        allowed = {"retention_days", "export_formats", "cooperation_hours_cap", "tm_rate_lock_cents"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_field")
        req = ("retention_days", "export_formats", "cooperation_hours_cap", "tm_rate_lock_cents")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, sorted(missing))
        ret = u.int_in(d["retention_days"], 30, 3650)
        cap = u.int_in(d["cooperation_hours_cap"], 1, 10000)
        rate = u.int_in(d["tm_rate_lock_cents"], 0, 10000000)
        if ret is None or cap is None or rate is None:
            return u.inv(tid, "invalid_field")
        formats = d["export_formats"]
        if not isinstance(formats, list) or not formats or len(formats) > 8:
            return u.inv(tid, "invalid_field")
        valid_formats = {"csv", "json", "pdf"}
        fs = []
        for item in formats:
            if not isinstance(item, str) or item not in valid_formats:
                return u.inv(tid, "invalid_field")
            fs.append(item)
        return {
            "task_id": tid,
            "status": "valid",
            "retention_days": ret,
            "export_formats": sorted(set(fs)),
            "cooperation_hours_cap": cap,
            "tm_rate_lock_cents": rate,
            "transition_rate_locked": True,
        }

    def fn_trial_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        allowed = {"case_id", "exhibits", "exhibits_csv"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_field")
        if "exhibits" in d and "exhibits_csv" in d:
            return u.inv(tid, "invalid_field")
        missing = []
        if "case_id" not in d:
            missing.append("case_id")
        if "exhibits" not in d and "exhibits_csv" not in d:
            missing.append("exhibits")
        if missing:
            return u.need(tid, sorted(missing))
        raw_case = d["case_id"]
        case_id = u.str_id(raw_case, 80) if isinstance(raw_case, str) else None
        if case_id is None:
            return u.inv(tid, "invalid_field")
        records = []
        statuses = ("offered", "admitted", "withdrawn", "objection_sustained")
        if "exhibits" in d:
            raw = d["exhibits"]
            if not isinstance(raw, list) or not raw or len(raw) > 50:
                return u.inv(tid, "invalid_field")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_field")
                rid = item.get("id")
                st = item.get("status")
                eid = u.str_id(rid, 40) if isinstance(rid, str) else None
                if eid is None or not isinstance(st, str) or st not in statuses:
                    return u.inv(tid, "invalid_field")
                records.append((eid, st))
        else:
            raw = d["exhibits_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_field")
            rows = u.parse_csv(
                raw, ("id", "offered", "admitted", "withdrawn", "objection_sustained"), max_rows=50
            )
            if rows is None or not rows or len(rows) > 50:
                return u.inv(tid, "invalid_field")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "invalid_field")
                eid = u.str_id(row[0], 40) if isinstance(row[0], str) else None
                if eid is None:
                    return u.inv(tid, "invalid_field")
                flags = []
                for idx in range(1, 5):
                    b = u.csv_bool(row[idx]) if isinstance(row[idx], str) else None
                    if b is None:
                        return u.inv(tid, "invalid_field")
                    flags.append(b)
                if sum(1 for b in flags if b) != 1:
                    return u.inv(tid, "invalid_field")
                records.append((eid, statuses[flags.index(True)]))
        seen = set()
        for eid, st in records:
            if eid in seen:
                return u.inv(tid, "invalid_field")
            seen.add(eid)
        recs = [{"id": eid, "status": st} for eid, st in sorted(records, key=lambda x: x[0])]
        counts = {"admitted": 0, "objection_sustained": 0, "offered": 0, "withdrawn": 0}
        for rec in recs:
            counts[rec["status"]] += 1
        return {
            "task_id": tid,
            "status": "valid",
            "case_id": case_id,
            "exhibit_count": len(recs),
            "exhibits": recs,
            "counts": counts,
            "reconciled": True,
        }

    def fn_ucc1_r(tid, d, u):
        import datetime as _dt
        import calendar as _cal
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        allowed = {"charter_name", "filings", "filings_csv"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_field")
        if "filings" in d and "filings_csv" in d:
            return u.inv(tid, "invalid_field")
        missing = []
        if "charter_name" not in d:
            missing.append("charter_name")
        if "filings" not in d and "filings_csv" not in d:
            missing.append("filings")
        if missing:
            return u.need(tid, sorted(missing))
        raw_charter = d["charter_name"]
        if not isinstance(raw_charter, str) or u.str_id(raw_charter, 120) is None:
            return u.inv(tid, "invalid_field")
        charter = raw_charter
        raw_records = []
        if "filings" in d:
            raw = d["filings"]
            if not isinstance(raw, list) or not raw or len(raw) > 50:
                return u.inv(tid, "invalid_field")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_field")
                nm = item.get("debtor_name")
                fd = item.get("filing_date")
                if not isinstance(nm, str) or u.str_id(nm, 120) is None:
                    return u.inv(tid, "invalid_field")
                if not isinstance(fd, str):
                    return u.inv(tid, "invalid_field")
                dt = u.parse_date(fd)
                if dt is None:
                    return u.inv(tid, "invalid_field")
                raw_records.append((nm, dt))
        else:
            raw = d["filings_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_field")
            rows = u.parse_csv(raw, ("debtor_name", "year", "month", "day"), max_rows=50)
            if rows is None or not rows or len(rows) > 50:
                return u.inv(tid, "invalid_field")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "invalid_field")
                nm = row[0]
                if not isinstance(nm, str) or u.str_id(nm, 120) is None:
                    return u.inv(tid, "invalid_field")
                yy = u.csv_int(row[1], 1900, 2199)
                mm = u.csv_int(row[2], 1, 12)
                dd = u.csv_int(row[3], 1, 31)
                if yy is None or mm is None or dd is None:
                    return u.inv(tid, "invalid_field")
                try:
                    dt = _dt.date(yy, mm, dd)
                except ValueError:
                    return u.inv(tid, "invalid_field")
                raw_records.append((nm, dt))
        out = []
        for nm, fdate in raw_records:
            if nm != charter:
                return u.inv(tid, "invalid_field")
            ly = fdate.year + 5
            try:
                lapse = _dt.date(ly, fdate.month, fdate.day)
            except ValueError:
                lapse = _dt.date(ly, fdate.month, 28)
            m = lapse.month - 6
            y = lapse.year
            if m <= 0:
                m += 12
                y -= 1
            last = _cal.monthrange(y, m)[1]
            day = lapse.day if lapse.day <= last else last
            start = _dt.date(y, m, day)
            out.append({
                "debtor_name": nm,
                "filing_date": fdate.isoformat(),
                "lapse_date": lapse.isoformat(),
                "continuation_window_start": start.isoformat(),
                "continuation_window_end": lapse.isoformat(),
            })
        out.sort(key=lambda r: (r["filing_date"], r["debtor_name"]))
        return {
            "task_id": tid,
            "status": "valid",
            "charter_name": charter,
            "name_parity": True,
            "filing_count": len(out),
            "filings": out,
        }

    def fn_udrp_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        allowed = {"domain_name", "domain_created", "marks", "marks_csv", "evidence_dates"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_field")
        if "marks" in d and "marks_csv" in d:
            return u.inv(tid, "invalid_field")
        missing = []
        for f in ("domain_name", "domain_created", "evidence_dates"):
            if f not in d:
                missing.append(f)
        if "marks" not in d and "marks_csv" not in d:
            missing.append("marks")
        if missing:
            return u.need(tid, sorted(missing))
        raw_dom = d["domain_name"]
        raw_cr = d["domain_created"]
        domain = u.str_id(raw_dom, 253) if isinstance(raw_dom, str) else None
        created = u.parse_date(raw_cr) if isinstance(raw_cr, str) else None
        if domain is None or created is None:
            return u.inv(tid, "invalid_field")
        raw_marks = []
        if "marks" in d:
            raw = d["marks"]
            if not isinstance(raw, list) or not raw or len(raw) > 50:
                return u.inv(tid, "invalid_field")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_field")
                rm = item.get("mark_name")
                rd = item.get("registered_date")
                mn = u.str_id(rm, 120) if isinstance(rm, str) else None
                md = u.parse_date(rd) if isinstance(rd, str) else None
                if mn is None or md is None:
                    return u.inv(tid, "invalid_field")
                raw_marks.append((mn, md))
        else:
            raw = d["marks_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_field")
            rows = u.parse_csv(raw, ("mark_name", "registered_date"), max_rows=50)
            if rows is None or not rows or len(rows) > 50:
                return u.inv(tid, "invalid_field")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "invalid_field")
                rm = row[0]
                rd = row[1]
                mn = u.str_id(rm, 120) if isinstance(rm, str) else None
                md = u.parse_date(rd) if isinstance(rd, str) else None
                if mn is None or md is None:
                    return u.inv(tid, "invalid_field")
                raw_marks.append((mn, md))
        ev_raw = d["evidence_dates"]
        if not isinstance(ev_raw, list) or not ev_raw or len(ev_raw) > 50:
            return u.inv(tid, "invalid_field")
        ev = []
        for v in ev_raw:
            if not isinstance(v, str):
                return u.inv(tid, "invalid_field")
            dv = u.parse_date(v)
            if dv is None:
                return u.inv(tid, "invalid_field")
            ev.append(dv)
        if ev != sorted(ev):
            return u.inv(tid, "invalid_field")
        host = domain.strip(".").lower()
        parts = host.split(".")
        label = parts[-2] if len(parts) >= 2 else parts[0]
        label_norm = "".join(
            ch for ch in label.lower() if ("a" <= ch <= "z") or ("0" <= ch <= "9")
        )
        marks_out = []
        matched = None
        for mn, md in sorted(raw_marks, key=lambda x: (x[1], x[0])):
            if not (md < created):
                return u.inv(tid, "invalid_field")
            mn_norm = "".join(
                ch for ch in mn.lower() if ("a" <= ch <= "z") or ("0" <= ch <= "9")
            )
            if mn_norm == label_norm and matched is None:
                matched = mn
            marks_out.append({"mark_name": mn, "registered_date": md.isoformat()})
        if matched is None:
            return u.inv(tid, "invalid_field")
        return {
            "task_id": tid,
            "status": "valid",
            "domain_name": domain,
            "domain_created": created.isoformat(),
            "mark_count": len(marks_out),
            "marks": marks_out,
            "mark_priority": True,
            "confusing_match": True,
            "matched_mark": matched,
            "evidence_dates": [dv.isoformat() for dv in ev],
            "evidence_complete": True,
        }

    def fn_uk_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        allowed = {
            "eu_scc_date", "addendum_scc_date", "exporter", "importer",
            "table1_exporter", "table1_importer", "scc_module", "ico_ref"
        }
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_field")
        req = (
            "eu_scc_date", "addendum_scc_date", "exporter", "importer",
            "table1_exporter", "table1_importer", "scc_module", "ico_ref"
        )
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, sorted(missing))
        raw_eu = d["eu_scc_date"]
        raw_ad = d["addendum_scc_date"]
        eu = u.parse_date(raw_eu) if isinstance(raw_eu, str) else None
        ad = u.parse_date(raw_ad) if isinstance(raw_ad, str) else None
        rexp = d["exporter"]
        rimp = d["importer"]
        rt1e = d["table1_exporter"]
        rt1i = d["table1_importer"]
        rico = d["ico_ref"]
        exp = u.str_id(rexp, 120) if isinstance(rexp, str) else None
        imp = u.str_id(rimp, 120) if isinstance(rimp, str) else None
        t1e = u.str_id(rt1e, 120) if isinstance(rt1e, str) else None
        t1i = u.str_id(rt1i, 120) if isinstance(rt1i, str) else None
        ico = u.str_id(rico, 40) if isinstance(rico, str) else None
        mod = d["scc_module"]
        if (eu is None or ad is None or exp is None or imp is None
                or t1e is None or t1i is None or ico is None):
            return u.inv(tid, "invalid_field")
        if not isinstance(mod, str) or mod not in {"module1", "module2", "module3", "module4"}:
            return u.inv(tid, "invalid_field")
        if eu != ad or exp != t1e or imp != t1i or ico != "ICO":
            return u.inv(tid, "invalid_field")
        return {
            "task_id": tid,
            "status": "valid",
            "tables_complete": True,
            "eu_scc_date": eu.isoformat(),
            "addendum_scc_date": ad.isoformat(),
            "table1": {"exporter": t1e, "importer": t1i, "date_match": True, "parties_match": True},
            "table2": {"module": mod},
            "table3": {"ico_reference": ico},
            "table4": {"complete": True},
        }

    RENDER_FNS = {
        "leg-transition-assistance-terms": fn_transition_r,
        "leg-trial-exhibit-status-tie": fn_trial_r,
        "leg-ucc1-name-continuation-qa": fn_ucc1_r,
        "leg-udrp-badfaith-evidence": fn_udrp_r,
        "leg-uk-idta-addendum-parity": fn_uk_r,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_cashless(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if d.get("as_of") is None:
            missing.append("as_of")
        if d.get("notice_days") is None:
            missing.append("notice_days")
        has_csv = d.get("warrants_csv") is not None
        has_json = d.get("warrants") is not None
        if not has_csv and not has_json:
            missing.append("warrants")
        if missing:
            return u.need(tid, missing)
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_date")
        notice_days = u.int_in(d["notice_days"], 0, 3650)
        if notice_days is None:
            return u.inv(tid, "bad_int")
        rows = []
        if has_csv:
            raw = d["warrants_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("shares", "fmv", "strike", "expiry"))
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) > 50:
                return u.inv(tid, "bad_warrants")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_row")
                shares = u.csv_int(r[0], 0, 1000000000)
                fmv = u.csv_int(r[1], 1, 1000000000)
                strike = u.csv_int(r[2], 0, 1000000000)
                expiry = u.parse_date(r[3])
                if shares is None or fmv is None or strike is None or expiry is None:
                    return u.inv(tid, "bad_row")
                rows.append((shares, fmv, strike, expiry))
        else:
            src = d["warrants"]
            if not isinstance(src, list):
                return u.inv(tid, "bad_warrants")
            if len(src) == 0 or len(src) > 50:
                return u.inv(tid, "bad_warrants")
            for it in src:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                shares = u.int_in(it.get("shares"), 0, 1000000000)
                fmv = u.int_in(it.get("fmv"), 1, 1000000000)
                strike = u.int_in(it.get("strike"), 0, 1000000000)
                expiry = u.parse_date(it.get("expiry"))
                if shares is None or fmv is None or strike is None or expiry is None:
                    return u.inv(tid, "bad_row")
                rows.append((shares, fmv, strike, expiry))
        if len(rows) == 0:
            return u.inv(tid, "bad_warrants")
        total = 0
        expiring = 0
        expired = 0
        for shares, fmv, strike, expiry in rows:
            if strike >= fmv:
                return u.inv(tid, "bad_spread")
            total += u.div_he(shares * (fmv - strike), fmv)
            diff = (expiry - as_of).days
            if diff < 0:
                expired += 1
            elif diff <= notice_days:
                expiring += 1
        return {
            "task_id": tid,
            "status": "valid",
            "net_shares": total,
            "expiring_notices": expiring,
            "expired_warrants": expired,
            "row_count": len(rows),
        }

    def fn_render_warranty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("warranty_days", "remedy", "exclusive", "disclaimer")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        days = u.int_in(d["warranty_days"], 1, 3650)
        if days is None:
            return u.inv(tid, "bad_days")
        remedy = d["remedy"]
        if not isinstance(remedy, str) or remedy not in ("reperform", "refund", "reperform_or_refund"):
            return u.inv(tid, "bad_remedy")
        exclusive = d["exclusive"]
        if not isinstance(exclusive, bool):
            return u.inv(tid, "bad_bool")
        disclaimer = d["disclaimer"]
        if not isinstance(disclaimer, str) or len(disclaimer) == 0 or len(disclaimer) > 2000:
            return u.inv(tid, "bad_text")
        up = disclaimer.upper()
        tokens = []
        for tok in ("MERCHANTABILITY", "FITNESS", "DISCLAIM", "AS IS"):
            if tok in up:
                tokens.append(tok)
        ok = ("MERCHANTABILITY" in up) and ("FITNESS" in up) and ("DISCLAIM" in up)
        return {
            "task_id": tid,
            "status": "valid",
            "warranty_days": days,
            "remedy": remedy,
            "exclusive": exclusive,
            "disclaimer_ok": ok,
            "disclaimer_tokens": tokens,
            "compliant": bool(exclusive and ok),
        }

    def fn_render_whistle(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        has_csv = d.get("reports_csv") is not None
        has_json = d.get("reports") is not None
        if not has_csv and not has_json:
            return u.need(tid, ["reports"])
        rows = []
        if has_csv:
            raw = d["reports_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("report_id", "received", "anonymous", "channel"))
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) == 0:
                return u.inv(tid, "empty_reports")
            if len(parsed) > 50:
                return u.inv(tid, "too_many_reports")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_row")
                rid = u.str_id(r[0])
                received = u.parse_date(r[1])
                anon = u.csv_bool(r[2])
                channel = u.str_id(r[3])
                if rid is None or received is None or anon is None or channel is None:
                    return u.inv(tid, "bad_row")
                rows.append((rid, received, anon, channel))
        else:
            src = d["reports"]
            if not isinstance(src, list):
                return u.inv(tid, "bad_reports")
            if len(src) == 0:
                return u.inv(tid, "empty_reports")
            if len(src) > 50:
                return u.inv(tid, "too_many_reports")
            for it in src:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                rid = u.str_id(it.get("report_id"))
                received = u.parse_date(it.get("received"))
                anon = it.get("anonymous")
                channel = u.str_id(it.get("channel"))
                if not isinstance(anon, bool):
                    return u.inv(tid, "bad_row")
                if rid is None or received is None or channel is None:
                    return u.inv(tid, "bad_row")
                rows.append((rid, received, anon, channel))
        for rid, received, anon, channel in rows:
            if channel not in ("anonymous", "named", "confidential"):
                return u.inv(tid, "bad_row")
            if anon and channel != "anonymous":
                return u.inv(tid, "anonymity_separation")
            if (not anon) and channel == "anonymous":
                return u.inv(tid, "anonymity_separation")
        items = []
        for rid, received, anon, channel in rows:
            ack = received + datetime.timedelta(days=7)
            m = received.month + 3
            y = received.year + (m - 1) // 12
            mo = (m - 1) % 12 + 1
            dim = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mo - 1]
            if mo == 2 and (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)):
                dim = 29
            day = received.day if received.day <= dim else dim
            fb = datetime.date(y, mo, day)
            items.append({
                "report_id": rid,
                "ack_due": ack.isoformat(),
                "feedback_due": fb.isoformat(),
                "anonymous": anon,
            })
        return {"task_id": tid, "status": "valid", "count": len(items), "items": items}

    def fn_render_words(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("text") is None:
            return u.need(tid, ["text"])
        text = d["text"]
        if not isinstance(text, str) or len(text) == 0 or len(text) > 4000:
            return u.inv(tid, "bad_text")
        ones = {
            "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
            "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
            "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
        }
        tens = {
            "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
            "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
        }
        vocab = list(ones.keys()) + list(tens.keys()) + ["hundred", "thousand", "million", "billion", "and", "a"]
        vocab = sorted(vocab, key=len, reverse=True)
        alt = "|".join(vocab)
        pat = re.compile(
            r"\b((?:" + alt + r")(?:(?:\s+|-)(?:" + alt + r"))*)\s*\(\s*\$?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*\)",
            re.I,
        )
        mismatches = []
        checked = 0
        for m in pat.finditer(text):
            raw_words = m.group(1)
            num_raw = m.group(2)
            parts = [w for w in re.split(r"[\s-]+", raw_words.strip().lower()) if w]
            if not parts:
                continue
            if all(w == "and" for w in parts):
                continue
            total = 0
            cur = 0
            good = True
            for w in parts:
                if w == "and":
                    continue
                if w in ones:
                    cur += ones[w]
                elif w in tens:
                    cur += tens[w]
                elif w == "hundred":
                    cur = (cur if cur != 0 else 1) * 100
                elif w == "thousand":
                    total += (cur if cur != 0 else 1) * 1000
                    cur = 0
                elif w == "million":
                    total += (cur if cur != 0 else 1) * 1000000
                    cur = 0
                elif w == "billion":
                    total += (cur if cur != 0 else 1) * 1000000000
                    cur = 0
                elif w == "a":
                    cur += 1
                else:
                    good = False
                    break
            if not good:
                continue
            wval = total + cur
            ns = num_raw.replace(",", "").replace("$", "")
            if "." in ns or not ns.isdigit():
                continue
            nval = int(ns)
            checked += 1
            if wval != nval:
                mismatches.append({"words": raw_words.strip(), "words_value": wval, "numeral_value": nval})
        return {
            "task_id": tid,
            "status": "valid",
            "checked": checked,
            "mismatch_count": len(mismatches),
            "mismatches": mismatches,
        }

    def fn_render_ip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("clause", "license_scope") if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        clause = d["clause"]
        if not isinstance(clause, str) or len(clause) == 0 or len(clause) > 2000:
            return u.inv(tid, "bad_text")
        scope = d["license_scope"]
        if not isinstance(scope, str) or scope not in ("none", "internal", "worldwide", "sublicensable"):
            return u.inv(tid, "bad_scope")
        low = clause.lower()
        assign = "hereby assigns" in low
        wmfw = ("work made for hire" in low) or ("work-made-for-hire" in low) or ("work for hire" in low)
        bg = ("background" in low) and ("license" in low)
        waiver = ("moral rights" in low) and ("waiv" in low)
        quote = ""
        ix = low.find("hereby assigns")
        if ix >= 0:
            quote = clause[ix:ix + len("hereby assigns")]
        return {
            "task_id": tid,
            "status": "valid",
            "assignment_present": assign,
            "wmfw_fallback": wmfw,
            "background_license": bg,
            "moral_rights_waiver": waiver,
            "compliant": bool(assign and wmfw and bg and waiver),
            "license_scope": scope,
            "assignment_quote": quote,
        }

    RENDER_FNS = {
        "leg-warrant-cashless-net-calc": fn_render_cashless,
        "leg-warranty-period-audit": fn_render_warranty,
        "leg-whistleblower-eu-sla-audit": fn_render_whistle,
        "leg-words-vs-numerals-audit": fn_render_words,
        "leg-work-for-hire-ip-check": fn_render_ip,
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
