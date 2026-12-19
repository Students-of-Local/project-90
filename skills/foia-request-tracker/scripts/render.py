#!/usr/bin/env python3
"""Deterministic renderer for foia-request-tracker."""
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
  "foia-request-tracker": "foia-request-tracker",
  "hipaa-baa-clause-check": "hipaa-baa-clause-check",
  "leg-accessibility-vpat-clause": "leg-accessibility-vpat-clause",
  "leg-affiliate-joinder-lineage": "leg-affiliate-joinder-lineage",
  "leg-agm-proxy-inspector-tally": "leg-agm-proxy-inspector-tally",
  "leg-ai-training-optout-clause": "leg-ai-training-optout-clause",
  "leg-aia-subcontract-retainage": "leg-aia-subcontract-retainage",
  "leg-alwd-parallel-cite-format": "leg-alwd-parallel-cite-format",
  "leg-amendment-chain-rollup": "leg-amendment-chain-rollup",
  "leg-antidilution-bbwa-calc": "leg-antidilution-bbwa-calc",
  "leg-bipa-biometric-policy-lint": "leg-bipa-biometric-policy-lint",
  "leg-bluebook-case-cite-norm": "leg-bluebook-case-cite-norm",
  "leg-bluebook-const-ucc-format": "leg-bluebook-const-ucc-format",
  "leg-bluebook-legis-history-fmt": "leg-bluebook-legis-history-fmt",
  "leg-bluebook-shortcite-id-lint": "leg-bluebook-shortcite-id-lint",
  "leg-bluebook-treaty-icj-format": "leg-bluebook-treaty-icj-format",
  "leg-bluebook-usc-cfr-format": "leg-bluebook-usc-cfr-format",
  "leg-board-notice-quorum-audit": "leg-board-notice-quorum-audit",
  "leg-bpo-benchmarking-extract": "leg-bpo-benchmarking-extract",
  "leg-brand-usage-trademark-qa": "leg-brand-usage-trademark-qa"
}
REQ_FIELDS = {
  "foia-request-tracker": [
    "as_of"
  ],
  "hipaa-baa-clause-check": [
    "text",
    "breach_days"
  ],
  "leg-accessibility-vpat-clause": [
    "text",
    "issued",
    "vpat_days",
    "p1_days",
    "p2_days"
  ],
  "leg-affiliate-joinder-lineage": [
    "msa_id",
    "parent_id",
    "joinders",
    "cap_mode",
    "cap_amount"
  ],
  "leg-agm-proxy-inspector-tally": [
    "agm_date",
    "record_date",
    "shares_outstanding",
    "quorum_shares"
  ],
  "leg-ai-training-optout-clause": [
    "clause_text",
    "input_owner",
    "output_owner",
    "training_mode",
    "telemetry_scope",
    "zero_retention",
    "quote"
  ],
  "leg-aia-subcontract-retainage": [
    "contract_text",
    "contract_sum_cents",
    "retainage_bps",
    "lien_waiver_type",
    "substantial_completion",
    "flow_down_clauses",
    "quote"
  ],
  "leg-alwd-parallel-cite-format": [
    "state",
    "case_name",
    "official_cite",
    "regional_cite",
    "court_abbr",
    "year"
  ],
  "leg-amendment-chain-rollup": [
    "base_text",
    "base_fee_cents",
    "base_cap_cents",
    "base_term_end",
    "amendments"
  ],
  "leg-antidilution-bbwa-calc": [
    "cp1_mills",
    "a_shares",
    "b_shares",
    "c_shares",
    "classes"
  ],
  "leg-bipa-biometric-policy-lint": [
    "written_release",
    "informed_writing",
    "purpose_duration",
    "destruction_schedule",
    "no_sale_profit"
  ],
  "leg-bluebook-case-cite-norm": [
    "case_name",
    "volume",
    "reporter",
    "page",
    "year"
  ],
  "leg-bluebook-const-ucc-format": [
    "kind"
  ],
  "leg-bluebook-legis-history-fmt": [
    "source_type"
  ],
  "leg-bluebook-shortcite-id-lint": [
    "entries"
  ],
  "leg-bluebook-treaty-icj-format": [
    "kind",
    "name",
    "date"
  ],
  "leg-bluebook-usc-cfr-format": [
    "kind",
    "title",
    "section",
    "year"
  ],
  "leg-board-notice-quorum-audit": [
    "notice_hours",
    "min_hours",
    "waiver_signed",
    "present",
    "quorum_required"
  ],
  "leg-bpo-benchmarking-extract": [
    "benchmark_months",
    "panel_size",
    "quartile",
    "dispute_days",
    "selection",
    "source_text",
    "quote"
  ],
  "leg-brand-usage-trademark-qa": [
    "mark",
    "mark_status",
    "countries",
    "symbol",
    "usage"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "foia-request-tracker": [
    "as_of",
    "requests",
    "requests_csv"
  ],
  "hipaa-baa-clause-check": [
    "breach_days",
    "text"
  ],
  "leg-accessibility-vpat-clause": [
    "issued",
    "p1_days",
    "p2_days",
    "text",
    "vpat_days"
  ],
  "leg-affiliate-joinder-lineage": [
    "cap_amount",
    "cap_mode",
    "joinders",
    "msa_id",
    "parent_id"
  ],
  "leg-agm-proxy-inspector-tally": [
    "agm_date",
    "ballots",
    "ballots_csv",
    "quorum_shares",
    "record_date",
    "shares_outstanding"
  ],
  "leg-ai-training-optout-clause": [
    "clause_text",
    "input_owner",
    "output_owner",
    "quote",
    "telemetry_scope",
    "training_mode",
    "zero_retention"
  ],
  "leg-aia-subcontract-retainage": [
    "contract_sum_cents",
    "contract_text",
    "flow_down_clauses",
    "lien_waiver_type",
    "quote",
    "retainage_bps",
    "retainage_holdback_cents",
    "substantial_completion"
  ],
  "leg-alwd-parallel-cite-format": [
    "case_name",
    "court_abbr",
    "formatted_citation",
    "official_cite",
    "parallel_cites",
    "regional_cite",
    "state",
    "year"
  ],
  "leg-amendment-chain-rollup": [
    "amendments",
    "base_cap_cents",
    "base_fee_cents",
    "base_term_end",
    "base_text",
    "cap_cents",
    "cap_ref",
    "fee_cents",
    "fee_ref",
    "term_end",
    "term_end_ref"
  ],
  "leg-antidilution-bbwa-calc": [
    "a_shares",
    "b_shares",
    "c_shares",
    "classes",
    "cp1_mills",
    "cp2_den",
    "cp2_micros",
    "cp2_mills",
    "cp2_num"
  ],
  "leg-bipa-biometric-policy-lint": [
    "destruction_schedule",
    "informed_writing",
    "no_sale_profit",
    "purpose_duration",
    "written_release"
  ],
  "leg-bluebook-case-cite-norm": [
    "case_name",
    "court",
    "page",
    "pinpoint",
    "reporter",
    "volume",
    "year"
  ],
  "leg-bluebook-const-ucc-format": [
    "amendment",
    "article",
    "kind",
    "section",
    "series",
    "state",
    "title"
  ],
  "leg-bluebook-legis-history-fmt": [
    "chamber",
    "congress",
    "daily",
    "date",
    "number",
    "page",
    "page_prefix",
    "source_type",
    "volume",
    "year"
  ],
  "leg-bluebook-shortcite-id-lint": [
    "entries"
  ],
  "leg-bluebook-treaty-icj-format": [
    "date",
    "kind",
    "name",
    "series",
    "volume"
  ],
  "leg-bluebook-usc-cfr-format": [
    "kind",
    "section",
    "subsection",
    "title",
    "year"
  ],
  "leg-board-notice-quorum-audit": [
    "interested",
    "min_hours",
    "notice_hours",
    "present",
    "quorum_required",
    "recused",
    "waiver_signed"
  ],
  "leg-bpo-benchmarking-extract": [
    "benchmark_months",
    "dispute_days",
    "panel_size",
    "quartile",
    "quote",
    "selection",
    "source_text"
  ],
  "leg-brand-usage-trademark-qa": [
    "countries",
    "mark",
    "mark_status",
    "symbol",
    "usage"
  ]
}.items()}
CSV_MODES = {
  "foia-request-tracker": [
    "requests",
    "requests_csv"
  ],
  "leg-agm-proxy-inspector-tally": [
    "ballots",
    "ballots_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def render_foia(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "as_of" not in d or d.get("as_of") is None or (isinstance(d.get("as_of"), str) and d.get("as_of") == ""):
            return u.need(tid, ["as_of"])
        if not isinstance(d.get("as_of"), str):
            return u.inv(tid, "invalid_input")
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "invalid_input")
        has_json = "requests" in d and d.get("requests") is not None and d.get("requests") != ""
        has_csv = "requests_csv" in d and d.get("requests_csv") is not None and d.get("requests_csv") != ""
        entries = []
        if has_json:
            raw_list = d["requests"]
            if not isinstance(raw_list, list):
                return u.inv(tid, "invalid_input")
            for it in raw_list:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                rid = u.str_id(it.get("id"))
                if rid is None or not isinstance(it.get("filed"), str):
                    return u.inv(tid, "invalid_input")
                filed = u.parse_date(it["filed"])
                toll = u.int_in(it.get("toll_days"), 0, 365)
                if filed is None or toll is None:
                    return u.inv(tid, "invalid_input")
                entries.append((rid, filed, toll))
        elif has_csv:
            raw = d["requests_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("id", "filed", "toll_days"), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "invalid_input")
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[2], str):
                    return u.inv(tid, "invalid_input")
                rid = u.str_id(row[0])
                filed = u.parse_date(row[1])
                toll = u.csv_int(row[2], 0, 365)
                if rid is None or filed is None or toll is None:
                    return u.inv(tid, "invalid_input")
                entries.append((rid, filed, toll))
        else:
            return u.need(tid, ["requests"])
        entries.sort(key=lambda x: x[0])
        out = []
        overdue = 0
        for rid, filed, toll in entries:
            cur = filed
            added = 0
            target = 20 + toll
            while added < target:
                cur += timedelta(days=1)
                if cur.weekday() < 5:
                    added += 1
            due = cur
            cur = due
            added = 0
            while added < 30:
                cur += timedelta(days=1)
                if cur.weekday() < 5:
                    added += 1
            appeal = cur
            st = "overdue" if as_of > due else "on_time"
            if st == "overdue":
                overdue += 1
            out.append({"id": rid, "response_due": due.isoformat(), "appeal_deadline": appeal.isoformat(), "status": st, "appeal_overdue": as_of > appeal})
        return {"task_id": tid, "status": "valid", "count": len(out), "overdue": overdue, "requests": out}

    def render_hipaa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for f in ("text", "breach_days"):
            if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        text = d.get("text")
        if not isinstance(text, str):
            return u.inv(tid, "invalid_input")
        days = u.int_in(d.get("breach_days"), 1, 120)
        if days is None:
            return u.inv(tid, "invalid_input")
        low = text.lower()
        clauses = {
            "permitted_uses": "permitted use" in low,
            "safeguards": "safeguard" in low,
            "breach_notice": "breach" in low,
            "subcontractor_flowdown": "subcontractor" in low and ("flow" in low or "same" in low or "at least as protective" in low),
            "return_destroy": ("return" in low and "destroy" in low) or "return or destroy" in low,
        }
        absent = sorted([k for k, v in clauses.items() if not v])
        return {"task_id": tid, "status": "valid", "clauses": clauses, "missing": absent, "breach_days": days, "breach_ok": days <= 60, "complete": len(absent) == 0}

    def render_vpat(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for f in ("text", "issued", "vpat_days", "p1_days", "p2_days"):
            if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        text = d.get("text")
        issued_raw = d.get("issued")
        if not isinstance(text, str) or not isinstance(issued_raw, str):
            return u.inv(tid, "invalid_input")
        issued = u.parse_date(issued_raw)
        if issued is None:
            return u.inv(tid, "invalid_input")
        vpat_days = u.int_in(d.get("vpat_days"), 1, 180)
        p1_days = u.int_in(d.get("p1_days"), 1, 30)
        p2_days = u.int_in(d.get("p2_days"), 1, 90)
        if vpat_days is None or p1_days is None or p2_days is None:
            return u.inv(tid, "invalid_input")
        low = text.lower()
        if "2.2 aa" in low:
            wcag = "2.2 AA"
        elif "2.1 aa" in low:
            wcag = "2.1 AA"
        else:
            return u.inv(tid, "invalid_input")
        vpat_due = issued + timedelta(days=vpat_days)
        p1_due = vpat_due + timedelta(days=p1_days)
        p2_due = vpat_due + timedelta(days=p2_days)
        return {"task_id": tid, "status": "valid", "wcag": wcag, "vpat_due": vpat_due.isoformat(), "p1_due": p1_due.isoformat(), "p2_due": p2_due.isoformat(), "sla": {"vpat_days": vpat_days, "p1_days": p1_days, "p2_days": p2_days}}

    def render_affiliate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for f in ("msa_id", "parent_id", "joinders", "cap_mode", "cap_amount"):
            if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        msa_id = u.str_id(d.get("msa_id"))
        parent_id = u.str_id(d.get("parent_id"))
        if msa_id is None or parent_id is None:
            return u.inv(tid, "invalid_input")
        mode_raw = d.get("cap_mode")
        if not isinstance(mode_raw, str) or mode_raw not in ("aggregate", "per_joinder"):
            return u.inv(tid, "invalid_input")
        cap_amount = u.int_in(d.get("cap_amount"), 1, 1000000000)
        if cap_amount is None:
            return u.inv(tid, "invalid_input")
        joinders_raw = d.get("joinders")
        if not isinstance(joinders_raw, list):
            return u.inv(tid, "invalid_input")
        entries = []
        for it in joinders_raw:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            entity = u.str_id(it.get("entity"))
            parent = u.str_id(it.get("parent"))
            if entity is None or parent is None:
                return u.inv(tid, "invalid_input")
            av = it.get("addendum")
            if av is None:
                addendum = ""
            elif not isinstance(av, str):
                return u.inv(tid, "invalid_input")
            elif av == "":
                addendum = ""
            else:
                addendum = u.str_id(av)
                if addendum is None:
                    return u.inv(tid, "invalid_input")
            entries.append((entity, parent, addendum))
        entities = [e for e, p, a in entries]
        entity_set = set(entities)
        tree_ok = len(entity_set) == len(entities)
        if tree_ok:
            for entity, parent, addendum in entries:
                if parent == entity or (parent != parent_id and parent not in entity_set):
                    tree_ok = False
                    break
        if tree_ok:
            pmap = {}
            for entity, parent, addendum in entries:
                pmap[entity] = parent
            for entity in pmap:
                seen = set()
                cur = entity
                while cur in pmap:
                    if cur in seen:
                        tree_ok = False
                        break
                    seen.add(cur)
                    cur = pmap[cur]
                if not tree_ok:
                    break
        addenda = sorted([a for e, p, a in entries if a != ""])
        member_count = len(entities)
        total_cap = cap_amount if mode_raw == "aggregate" else cap_amount * member_count
        return {"task_id": tid, "status": "valid", "msa_id": msa_id, "parent_id": parent_id, "tree_ok": tree_ok, "member_count": member_count, "cap_mode": mode_raw, "cap_amount": cap_amount, "total_cap": total_cap, "addenda": addenda, "addenda_count": len(addenda)}

    def render_agm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for f in ("agm_date", "record_date", "shares_outstanding", "quorum_shares"):
            if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        agm_raw = d.get("agm_date")
        rec_raw = d.get("record_date")
        if not isinstance(agm_raw, str) or not isinstance(rec_raw, str):
            return u.inv(tid, "invalid_input")
        agm = u.parse_date(agm_raw)
        rec = u.parse_date(rec_raw)
        if agm is None or rec is None:
            return u.inv(tid, "invalid_input")
        shares = u.int_in(d.get("shares_outstanding"), 1, 1000000000)
        quorum = u.int_in(d.get("quorum_shares"), 0, 1000000000)
        if shares is None or quorum is None:
            return u.inv(tid, "invalid_input")
        has_json = "ballots" in d and d.get("ballots") is not None and d.get("ballots") != ""
        has_csv = "ballots_csv" in d and d.get("ballots_csv") is not None and d.get("ballots_csv") != ""
        fv = av = abv = bnv = 0
        allowed = ("for", "against", "abstain", "broker_nonvote")
        if has_json:
            raw_list = d["ballots"]
            if not isinstance(raw_list, list):
                return u.inv(tid, "invalid_input")
            for it in raw_list:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                holder = u.str_id(it.get("holder"))
                sh = u.int_in(it.get("shares"), 0, 1000000000)
                vote = it.get("vote")
                if holder is None or sh is None or not isinstance(vote, str) or vote not in allowed:
                    return u.inv(tid, "invalid_input")
                if vote == "for":
                    fv += sh
                elif vote == "against":
                    av += sh
                elif vote == "abstain":
                    abv += sh
                else:
                    bnv += sh
        elif has_csv:
            raw = d["ballots_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("holder", "shares", "vote"), max_rows=50)
            if rows is None:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "invalid_input")
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[2], str):
                    return u.inv(tid, "invalid_input")
                holder = u.str_id(row[0])
                sh = u.csv_int(row[1], 0, 1000000000)
                vote = row[2]
                if holder is None or sh is None or vote not in allowed:
                    return u.inv(tid, "invalid_input")
                if vote == "for":
                    fv += sh
                elif vote == "against":
                    av += sh
                elif vote == "abstain":
                    abv += sh
                else:
                    bnv += sh
        else:
            return u.need(tid, ["ballots"])
        record_days = (agm - rec).days
        total = fv + av + abv + bnv
        return {"task_id": tid, "status": "valid", "record_days": record_days, "record_ok": 10 <= record_days <= 60, "quorum_ok": quorum * 2 > shares, "tally": {"for": fv, "against": av, "abstain": abv, "broker_nonvote": bnv}, "total_ballots": total, "tieout_ok": total <= shares}

    RENDER_FNS = {
        "foia-request-tracker": render_foia,
        "hipaa-baa-clause-check": render_hipaa,
        "leg-accessibility-vpat-clause": render_vpat,
        "leg-affiliate-joinder-lineage": render_affiliate,
        "leg-agm-proxy-inspector-tally": render_agm,
    }
    return RENDER_FNS


def _init_b1():
    def fn_ai(tid, d, u):
        req = ("clause_text", "input_owner", "output_owner", "training_mode", "telemetry_scope", "zero_retention", "quote")
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ct = d["clause_text"]
        q = d["quote"]
        if not isinstance(ct, str) or len(ct) == 0 or len(ct) > 4000:
            return u.inv(tid, "E_TEXT")
        io = d["input_owner"]
        oo = d["output_owner"]
        tm = d["training_mode"]
        ts = d["telemetry_scope"]
        for v, ok in ((io, ("customer", "vendor", "shared")), (oo, ("customer", "vendor", "shared")), (tm, ("prohibited", "opt_out_available", "permitted")), (ts, ("none", "aggregated_anonymized", "account_metadata", "content"))):
            if not isinstance(v, str) or v not in ok:
                return u.inv(tid, "E_ENUM")
        zr = d["zero_retention"]
        if type(zr) is not bool:
            return u.inv(tid, "E_BOOL")
        if not isinstance(q, str) or len(q) == 0 or len(q) > 500 or q not in ct:
            return u.inv(tid, "E_QUOTE")
        return {"task_id": tid, "status": "valid", "clause_text": ct, "input_owner": io, "output_owner": oo, "training_mode": tm, "telemetry_scope": ts, "zero_retention": zr, "quote": q}

    def fn_sub(tid, d, u):
        req = ("contract_text", "contract_sum_cents", "retainage_bps", "lien_waiver_type", "substantial_completion", "flow_down_clauses", "quote")
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ct = d["contract_text"]
        q = d["quote"]
        if not isinstance(ct, str) or len(ct) == 0 or len(ct) > 5000:
            return u.inv(tid, "E_TEXT")
        if not isinstance(q, str) or len(q) == 0 or len(q) > 500 or q not in ct:
            return u.inv(tid, "E_QUOTE")
        total = u.int_in(d["contract_sum_cents"], 0, 1000000000000)
        if total is None:
            return u.inv(tid, "E_SUM")
        bps = u.int_in(d["retainage_bps"], 0, 10000)
        if bps is None:
            return u.inv(tid, "E_PCT")
        lw = d["lien_waiver_type"]
        if not isinstance(lw, str) or lw not in ("conditional", "unconditional", "not_required"):
            return u.inv(tid, "E_ENUM")
        sd = d["substantial_completion"]
        if not isinstance(sd, str):
            return u.inv(tid, "E_DATE")
        day = u.parse_date(sd)
        if day is None:
            return u.inv(tid, "E_DATE")
        fc = d["flow_down_clauses"]
        if not isinstance(fc, list) or len(fc) > 20:
            return u.inv(tid, "E_FLOW")
        for x in fc:
            if not isinstance(x, str) or len(x) == 0 or len(x) > 80:
                return u.inv(tid, "E_FLOW")
        hold = u.div_he(total * bps, 10000)
        return {"task_id": tid, "status": "valid", "contract_text": ct, "contract_sum_cents": total, "retainage_bps": bps, "lien_waiver_type": lw, "substantial_completion": day.isoformat(), "flow_down_clauses": list(fc), "quote": q, "retainage_holdback_cents": hold}

    def fn_cite(tid, d, u):
        req = ("state", "case_name", "official_cite", "regional_cite", "court_abbr", "year")
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rules = {"NY": ("N.Y. App. Div.", "N.Y.", "N.Y.S."), "CA": ("Cal. Ct. App.", "Cal.", "Cal."), "TX": ("Tex. App.", "Tex.", "S.W."), "FL": ("Fla. Dist. Ct. App.", "Fla.", "So.")}
        st = d["state"]
        if not isinstance(st, str) or st not in rules:
            return u.inv(tid, "E_STATE")
        court = d["court_abbr"]
        if not isinstance(court, str) or court != rules[st][0]:
            return u.inv(tid, "E_COURT")
        cn = d["case_name"]
        off = d["official_cite"]
        reg = d["regional_cite"]
        for v in (cn, off, reg):
            if not isinstance(v, str) or len(v) == 0 or len(v) > 120:
                return u.inv(tid, "E_CITE")
        yr = u.int_in(d["year"], 1700, 2100)
        if yr is None:
            return u.inv(tid, "E_YEAR")
        cn2 = " ".join(cn.split())
        off2 = " ".join(off.split())
        reg2 = " ".join(reg.split())
        if len(cn2) == 0 or len(off2) == 0 or len(reg2) == 0:
            return u.inv(tid, "E_CITE")
        fmt = f"{cn2}, {off2}, {reg2} ({court} {yr})"
        return {"task_id": tid, "status": "valid", "state": st, "case_name": cn2, "official_cite": off2, "regional_cite": reg2, "court_abbr": court, "year": yr, "formatted_citation": fmt, "parallel_cites": [off2, reg2]}

    def fn_amend(tid, d, u):
        req = ("base_text", "base_fee_cents", "base_cap_cents", "base_term_end", "amendments")
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        bt = d["base_text"]
        if not isinstance(bt, str) or len(bt) == 0 or len(bt) > 2000:
            return u.inv(tid, "E_TEXT")
        bfee = u.int_in(d["base_fee_cents"], 0, 10000000000000)
        if bfee is None:
            return u.inv(tid, "E_INT")
        bcap = u.int_in(d["base_cap_cents"], 0, 10000000000000)
        if bcap is None:
            return u.inv(tid, "E_INT")
        btd = d["base_term_end"]
        if not isinstance(btd, str):
            return u.inv(tid, "E_DATE")
        bday = u.parse_date(btd)
        if bday is None:
            return u.inv(tid, "E_DATE")
        ams = d["amendments"]
        if not isinstance(ams, list) or len(ams) > 20:
            return u.inv(tid, "E_AMEND")
        rows = []
        for am in ams:
            if not isinstance(am, dict):
                return u.inv(tid, "E_AMEND")
            n = u.int_in(am.get("n"), 1, 1000)
            if n is None:
                return u.inv(tid, "E_AMEND")
            rows.append((n, am))
        ns = [x[0] for x in rows]
        if sorted(ns) != list(range(1, len(rows) + 1)):
            return u.inv(tid, "E_AMEND")
        rows.sort(key=lambda x: x[0])
        fee = bfee
        cap = bcap
        term = bday
        fref = "Base"
        cref = "Base"
        tref = "Base"
        out_ams = []
        for n, am in rows:
            item = {"n": n}
            if "fee_cents" in am and am["fee_cents"] is not None:
                v = u.int_in(am["fee_cents"], 0, 10000000000000)
                if v is None:
                    return u.inv(tid, "E_AMEND")
                fee = v
                fref = f"Amendment {n}"
                item["fee_cents"] = v
            if "cap_cents" in am and am["cap_cents"] is not None:
                v = u.int_in(am["cap_cents"], 0, 10000000000000)
                if v is None:
                    return u.inv(tid, "E_AMEND")
                cap = v
                cref = f"Amendment {n}"
                item["cap_cents"] = v
            if "term_end" in am and am["term_end"] is not None:
                td = am["term_end"]
                if not isinstance(td, str):
                    return u.inv(tid, "E_DATE")
                day = u.parse_date(td)
                if day is None:
                    return u.inv(tid, "E_DATE")
                if day < term:
                    return u.inv(tid, "E_TERM")
                term = day
                tref = f"Amendment {n}"
                item["term_end"] = day.isoformat()
            out_ams.append(item)
        return {"task_id": tid, "status": "valid", "base_text": bt, "base_fee_cents": bfee, "base_cap_cents": bcap, "base_term_end": bday.isoformat(), "amendments": out_ams, "fee_cents": fee, "cap_cents": cap, "term_end": term.isoformat(), "fee_ref": fref, "cap_ref": cref, "term_end_ref": tref}

    def fn_bbwa(tid, d, u):
        req = ("cp1_mills", "a_shares", "b_shares", "c_shares", "classes")
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cp1 = u.int_in(d["cp1_mills"], 1, 1000000000)
        a = u.int_in(d["a_shares"], 0, 1000000000000)
        b = u.int_in(d["b_shares"], 0, 1000000000000)
        c = u.int_in(d["c_shares"], 0, 1000000000000)
        if cp1 is None or a is None or b is None or c is None:
            return u.inv(tid, "E_INT")
        if a + b <= 0 or a + c <= 0:
            return u.inv(tid, "E_MATH")
        cls = d["classes"]
        if not isinstance(cls, list) or len(cls) > 20:
            return u.inv(tid, "E_CLASS")
        rows = []
        for x in cls:
            if not isinstance(x, dict):
                return u.inv(tid, "E_CLASS")
            nm = x.get("name")
            sh = u.int_in(x.get("shares"), 0, 1000000000000)
            pr = u.int_in(x.get("price_mills"), 1, 1000000000)
            pf = u.int_in(x.get("pref_mills"), 1, 1000000000000)
            if not isinstance(nm, str) or len(nm) == 0 or len(nm) > 40 or sh is None or pr is None or pf is None:
                return u.inv(tid, "E_CLASS")
            rows.append((nm, sh, pr, pf))
        rows.sort()
        num = cp1 * (a + b)
        den = a + c
        cp2m = u.div_he(num, den)
        cp2u = u.div_he(num * 1000, den)
        if cp2m <= 0:
            return u.inv(tid, "E_MATH")
        outc = []
        for nm, sh, pr, pf in rows:
            cnum = pr * (a + b)
            cm = u.div_he(cnum, den)
            if cm <= 0:
                return u.inv(tid, "E_MATH")
            ratio = u.div_he(pf * 1000000, cm)
            outc.append({"name": nm, "shares": sh, "price_mills": pr, "pref_mills": pf, "cp2_mills": cm, "ratio_micros": ratio})
        return {"task_id": tid, "status": "valid", "cp1_mills": cp1, "a_shares": a, "b_shares": b, "c_shares": c, "classes": outc, "cp2_num": num, "cp2_den": den, "cp2_mills": cp2m, "cp2_micros": cp2u}

    RENDER_FNS = {
        "leg-ai-training-optout-clause": fn_ai,
        "leg-aia-subcontract-retainage": fn_sub,
        "leg-alwd-parallel-cite-format": fn_cite,
        "leg-amendment-chain-rollup": fn_amend,
        "leg-antidilution-bbwa-calc": fn_bbwa,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_bipa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        allowed = ("written_release", "informed_writing", "purpose_duration", "destruction_schedule", "no_sale_profit")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_value")
        miss = sorted(k for k in allowed if k not in d)
        if miss:
            return u.need(tid, miss)
        for k in allowed:
            if type(d[k]) is not bool:
                return u.inv(tid, "invalid_value")
        passed = 0
        for k in allowed:
            if d[k] is True:
                passed += 1
        return {"task_id": tid, "status": "valid", "compliant": passed == 5, "passed": passed, "total": 5}

    def fn_render_case(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        allowed = ("case_name", "volume", "reporter", "page", "pinpoint", "court", "year")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_value")
        req = ("case_name", "volume", "reporter", "page", "year")
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        if type(d["case_name"]) is not str or not d["case_name"].strip():
            return u.inv(tid, "invalid_value")
        if type(d["reporter"]) is not str or not d["reporter"].strip():
            return u.inv(tid, "invalid_value")
        vol = u.int_in(d["volume"], 1, 9999)
        pg = u.int_in(d["page"], 1, 99999)
        yr = u.int_in(d["year"], 1600, 2200)
        if vol is None or pg is None or yr is None:
            return u.inv(tid, "invalid_value")
        pin = d.get("pinpoint", "")
        court = d.get("court", "")
        if type(pin) is not str or type(court) is not str:
            return u.inv(tid, "invalid_value")
        name = " ".join(d["case_name"].split())
        rep = " ".join(d["reporter"].split())
        pin = " ".join(pin.split())
        court = " ".join(court.split())
        if pin and any(c not in "0123456789-, " for c in pin):
            return u.inv(tid, "invalid_value")
        cite = name + ", " + str(vol) + " " + rep + " " + str(pg)
        if pin:
            cite += ", " + pin
        if court:
            cite += " (" + court + " " + str(yr) + ")"
        else:
            cite += " (" + str(yr) + ")"
        return {"task_id": tid, "status": "valid", "citation": cite}

    def fn_render_const_ucc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        allowed = ("kind", "article", "amendment", "series", "section", "state", "title")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_value")
        if "kind" not in d:
            return u.need(tid, ["kind"])
        kind = d["kind"]
        if type(kind) is not str or kind not in ("const", "restatement", "ucc"):
            return u.inv(tid, "invalid_value")
        for k in ("article", "amendment", "series", "section", "state", "title"):
            if k in d and type(d[k]) is not str:
                return u.inv(tid, "invalid_value")
        if kind == "const":
            a = d.get("article")
            m = d.get("amendment")
            if a is None and m is None:
                return u.need(tid, ["amendment", "article"])
            if a is not None and m is not None:
                return u.inv(tid, "invalid_value")
            r = (a if a is not None else m).strip().upper()
            if not r or any(c not in "IVXLCDM" for c in r):
                return u.inv(tid, "invalid_value")
            sec = d.get("section")
            if sec is not None:
                if not sec or any(c not in "0123456789" for c in sec):
                    return u.inv(tid, "invalid_value")
            cite = ("U.S. Const. art. " if a is not None else "U.S. Const. amend. ") + r
            if sec is not None:
                cite += ", § " + sec
            return {"task_id": tid, "status": "valid", "kind": kind, "citation": cite}
        if kind == "restatement":
            ser = d.get("series")
            sec = d.get("section")
            miss = []
            if ser is None:
                miss.append("series")
            if sec is None:
                miss.append("section")
            if miss:
                return u.need(tid, sorted(miss))
            if ser not in ("Second", "Third"):
                return u.inv(tid, "invalid_value")
            sec = sec.strip()
            if not sec or any(c not in "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-." for c in sec):
                return u.inv(tid, "invalid_value")
            title = d.get("title")
            if title is not None:
                title = title.strip()
                if not title:
                    return u.inv(tid, "invalid_value")
                cite = "Restatement (" + ser + ") of " + title + " § " + sec
            else:
                cite = "Restatement (" + ser + ") § " + sec
            return {"task_id": tid, "status": "valid", "kind": kind, "citation": cite}
        st = d.get("state")
        sec = d.get("section")
        miss = []
        if st is None:
            miss.append("state")
        if sec is None:
            miss.append("section")
        if miss:
            return u.need(tid, sorted(miss))
        st = st.strip()
        sec = sec.strip()
        if not st or not sec:
            return u.inv(tid, "invalid_value")
        if any(c not in "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-" for c in sec):
            return u.inv(tid, "invalid_value")
        return {"task_id": tid, "status": "valid", "kind": kind, "citation": st + " U.C.C. § " + sec}

    def fn_render_legis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        allowed = ("source_type", "chamber", "number", "congress", "volume", "page", "page_prefix", "daily", "date", "year")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_value")
        if "source_type" not in d:
            return u.need(tid, ["source_type"])
        st = d["source_type"]
        if type(st) is not str or st not in ("bill", "record", "report", "fedreg"):
            return u.inv(tid, "invalid_value")
        for k in ("chamber", "page_prefix", "date"):
            if k in d and type(d[k]) is not str:
                return u.inv(tid, "invalid_value")
        if "daily" in d and type(d["daily"]) is not bool:
            return u.inv(tid, "invalid_value")
        if st == "bill":
            req = ("chamber", "number", "congress", "year")
            miss = sorted(k for k in req if k not in d)
            if miss:
                return u.need(tid, miss)
            ch = d["chamber"]
            if ch not in ("H.R.", "S."):
                return u.inv(tid, "invalid_value")
            num = u.int_in(d["number"], 1, 99999)
            con = u.int_in(d["congress"], 1, 200)
            yr = u.int_in(d["year"], 1600, 2200)
            if num is None or con is None or yr is None:
                return u.inv(tid, "invalid_value")
            m100, m10 = con % 100, con % 10
            if 10 <= m100 <= 20:
                suf = "th"
            elif m10 == 1:
                suf = "st"
            elif m10 == 2:
                suf = "nd"
            elif m10 == 3:
                suf = "rd"
            else:
                suf = "th"
            return {"task_id": tid, "status": "valid", "source_type": st, "citation": ch + " " + str(num) + ", " + str(con) + suf + " Cong. (" + str(yr) + ")"}
        if st == "report":
            req = ("chamber", "congress", "number", "year")
            miss = sorted(k for k in req if k not in d)
            if miss:
                return u.need(tid, miss)
            ch = d["chamber"]
            if ch not in ("H.R.", "S."):
                return u.inv(tid, "invalid_value")
            num = u.int_in(d["number"], 1, 99999)
            con = u.int_in(d["congress"], 1, 200)
            yr = u.int_in(d["year"], 1600, 2200)
            if num is None or con is None or yr is None:
                return u.inv(tid, "invalid_value")
            pref = "H.R. Rep. No." if ch == "H.R." else "S. Rep. No."
            return {"task_id": tid, "status": "valid", "source_type": st, "citation": pref + " " + str(con) + "-" + str(num) + " (" + str(yr) + ")"}
        req = ("volume", "page")
        miss = sorted(k for k in req if k not in d)
        if miss:
            return u.need(tid, miss)
        vol = u.int_in(d["volume"], 1, 9999)
        pg = u.int_in(d["page"], 1, 999999)
        if vol is None or pg is None:
            return u.inv(tid, "invalid_value")
        if st == "record":
            daily = d.get("daily", False)
            if daily:
                if "date" not in d:
                    return u.need(tid, ["date"])
                dt = u.parse_date(d["date"])
                if dt is None:
                    return u.inv(tid, "invalid_value")
                tail = " (daily ed. " + dt.isoformat() + ")"
            else:
                if "year" not in d:
                    return u.need(tid, ["year"])
                yr = u.int_in(d["year"], 1600, 2200)
                if yr is None:
                    return u.inv(tid, "invalid_value")
                tail = " (" + str(yr) + ")"
            pref = d.get("page_prefix", "")
            if pref:
                if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ" for c in pref):
                    return u.inv(tid, "invalid_value")
                pref = pref.upper()
            return {"task_id": tid, "status": "valid", "source_type": st, "citation": str(vol) + " Cong. Rec. " + pref + str(pg) + tail}
        if "date" in d:
            dt = u.parse_date(d["date"])
            if dt is None:
                return u.inv(tid, "invalid_value")
            months = ("Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")
            tail = " (" + months[dt.month - 1] + " " + str(dt.day) + ", " + str(dt.year) + ")"
        else:
            if "year" not in d:
                return u.need(tid, ["date", "year"])
            yr = u.int_in(d["year"], 1600, 2200)
            if yr is None:
                return u.inv(tid, "invalid_value")
            tail = " (" + str(yr) + ")"
        return {"task_id": tid, "status": "valid", "source_type": st, "citation": str(vol) + " Fed. Reg. " + str(pg) + tail}

    def fn_render_shortcite(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        if any(k not in ("entries",) for k in d):
            return u.inv(tid, "invalid_value")
        if "entries" not in d:
            return u.need(tid, ["entries"])
        arr = d["entries"]
        if type(arr) is not list or len(arr) < 1 or len(arr) > 50:
            return u.inv(tid, "invalid_value")
        norm = []
        for it in arr:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_value")
            if any(k not in ("fn", "type", "cite", "anchor") for k in it):
                return u.inv(tid, "invalid_value")
            if "fn" not in it or "type" not in it:
                return u.inv(tid, "invalid_value")
            fn = u.int_in(it["fn"], 1, 9999)
            typ = it["type"]
            if fn is None or type(typ) is not str or typ not in ("full", "hereinafter", "id", "supra", "short"):
                return u.inv(tid, "invalid_value")
            cite = it.get("cite", "")
            anchor = it.get("anchor", "")
            if type(cite) is not str or type(anchor) is not str:
                return u.inv(tid, "invalid_value")
            cite = " ".join(cite.split())
            anchor = " ".join(anchor.split())
            if typ in ("full", "hereinafter") and not cite:
                return u.inv(tid, "invalid_value")
            if typ in ("hereinafter", "supra", "short") and not anchor:
                return u.inv(tid, "invalid_value")
            if typ == "full" and not anchor:
                anchor = cite
            norm.append((fn, typ, cite, anchor))
        counts = {}
        for fn, typ, cite, anchor in norm:
            counts[fn] = counts.get(fn, 0) + 1
        anchors = {}
        id_err = 0
        prox = 0
        anc = 0
        for i, (fn, typ, cite, anchor) in enumerate(norm):
            if typ in ("full", "hereinafter"):
                anchors[anchor] = fn
                if typ == "full":
                    anchors[cite] = fn
            elif typ == "id":
                if i == 0 or counts.get(norm[i - 1][0], 0) != 1:
                    id_err += 1
            elif anchor not in anchors:
                anc += 1
            else:
                gap = fn - anchors[anchor]
                if gap < 0 or gap > 5:
                    prox += 1
        ok = id_err == 0 and prox == 0 and anc == 0
        return {"task_id": tid, "status": "valid", "ok": ok, "id_errors": id_err, "proximity_errors": prox, "anchor_errors": anc, "checked": len(norm)}

    RENDER_FNS = {
        "leg-bipa-biometric-policy-lint": fn_render_bipa,
        "leg-bluebook-case-cite-norm": fn_render_case,
        "leg-bluebook-const-ucc-format": fn_render_const_ucc,
        "leg-bluebook-legis-history-fmt": fn_render_legis,
        "leg-bluebook-shortcite-id-lint": fn_render_shortcite,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_treaty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("kind", "name", "date") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        kind = d.get("kind")
        if not isinstance(kind, str) or kind not in ("treaty", "un_resolution", "icj", "ecthr"):
            return u.inv(tid, "bad_kind")
        name = u.str_id(d.get("name"), 120)
        if name is None:
            return u.inv(tid, "bad_name")
        dt = u.parse_date(d.get("date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        if kind == "treaty":
            miss2 = [k for k in ("series", "volume") if k not in d or d[k] is None]
            if miss2:
                return u.need(tid, miss2)
            vol = u.int_in(d.get("volume"), 1, 100000)
            if vol is None:
                return u.inv(tid, "bad_volume")
            series = d.get("series")
            if not isinstance(series, str) or series not in ("UST", "UNTS", "ILM", "TIAS"):
                return u.inv(tid, "bad_series")
            cit = name + ", " + dt.isoformat() + ", " + str(vol) + " " + series + " (" + str(dt.year) + ")"
        elif kind == "un_resolution":
            cit = name + ", U.N. Doc., " + dt.isoformat() + " (" + str(dt.year) + ")"
        elif kind == "icj":
            cit = name + " (I.C.J. " + dt.isoformat() + ")"
        else:
            cit = name + " (Eur. Ct. H.R. " + dt.isoformat() + ")"
        return {"task_id": tid, "status": "valid", "kind": kind, "citation": cit, "date_iso": dt.isoformat(), "year": dt.year, "month": dt.month, "day": dt.day, "rule": "21"}

    def fn_render_usc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("kind", "title", "section", "year") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        kind = d.get("kind")
        if not isinstance(kind, str) or kind not in ("usc", "cfr", "pub_l"):
            return u.inv(tid, "bad_kind")
        title = u.int_in(d.get("title"), 1, 54)
        if title is None:
            return u.inv(tid, "bad_title")
        if kind == "cfr" and title > 50:
            return u.inv(tid, "bad_cfr_title")
        sec_raw = u.str_id(d.get("section"), 24)
        if sec_raw is None or not sec_raw.isascii() or not sec_raw.isdigit():
            return u.inv(tid, "bad_section")
        sec_int = int(sec_raw)
        if sec_int < 1 or sec_int > 99999:
            return u.inv(tid, "bad_section")
        sec = str(sec_int)
        sub = ""
        raw_sub = d.get("subsection")
        if raw_sub is not None:
            if not isinstance(raw_sub, str) or len(raw_sub) == 0 or len(raw_sub) > 24:
                return u.inv(tid, "bad_subsection")
            for ch in raw_sub:
                if ch not in "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ()-.":
                    return u.inv(tid, "bad_subsection")
            sub = raw_sub if raw_sub.startswith("(") else "(" + raw_sub + ")"
        year = u.int_in(d.get("year"), 1900, 2100)
        if year is None:
            return u.inv(tid, "bad_year")
        if kind == "usc":
            cit = str(title) + " U.S.C. § " + sec + sub + " (" + str(year) + ")"
        elif kind == "cfr":
            cit = str(title) + " C.F.R. § " + sec + sub + " (" + str(year) + ")"
        else:
            cit = "Pub. L. No. " + str(title) + "-" + sec + " (" + str(year) + ")"
        return {"task_id": tid, "status": "valid", "kind": kind, "title": title, "section": sec, "subsection": sub, "year": year, "citation": cit}

    def fn_render_board(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("notice_hours", "min_hours", "waiver_signed", "present", "quorum_required") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        notice = u.int_in(d.get("notice_hours"), 0, 10000)
        if notice is None:
            return u.inv(tid, "bad_notice")
        minh = u.int_in(d.get("min_hours"), 0, 10000)
        if minh is None:
            return u.inv(tid, "bad_min")
        wa = d.get("waiver_signed")
        if not isinstance(wa, bool):
            return u.inv(tid, "bad_waiver")
        present = u.int_in(d.get("present"), 0, 1000)
        if present is None:
            return u.inv(tid, "bad_present")
        quorum = u.int_in(d.get("quorum_required"), 1, 1000)
        if quorum is None:
            return u.inv(tid, "bad_quorum")
        interested = 0
        if "interested" in d and d["interested"] is not None:
            interested = u.int_in(d.get("interested"), 0, 1000)
            if interested is None:
                return u.inv(tid, "bad_interested")
        recused = 0
        if "recused" in d and d["recused"] is not None:
            recused = u.int_in(d.get("recused"), 0, 1000)
            if recused is None:
                return u.inv(tid, "bad_recused")
        notice_ok = bool(wa) or notice >= minh
        quorum_ok = present >= quorum
        recusal_ok = recused >= interested and interested <= present
        flags = []
        if not notice_ok:
            flags.append("late_notice")
        if not quorum_ok:
            flags.append("no_quorum")
        if not recusal_ok:
            flags.append("unrecused_interest")
        flags_str = ",".join(flags)
        return {"task_id": tid, "status": "valid", "notice_ok": notice_ok, "waiver_used": wa, "notice_hours": notice, "min_hours": minh, "notice_margin_hours": notice - minh, "quorum_ok": quorum_ok, "present": present, "quorum_required": quorum, "quorum_margin": present - quorum, "recusal_ok": recusal_ok, "interested": interested, "recused": recused, "flags": flags_str, "meeting_valid": notice_ok and quorum_ok and recusal_ok}

    def fn_render_bpo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("benchmark_months", "panel_size", "quartile", "dispute_days", "selection", "source_text", "quote") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        bm = u.int_in(d.get("benchmark_months"), 1, 120)
        if bm is None:
            return u.inv(tid, "bad_benchmark_months")
        ps = u.int_in(d.get("panel_size"), 1, 9)
        if ps is None:
            return u.inv(tid, "bad_panel_size")
        q = u.int_in(d.get("quartile"), 1, 4)
        if q is None:
            return u.inv(tid, "bad_quartile")
        dd = u.int_in(d.get("dispute_days"), 1, 365)
        if dd is None:
            return u.inv(tid, "bad_dispute_days")
        sel = u.str_id(d.get("selection"), 24)
        if sel is None or sel not in ("independent", "mutual"):
            return u.inv(tid, "bad_selection")
        src = u.str_id(d.get("source_text"), 200)
        if src is None:
            return u.inv(tid, "bad_source")
        quote = u.str_id(d.get("quote"), 200)
        if quote is None:
            return u.inv(tid, "bad_quote")
        if quote not in src:
            return u.inv(tid, "quote_not_grounded")
        return {"task_id": tid, "status": "valid", "benchmark_months": bm, "panel_size": ps, "selection": sel, "independent_benchmarker": sel == "independent", "peer_quartile": q, "dispute_window_days": dd, "quote_grounded": True}

    def fn_render_brand(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("mark", "mark_status", "countries", "symbol", "usage") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        mark = u.str_id(d.get("mark"), 80)
        if mark is None:
            return u.inv(tid, "bad_mark")
        st = u.str_id(d.get("mark_status"), 20)
        if st is None or st not in ("registered", "pending"):
            return u.inv(tid, "bad_status")
        c_raw = u.str_id(d.get("countries"), 120)
        if c_raw is None or c_raw.strip() == "":
            return u.inv(tid, "bad_countries")
        valid_codes = ("US", "EU", "GB", "JP", "CA", "AU", "CN")
        seen = []
        for c in c_raw.split(","):
            cc = c.strip()
            if cc not in valid_codes:
                return u.inv(tid, "bad_country")
            if cc in seen:
                return u.inv(tid, "bad_country")
            seen.append(cc)
        if len(seen) == 0:
            return u.inv(tid, "bad_countries")
        sym = u.str_id(d.get("symbol"), 8)
        if sym is None or sym not in ("(R)", "(TM)"):
            return u.inv(tid, "bad_symbol")
        usage = u.str_id(d.get("usage"), 200)
        if usage is None:
            return u.inv(tid, "bad_usage")
        expected = "(R)" if st == "registered" else "(TM)"
        symbol_ok = sym == expected
        per_country = ",".join(cc + ":" + expected for cc in seen)
        found = None
        idx = -1
        v1 = mark + sym
        v2 = mark + " " + sym
        if v1 in usage:
            found = v1
            idx = usage.find(v1)
        elif v2 in usage:
            found = v2
            idx = usage.find(v2)
        adjective_ok = False
        if found is not None:
            rest = usage[idx + len(found):].strip()
            if len(rest) > 0 and rest[0].isalpha():
                adjective_ok = True
        alterations_ok = usage.count(mark) == 1
        compliant = symbol_ok and adjective_ok and alterations_ok
        return {"task_id": tid, "status": "valid", "mark": mark, "mark_status": st, "expected_symbol": expected, "per_country_symbols": per_country, "symbol_ok": symbol_ok, "adjective_ok": adjective_ok, "alterations_ok": alterations_ok, "compliant": compliant}

    RENDER_FNS = {
        "leg-bluebook-treaty-icj-format": fn_render_treaty,
        "leg-bluebook-usc-cfr-format": fn_render_usc,
        "leg-board-notice-quorum-audit": fn_render_board,
        "leg-bpo-benchmarking-extract": fn_render_bpo,
        "leg-brand-usage-trademark-qa": fn_render_brand,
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
