#!/usr/bin/env python3
"""Deterministic renderer for leg-brief-caption-cos-parity."""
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
  "leg-brief-caption-cos-parity": "leg-brief-caption-cos-parity",
  "leg-brief-toa-page-reconcile": "leg-brief-toa-page-reconcile",
  "leg-brief-wordcount-frap32": "leg-brief-wordcount-frap32",
  "leg-canspam-tcpa-consent-audit": "leg-canspam-tcpa-consent-audit",
  "leg-captable-fully-diluted-tie": "leg-captable-fully-diluted-tie",
  "leg-ccpa-authorized-agent-poa": "leg-ccpa-authorized-agent-poa",
  "leg-counterpart-sig-reconcile": "leg-counterpart-sig-reconcile",
  "leg-cpi-uplift-cap-calc": "leg-cpi-uplift-cap-calc",
  "leg-cpra-loyalty-notice-audit": "leg-cpra-loyalty-notice-audit",
  "leg-credit-facility-covenants": "leg-credit-facility-covenants",
  "leg-crossborder-pipl-scc-audit": "leg-crossborder-pipl-scc-audit",
  "leg-cure-period-matrix": "leg-cure-period-matrix",
  "leg-currency-fx-fee-extract": "leg-currency-fx-fee-extract",
  "leg-data-feed-license-rules": "leg-data-feed-license-rules",
  "leg-data-residency-allowlist": "leg-data-residency-allowlist",
  "leg-email-thread-inclusive-map": "leg-email-thread-inclusive-map",
  "leg-entire-agreement-check": "leg-entire-agreement-check",
  "leg-entity-ein-registry-parity": "leg-entity-ein-registry-parity",
  "leg-equipment-lease-schedule": "leg-equipment-lease-schedule",
  "leg-equitable-relief-bond-waiver": "leg-equitable-relief-bond-waiver"
}
REQ_FIELDS = {
  "leg-brief-caption-cos-parity": [
    "m_case",
    "o_case",
    "c_case",
    "div",
    "plt",
    "dfd",
    "bar",
    "f_date",
    "s_date"
  ],
  "leg-brief-toa-page-reconcile": [
    "last",
    "body",
    "entries"
  ],
  "leg-brief-wordcount-frap32": [
    "brief",
    "sections"
  ],
  "leg-canspam-tcpa-consent-audit": [
    "records"
  ],
  "leg-captable-fully-diluted-tie": [
    "auth",
    "rows"
  ],
  "leg-ccpa-authorized-agent-poa": [
    "auth_type",
    "signer",
    "sig_present",
    "id_verified"
  ],
  "leg-counterpart-sig-reconcile": [
    "title_a",
    "title_b",
    "eff_a",
    "eff_b",
    "sig_a",
    "sig_b",
    "party_a",
    "party_b"
  ],
  "leg-cpi-uplift-cap-calc": [
    "prior_cents",
    "pub_bps",
    "cap_bps",
    "clause_text",
    "clause_quote",
    "quoted_cents"
  ],
  "leg-cpra-loyalty-notice-audit": [
    "terms_text",
    "val_quote",
    "mat_quote",
    "optin_quote",
    "withdraw_quote"
  ],
  "leg-credit-facility-covenants": [
    "cov_text",
    "dscr_q",
    "lev_q",
    "rep_q",
    "cure_q",
    "dscr_bps",
    "lev_bps",
    "due_days",
    "cure_days"
  ],
  "leg-crossborder-pipl-scc-audit": [
    "annual_pi_count",
    "sensitive_pi_count"
  ],
  "leg-cure-period-matrix": [
    "convenience_notice_days",
    "breach_cure_days",
    "nonpayment_cure_days",
    "prepaid_fee_refund",
    "clause_ref"
  ],
  "leg-currency-fx-fee-extract": [
    "billing_currency",
    "fx_source",
    "fx_date",
    "wire_fee_bearer",
    "fx_adjustment_trigger",
    "clause_ref",
    "source_line"
  ],
  "leg-data-feed-license-rules": [
    "internal_use_only",
    "delayed_quote_minutes",
    "copyright_legend",
    "derived_data_owner"
  ],
  "leg-data-residency-allowlist": [
    "primary_region",
    "primary_country",
    "backup_region",
    "backup_country",
    "approved_countries",
    "contract_term_months"
  ],
  "leg-email-thread-inclusive-map": [
    "emails",
    "suppressed"
  ],
  "leg-entire-agreement-check": [
    "clause"
  ],
  "leg-entity-ein-registry-parity": [
    "party_name",
    "party_state",
    "party_ein"
  ],
  "leg-equipment-lease-schedule": [
    "serials",
    "term_months",
    "monthly_cents",
    "buyout",
    "total_cents"
  ],
  "leg-equitable-relief-bond-waiver": [
    "clause"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-brief-caption-cos-parity": [
    "bar",
    "c_case",
    "dfd",
    "div",
    "f_date",
    "m_case",
    "o_case",
    "plt",
    "s_date"
  ],
  "leg-brief-toa-page-reconcile": [
    "body",
    "entries",
    "last"
  ],
  "leg-brief-wordcount-frap32": [
    "brief",
    "sections"
  ],
  "leg-canspam-tcpa-consent-audit": [
    "records",
    "records_csv"
  ],
  "leg-captable-fully-diluted-tie": [
    "auth",
    "rows",
    "rows_csv"
  ],
  "leg-ccpa-authorized-agent-poa": [
    "auth_type",
    "id_verified",
    "note",
    "sig_present",
    "signer"
  ],
  "leg-counterpart-sig-reconcile": [
    "eff_a",
    "eff_b",
    "note",
    "party_a",
    "party_b",
    "sig_a",
    "sig_b",
    "title_a",
    "title_b"
  ],
  "leg-cpi-uplift-cap-calc": [
    "cap_bps",
    "clause_quote",
    "clause_text",
    "note",
    "prior_cents",
    "pub_bps",
    "quoted_cents"
  ],
  "leg-cpra-loyalty-notice-audit": [
    "mat_quote",
    "note",
    "optin_quote",
    "terms_text",
    "val_quote",
    "withdraw_quote"
  ],
  "leg-credit-facility-covenants": [
    "cov_text",
    "cure_days",
    "cure_q",
    "dscr_bps",
    "dscr_q",
    "due_days",
    "lev_bps",
    "lev_q",
    "note",
    "rep_q"
  ],
  "leg-crossborder-pipl-scc-audit": [
    "annual_pi_count",
    "sensitive_pi_count"
  ],
  "leg-cure-period-matrix": [
    "breach_cure_days",
    "clause_ref",
    "convenience_notice_days",
    "nonpayment_cure_days",
    "prepaid_fee_refund"
  ],
  "leg-currency-fx-fee-extract": [
    "billing_currency",
    "clause_ref",
    "fx_adjustment_trigger",
    "fx_date",
    "fx_source",
    "source_line",
    "wire_fee_bearer"
  ],
  "leg-data-feed-license-rules": [
    "copyright_legend",
    "delayed_quote_minutes",
    "derived_data_owner",
    "internal_use_only"
  ],
  "leg-data-residency-allowlist": [
    "approved_countries",
    "backup_country",
    "backup_region",
    "contract_term_months",
    "primary_country",
    "primary_region"
  ],
  "leg-email-thread-inclusive-map": [
    "emails",
    "suppressed"
  ],
  "leg-entire-agreement-check": [
    "clause"
  ],
  "leg-entity-ein-registry-parity": [
    "entities",
    "entities_csv",
    "party_ein",
    "party_name",
    "party_state"
  ],
  "leg-equipment-lease-schedule": [
    "buyout",
    "monthly_cents",
    "serials",
    "term_months",
    "total_cents"
  ],
  "leg-equitable-relief-bond-waiver": [
    "clause"
  ]
}.items()}
CSV_MODES = {
  "leg-canspam-tcpa-consent-audit": [
    "records",
    "records_csv"
  ],
  "leg-captable-fully-diluted-tie": [
    "rows",
    "rows_csv"
  ],
  "leg-entity-ein-registry-parity": [
    "entities",
    "entities_csv"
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
    def fn_render_caption(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        vals = []
        for k in ("m_case", "o_case", "c_case", "div", "plt", "dfd", "bar"):
            s = u.str_id(d.get(k), 80)
            if s is None:
                return u.inv(tid, "bad_val")
            vals.append(s)
        m, o, c, div, plt, dfd, bar = vals
        if not (m == o == c):
            return u.inv(tid, "parity")
        if len(bar) != 8 or not all("A" <= ch <= "Z" for ch in bar[:2]):
            return u.inv(tid, "bar")
        if not all("0" <= ch <= "9" for ch in bar[2:]):
            return u.inv(tid, "bar")
        f = u.parse_date(d.get("f_date"))
        s = u.parse_date(d.get("s_date"))
        if f is None or s is None:
            return u.inv(tid, "bad_val")
        if s < f:
            return u.inv(tid, "date")
        return {"task_id": tid, "status": "valid", "case_no": m, "bar_no": bar, "service_date": s.isoformat()}

    def fn_render_toa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        last = u.int_in(d.get("last"), 1, 5000)
        if last is None:
            return u.inv(tid, "bad_val")
        body = d.get("body")
        entries = d.get("entries")
        if type(body) is not list or type(entries) is not list or not body or not entries:
            return u.inv(tid, "bad_val")
        if len(body) > 50 or len(entries) > 20:
            return u.inv(tid, "bad_val")
        prev = 0
        bp = set()
        for v in body:
            x = u.int_in(v, 1, last)
            if x is None:
                return u.inv(tid, "bad_val")
            if x <= prev:
                return u.inv(tid, "order")
            prev = x
            bp.add(x)
        ranks = {"case": 0, "statute": 1, "rule": 2, "secondary": 3}
        seen = set()
        pages_all = set()
        prev_rank = -1
        prev_name = ""
        for e in entries:
            if type(e) is not dict or set(e.keys()) != {"kind", "name", "pages"}:
                return u.inv(tid, "bad_val")
            k = u.str_id(e.get("kind"), 20)
            if k is None or k not in ranks:
                return u.inv(tid, "bad_val")
            nm = u.str_id(e.get("name"), 80)
            if nm is None:
                return u.inv(tid, "bad_val")
            ps = e.get("pages")
            if type(ps) is not list or not ps or len(ps) > 50:
                return u.inv(tid, "bad_val")
            key = (k, nm.casefold())
            if key in seen:
                return u.inv(tid, "dup")
            seen.add(key)
            rank = ranks[k]
            if rank < prev_rank or (rank == prev_rank and nm.casefold() < prev_name):
                return u.inv(tid, "order")
            pv = 0
            for p in ps:
                z = u.int_in(p, 1, last)
                if z is None:
                    return u.inv(tid, "bad_val")
                if z <= pv:
                    return u.inv(tid, "order")
                pv = z
                pages_all.add(z)
            prev_rank = rank
            prev_name = nm.casefold()
        if pages_all != bp:
            return u.inv(tid, "pages")
        return {"task_id": tid, "status": "valid", "authorities": len(entries), "pages": len(pages_all)}

    def fn_render_frap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        brief = u.str_id(d.get("brief"), 20)
        if brief not in ("opening", "reply"):
            return u.inv(tid, "bad_val")
        cap = 13000 if brief == "opening" else 6500
        secs = d.get("sections")
        if type(secs) is not list or not secs or len(secs) > 40:
            return u.inv(tid, "bad_val")
        excl_names = {"caption", "toc", "toa", "signature", "certificates"}
        seen = set()
        body_words = 0
        excl_words = 0
        included = 0
        for e in secs:
            if type(e) is not dict or set(e.keys()) != {"sec", "words", "excl"}:
                return u.inv(tid, "bad_val")
            sec = u.str_id(e.get("sec"), 40)
            if sec is None:
                return u.inv(tid, "bad_val")
            w = u.int_in(e.get("words"), 0, 200000)
            if w is None:
                return u.inv(tid, "bad_val")
            ex = e.get("excl")
            if type(ex) is not bool:
                return u.inv(tid, "bad_val")
            if sec in seen:
                return u.inv(tid, "dup")
            seen.add(sec)
            if ex:
                if sec not in excl_names:
                    return u.inv(tid, "bad_val")
                excl_words += w
            else:
                if sec in excl_names:
                    return u.inv(tid, "bad_val")
                body_words += w
                included += 1
        if included == 0:
            return u.inv(tid, "bad_val")
        if body_words > cap:
            return u.inv(tid, "cap")
        return {
            "task_id": tid, "status": "valid", "body_words": body_words,
            "excluded_words": excl_words, "cap": cap, "remaining": cap - body_words,
        }

    def fn_render_consent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        hdr = ("channel", "contact", "text", "ok", "ip", "date", "days")
        keys = {"channel", "contact", "text", "ok", "ip", "date", "days"}
        items = []
        if "records_csv" in d:
            rows = u.parse_csv(d.get("records_csv"), hdr, 50)
            if rows is None:
                return u.inv(tid, "csv")
            if not rows or len(rows) > 50:
                return u.inv(tid, "bad_val")
            for r in rows:
                items.append((
                    u.str_id(r[0], 10), u.str_id(r[1], 80), u.str_id(r[2], 200),
                    u.csv_bool(r[3]), u.str_id(r[4], 45), u.parse_date(r[5]),
                    u.csv_int(r[6], -1, 3650),
                ))
        else:
            raw = d.get("records")
            if type(raw) is not list or not raw or len(raw) > 50:
                return u.inv(tid, "bad_val")
            for e in raw:
                if type(e) is not dict or set(e.keys()) != keys:
                    return u.inv(tid, "bad_val")
                okv = e.get("ok")
                items.append((
                    u.str_id(e.get("channel"), 10), u.str_id(e.get("contact"), 80),
                    u.str_id(e.get("text"), 200), okv if type(okv) is bool else None,
                    u.str_id(e.get("ip"), 45), u.parse_date(e.get("date")),
                    u.int_in(e.get("days"), -1, 3650),
                ))
        optouts = 0
        max_days = -1
        for ch, ct, tx, ok, ip, dt, dy in items:
            if ch is None or ch not in ("sms", "email"):
                return u.inv(tid, "bad_val")
            if ok is not True:
                return u.inv(tid, "bad_val")
            if ct is None or tx is None or len(tx) < 12:
                return u.inv(tid, "bad_val")
            low = tx.lower()
            if ch == "sms":
                body = ct[1:] if ct.startswith("+") else ct
                if not body or len(body) < 7 or len(body) > 15 or not all("0" <= c <= "9" for c in body):
                    return u.inv(tid, "bad_val")
                if "stop" not in low:
                    return u.inv(tid, "bad_val")
            else:
                if ct.count("@") != 1:
                    return u.inv(tid, "bad_val")
                parts = ct.split("@")
                if not parts[0] or "." not in parts[1] or len(parts[1]) < 3:
                    return u.inv(tid, "bad_val")
                if "unsubscribe" not in low:
                    return u.inv(tid, "bad_val")
            if ip is None or len(ip) < 7 or ("." not in ip and ":" not in ip):
                return u.inv(tid, "bad_val")
            if any(c not in "0123456789abcdefABCDEF.:" for c in ip):
                return u.inv(tid, "bad_val")
            if dt is None or dy is None:
                return u.inv(tid, "bad_val")
            if dy > 10:
                return u.inv(tid, "sla")
            if dy >= 0:
                optouts += 1
                if dy > max_days:
                    max_days = dy
        return {"task_id": tid, "status": "valid", "records": len(items), "optouts": optouts, "max_days": max_days}

    def fn_render_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        auth = u.int_in(d.get("auth"), 1, 1000000000000)
        if auth is None:
            return u.inv(tid, "bad_val")
        hdr = ("cls", "issued", "pool", "over", "cap")
        keys = {"cls", "issued", "pool", "over", "cap"}
        rows = []
        if "rows_csv" in d:
            parsed = u.parse_csv(d.get("rows_csv"), hdr, 50)
            if parsed is None:
                return u.inv(tid, "csv")
            if len(parsed) != 4:
                return u.inv(tid, "bad_val")
            for r in parsed:
                rows.append((
                    u.str_id(r[0], 20), u.csv_int(r[1], 0, 1000000000000),
                    u.csv_int(r[2], 0, 1000000000000), u.csv_int(r[3], 0, 1000000000000),
                    u.csv_int(r[4], 1, 1000000000000),
                ))
        else:
            raw = d.get("rows")
            if type(raw) is not list or len(raw) != 4:
                return u.inv(tid, "bad_val")
            for e in raw:
                if type(e) is not dict or set(e.keys()) != keys:
                    return u.inv(tid, "bad_val")
                rows.append((
                    u.str_id(e.get("cls"), 20), u.int_in(e.get("issued"), 0, 1000000000000),
                    u.int_in(e.get("pool"), 0, 1000000000000), u.int_in(e.get("over"), 0, 1000000000000),
                    u.int_in(e.get("cap"), 1, 1000000000000),
                ))
        expected = ("common", "preferred", "options", "warrants")
        total = 0
        fds = []
        for idx, (cls, issued, pool, over, cap) in enumerate(rows):
            if cls is None or cls != expected[idx]:
                return u.inv(tid, "bad_val")
            if issued is None or pool is None or over is None or cap is None:
                return u.inv(tid, "bad_val")
            fd = issued + pool + over
            if fd > cap:
                return u.inv(tid, "cap")
            fds.append(fd)
            total += fd
        if total != auth:
            return u.inv(tid, "tie")
        ppm = 0
        for fd in fds:
            ppm += u.div_he(fd * 1000000, total)
        if ppm != 1000000:
            return u.inv(tid, "tie")
        return {"task_id": tid, "status": "valid", "total": total, "pct_ppm": ppm, "classes": 4}

    RENDER_FNS = {
        "leg-brief-caption-cos-parity": fn_render_caption,
        "leg-brief-toa-page-reconcile": fn_render_toa,
        "leg-brief-wordcount-frap32": fn_render_frap,
        "leg-canspam-tcpa-consent-audit": fn_render_consent,
        "leg-captable-fully-diluted-tie": fn_render_cap,
    }

    CSV5 = (
        "cls,issued,pool,over,cap\n"
        "common,600000,0,0,650000\n"
        "preferred,250000,0,0,250000\n"
        "options,50000,50000,0,120000\n"
        "warrants,25000,0,25000,80000"
    )

    CSV5_HELD = (
        "cls,issued,pool,over,cap\n"
        "common,300000,0,0,350000\n"
        "preferred,100000,0,0,100000\n"
        "options,40000,10000,0,60000\n"
        "warrants,25000,0,25000,50000"
    )
    return RENDER_FNS


def _init_b1():
    def render_ccpa_poa(tid, d, u):
        req = ("auth_type", "signer", "sig_present", "id_verified")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if miss:
            return u.need(tid, miss)
        at = d["auth_type"]
        if not isinstance(at, str) or at not in ("poa", "signed_permission"):
            return u.inv(tid, "bad_auth_type")
        if u.str_id(d["signer"], 80) is None:
            return u.inv(tid, "bad_signer")
        sp = d["sig_present"]
        iv = d["id_verified"]
        if not isinstance(sp, bool):
            return u.inv(tid, "bad_signature")
        if not isinstance(iv, bool):
            return u.inv(tid, "bad_identity")
        ok = sp and iv
        return {"task_id": tid, "status": "valid", "authorized": ok, "release_access": ok, "signature_ok": sp, "identity_verified": iv}

    def render_counterpart(tid, d, u):
        req = ("title_a", "title_b", "eff_a", "eff_b", "sig_a", "sig_b", "party_a", "party_b")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if miss:
            return u.need(tid, miss)
        ta = u.str_id(d["title_a"], 120)
        tb = u.str_id(d["title_b"], 120)
        if ta is None or tb is None:
            return u.inv(tid, "bad_title")
        pa = u.str_id(d["party_a"], 80)
        pb = u.str_id(d["party_b"], 80)
        if pa is None or pb is None:
            return u.inv(tid, "bad_party")
        ea = u.parse_date(d["eff_a"])
        eb = u.parse_date(d["eff_b"])
        sa = u.parse_date(d["sig_a"])
        sb = u.parse_date(d["sig_b"])
        if ea is None or eb is None or sa is None or sb is None:
            return u.inv(tid, "bad_date")
        tm = ta.strip().lower() == tb.strip().lower()
        em = ea == eb
        pd = pa.strip().lower() != pb.strip().lower()
        dc = True
        rec = tm and em and pd and dc
        return {"task_id": tid, "status": "valid", "title_match": tm, "effective_match": em, "parties_distinct": pd, "dates_complete": dc, "reconciled": rec}

    def render_cpi_uplift(tid, d, u):
        req = ("prior_cents", "pub_bps", "cap_bps", "clause_text", "clause_quote", "quoted_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if miss:
            return u.need(tid, miss)
        prior = u.int_in(d["prior_cents"], 0, 10 ** 12)
        quoted = u.int_in(d["quoted_cents"], 0, 10 ** 15)
        if prior is None or quoted is None:
            return u.inv(tid, "bad_cents")
        pub = u.int_in(d["pub_bps"], 0, 100000)
        cap = u.int_in(d["cap_bps"], 0, 100000)
        if pub is None or cap is None:
            return u.inv(tid, "bad_pct")
        text = u.str_id(d["clause_text"], 500)
        quote = u.str_id(d["clause_quote"], 500)
        if text is None or quote is None:
            return u.inv(tid, "bad_clause")
        if quote not in text:
            return u.inv(tid, "clause_not_grounded")
        applied = pub if pub <= cap else cap
        uplift = u.div_he(prior * applied, 10000)
        expected = prior + uplift
        return {"task_id": tid, "status": "valid", "applied_bps": applied, "uplift_cents": uplift, "expected_cents": expected, "quote_ok": quoted == expected, "grounded": True}

    def render_cpra_loyalty(tid, d, u):
        req = ("terms_text", "val_quote", "mat_quote", "optin_quote", "withdraw_quote")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if miss:
            return u.need(tid, miss)
        text = u.str_id(d["terms_text"], 2000)
        vq = u.str_id(d["val_quote"], 500)
        mq = u.str_id(d["mat_quote"], 500)
        oq = u.str_id(d["optin_quote"], 500)
        wq = u.str_id(d["withdraw_quote"], 500)
        if text is None or vq is None or mq is None or oq is None or wq is None:
            return u.inv(tid, "bad_text")
        if vq not in text or mq not in text or oq not in text or wq not in text:
            return u.inv(tid, "quote_not_grounded")
        return {"task_id": tid, "status": "valid", "valuation_ok": True, "terms_ok": True, "optin_ok": True, "withdrawal_ok": True, "audit_pass": True}

    def render_credit_covenants(tid, d, u):
        req = ("cov_text", "dscr_q", "lev_q", "rep_q", "cure_q", "dscr_bps", "lev_bps", "due_days", "cure_days")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if miss:
            return u.need(tid, miss)
        text = u.str_id(d["cov_text"], 2000)
        dq = u.str_id(d["dscr_q"], 500)
        lq = u.str_id(d["lev_q"], 500)
        rq = u.str_id(d["rep_q"], 500)
        cq = u.str_id(d["cure_q"], 500)
        if text is None or dq is None or lq is None or rq is None or cq is None:
            return u.inv(tid, "bad_text")
        dscr = u.int_in(d["dscr_bps"], 1, 10000)
        lev = u.int_in(d["lev_bps"], 1, 10000)
        if dscr is None or lev is None:
            return u.inv(tid, "bad_ratio")
        due = u.int_in(d["due_days"], 1, 365)
        cd = u.int_in(d["cure_days"], 1, 365)
        if due is None or cd is None:
            return u.inv(tid, "bad_days")
        if dq not in text or lq not in text or rq not in text or cq not in text:
            return u.inv(tid, "quote_not_grounded")
        return {"task_id": tid, "status": "valid", "min_dscr_bps": dscr, "max_lev_bps": lev, "stmt_due_days": due, "cure_days": cd, "grounded": True, "bounds_ok": True}

    RENDER_FNS = {
        "leg-ccpa-authorized-agent-poa": render_ccpa_poa,
        "leg-counterpart-sig-reconcile": render_counterpart,
        "leg-cpi-uplift-cap-calc": render_cpi_uplift,
        "leg-cpra-loyalty-notice-audit": render_cpra_loyalty,
        "leg-credit-facility-covenants": render_credit_covenants,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_pipl(tid, d, u):
        req = ("annual_pi_count", "sensitive_pi_count")
        allowed = {"annual_pi_count", "sensitive_pi_count"}
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_field")
        a = u.int_in(d["annual_pi_count"], 0, 100000000)
        s = u.int_in(d["sensitive_pi_count"], 0, 100000000)
        if a is None or s is None:
            return u.inv(tid, "invalid_field")
        if a >= 100000 or s >= 10000:
            tier, mech = "security_assessment", "cac_security_assessment"
        elif a > 0 or s > 0:
            tier, mech = "standard_contract", "cac_standard_contract"
        else:
            tier, mech = "exempt", "none"
        return {"task_id": tid, "status": "valid", "annual_pi_count": a, "sensitive_pi_count": s, "tier": tier, "mechanism": mech}

    def fn_render_cure(tid, d, u):
        req = ("convenience_notice_days", "breach_cure_days", "nonpayment_cure_days", "prepaid_fee_refund", "clause_ref")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_field")
        c = u.int_in(d["convenience_notice_days"], 0, 365)
        b = u.int_in(d["breach_cure_days"], 0, 180)
        n = u.int_in(d["nonpayment_cure_days"], 0, 180)
        if c is None or b is None or n is None:
            return u.inv(tid, "invalid_field")
        p = d["prepaid_fee_refund"]
        if not isinstance(p, bool):
            return u.inv(tid, "invalid_field")
        ref = u.str_id(d["clause_ref"], 40)
        if ref is None:
            return u.inv(tid, "invalid_field")
        return {"task_id": tid, "status": "valid", "convenience_notice_days": c, "breach_cure_days": b, "nonpayment_cure_days": n, "prepaid_fee_refund": p, "refund_obligation": "pro_rata" if p else "none", "clause_ref": ref}

    def fn_render_fx(tid, d, u):
        req = ("billing_currency", "fx_source", "fx_date", "wire_fee_bearer", "fx_adjustment_trigger", "clause_ref", "source_line")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_field")
        cur = u.str_id(d["billing_currency"], 3)
        src = u.str_id(d["fx_source"], 20)
        dt = u.parse_date(d["fx_date"])
        bearer = u.str_id(d["wire_fee_bearer"], 20)
        trig = u.str_id(d["fx_adjustment_trigger"], 30)
        ref = u.str_id(d["clause_ref"], 40)
        line = u.int_in(d["source_line"], 1, 10000)
        if cur is None or cur not in {"USD", "EUR", "CNY", "GBP", "JPY", "SGD", "HKD"}:
            return u.inv(tid, "invalid_field")
        if src is None or src not in {"ECB", "PBOC", "FED", "BOE"}:
            return u.inv(tid, "invalid_field")
        if dt is None or bearer is None or bearer not in {"remitter", "beneficiary", "shared"}:
            return u.inv(tid, "invalid_field")
        if trig is None or trig not in {"move_over_2pct", "move_over_3pct", "annual_review", "none"}:
            return u.inv(tid, "invalid_field")
        if ref is None or line is None:
            return u.inv(tid, "invalid_field")
        return {"task_id": tid, "status": "valid", "billing_currency": cur, "fx_source": src, "fx_date": dt.isoformat(), "wire_fee_bearer": bearer, "fx_adjustment_trigger": trig, "clause_ref": ref, "source_line": line}

    def fn_render_feed(tid, d, u):
        req = ("internal_use_only", "delayed_quote_minutes", "copyright_legend", "derived_data_owner")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_field")
        b = d["internal_use_only"]
        if not isinstance(b, bool):
            return u.inv(tid, "invalid_field")
        m = u.int_in(d["delayed_quote_minutes"], 0, 1440)
        leg = u.str_id(d["copyright_legend"], 120)
        owner = u.str_id(d["derived_data_owner"], 20)
        if m is None or leg is None or owner is None or owner not in {"provider", "licensee", "joint"}:
            return u.inv(tid, "invalid_field")
        return {"task_id": tid, "status": "valid", "internal_use_only": b, "redistribution_allowed": not b, "delayed_quote_minutes": m, "copyright_legend": leg, "derived_data_owner": owner}

    def fn_render_res(tid, d, u):
        req = ("primary_region", "primary_country", "backup_region", "backup_country", "approved_countries", "contract_term_months")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_field")
        pr = u.str_id(d["primary_region"], 40)
        pc = u.str_id(d["primary_country"], 32)
        br = u.str_id(d["backup_region"], 40)
        bc = u.str_id(d["backup_country"], 32)
        term = u.int_in(d["contract_term_months"], 1, 120)
        raw = d["approved_countries"]
        if pr is None or pc is None or br is None or bc is None or term is None or not isinstance(raw, list) or not (1 <= len(raw) <= 50):
            return u.inv(tid, "invalid_field")
        vals = []
        for item in raw:
            s = u.str_id(item, 32)
            if s is None:
                return u.inv(tid, "invalid_field")
            vals.append(s)
        aps = set(vals)
        ok = pc in aps and bc in aps
        return {"task_id": tid, "status": "valid", "primary_region": pr, "primary_country": pc, "backup_region": br, "backup_country": bc, "approved_countries": sorted(aps), "contract_term_months": term, "compliant": ok, "verdict": "pass" if ok else "fail"}

    RENDER_FNS = {
        "leg-crossborder-pipl-scc-audit": fn_render_pipl,
        "leg-cure-period-matrix": fn_render_cure,
        "leg-currency-fx-fee-extract": fn_render_fx,
        "leg-data-feed-license-rules": fn_render_feed,
        "leg-data-residency-allowlist": fn_render_res,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_email(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("emails", "suppressed"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        emails = d.get("emails")
        suppressed = d.get("suppressed")
        if not isinstance(emails, list) or len(emails) > 200:
            return u.inv(tid, "bad_emails")
        if not isinstance(suppressed, list) or len(suppressed) > 200:
            return u.inv(tid, "bad_suppressed")
        ids = []
        refs_map = {}
        for e in emails:
            if not isinstance(e, dict):
                return u.inv(tid, "bad_emails")
            eid = e.get("id")
            refs = e.get("refs")
            if not isinstance(eid, str) or len(eid) == 0 or len(eid) > 80:
                return u.inv(tid, "bad_emails")
            if not isinstance(refs, list) or len(refs) > 50:
                return u.inv(tid, "bad_emails")
            clean_refs = []
            for r in refs:
                if not isinstance(r, str) or len(r) == 0 or len(r) > 80:
                    return u.inv(tid, "bad_emails")
                clean_refs.append(r)
            if eid in refs_map:
                return u.inv(tid, "dup_id")
            refs_map[eid] = clean_refs
            ids.append(eid)
        sup = []
        for s in suppressed:
            if not isinstance(s, str) or len(s) == 0 or len(s) > 80:
                return u.inv(tid, "bad_suppressed")
            if s not in refs_map:
                return u.inv(tid, "unknown_suppressed")
            sup.append(s)
        idset = set(ids)
        sup_set = set(sup)
        roots = 0
        for eid in ids:
            parents = []
            for r in refs_map[eid]:
                if r in idset:
                    parents.append(r)
            if len(parents) == 0:
                roots += 1
        covered_set = set()
        for k in ids:
            if k in sup_set:
                continue
            stack = list(refs_map[k])
            seen = set()
            while stack:
                x = stack.pop()
                if x in seen:
                    continue
                seen.add(x)
                if x in idset:
                    covered_set.add(x)
                    for r in refs_map[x]:
                        if r not in seen:
                            stack.append(r)
        uncovered = []
        for s in sorted(sup_set):
            if s not in covered_set:
                uncovered.append(s)
        return {
            "task_id": tid,
            "status": "valid",
            "emails": len(ids),
            "suppressed": len(sup_set),
            "roots": roots,
            "covered": len(uncovered) == 0,
            "uncovered": uncovered,
        }

    def fn_render_agreement(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "clause" not in d or d.get("clause") is None:
            return u.need(tid, ["clause"])
        clause = d.get("clause")
        if not isinstance(clause, str) or len(clause.strip()) == 0 or len(clause) > 600:
            return u.inv(tid, "bad_clause")
        lo = clause.lower()
        po_term = ("purchase order" in lo) or ("pre-printed" in lo) or ("preprinted" in lo) or ("po terms" in lo)
        po_rej = ("reject" in lo) or ("supersede" in lo) or ("shall not" in lo) or ("no pre-printed" in lo) or ("not binding" in lo) or ("override" in lo) or ("exclude" in lo)
        rejects_po = po_term and po_rej
        cw_term = ("clickwrap" in lo) or ("browsewrap" in lo) or ("click-through" in lo) or ("click through" in lo)
        cw_rej = ("reject" in lo) or ("supersede" in lo) or ("shall not" in lo) or ("not binding" in lo) or ("no clickwrap" in lo) or ("waive" in lo) or ("modify" in lo)
        rejects_cw = cw_term and cw_rej
        quote = clause.strip()[:80]
        return {
            "task_id": tid,
            "status": "valid",
            "rejects_po_terms": rejects_po,
            "rejects_clickwrap": rejects_cw,
            "quote": quote,
        }

    def fn_render_entity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("party_name", "party_state", "party_ein"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        has_ent = d.get("entities") is not None
        has_csv = d.get("entities_csv") is not None
        if not has_ent and not has_csv:
            return u.need(tid, ["entities", "entities_csv"])
        pn = d.get("party_name")
        ps = d.get("party_state")
        pe = d.get("party_ein")
        if not isinstance(pn, str) or len(pn) == 0 or len(pn) > 120:
            return u.inv(tid, "bad_party")
        if not isinstance(ps, str) or len(ps) == 0 or len(ps) > 40:
            return u.inv(tid, "bad_party")
        if not isinstance(pe, str) or len(pe) == 0 or len(pe) > 40:
            return u.inv(tid, "bad_party")
        ein_valid = len(pe) == 10 and pe[2] == "-" and (pe[:2].isascii() and pe[:2].isdigit()) and (pe[3:].isascii() and pe[3:].isdigit())
        ents = []
        if has_ent:
            raw_ents = d.get("entities")
            if not isinstance(raw_ents, list) or len(raw_ents) > 50:
                return u.inv(tid, "bad_entities")
            for e in raw_ents:
                if not isinstance(e, dict):
                    return u.inv(tid, "bad_entities")
                eid = e.get("id")
                en = e.get("name")
                es = e.get("state")
                ee = e.get("ein")
                ea = e.get("active")
                if not isinstance(eid, int) or isinstance(eid, bool) or eid < 1 or eid > 1000000:
                    return u.inv(tid, "bad_entities")
                if not isinstance(en, str) or len(en) == 0 or len(en) > 120:
                    return u.inv(tid, "bad_entities")
                if not isinstance(es, str) or len(es) == 0 or len(es) > 40:
                    return u.inv(tid, "bad_entities")
                if not isinstance(ee, str) or len(ee) == 0 or len(ee) > 40:
                    return u.inv(tid, "bad_entities")
                if not isinstance(ea, bool):
                    return u.inv(tid, "bad_entities")
                ents.append((en, es, ee, ea))
        else:
            raw_csv = d.get("entities_csv")
            if not isinstance(raw_csv, str) or len(raw_csv) > 4000:
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw_csv, ("id", "name", "state", "ein", "active"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                eid = u.csv_int(row[0], 1, 1000000)
                ea = u.csv_bool(row[4])
                en = row[1]
                es = row[2]
                ee = row[3]
                if eid is None or ea is None:
                    return u.inv(tid, "bad_csv")
                if not isinstance(en, str) or len(en) == 0 or len(en) > 120:
                    return u.inv(tid, "bad_csv")
                if not isinstance(es, str) or len(es) == 0 or len(es) > 40:
                    return u.inv(tid, "bad_csv")
                if not isinstance(ee, str) or len(ee) == 0 or len(ee) > 40:
                    return u.inv(tid, "bad_csv")
                ents.append((en, es, ee, ea))
        name_match = False
        state_match = False
        ein_match = False
        parity = False
        for en, es, ee, ea in ents:
            if not ea:
                continue
            if en == pn:
                name_match = True
                if es == ps:
                    state_match = True
                if ee == pe:
                    ein_match = True
                if es == ps and ee == pe:
                    parity = True
        return {
            "task_id": tid,
            "status": "valid",
            "name_match": name_match,
            "state_match": state_match,
            "ein_match": ein_match,
            "ein_valid": ein_valid,
            "parity": parity and ein_valid,
        }

    def fn_render_lease(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("serials", "term_months", "monthly_cents", "buyout", "total_cents"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        serials = d.get("serials")
        if not isinstance(serials, list) or len(serials) == 0 or len(serials) > 100:
            return u.inv(tid, "bad_serials")
        clean = []
        for s in serials:
            if not isinstance(s, str) or len(s) == 0 or len(s) > 64:
                return u.inv(tid, "bad_serials")
            clean.append(s)
        tm = u.int_in(d.get("term_months"), 1, 600)
        if tm is None:
            return u.inv(tid, "bad_term")
        mc = u.int_in(d.get("monthly_cents"), 1, 1000000000)
        if mc is None:
            return u.inv(tid, "bad_rent")
        tc = u.int_in(d.get("total_cents"), 0, 1000000000000)
        if tc is None:
            return u.inv(tid, "bad_total")
        buyout = d.get("buyout")
        if not isinstance(buyout, str) or buyout not in ("fmv", "one_dollar"):
            return u.inv(tid, "bad_buyout")
        unique = len(set(clean)) == len(clean)
        expected = tm * mc
        return {
            "task_id": tid,
            "status": "valid",
            "serial_count": len(clean),
            "serial_unique": unique,
            "term_months": tm,
            "monthly_cents": mc,
            "expected_total_cents": expected,
            "tie_out": tc == expected,
            "buyout": buyout,
        }

    def fn_render_relief(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "clause" not in d or d.get("clause") is None:
            return u.need(tid, ["clause"])
        clause = d.get("clause")
        if not isinstance(clause, str) or len(clause.strip()) == 0 or len(clause) > 600:
            return u.inv(tid, "bad_clause")
        lo = clause.lower()
        ih = ("irreparable harm" in lo) or ("irreparable injury" in lo)
        er = ("injunctive relief" in lo) or ("equitable relief" in lo) or ("specific performance" in lo)
        bw = ("bond" in lo) and (("waive" in lo) or ("waiver" in lo) or ("without posting" in lo) or ("not required" in lo) or ("no bond" in lo))
        import re
        sections = []
        for m in re.finditer(r"(?i)section\s+([0-9]+(?:\.[0-9]+)*)", clause):
            num = m.group(1)
            if num not in sections:
                sections.append(num)
        sections.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "irreparable_harm": ih,
            "equitable_relief": er,
            "bond_waiver": bw,
            "sections": sections,
        }

    RENDER_FNS = {
        "leg-email-thread-inclusive-map": fn_render_email,
        "leg-entire-agreement-check": fn_render_agreement,
        "leg-entity-ein-registry-parity": fn_render_entity,
        "leg-equipment-lease-schedule": fn_render_lease,
        "leg-equitable-relief-bond-waiver": fn_render_relief,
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
