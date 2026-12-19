#!/usr/bin/env python3
"""Clean-room independent verifier for foia-request-tracker."""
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
    def check_foia(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        av = d.get("as_of")
        if "as_of" not in d or av is None or (isinstance(av, str) and av == ""):
            return u.need(tid, ["as_of"])
        if not isinstance(av, str):
            return u.inv(tid, "invalid_input")
        as_of = u.parse_date(av)
        if as_of is None:
            return u.inv(tid, "invalid_input")
        jv = d.get("requests")
        cv = d.get("requests_csv")
        use_json = "requests" in d and jv is not None and jv != ""
        use_csv = "requests_csv" in d and cv is not None and cv != ""
        rows = []
        if use_json:
            if not isinstance(jv, list):
                return u.inv(tid, "invalid_input")
            for item in jv:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                rid = u.str_id(item.get("id"))
                fr = item.get("filed")
                if rid is None or not isinstance(fr, str):
                    return u.inv(tid, "invalid_input")
                fd = u.parse_date(fr)
                td = u.int_in(item.get("toll_days"), 0, 365)
                if fd is None or td is None:
                    return u.inv(tid, "invalid_input")
                rows.append((rid, fd, td))
        elif use_csv:
            if not isinstance(cv, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(cv, ("id", "filed", "toll_days"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "invalid_input")
                if not isinstance(r[0], str) or not isinstance(r[1], str) or not isinstance(r[2], str):
                    return u.inv(tid, "invalid_input")
                rid = u.str_id(r[0])
                fd = u.parse_date(r[1])
                td = u.csv_int(r[2], 0, 365)
                if rid is None or fd is None or td is None:
                    return u.inv(tid, "invalid_input")
                rows.append((rid, fd, td))
        else:
            return u.need(tid, ["requests"])
        rows.sort(key=lambda x: x[0])
        result = []
        late = 0
        for rid, fd, td in rows:
            x = fd
            k = 0
            limit = 20 + td
            while k < limit:
                x += timedelta(days=1)
                if x.weekday() < 5:
                    k += 1
            due = x
            y = due
            k = 0
            while k < 30:
                y += timedelta(days=1)
                if y.weekday() < 5:
                    k += 1
            appeal = y
            flag = "overdue" if as_of > due else "on_time"
            late += 1 if flag == "overdue" else 0
            result.append({"id": rid, "response_due": due.isoformat(), "appeal_deadline": appeal.isoformat(), "status": flag, "appeal_overdue": as_of > appeal})
        return {"task_id": tid, "status": "valid", "count": len(result), "overdue": late, "requests": result}

    def check_hipaa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent_fields = []
        for f in ("text", "breach_days"):
            v = d.get(f)
            if f not in d or v is None or (isinstance(v, str) and v == ""):
                absent_fields.append(f)
        if absent_fields:
            return u.need(tid, absent_fields)
        text = d.get("text")
        if not isinstance(text, str):
            return u.inv(tid, "invalid_input")
        days = u.int_in(d.get("breach_days"), 1, 120)
        if days is None:
            return u.inv(tid, "invalid_input")
        low = text.lower()
        flags = {
            "permitted_uses": "permitted use" in low,
            "safeguards": "safeguard" in low,
            "breach_notice": "breach" in low,
            "subcontractor_flowdown": "subcontractor" in low and ("flow" in low or "same" in low or "at least as protective" in low),
            "return_destroy": ("return" in low and "destroy" in low) or "return or destroy" in low,
        }
        absent = sorted([k for k in flags if not flags[k]])
        return {"task_id": tid, "status": "valid", "clauses": flags, "missing": absent, "breach_days": days, "breach_ok": days <= 60, "complete": len(absent) == 0}

    def check_vpat(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent_fields = []
        for f in ("text", "issued", "vpat_days", "p1_days", "p2_days"):
            v = d.get(f)
            if f not in d or v is None or (isinstance(v, str) and v == ""):
                absent_fields.append(f)
        if absent_fields:
            return u.need(tid, absent_fields)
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

    def check_affiliate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent_fields = []
        for f in ("msa_id", "parent_id", "joinders", "cap_mode", "cap_amount"):
            v = d.get(f)
            if f not in d or v is None or (isinstance(v, str) and v == ""):
                absent_fields.append(f)
        if absent_fields:
            return u.need(tid, absent_fields)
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
        rows = []
        for item in joinders_raw:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            entity = u.str_id(item.get("entity"))
            parent = u.str_id(item.get("parent"))
            if entity is None or parent is None:
                return u.inv(tid, "invalid_input")
            av = item.get("addendum")
            if av is None or (isinstance(av, str) and av == ""):
                addendum = ""
            elif not isinstance(av, str):
                return u.inv(tid, "invalid_input")
            else:
                addendum = u.str_id(av)
                if addendum is None:
                    return u.inv(tid, "invalid_input")
            rows.append((entity, parent, addendum))
        entities = [e for e, p, a in rows]
        entity_set = set(entities)
        tree_ok = len(entity_set) == len(entities)
        if tree_ok:
            for entity, parent, addendum in rows:
                if parent == entity or (parent != parent_id and parent not in entity_set):
                    tree_ok = False
                    break
        if tree_ok:
            pmap = {}
            for entity, parent, addendum in rows:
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
        addenda = sorted([a for e, p, a in rows if a != ""])
        member_count = len(entities)
        total_cap = cap_amount if mode_raw == "aggregate" else cap_amount * member_count
        return {"task_id": tid, "status": "valid", "msa_id": msa_id, "parent_id": parent_id, "tree_ok": tree_ok, "member_count": member_count, "cap_mode": mode_raw, "cap_amount": cap_amount, "total_cap": total_cap, "addenda": addenda, "addenda_count": len(addenda)}

    def check_agm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent_fields = []
        for f in ("agm_date", "record_date", "shares_outstanding", "quorum_shares"):
            v = d.get(f)
            if f not in d or v is None or (isinstance(v, str) and v == ""):
                absent_fields.append(f)
        if absent_fields:
            return u.need(tid, absent_fields)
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
        jv = d.get("ballots")
        cv = d.get("ballots_csv")
        use_json = "ballots" in d and jv is not None and jv != ""
        use_csv = "ballots_csv" in d and cv is not None and cv != ""
        fv = av = abv = bnv = 0
        allowed = ("for", "against", "abstain", "broker_nonvote")
        if use_json:
            if not isinstance(jv, list):
                return u.inv(tid, "invalid_input")
            for item in jv:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                holder = u.str_id(item.get("holder"))
                sh = u.int_in(item.get("shares"), 0, 1000000000)
                vote = item.get("vote")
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
        elif use_csv:
            if not isinstance(cv, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(cv, ("holder", "shares", "vote"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "invalid_input")
                if not isinstance(r[0], str) or not isinstance(r[1], str) or not isinstance(r[2], str):
                    return u.inv(tid, "invalid_input")
                holder = u.str_id(r[0])
                sh = u.csv_int(r[1], 0, 1000000000)
                vote = r[2]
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

    CHECK_FNS = {
        "foia-request-tracker": check_foia,
        "hipaa-baa-clause-check": check_hipaa,
        "leg-accessibility-vpat-clause": check_vpat,
        "leg-affiliate-joinder-lineage": check_affiliate,
        "leg-agm-proxy-inspector-tally": check_agm,
    }
    return CHECK_FNS


def _init_b1():
    def chk_ai(tid, d, u):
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
        if not isinstance(q, str) or len(q) == 0 or len(q) > 500 or q not in ct:
            return u.inv(tid, "E_QUOTE")
        if not isinstance(d["input_owner"], str) or d["input_owner"] not in ("customer", "vendor", "shared"):
            return u.inv(tid, "E_ENUM")
        if not isinstance(d["output_owner"], str) or d["output_owner"] not in ("customer", "vendor", "shared"):
            return u.inv(tid, "E_ENUM")
        if not isinstance(d["training_mode"], str) or d["training_mode"] not in ("prohibited", "opt_out_available", "permitted"):
            return u.inv(tid, "E_ENUM")
        if not isinstance(d["telemetry_scope"], str) or d["telemetry_scope"] not in ("none", "aggregated_anonymized", "account_metadata", "content"):
            return u.inv(tid, "E_ENUM")
        if type(d["zero_retention"]) is not bool:
            return u.inv(tid, "E_BOOL")
        return {"task_id": tid, "status": "valid", "clause_text": ct, "input_owner": d["input_owner"], "output_owner": d["output_owner"], "training_mode": d["training_mode"], "telemetry_scope": d["telemetry_scope"], "zero_retention": d["zero_retention"], "quote": q}

    def chk_sub(tid, d, u):
        req = ("contract_text", "contract_sum_cents", "retainage_bps", "lien_waiver_type", "substantial_completion", "flow_down_clauses", "quote")
        if not isinstance(d, dict):
            return u.inv(tid, "E_INPUT")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ct = d["contract_text"]
        if not isinstance(ct, str) or len(ct) == 0 or len(ct) > 5000:
            return u.inv(tid, "E_TEXT")
        q = d["quote"]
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
        for item in fc:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 80:
                return u.inv(tid, "E_FLOW")
        return {"task_id": tid, "status": "valid", "contract_text": ct, "contract_sum_cents": total, "retainage_bps": bps, "lien_waiver_type": lw, "substantial_completion": day.isoformat(), "flow_down_clauses": list(fc), "quote": q, "retainage_holdback_cents": u.div_he(total * bps, 10000)}

    def chk_cite(tid, d, u):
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
        vals = (d["case_name"], d["official_cite"], d["regional_cite"])
        for v in vals:
            if not isinstance(v, str) or len(v) == 0 or len(v) > 120:
                return u.inv(tid, "E_CITE")
        yr = u.int_in(d["year"], 1700, 2100)
        if yr is None:
            return u.inv(tid, "E_YEAR")
        cn2 = " ".join(d["case_name"].split())
        off2 = " ".join(d["official_cite"].split())
        reg2 = " ".join(d["regional_cite"].split())
        if len(cn2) == 0 or len(off2) == 0 or len(reg2) == 0:
            return u.inv(tid, "E_CITE")
        return {"task_id": tid, "status": "valid", "state": st, "case_name": cn2, "official_cite": off2, "regional_cite": reg2, "court_abbr": court, "year": yr, "formatted_citation": f"{cn2}, {off2}, {reg2} ({court} {yr})", "parallel_cites": [off2, reg2]}

    def chk_amend(tid, d, u):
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
        bcap = u.int_in(d["base_cap_cents"], 0, 10000000000000)
        if bfee is None or bcap is None:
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
        if sorted(x[0] for x in rows) != list(range(1, len(rows) + 1)):
            return u.inv(tid, "E_AMEND")
        rows.sort(key=lambda x: x[0])
        fee, cap, term = bfee, bcap, bday
        fref, cref, tref = "Base", "Base", "Base"
        out_ams = []
        for n, am in rows:
            item = {"n": n}
            if "fee_cents" in am and am["fee_cents"] is not None:
                v = u.int_in(am["fee_cents"], 0, 10000000000000)
                if v is None:
                    return u.inv(tid, "E_AMEND")
                fee, fref = v, f"Amendment {n}"
                item["fee_cents"] = v
            if "cap_cents" in am and am["cap_cents"] is not None:
                v = u.int_in(am["cap_cents"], 0, 10000000000000)
                if v is None:
                    return u.inv(tid, "E_AMEND")
                cap, cref = v, f"Amendment {n}"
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
                term, tref = day, f"Amendment {n}"
                item["term_end"] = day.isoformat()
            out_ams.append(item)
        return {"task_id": tid, "status": "valid", "base_text": bt, "base_fee_cents": bfee, "base_cap_cents": bcap, "base_term_end": bday.isoformat(), "amendments": out_ams, "fee_cents": fee, "cap_cents": cap, "term_end": term.isoformat(), "fee_ref": fref, "cap_ref": cref, "term_end_ref": tref}

    def chk_bbwa(tid, d, u):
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
        if cp2m <= 0:
            return u.inv(tid, "E_MATH")
        outc = []
        for nm, sh, pr, pf in rows:
            cm = u.div_he(pr * (a + b), den)
            if cm <= 0:
                return u.inv(tid, "E_MATH")
            outc.append({"name": nm, "shares": sh, "price_mills": pr, "pref_mills": pf, "cp2_mills": cm, "ratio_micros": u.div_he(pf * 1000000, cm)})
        return {"task_id": tid, "status": "valid", "cp1_mills": cp1, "a_shares": a, "b_shares": b, "c_shares": c, "classes": outc, "cp2_num": num, "cp2_den": den, "cp2_mills": cp2m, "cp2_micros": u.div_he(num * 1000, den)}

    CHECK_FNS = {
        "leg-ai-training-optout-clause": chk_ai,
        "leg-aia-subcontract-retainage": chk_sub,
        "leg-alwd-parallel-cite-format": chk_cite,
        "leg-amendment-chain-rollup": chk_amend,
        "leg-antidilution-bbwa-calc": chk_bbwa,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_bipa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        keys = ("written_release", "informed_writing", "purpose_duration", "destruction_schedule", "no_sale_profit")
        for k in d:
            if k not in keys:
                return u.inv(tid, "invalid_value")
        missing = []
        for k in keys:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        n = 0
        for k in keys:
            if type(d[k]) is not bool:
                return u.inv(tid, "invalid_value")
            if d[k]:
                n += 1
        return {"task_id": tid, "status": "valid", "compliant": n == 5, "passed": n, "total": 5}

    def fn_check_case(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        keys = ("case_name", "volume", "reporter", "page", "pinpoint", "court", "year")
        for k in d:
            if k not in keys:
                return u.inv(tid, "invalid_value")
        need = []
        for k in ("case_name", "volume", "reporter", "page", "year"):
            if k not in d:
                need.append(k)
        if need:
            return u.need(tid, sorted(need))
        if type(d["case_name"]) is not str or not d["case_name"].strip():
            return u.inv(tid, "invalid_value")
        if type(d["reporter"]) is not str or not d["reporter"].strip():
            return u.inv(tid, "invalid_value")
        v = u.int_in(d["volume"], 1, 9999)
        p = u.int_in(d["page"], 1, 99999)
        y = u.int_in(d["year"], 1600, 2200)
        if v is None or p is None or y is None:
            return u.inv(tid, "invalid_value")
        pin = d.get("pinpoint", "")
        ct = d.get("court", "")
        if type(pin) is not str or type(ct) is not str:
            return u.inv(tid, "invalid_value")
        nm = " ".join(d["case_name"].split())
        rp = " ".join(d["reporter"].split())
        pin = " ".join(pin.split())
        ct = " ".join(ct.split())
        if pin and any(ch not in "0123456789-, " for ch in pin):
            return u.inv(tid, "invalid_value")
        s = nm + ", " + str(v) + " " + rp + " " + str(p)
        if pin:
            s += ", " + pin
        if ct:
            s += " (" + ct + " " + str(y) + ")"
        else:
            s += " (" + str(y) + ")"
        return {"task_id": tid, "status": "valid", "citation": s}

    def fn_check_const_ucc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        keys = ("kind", "article", "amendment", "series", "section", "state", "title")
        for k in d:
            if k not in keys:
                return u.inv(tid, "invalid_value")
        if "kind" not in d:
            return u.need(tid, ["kind"])
        kind = d["kind"]
        if type(kind) is not str or kind not in ("const", "restatement", "ucc"):
            return u.inv(tid, "invalid_value")
        for k in keys:
            if k != "kind" and k in d and type(d[k]) is not str:
                return u.inv(tid, "invalid_value")
        chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if kind == "const":
            a, m = d.get("article"), d.get("amendment")
            if a is None and m is None:
                return u.need(tid, ["amendment", "article"])
            if a is not None and m is not None:
                return u.inv(tid, "invalid_value")
            r = (a if a is not None else m).strip().upper()
            if not r or any(c not in "IVXLCDM" for c in r):
                return u.inv(tid, "invalid_value")
            sec = d.get("section")
            if sec is not None and (not sec or any(c not in "0123456789" for c in sec)):
                return u.inv(tid, "invalid_value")
            s = ("U.S. Const. art. " if a is not None else "U.S. Const. amend. ") + r
            if sec is not None:
                s += ", § " + sec
            return {"task_id": tid, "status": "valid", "kind": kind, "citation": s}
        if kind == "restatement":
            ser, sec = d.get("series"), d.get("section")
            miss = sorted(k for k, val in (("series", ser), ("section", sec)) if val is None)
            if miss:
                return u.need(tid, miss)
            if ser not in ("Second", "Third"):
                return u.inv(tid, "invalid_value")
            sec = sec.strip()
            if not sec or any(c not in chars + "-." for c in sec):
                return u.inv(tid, "invalid_value")
            title = d.get("title")
            if title is not None:
                title = title.strip()
                if not title:
                    return u.inv(tid, "invalid_value")
                s = "Restatement (" + ser + ") of " + title + " § " + sec
            else:
                s = "Restatement (" + ser + ") § " + sec
            return {"task_id": tid, "status": "valid", "kind": kind, "citation": s}
        st, sec = d.get("state"), d.get("section")
        miss = sorted(k for k, val in (("section", sec), ("state", st)) if val is None)
        if miss:
            return u.need(tid, miss)
        st, sec = st.strip(), sec.strip()
        if not st or not sec or any(c not in chars + "-" for c in sec):
            return u.inv(tid, "invalid_value")
        return {"task_id": tid, "status": "valid", "kind": kind, "citation": st + " U.C.C. § " + sec}

    def fn_check_legis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        keys = ("source_type", "chamber", "number", "congress", "volume", "page", "page_prefix", "daily", "date", "year")
        for k in d:
            if k not in keys:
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
        if st in ("bill", "report"):
            req = ("chamber", "congress", "number", "year") if st == "report" else ("chamber", "number", "congress", "year")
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
            if st == "bill":
                n100, n10 = con % 100, con % 10
                suf = "th" if 10 <= n100 <= 20 else ("st" if n10 == 1 else "nd" if n10 == 2 else "rd" if n10 == 3 else "th")
                cite = ch + " " + str(num) + ", " + str(con) + suf + " Cong. (" + str(yr) + ")"
            else:
                pref = "H.R. Rep. No." if ch == "H.R." else "S. Rep. No."
                cite = pref + " " + str(con) + "-" + str(num) + " (" + str(yr) + ")"
            return {"task_id": tid, "status": "valid", "source_type": st, "citation": cite}
        need = sorted(k for k in ("volume", "page") if k not in d)
        if need:
            return u.need(tid, need)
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
            cite = str(vol) + " Cong. Rec. " + pref + str(pg) + tail
            return {"task_id": tid, "status": "valid", "source_type": st, "citation": cite}
        if "date" in d:
            dt = u.parse_date(d["date"])
            if dt is None:
                return u.inv(tid, "invalid_value")
            names = ("Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")
            tail = " (" + names[dt.month - 1] + " " + str(dt.day) + ", " + str(dt.year) + ")"
        else:
            if "year" not in d:
                return u.need(tid, ["date", "year"])
            yr = u.int_in(d["year"], 1600, 2200)
            if yr is None:
                return u.inv(tid, "invalid_value")
            tail = " (" + str(yr) + ")"
        return {"task_id": tid, "status": "valid", "source_type": st, "citation": str(vol) + " Fed. Reg. " + str(pg) + tail}

    def fn_check_shortcite(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_value")
        for k in d:
            if k != "entries":
                return u.inv(tid, "invalid_value")
        if "entries" not in d:
            return u.need(tid, ["entries"])
        arr = d["entries"]
        if type(arr) is not list or not (1 <= len(arr) <= 50):
            return u.inv(tid, "invalid_value")
        items = []
        for it in arr:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_value")
            for k in it:
                if k not in ("fn", "type", "cite", "anchor"):
                    return u.inv(tid, "invalid_value")
            if "fn" not in it or "type" not in it:
                return u.inv(tid, "invalid_value")
            fn = u.int_in(it["fn"], 1, 9999)
            typ = it["type"]
            if fn is None or type(typ) is not str or typ not in ("full", "hereinafter", "id", "supra", "short"):
                return u.inv(tid, "invalid_value")
            cite, anchor = it.get("cite", ""), it.get("anchor", "")
            if type(cite) is not str or type(anchor) is not str:
                return u.inv(tid, "invalid_value")
            cite, anchor = " ".join(cite.split()), " ".join(anchor.split())
            if typ in ("full", "hereinafter") and not cite:
                return u.inv(tid, "invalid_value")
            if typ in ("hereinafter", "supra", "short") and not anchor:
                return u.inv(tid, "invalid_value")
            if typ == "full" and not anchor:
                anchor = cite
            items.append((fn, typ, cite, anchor))
        counts = {}
        for row in items:
            counts[row[0]] = counts.get(row[0], 0) + 1
        anchors = {}
        ie = pe = ae = 0
        for i, row in enumerate(items):
            fn, typ, cite, anchor = row
            if typ == "full" or typ == "hereinafter":
                anchors[anchor] = fn
                if typ == "full":
                    anchors[cite] = fn
            elif typ == "id":
                if i == 0:
                    ie += 1
                elif counts.get(items[i - 1][0], 0) != 1:
                    ie += 1
            else:
                if anchor not in anchors:
                    ae += 1
                else:
                    dlt = fn - anchors[anchor]
                    if dlt < 0 or dlt > 5:
                        pe += 1
        return {"task_id": tid, "status": "valid", "ok": ie == 0 and pe == 0 and ae == 0, "id_errors": ie, "proximity_errors": pe, "anchor_errors": ae, "checked": len(items)}

    CHECK_FNS = {
        "leg-bipa-biometric-policy-lint": fn_check_bipa,
        "leg-bluebook-case-cite-norm": fn_check_case,
        "leg-bluebook-const-ucc-format": fn_check_const_ucc,
        "leg-bluebook-legis-history-fmt": fn_check_legis,
        "leg-bluebook-shortcite-id-lint": fn_check_shortcite,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_treaty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("kind", "name", "date")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        kind = d.get("kind")
        allowed_kinds = ("treaty", "un_resolution", "icj", "ecthr")
        if not isinstance(kind, str) or kind not in allowed_kinds:
            return u.inv(tid, "bad_kind")
        name = u.str_id(d.get("name"), 120)
        if name is None:
            return u.inv(tid, "bad_name")
        dt = u.parse_date(d.get("date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        if kind == "treaty":
            miss2 = []
            for k in ("series", "volume"):
                if k not in d or d[k] is None:
                    miss2.append(k)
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

    def fn_check_usc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("kind", "title", "section", "year")
        missing = [k for k in req if k not in d or d[k] is None]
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

    def fn_check_board(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("notice_hours", "min_hours", "waiver_signed", "present", "quorum_required")
        missing = [k for k in req if k not in d or d[k] is None]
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

    def fn_check_bpo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("benchmark_months", "panel_size", "quartile", "dispute_days", "selection", "source_text", "quote")
        missing = [k for k in req if k not in d or d[k] is None]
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

    def fn_check_brand(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("mark", "mark_status", "countries", "symbol", "usage")
        missing = [k for k in req if k not in d or d[k] is None]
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

    CHECK_FNS = {
        "leg-bluebook-treaty-icj-format": fn_check_treaty,
        "leg-bluebook-usc-cfr-format": fn_check_usc,
        "leg-board-notice-quorum-audit": fn_check_board,
        "leg-bpo-benchmarking-extract": fn_check_bpo,
        "leg-brand-usage-trademark-qa": fn_check_brand,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "FOIA/public-records filing log CSV to 20-business-day statutory SLA audit": "foia-request-tracker",
  "Draft HIPAA Business Associate Agreement to 45 CFR 164.504 checklist": "hipaa-baa-clause-check",
  "Software procurement accessibility text to WCAG level & VPAT SLA JSON": "leg-accessibility-vpat-clause",
  "Global MSA + local affiliate joinders to entity hierarchy & cap-pool JSON": "leg-affiliate-joinder-lineage",
  "Stockholder ballot CSV + record-date share ledger to Inspector report": "leg-agm-proxy-inspector-tally",
  "AI/Data clause text to input/output ownership & training restriction JSON": "leg-ai-training-optout-clause",
  "Construction subcontract text to progress billing, retainage % & lien JSON": "leg-aia-subcontract-retainage",
  "State appellate citations to ALWD Guide dual-parallel local-rule JSON": "leg-alwd-parallel-cite-format",
  "Base MSA + Amendments 1..N text to current consolidated effective terms": "leg-amendment-chain-rollup",
  "Down-round priced financing terms + prior preferred classes to BBWA math": "leg-antidilution-bbwa-calc",
  "Biometric privacy notice & release text to Illinois BIPA 5-element audit": "leg-bipa-biometric-policy-lint",
  "Raw federal & state case citations to Bluebook 21st Ed. JSON & lint": "leg-bluebook-case-cite-norm",
  "Constitutional, Restatement & UCC references to Bluebook T1/R11/R12": "leg-bluebook-const-ucc-format",
  "Congressional bill, report & Fed. Reg. metadata to Bluebook citations": "leg-bluebook-legis-history-fmt",
  "Legal brief text to broken Id., supra & hereinafter anchor audit JSON": "leg-bluebook-shortcite-id-lint",
  "Treaty, UN resolution & ICJ/ECtHR metadata to Bluebook Rule 21 format": "leg-bluebook-treaty-icj-format",
  "Statute & regulation strings to Bluebook U.S.C., C.F.R. & Pub. L. JSON": "leg-bluebook-usc-cfr-format",
  "Bylaws notice/quorum rules + board meeting attendance to validity JSON": "leg-board-notice-quorum-audit",
  "Outsourcing agreement benchmarking text to trigger, panel & fee-reset JSON": "leg-bpo-benchmarking-extract",
  "Marketing/partner asset metadata JSON to TM/R symbol & brand-guideline QA": "leg-brand-usage-trademark-qa"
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
    lines = raw_text.rstrip("\r\n").split("\n")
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
