#!/usr/bin/env python3
"""Clean-room independent verifier for leg-source-escrow-triggers."""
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
    def check_escrow(tid, d, u):
        keys = ("escrow_agent", "deposit_days", "verify_tier", "rel_bankrupt", "rel_support", "post_license", "section")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        if any(k not in keys for k in d):
            return u.inv(tid, "unknown_field")
        a = u.str_id(d["escrow_agent"], 40)
        if a is None:
            return u.inv(tid, "bad_agent")
        dd = u.int_in(d["deposit_days"], 1, 365)
        if dd is None:
            return u.inv(tid, "bad_deposit_days")
        vt = d["verify_tier"]
        if not isinstance(vt, str) or vt not in ("none", "build", "test", "full"):
            return u.inv(tid, "bad_verify_tier")
        b1 = d["rel_bankrupt"]
        if not isinstance(b1, bool):
            return u.inv(tid, "bad_rel_bankrupt")
        b2 = d["rel_support"]
        if not isinstance(b2, bool):
            return u.inv(tid, "bad_rel_support")
        pl = d["post_license"]
        if not isinstance(pl, str) or pl not in ("none", "perpetual", "source", "limited"):
            return u.inv(tid, "bad_post_license")
        sc = u.str_id(d["section"], 16)
        if sc is None:
            return u.inv(tid, "bad_section")
        return {"task_id": tid, "status": "valid", "escrow_agent": a, "deposit_days": dd, "verify_tier": vt, "rel_bankrupt": b1, "rel_support": b2, "post_license": pl, "section": sc}

    def check_co(tid, d, u):
        import datetime
        keys = ("base_value_cents", "base_date", "change_orders")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        if any(k not in keys for k in d):
            return u.inv(tid, "unknown_field")
        bv = u.int_in(d["base_value_cents"], 0, 1000000000000)
        if bv is None:
            return u.inv(tid, "bad_base_value")
        bd = u.parse_date(d["base_date"])
        if bd is None:
            return u.inv(tid, "bad_base_date")
        co = d["change_orders"]
        if not isinstance(co, list) or len(co) > 50:
            return u.inv(tid, "bad_change_orders")
        ds = 0
        dly = 0
        for row in co:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_order")
            if any(k not in ("id", "delta_cents", "delay_days") for k in row):
                return u.inv(tid, "bad_order")
            if any(k not in row for k in ("id", "delta_cents", "delay_days")):
                return u.inv(tid, "bad_order")
            if u.str_id(row["id"], 40) is None:
                return u.inv(tid, "bad_order_id")
            x = u.int_in(row["delta_cents"], -1000000000000, 1000000000000)
            if x is None:
                return u.inv(tid, "bad_order_delta")
            y = u.int_in(row["delay_days"], 0, 3650)
            if y is None:
                return u.inv(tid, "bad_order_delay")
            ds += x
            dly += y
        if dly > 36500:
            return u.inv(tid, "delay_overflow")
        rv = bv + ds
        if rv < 0:
            return u.inv(tid, "negative_total")
        try:
            rd = bd + datetime.timedelta(days=dly)
        except (OverflowError, ValueError):
            return u.inv(tid, "date_overflow")
        return {"task_id": tid, "status": "valid", "base_value_cents": bv, "base_date": bd.isoformat(), "total_delta_cents": ds, "revised_value_cents": rv, "total_delay_days": dly, "revised_date": rd.isoformat(), "order_count": len(co), "reconciled": True}

    def check_deliv(tid, d, u):
        keys = ("deliverables", "accept_days", "deemed", "fee_mode", "total_cents", "section")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        if any(k not in keys for k in d):
            return u.inv(tid, "unknown_field")
        rows = d["deliverables"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_deliverables")
        ids = []
        total = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_deliverable")
            if any(k not in ("id", "cents") for k in row):
                return u.inv(tid, "bad_deliverable")
            if any(k not in row for k in ("id", "cents")):
                return u.inv(tid, "bad_deliverable")
            did = u.str_id(row["id"], 40)
            if did is None:
                return u.inv(tid, "bad_deliverable_id")
            if did in ids:
                return u.inv(tid, "duplicate_deliverable")
            c = u.int_in(row["cents"], 0, 1000000000000)
            if c is None:
                return u.inv(tid, "bad_deliverable_cents")
            ids.append(did)
            total += c
        ad = u.int_in(d["accept_days"], 1, 180)
        if ad is None:
            return u.inv(tid, "bad_accept_days")
        dm = d["deemed"]
        if not isinstance(dm, bool):
            return u.inv(tid, "bad_deemed")
        fm = d["fee_mode"]
        if not isinstance(fm, str) or fm not in ("tm", "fixed"):
            return u.inv(tid, "bad_fee_mode")
        tf = u.int_in(d["total_cents"], 0, 1000000000000)
        if tf is None:
            return u.inv(tid, "bad_total")
        sc = u.str_id(d["section"], 16)
        if sc is None:
            return u.inv(tid, "bad_section")
        if total != tf:
            return u.inv(tid, "milestone_mismatch")
        return {"task_id": tid, "status": "valid", "deliverable_ids": ids, "milestone_total_cents": total, "total_cents": tf, "reconciled": True, "accept_days": ad, "deemed": dm, "fee_mode": fm, "section": sc}

    def check_breach(tid, d, u):
        import datetime
        keys = ("breach_date", "residents", "data_types")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        if any(k not in keys for k in d):
            return u.inv(tid, "unknown_field")
        bdt = u.parse_date(d["breach_date"])
        if bdt is None:
            return u.inv(tid, "bad_breach_date")
        rows = d["residents"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_residents")
        seen = []
        pairs = []
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_resident")
            if any(k not in ("state", "count") for k in row):
                return u.inv(tid, "bad_resident")
            if any(k not in row for k in ("state", "count")):
                return u.inv(tid, "bad_resident")
            st = u.str_id(row["state"], 8)
            if st is None or len(st) != 2 or not ("A" <= st[0] <= "Z" and "A" <= st[1] <= "Z"):
                return u.inv(tid, "bad_state")
            if st in seen:
                return u.inv(tid, "duplicate_state")
            cnt = u.int_in(row["count"], 0, 1000000000)
            if cnt is None:
                return u.inv(tid, "bad_count")
            seen.append(st)
            pairs.append((st, cnt))
        dts = d["data_types"]
        if not isinstance(dts, list) or len(dts) < 1 or len(dts) > 8:
            return u.inv(tid, "bad_data_types")
        allowed = ("ssn", "financial", "medical", "biometric", "credentials")
        out_dt = []
        for x in dts:
            if not isinstance(x, str) or x not in allowed:
                return u.inv(tid, "bad_data_type")
            out_dt.append(x)
        out_dt = sorted(set(out_dt))
        rules = {"CA": (500, 30, True), "TX": (250, 45, True), "NY": (500, 30, False), "FL": (500, 30, False), "WA": (500, 30, False)}
        notes = []
        cm = []
        for st, cnt in pairs:
            th, nd, cmf = rules.get(st, (1000, 60, False))
            if cnt > th:
                try:
                    dl = bdt + datetime.timedelta(days=nd)
                except (OverflowError, ValueError):
                    return u.inv(tid, "date_overflow")
                notes.append({"state": st, "count": cnt, "threshold": th, "notice_days": nd, "deadline": dl.isoformat(), "credit_monitoring": cmf})
                if cmf:
                    cm.append(st)
        notes.sort(key=lambda r: (r["deadline"], r["state"]))
        return {"task_id": tid, "status": "valid", "breach_date": bdt.isoformat(), "data_types": out_dt, "notifications": notes, "credit_monitoring_states": sorted(set(cm))}

    def check_stepin(tid, d, u):
        keys = ("sla_trigger", "insolvency_trigger", "advance_hours", "handover_required", "cost_offset", "section")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in keys if k not in d]
        if need:
            return u.need(tid, need)
        if any(k not in keys for k in d):
            return u.inv(tid, "unknown_field")
        b1 = d["sla_trigger"]
        if not isinstance(b1, bool):
            return u.inv(tid, "bad_sla_trigger")
        b2 = d["insolvency_trigger"]
        if not isinstance(b2, bool):
            return u.inv(tid, "bad_insolvency_trigger")
        hr = u.int_in(d["advance_hours"], 0, 720)
        if hr is None:
            return u.inv(tid, "bad_advance_hours")
        hd = d["handover_required"]
        if not isinstance(hd, bool):
            return u.inv(tid, "bad_handover_required")
        co = d["cost_offset"]
        if not isinstance(co, str) or co not in ("none", "actual", "capped", "pro_rata"):
            return u.inv(tid, "bad_cost_offset")
        sc = u.str_id(d["section"], 16)
        if sc is None:
            return u.inv(tid, "bad_section")
        return {"task_id": tid, "status": "valid", "sla_trigger": b1, "insolvency_trigger": b2, "advance_hours": hr, "handover_required": hd, "cost_offset": co, "section": sc, "step_in_available": bool(b1 or b2)}

    CHECK_FNS = {
        "leg-source-escrow-triggers": check_escrow,
        "leg-sow-change-order-tieout": check_co,
        "leg-sow-deliverable-tieout": check_deliv,
        "leg-state-breach-matrix-calc": check_breach,
        "leg-step-in-rights-checklist": check_stepin,
    }
    return CHECK_FNS


def _init_b1():
    def fn_c_supply(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "clause_text" not in d or d["clause_text"] is None:
            return u.need(tid, ["clause_text"])
        txt = d["clause_text"]
        if type(txt) is not str or len(txt.strip()) == 0:
            return u.inv(tid, "bad_clause_text")
        s = txt.lower()
        a = ("forced labor" in s or "forced labour" in s or "modern slavery" in s) and ("warrant" in s or "represent" in s or "prohibit" in s or "shall not" in s or "must not" in s)
        b = ("supplier" in s) and ("flow down" in s or "flow-down" in s or "flowdown" in s or ("flow" in s and "down" in s)) and ("tier" in s)
        c = ("audit" in s) and ("inspect" in s or "inspection" in s) and ("right" in s or "access" in s or "records" in s or "books" in s)
        e = ("annual" in s or "annually" in s or "yearly" in s) and ("certif" in s)
        a = bool(a); b = bool(b); c = bool(c); e = bool(e)
        return {"task_id": tid, "status": "valid", "forced_labor_warranty": a, "tier1_flow_down": b, "audit_inspection_right": c, "annual_certification": e, "compliant": a and b and c and e}

    def fn_c_support(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = ("p1r", "p1w", "p2r", "p2w", "p3r", "p3w", "p4r", "p4w", "tz", "eol_m")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        out = {"task_id": tid, "status": "valid"}
        for k in ("p1r", "p1w", "p2r", "p2w", "p3r", "p3w", "p4r", "p4w"):
            n = u.int_in(d[k], 1, 1000000000)
            if n is None:
                return u.inv(tid, "bad_sla")
            out[k] = n
        tz = d["tz"]
        if type(tz) is not str or tz not in ("UTC", "America/New_York", "Europe/London", "Asia/Tokyo"):
            return u.inv(tid, "bad_tz")
        eol = u.int_in(d["eol_m"], 1, 120)
        if eol is None:
            return u.inv(tid, "bad_eol")
        if not (out["p1r"] <= out["p2r"] <= out["p3r"] <= out["p4r"] and out["p1w"] <= out["p2w"] <= out["p3w"] <= out["p4w"]):
            return u.inv(tid, "non_monotonic_sla")
        for k in ("p1", "p2", "p3", "p4"):
            if out[k + "r"] > out[k + "w"]:
                return u.inv(tid, "non_monotonic_sla")
        out["tz"] = tz
        out["eol_m"] = eol
        out["monotonic"] = True
        return out

    def fn_c_survival(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = ("sections", "survival_text", "conf_sec", "ind_sec", "liab_sec")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        secs = d["sections"]
        if type(secs) is not list or len(secs) == 0:
            return u.inv(tid, "bad_section_ref")
        existing = []
        for x in secs:
            n = u.int_in(x, 1, 9999)
            if n is None:
                return u.inv(tid, "bad_section_ref")
            existing.append(n)
        txt = d["survival_text"]
        if type(txt) is not str or len(txt.strip()) == 0:
            return u.inv(tid, "bad_survival_text")
        conf = u.int_in(d["conf_sec"], 1, 9999)
        ind = u.int_in(d["ind_sec"], 1, 9999)
        liab = u.int_in(d["liab_sec"], 1, 9999)
        if conf is None or ind is None or liab is None:
            return u.inv(tid, "bad_required_ref")
        digits = ""
        for ch in txt:
            if "0" <= ch <= "9":
                digits += ch
            else:
                digits += " "
        raw = []
        cur = ""
        for ch in digits:
            if ch == " ":
                if cur:
                    raw.append(int(cur))
                    cur = ""
            else:
                cur += ch
        if cur:
            raw.append(int(cur))
        if not raw:
            return u.inv(tid, "no_sections_listed")
        listed = sorted(list(dict.fromkeys(raw)))
        unknown = [n for n in listed if n not in existing]
        reqs = (conf, ind, liab)
        flags = [(x in listed and x in existing) for x in reqs]
        miss_req = [reqs[j] for j in (0, 1, 2) if not flags[j]]
        return {"task_id": tid, "status": "valid", "listed_sections": listed, "unknown_sections": unknown, "all_sections_exist": len(unknown) == 0, "confidentiality_survives": flags[0], "indemnity_survives": flags[1], "liability_survives": flags[2], "missing_required_refs": miss_req, "audit_ok": bool(len(unknown) == 0 and len(miss_req) == 0)}

    def fn_c_trueup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "min_floor_cents" not in d or d["min_floor_cents"] is None:
            return u.need(tid, ["min_floor_cents"])
        floor = u.int_in(d["min_floor_cents"], 0, 1000000000000000)
        if floor is None:
            return u.inv(tid, "bad_floor")
        total = 0
        months = 0
        if "usage_csv" in d and d["usage_csv"] is not None:
            raw = d["usage_csv"]
            if type(raw) is not str:
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("month", "cents"), max_rows=12)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if type(row) is not list or len(row) < 2:
                    return u.inv(tid, "bad_csv")
                mm = u.csv_int(row[0], 1, 12)
                cc = u.csv_int(row[1], 0, 1000000000000)
                if mm is None or cc is None:
                    return u.inv(tid, "bad_csv")
                total += cc
                months += 1
        else:
            arr = d.get("usage_cents")
            if type(arr) is not list or len(arr) == 0 or len(arr) > 12:
                return u.inv(tid, "bad_usage")
            for x in arr:
                cc = u.int_in(x, 0, 1000000000000)
                if cc is None:
                    return u.inv(tid, "bad_usage")
                total += cc
                months += 1
        shortfall = 0
        if floor > total:
            shortfall = floor - total
        return {"task_id": tid, "status": "valid", "total_usage_cents": total, "floor_cents": floor, "shortfall_cents": shortfall, "invoice_cents": shortfall, "met_floor": shortfall == 0, "months_counted": months}

    def fn_c_talent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "release_id" not in d or d["release_id"] is None:
            return u.need(tid, ["release_id"])
        if u.str_id(d["release_id"], 80) is None:
            return u.inv(tid, "bad_release_id")
        parsed = []
        if "talent_csv" in d and d["talent_csv"] is not None:
            raw = d["talent_csv"]
            if type(raw) is not str:
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("name", "age", "terr", "perp", "exp", "ai", "guard"), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if type(row) is not list or len(row) < 7:
                    return u.inv(tid, "bad_row")
                nm = row[0]; tr = row[2]; ex = row[4]
                if type(nm) is not str or not nm.strip() or type(tr) is not str or type(ex) is not str:
                    return u.inv(tid, "bad_row")
                ag = u.csv_int(row[1], 0, 120)
                pp = u.csv_bool(row[3])
                aa = u.csv_bool(row[5])
                gg = u.csv_bool(row[6])
                if ag is None or pp is None or aa is None or gg is None:
                    return u.inv(tid, "bad_row")
                parsed.append((ag, tr, pp, ex, aa, gg))
        else:
            arr = d.get("talent_rows")
            if type(arr) is not list or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_talent")
            for item in arr:
                if type(item) is not dict:
                    return u.inv(tid, "bad_talent")
                nm = item.get("name"); tr = item.get("terr"); ex = item.get("exp")
                if type(nm) is not str or not nm.strip() or type(tr) is not str or type(ex) is not str:
                    return u.inv(tid, "bad_talent")
                ag = u.int_in(item.get("age"), 0, 120)
                pp = item.get("perp"); aa = item.get("ai"); gg = item.get("guard")
                if ag is None or type(pp) is not bool or type(aa) is not bool or type(gg) is not bool:
                    return u.inv(tid, "bad_talent")
                parsed.append((ag, tr, pp, ex, aa, gg))
        total = len(parsed); cleared = 0
        terr_all = True; minor_all = True; ai_all = True; term_all = True
        for ag, tr, pp, ex, aa, gg in parsed:
            t_ok = tr in ("US", "EU", "UK", "WORLD")
            p_ok = pp or (u.parse_date(ex) is not None)
            a_ok = aa is True
            g_ok = (ag >= 18) or (gg is True)
            if not t_ok:
                terr_all = False
            if not g_ok:
                minor_all = False
            if not a_ok:
                ai_all = False
            if not p_ok:
                term_all = False
            if t_ok and p_ok and a_ok and g_ok:
                cleared += 1
        blocked = total - cleared
        return {"task_id": tid, "status": "valid", "total": total, "cleared": cleared, "blocked": blocked, "rights_status": ("clear" if blocked == 0 else "blocked"), "all_territories_valid": terr_all, "all_minor_guardian": minor_all, "all_ai_consent": ai_all, "all_term_valid": term_all}

    CHECK_FNS = {
        "leg-supply-modern-slavery-check": fn_c_supply,
        "leg-support-tier-eol-extract": fn_c_support,
        "leg-survival-clause-audit": fn_c_survival,
        "leg-take-or-pay-trueup": fn_c_trueup,
        "leg-talent-release-rights-qa": fn_c_talent,
    }
    return CHECK_FNS


def _init_b2():
    def fn_transition_c(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        schema_keys = frozenset(
            ("retention_days", "export_formats", "cooperation_hours_cap", "tm_rate_lock_cents")
        )
        if not set(d.keys()).issubset(schema_keys):
            return u.inv(tid, "invalid_field")
        absent = sorted(schema_keys.difference(d.keys()))
        if absent:
            return u.need(tid, absent)
        retention = u.int_in(d["retention_days"], 30, 3650)
        coop_cap = u.int_in(d["cooperation_hours_cap"], 1, 10000)
        rate_lock = u.int_in(d["tm_rate_lock_cents"], 0, 10000000)
        raw_fmts = d["export_formats"]
        if (
            retention is None
            or coop_cap is None
            or rate_lock is None
            or type(raw_fmts) is not list
            or not (1 <= len(raw_fmts) <= 8)
        ):
            return u.inv(tid, "invalid_field")
        allowed_fmts = frozenset(("csv", "json", "pdf"))
        unique_fmts = set()
        for entry in raw_fmts:
            if type(entry) is not str or entry not in allowed_fmts:
                return u.inv(tid, "invalid_field")
            unique_fmts.add(entry)
        return {
            "task_id": tid,
            "status": "valid",
            "retention_days": retention,
            "export_formats": sorted(unique_fmts),
            "cooperation_hours_cap": coop_cap,
            "tm_rate_lock_cents": rate_lock,
            "transition_rate_locked": True,
        }

    def fn_trial_c(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        if not set(d.keys()).issubset({"case_id", "exhibits", "exhibits_csv"}):
            return u.inv(tid, "invalid_field")
        if "exhibits" in d and "exhibits_csv" in d:
            return u.inv(tid, "invalid_field")
        lacking = []
        if "case_id" not in d:
            lacking.append("case_id")
        if "exhibits" not in d and "exhibits_csv" not in d:
            lacking.append("exhibits")
        if lacking:
            return u.need(tid, sorted(lacking))
        cid_raw = d["case_id"]
        cid = u.str_id(cid_raw, 80) if type(cid_raw) is str else None
        if cid is None:
            return u.inv(tid, "invalid_field")
        valid_states = ("offered", "admitted", "withdrawn", "objection_sustained")
        state_set = frozenset(valid_states)
        by_id = {}
        if "exhibits" in d:
            ex_list = d["exhibits"]
            if type(ex_list) is not list or not (1 <= len(ex_list) <= 50):
                return u.inv(tid, "invalid_field")
            for obj in ex_list:
                if type(obj) is not dict:
                    return u.inv(tid, "invalid_field")
                raw_eid = obj.get("id")
                raw_st = obj.get("status")
                eid = u.str_id(raw_eid, 40) if type(raw_eid) is str else None
                if eid is None or type(raw_st) is not str or raw_st not in state_set or eid in by_id:
                    return u.inv(tid, "invalid_field")
                by_id[eid] = raw_st
        else:
            csv_blob = d["exhibits_csv"]
            if type(csv_blob) is not str:
                return u.inv(tid, "invalid_field")
            parsed = u.parse_csv(
                csv_blob, ("id", "offered", "admitted", "withdrawn", "objection_sustained"), max_rows=50
            )
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "invalid_field")
            for cols in parsed:
                if type(cols) is not list or len(cols) != 5:
                    return u.inv(tid, "invalid_field")
                eid = u.str_id(cols[0], 40) if type(cols[0]) is str else None
                if eid is None or eid in by_id:
                    return u.inv(tid, "invalid_field")
                matched_state = None
                for pos, st_name in enumerate(valid_states, start=1):
                    flag = u.csv_bool(cols[pos]) if type(cols[pos]) is str else None
                    if flag is None:
                        return u.inv(tid, "invalid_field")
                    if flag:
                        if matched_state is not None:
                            return u.inv(tid, "invalid_field")
                        matched_state = st_name
                if matched_state is None:
                    return u.inv(tid, "invalid_field")
                by_id[eid] = matched_state
        ordered = [{"id": k, "status": by_id[k]} for k in sorted(by_id)]
        tally = {st: 0 for st in ("admitted", "objection_sustained", "offered", "withdrawn")}
        for item in ordered:
            tally[item["status"]] += 1
        return {
            "task_id": tid,
            "status": "valid",
            "case_id": cid,
            "exhibit_count": len(ordered),
            "exhibits": ordered,
            "counts": tally,
            "reconciled": True,
        }

    def fn_ucc1_c(tid, d, u):
        import datetime as _dt
        import calendar as _cal
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        if not set(d.keys()).issubset({"charter_name", "filings", "filings_csv"}):
            return u.inv(tid, "invalid_field")
        if "filings" in d and "filings_csv" in d:
            return u.inv(tid, "invalid_field")
        lacking = []
        if "charter_name" not in d:
            lacking.append("charter_name")
        if "filings" not in d and "filings_csv" not in d:
            lacking.append("filings")
        if lacking:
            return u.need(tid, sorted(lacking))
        cname = d["charter_name"]
        if type(cname) is not str or u.str_id(cname, 120) is None:
            return u.inv(tid, "invalid_field")
        entries = []
        if "filings" in d:
            flist = d["filings"]
            if type(flist) is not list or not (1 <= len(flist) <= 50):
                return u.inv(tid, "invalid_field")
            for rec in flist:
                if type(rec) is not dict:
                    return u.inv(tid, "invalid_field")
                debtor = rec.get("debtor_name")
                fstr = rec.get("filing_date")
                if type(debtor) is not str or u.str_id(debtor, 120) is None or debtor != cname:
                    return u.inv(tid, "invalid_field")
                fdt = u.parse_date(fstr) if type(fstr) is str else None
                if fdt is None:
                    return u.inv(tid, "invalid_field")
                entries.append((fdt, debtor))
        else:
            csv_blob = d["filings_csv"]
            if type(csv_blob) is not str:
                return u.inv(tid, "invalid_field")
            parsed = u.parse_csv(csv_blob, ("debtor_name", "year", "month", "day"), max_rows=50)
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "invalid_field")
            for cols in parsed:
                if type(cols) is not list or len(cols) != 4:
                    return u.inv(tid, "invalid_field")
                debtor = cols[0]
                if type(debtor) is not str or u.str_id(debtor, 120) is None or debtor != cname:
                    return u.inv(tid, "invalid_field")
                yr = u.csv_int(cols[1], 1900, 2199)
                mo = u.csv_int(cols[2], 1, 12)
                dy = u.csv_int(cols[3], 1, 31)
                if yr is None or mo is None or dy is None:
                    return u.inv(tid, "invalid_field")
                if dy > _cal.monthrange(yr, mo)[1]:
                    return u.inv(tid, "invalid_field")
                entries.append((_dt.date(yr, mo, dy), debtor))
        entries.sort(key=lambda pair: (pair[0].isoformat(), pair[1]))
        result_rows = []
        for fdt, debtor in entries:
            lapse_yr = fdt.year + 5
            lapse_day = min(fdt.day, _cal.monthrange(lapse_yr, fdt.month)[1])
            lapse_dt = _dt.date(lapse_yr, fdt.month, lapse_day)
            win_total_months = lapse_dt.year * 12 + (lapse_dt.month - 1) - 6
            win_yr, win_mo0 = divmod(win_total_months, 12)
            win_mo = win_mo0 + 1
            win_day = min(lapse_dt.day, _cal.monthrange(win_yr, win_mo)[1])
            win_start = _dt.date(win_yr, win_mo, win_day)
            result_rows.append({
                "debtor_name": debtor,
                "filing_date": fdt.isoformat(),
                "lapse_date": lapse_dt.isoformat(),
                "continuation_window_start": win_start.isoformat(),
                "continuation_window_end": lapse_dt.isoformat(),
            })
        return {
            "task_id": tid,
            "status": "valid",
            "charter_name": cname,
            "name_parity": True,
            "filing_count": len(result_rows),
            "filings": result_rows,
        }

    def fn_udrp_c(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        if not set(d.keys()).issubset({"domain_name", "domain_created", "marks", "marks_csv", "evidence_dates"}):
            return u.inv(tid, "invalid_field")
        if "marks" in d and "marks_csv" in d:
            return u.inv(tid, "invalid_field")
        lacking = [k for k in ("domain_name", "domain_created", "evidence_dates") if k not in d]
        if "marks" not in d and "marks_csv" not in d:
            lacking.append("marks")
        if lacking:
            return u.need(tid, sorted(lacking))
        dom_val = d["domain_name"]
        cr_val = d["domain_created"]
        dom = u.str_id(dom_val, 253) if type(dom_val) is str else None
        cr_dt = u.parse_date(cr_val) if type(cr_val) is str else None
        if dom is None or cr_dt is None:
            return u.inv(tid, "invalid_field")
        ev_list = d["evidence_dates"]
        if type(ev_list) is not list or not (1 <= len(ev_list) <= 50):
            return u.inv(tid, "invalid_field")
        ev_dates = []
        for s in ev_list:
            dt_val = u.parse_date(s) if type(s) is str else None
            if dt_val is None:
                return u.inv(tid, "invalid_field")
            if ev_dates and dt_val < ev_dates[-1]:
                return u.inv(tid, "invalid_field")
            ev_dates.append(dt_val)
        pairs = []
        if "marks" in d:
            mlist = d["marks"]
            if type(mlist) is not list or not (1 <= len(mlist) <= 50):
                return u.inv(tid, "invalid_field")
            for obj in mlist:
                if type(obj) is not dict:
                    return u.inv(tid, "invalid_field")
                mname = obj.get("mark_name")
                rdate = obj.get("registered_date")
                mn = u.str_id(mname, 120) if type(mname) is str else None
                rd = u.parse_date(rdate) if type(rdate) is str else None
                if mn is None or rd is None or not (rd < cr_dt):
                    return u.inv(tid, "invalid_field")
                pairs.append((rd, mn))
        else:
            csv_blob = d["marks_csv"]
            if type(csv_blob) is not str:
                return u.inv(tid, "invalid_field")
            parsed = u.parse_csv(csv_blob, ("mark_name", "registered_date"), max_rows=50)
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "invalid_field")
            for cols in parsed:
                if type(cols) is not list or len(cols) != 2:
                    return u.inv(tid, "invalid_field")
                mn = u.str_id(cols[0], 120) if type(cols[0]) is str else None
                rd = u.parse_date(cols[1]) if type(cols[1]) is str else None
                if mn is None or rd is None or not (rd < cr_dt):
                    return u.inv(tid, "invalid_field")
                pairs.append((rd, mn))
        pairs.sort(key=lambda item: (item[0], item[1]))
        segs = dom.strip(".").lower().split(".")
        sld = segs[-2] if len(segs) >= 2 else segs[0]
        target_alnum = "".join(c for c in sld if c.isascii() and c.isalnum())
        chosen = None
        rendered_marks = []
        for rd, mn in pairs:
            norm_m = "".join(c for c in mn.lower() if c.isascii() and c.isalnum())
            if chosen is None and norm_m == target_alnum:
                chosen = mn
            rendered_marks.append({"mark_name": mn, "registered_date": rd.isoformat()})
        if chosen is None:
            return u.inv(tid, "invalid_field")
        return {
            "task_id": tid,
            "status": "valid",
            "domain_name": dom,
            "domain_created": cr_dt.isoformat(),
            "mark_count": len(rendered_marks),
            "marks": rendered_marks,
            "mark_priority": True,
            "confusing_match": True,
            "matched_mark": chosen,
            "evidence_dates": [dt_v.isoformat() for dt_v in ev_dates],
            "evidence_complete": True,
        }

    def fn_uk_c(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        fields = frozenset((
            "eu_scc_date", "addendum_scc_date", "exporter", "importer",
            "table1_exporter", "table1_importer", "scc_module", "ico_ref",
        ))
        if not set(d.keys()).issubset(fields):
            return u.inv(tid, "invalid_field")
        absent = sorted(fields.difference(d.keys()))
        if absent:
            return u.need(tid, absent)
        eu_dt = u.parse_date(d["eu_scc_date"]) if type(d["eu_scc_date"]) is str else None
        ad_dt = u.parse_date(d["addendum_scc_date"]) if type(d["addendum_scc_date"]) is str else None
        if eu_dt is None or ad_dt is None or eu_dt != ad_dt:
            return u.inv(tid, "invalid_field")
        str_vals = {}
        for k, lim in (
            ("exporter", 120),
            ("importer", 120),
            ("table1_exporter", 120),
            ("table1_importer", 120),
            ("ico_ref", 40),
        ):
            raw_v = d[k]
            clean_v = u.str_id(raw_v, lim) if type(raw_v) is str else None
            if clean_v is None:
                return u.inv(tid, "invalid_field")
            str_vals[k] = clean_v
        module = d["scc_module"]
        if type(module) is not str or module not in frozenset(("module1", "module2", "module3", "module4")):
            return u.inv(tid, "invalid_field")
        if (
            str_vals["exporter"] != str_vals["table1_exporter"]
            or str_vals["importer"] != str_vals["table1_importer"]
            or str_vals["ico_ref"] != "ICO"
        ):
            return u.inv(tid, "invalid_field")
        return {
            "task_id": tid,
            "status": "valid",
            "tables_complete": True,
            "eu_scc_date": eu_dt.isoformat(),
            "addendum_scc_date": ad_dt.isoformat(),
            "table1": {
                "exporter": str_vals["table1_exporter"],
                "importer": str_vals["table1_importer"],
                "date_match": True,
                "parties_match": True,
            },
            "table2": {"module": module},
            "table3": {"ico_reference": str_vals["ico_ref"]},
            "table4": {"complete": True},
        }

    CHECK_FNS = {
        "leg-transition-assistance-terms": fn_transition_c,
        "leg-trial-exhibit-status-tie": fn_trial_c,
        "leg-ucc1-name-continuation-qa": fn_ucc1_c,
        "leg-udrp-badfaith-evidence": fn_udrp_c,
        "leg-uk-idta-addendum-parity": fn_uk_c,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_cashless(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("as_of", "notice_days"):
            if d.get(k) is None:
                miss.append(k)
        csv_present = d.get("warrants_csv") is not None
        json_present = d.get("warrants") is not None
        if not csv_present and not json_present:
            miss.append("warrants")
        if miss:
            return u.need(tid, miss)
        day = u.parse_date(d["as_of"])
        if day is None:
            return u.inv(tid, "bad_date")
        nd = u.int_in(d["notice_days"], 0, 3650)
        if nd is None:
            return u.inv(tid, "bad_int")
        records = []
        if csv_present:
            text = d["warrants_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(text, ("shares", "fmv", "strike", "expiry"))
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) > 50:
                return u.inv(tid, "bad_warrants")
            for cell_row in table:
                if not isinstance(cell_row, (list, tuple)) or len(cell_row) != 4:
                    return u.inv(tid, "bad_row")
                s = u.csv_int(cell_row[0], 0, 1000000000)
                f = u.csv_int(cell_row[1], 1, 1000000000)
                k = u.csv_int(cell_row[2], 0, 1000000000)
                e = u.parse_date(cell_row[3])
                if s is None or f is None or k is None or e is None:
                    return u.inv(tid, "bad_row")
                records.append((s, f, k, e))
        else:
            raw_list = d["warrants"]
            if not isinstance(raw_list, list):
                return u.inv(tid, "bad_warrants")
            if len(raw_list) == 0 or len(raw_list) > 50:
                return u.inv(tid, "bad_warrants")
            for row_obj in raw_list:
                if not isinstance(row_obj, dict):
                    return u.inv(tid, "bad_row")
                s = u.int_in(row_obj.get("shares"), 0, 1000000000)
                f = u.int_in(row_obj.get("fmv"), 1, 1000000000)
                k = u.int_in(row_obj.get("strike"), 0, 1000000000)
                e = u.parse_date(row_obj.get("expiry"))
                if s is None or f is None or k is None or e is None:
                    return u.inv(tid, "bad_row")
                records.append((s, f, k, e))
        if not records:
            return u.inv(tid, "bad_warrants")
        net = 0
        n_expiring = 0
        n_expired = 0
        for s, f, k, e in records:
            if k >= f:
                return u.inv(tid, "bad_spread")
            net = net + u.div_he(s * (f - k), f)
            delta = (e - day).days
            if delta < 0:
                n_expired += 1
            elif delta <= nd:
                n_expiring += 1
        return {
            "task_id": tid,
            "status": "valid",
            "net_shares": net,
            "expiring_notices": n_expiring,
            "expired_warrants": n_expired,
            "row_count": len(records),
        }

    def fn_check_warranty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("warranty_days", "remedy", "exclusive", "disclaimer") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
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
        found = [tok for tok in ("MERCHANTABILITY", "FITNESS", "DISCLAIM", "AS IS") if tok in up]
        ok = all(x in up for x in ("MERCHANTABILITY", "FITNESS", "DISCLAIM"))
        return {
            "task_id": tid,
            "status": "valid",
            "warranty_days": days,
            "remedy": remedy,
            "exclusive": exclusive,
            "disclaimer_ok": ok,
            "disclaimer_tokens": found,
            "compliant": bool(exclusive and ok),
        }

    def fn_check_whistle(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        csv_present = d.get("reports_csv") is not None
        json_present = d.get("reports") is not None
        if not csv_present and not json_present:
            return u.need(tid, ["reports"])
        records = []
        if csv_present:
            raw = d["reports_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("report_id", "received", "anonymous", "channel"))
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) == 0:
                return u.inv(tid, "empty_reports")
            if len(table) > 50:
                return u.inv(tid, "too_many_reports")
            for cell_row in table:
                if not isinstance(cell_row, (list, tuple)) or len(cell_row) != 4:
                    return u.inv(tid, "bad_row")
                rid = u.str_id(cell_row[0])
                received = u.parse_date(cell_row[1])
                anon = u.csv_bool(cell_row[2])
                channel = u.str_id(cell_row[3])
                if rid is None or received is None or anon is None or channel is None:
                    return u.inv(tid, "bad_row")
                records.append((rid, received, anon, channel))
        else:
            raw_list = d["reports"]
            if not isinstance(raw_list, list):
                return u.inv(tid, "bad_reports")
            if len(raw_list) == 0:
                return u.inv(tid, "empty_reports")
            if len(raw_list) > 50:
                return u.inv(tid, "too_many_reports")
            for row_obj in raw_list:
                if not isinstance(row_obj, dict):
                    return u.inv(tid, "bad_row")
                rid = u.str_id(row_obj.get("report_id"))
                received = u.parse_date(row_obj.get("received"))
                anon = row_obj.get("anonymous")
                channel = u.str_id(row_obj.get("channel"))
                if not isinstance(anon, bool):
                    return u.inv(tid, "bad_row")
                if rid is None or received is None or channel is None:
                    return u.inv(tid, "bad_row")
                records.append((rid, received, anon, channel))
        for rid, received, anon, channel in records:
            if channel not in ("anonymous", "named", "confidential"):
                return u.inv(tid, "bad_row")
            if anon and channel != "anonymous":
                return u.inv(tid, "anonymity_separation")
            if (not anon) and channel == "anonymous":
                return u.inv(tid, "anonymity_separation")
        out = []
        for rid, received, anon, channel in records:
            ack = received + datetime.timedelta(days=7)
            m0 = received.month - 1 + 3
            y = received.year + m0 // 12
            mo = m0 % 12 + 1
            mdays = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mo - 1]
            if mo == 2:
                if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)):
                    mdays = 29
            dday = min(received.day, mdays)
            fb = datetime.date(y, mo, dday)
            out.append({
                "report_id": rid,
                "ack_due": ack.isoformat(),
                "feedback_due": fb.isoformat(),
                "anonymous": anon,
            })
        return {"task_id": tid, "status": "valid", "count": len(out), "items": out}

    def fn_check_words(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("text") is None:
            return u.need(tid, ["text"])
        text = d["text"]
        if not isinstance(text, str) or len(text) == 0 or len(text) > 4000:
            return u.inv(tid, "bad_text")
        small = {
            "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
            "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
            "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
        }
        decades = {
            "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
            "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
        }
        words = sorted(
            list(small.keys()) + list(decades.keys())
            + ["hundred", "thousand", "million", "billion", "and", "a"],
            key=len,
            reverse=True,
        )
        options = "|".join(words)
        rx = re.compile(
            r"\b((?:" + options + r")(?:(?:\s+|-)(?:" + options + r"))*)\s*\(\s*\$?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*\)",
            re.I,
        )
        found = []
        count = 0
        for match in rx.finditer(text):
            phrase = match.group(1)
            digits = match.group(2)
            tokens = [t for t in re.split(r"[\s-]+", phrase.strip().lower()) if t]
            if not tokens or all(t == "and" for t in tokens):
                continue
            acc = 0
            chunk = 0
            ok = True
            for t in tokens:
                if t == "and":
                    continue
                if t in small:
                    chunk += small[t]
                elif t in decades:
                    chunk += decades[t]
                elif t == "hundred":
                    chunk = (chunk if chunk else 1) * 100
                elif t == "thousand":
                    acc += (chunk if chunk else 1) * 1000
                    chunk = 0
                elif t == "million":
                    acc += (chunk if chunk else 1) * 1000000
                    chunk = 0
                elif t == "billion":
                    acc += (chunk if chunk else 1) * 1000000000
                    chunk = 0
                elif t == "a":
                    chunk += 1
                else:
                    ok = False
                    break
            if not ok:
                continue
            word_val = acc + chunk
            clean = digits.replace(",", "").replace("$", "")
            if "." in clean or not clean.isdigit():
                continue
            num_val = int(clean)
            count += 1
            if word_val != num_val:
                found.append({"words": phrase.strip(), "words_value": word_val, "numeral_value": num_val})
        return {
            "task_id": tid,
            "status": "valid",
            "checked": count,
            "mismatch_count": len(found),
            "mismatches": found,
        }

    def fn_check_ip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("clause", "license_scope") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        clause = d["clause"]
        if not isinstance(clause, str) or len(clause) == 0 or len(clause) > 2000:
            return u.inv(tid, "bad_text")
        scope = d["license_scope"]
        if not isinstance(scope, str) or scope not in ("none", "internal", "worldwide", "sublicensable"):
            return u.inv(tid, "bad_scope")
        low = clause.lower()
        assign = "hereby assigns" in low
        wmfw = "work made for hire" in low or "work-made-for-hire" in low or "work for hire" in low
        bg = "background" in low and "license" in low
        waiver = "moral rights" in low and "waiv" in low
        pos = low.find("hereby assigns")
        quote = clause[pos:pos + 14] if pos >= 0 else ""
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

    CHECK_FNS = {
        "leg-warrant-cashless-net-calc": fn_check_cashless,
        "leg-warranty-period-audit": fn_check_warranty,
        "leg-whistleblower-eu-sla-audit": fn_check_whistle,
        "leg-words-vs-numerals-audit": fn_check_words,
        "leg-work-for-hire-ip-check": fn_check_ip,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Source-code escrow clause text to deposit cadence & release triggers JSON": "leg-source-escrow-triggers",
  "Base SOW + Change Orders 1..N to cumulative scope, schedule & cost JSON": "leg-sow-change-order-tieout",
  "SOW schedule text to deliverables, acceptance days & fee-cap JSON": "leg-sow-deliverable-tieout",
  "Affected resident counts by US state + data types to AG & notice clock": "leg-state-breach-matrix-calc",
  "Critical infrastructure outsourcing text to step-in triggers & cost JSON": "leg-step-in-rights-checklist",
  "Supplier code & MSA compliance text to forced-labor & audit reps JSON": "leg-supply-modern-slavery-check",
  "Software support schedule to P1-P4 response SLAs & EOL notice JSON": "leg-support-tier-eol-extract",
  "Contract survival section text to enumerated surviving-section audit JSON": "leg-survival-clause-audit",
  "Minimum commit schedule + metered usage CSV to annual shortfall invoice": "leg-take-or-pay-trueup",
  "Talent/actor release forms + AI likeness addenda to rights-clearance CSV": "leg-talent-release-rights-qa",
  "Exit/disengagement clause text to data-export format, window & rates JSON": "leg-transition-assistance-terms",
  "Party trial exhibit list CSV + courtroom minutes to admitted/objection": "leg-trial-exhibit-status-tie",
  "UCC-1 filing CSV + debtor charter text to Art. 9 name & 5yr window": "leg-ucc1-name-continuation-qa",
  "Disputed domain RDAP/Whois + TM registration CSV to UDRP 3-prong dossier": "leg-udrp-badfaith-evidence",
  "EU SCC schedule + UK IDTA/Addendum draft to Table 1-4 completeness JSON": "leg-uk-idta-addendum-parity",
  "Warrant ledger CSV + FMV + exercise notice to cashless net-share math": "leg-warrant-cashless-net-calc",
  "Performance warranty text to warranty days, remedies & disclaimer JSON": "leg-warranty-period-audit",
  "Ethics hotline intake log CSV to EU Directive 7d ack & 3m feedback SLA": "leg-whistleblower-eu-sla-audit",
  "Contract prose text to mismatched spelled-out vs numeral quantities JSON": "leg-words-vs-numerals-audit",
  "Consulting SOW IP clause text to work-made-for-hire & license-back JSON": "leg-work-for-hire-ip-check"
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
