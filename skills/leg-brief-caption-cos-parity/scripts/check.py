#!/usr/bin/env python3
"""Clean-room independent verifier for leg-brief-caption-cos-parity."""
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
    def fn_check_caption(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        names = ("m_case", "o_case", "c_case", "div", "plt", "dfd", "bar")
        got = []
        for key in names:
            x = u.str_id(d.get(key), 80)
            if x is None:
                return u.inv(tid, "bad_val")
            got.append(x)
        if got[0] != got[1] or got[1] != got[2]:
            return u.inv(tid, "parity")
        bar = got[6]
        if len(bar) != 8:
            return u.inv(tid, "bar")
        for ch in bar[:2]:
            if not ("A" <= ch <= "Z"):
                return u.inv(tid, "bar")
        for ch in bar[2:]:
            if not ("0" <= ch <= "9"):
                return u.inv(tid, "bar")
        fd = u.parse_date(d.get("f_date"))
        sd = u.parse_date(d.get("s_date"))
        if fd is None or sd is None:
            return u.inv(tid, "bad_val")
        if sd < fd:
            return u.inv(tid, "date")
        return {"task_id": tid, "status": "valid", "case_no": got[0], "bar_no": bar, "service_date": sd.isoformat()}

    def fn_check_toa(tid, d, u):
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
        body_set = set()
        for v in body:
            x = u.int_in(v, 1, last)
            if x is None:
                return u.inv(tid, "bad_val")
            if x <= prev:
                return u.inv(tid, "order")
            prev = x
            body_set.add(x)
        order = ("case", "statute", "rule", "secondary")
        seen = set()
        cited = set()
        last_rank = -1
        last_name = ""
        for e in entries:
            if type(e) is not dict or set(e.keys()) != {"kind", "name", "pages"}:
                return u.inv(tid, "bad_val")
            kind = u.str_id(e.get("kind"), 20)
            if kind is None or kind not in order:
                return u.inv(tid, "bad_val")
            name = u.str_id(e.get("name"), 80)
            if name is None:
                return u.inv(tid, "bad_val")
            pages = e.get("pages")
            if type(pages) is not list or not pages or len(pages) > 50:
                return u.inv(tid, "bad_val")
            folded = name.casefold()
            ident = (kind, folded)
            if ident in seen:
                return u.inv(tid, "dup")
            seen.add(ident)
            rank = order.index(kind)
            if rank < last_rank or (rank == last_rank and folded < last_name):
                return u.inv(tid, "order")
            pv = 0
            for p in pages:
                z = u.int_in(p, 1, last)
                if z is None:
                    return u.inv(tid, "bad_val")
                if z <= pv:
                    return u.inv(tid, "order")
                pv = z
                cited.add(z)
            last_rank = rank
            last_name = folded
        if cited != body_set:
            return u.inv(tid, "pages")
        return {"task_id": tid, "status": "valid", "authorities": len(entries), "pages": len(cited)}

    def fn_check_frap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        brief = u.str_id(d.get("brief"), 20)
        if brief != "opening" and brief != "reply":
            return u.inv(tid, "bad_val")
        cap = 13000 if brief == "opening" else 6500
        secs = d.get("sections")
        if type(secs) is not list or not secs or len(secs) > 40:
            return u.inv(tid, "bad_val")
        excl_names = {"caption", "toc", "toa", "signature", "certificates"}
        used = set()
        body_words = 0
        excl_words = 0
        body_count = 0
        for row in secs:
            if type(row) is not dict or set(row.keys()) != {"sec", "words", "excl"}:
                return u.inv(tid, "bad_val")
            name = u.str_id(row.get("sec"), 40)
            if name is None:
                return u.inv(tid, "bad_val")
            words = u.int_in(row.get("words"), 0, 200000)
            if words is None:
                return u.inv(tid, "bad_val")
            flag = row.get("excl")
            if type(flag) is not bool:
                return u.inv(tid, "bad_val")
            if name in used:
                return u.inv(tid, "dup")
            used.add(name)
            if flag is True:
                if name not in excl_names:
                    return u.inv(tid, "bad_val")
                excl_words += words
            else:
                if name in excl_names:
                    return u.inv(tid, "bad_val")
                body_words += words
                body_count += 1
        if body_count == 0:
            return u.inv(tid, "bad_val")
        if body_words > cap:
            return u.inv(tid, "cap")
        return {
            "task_id": tid, "status": "valid", "body_words": body_words,
            "excluded_words": excl_words, "cap": cap, "remaining": cap - body_words,
        }

    def fn_check_consent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        hdr = ("channel", "contact", "text", "ok", "ip", "date", "days")
        rec_keys = {"channel", "contact", "text", "ok", "ip", "date", "days"}
        rows = []
        if "records_csv" in d:
            parsed = u.parse_csv(d.get("records_csv"), hdr, 50)
            if parsed is None:
                return u.inv(tid, "csv")
            if len(parsed) == 0 or len(parsed) > 50:
                return u.inv(tid, "bad_val")
            for r in parsed:
                rows.append((
                    u.str_id(r[0], 10), u.str_id(r[1], 80), u.str_id(r[2], 200),
                    u.csv_bool(r[3]), u.str_id(r[4], 45), u.parse_date(r[5]),
                    u.csv_int(r[6], -1, 3650),
                ))
        else:
            raw = d.get("records")
            if type(raw) is not list or not raw or len(raw) > 50:
                return u.inv(tid, "bad_val")
            for e in raw:
                if type(e) is not dict or set(e.keys()) != rec_keys:
                    return u.inv(tid, "bad_val")
                okv = e.get("ok")
                ok = okv if type(okv) is bool else None
                rows.append((
                    u.str_id(e.get("channel"), 10), u.str_id(e.get("contact"), 80),
                    u.str_id(e.get("text"), 200), ok, u.str_id(e.get("ip"), 45),
                    u.parse_date(e.get("date")), u.int_in(e.get("days"), -1, 3650),
                ))
        optouts = 0
        max_days = -1
        for ch, ct, tx, ok, ip, dt, dy in rows:
            if ch is None or (ch != "sms" and ch != "email"):
                return u.inv(tid, "bad_val")
            if ok is not True:
                return u.inv(tid, "bad_val")
            if ct is None or tx is None or len(tx) < 12:
                return u.inv(tid, "bad_val")
            text_low = tx.lower()
            if ch == "sms":
                num = ct[1:] if ct.startswith("+") else ct
                if not num or len(num) < 7 or len(num) > 15:
                    return u.inv(tid, "bad_val")
                for c in num:
                    if not ("0" <= c <= "9"):
                        return u.inv(tid, "bad_val")
                if "stop" not in text_low:
                    return u.inv(tid, "bad_val")
            else:
                if ct.count("@") != 1:
                    return u.inv(tid, "bad_val")
                left, right = ct.split("@")
                if not left or "." not in right or len(right) < 3:
                    return u.inv(tid, "bad_val")
                if "unsubscribe" not in text_low:
                    return u.inv(tid, "bad_val")
            if ip is None or len(ip) < 7 or ("." not in ip and ":" not in ip):
                return u.inv(tid, "bad_val")
            for c in ip:
                if c not in "0123456789abcdefABCDEF.:":
                    return u.inv(tid, "bad_val")
            if dt is None or dy is None:
                return u.inv(tid, "bad_val")
            if dy > 10:
                return u.inv(tid, "sla")
            if dy >= 0:
                optouts += 1
                if dy > max_days:
                    max_days = dy
        return {"task_id": tid, "status": "valid", "records": len(rows), "optouts": optouts, "max_days": max_days}

    def fn_check_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        auth = u.int_in(d.get("auth"), 1, 1000000000000)
        if auth is None:
            return u.inv(tid, "bad_val")
        hdr = ("cls", "issued", "pool", "over", "cap")
        row_keys = {"cls", "issued", "pool", "over", "cap"}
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
                if type(e) is not dict or set(e.keys()) != row_keys:
                    return u.inv(tid, "bad_val")
                rows.append((
                    u.str_id(e.get("cls"), 20), u.int_in(e.get("issued"), 0, 1000000000000),
                    u.int_in(e.get("pool"), 0, 1000000000000), u.int_in(e.get("over"), 0, 1000000000000),
                    u.int_in(e.get("cap"), 1, 1000000000000),
                ))
        order = ("common", "preferred", "options", "warrants")
        total = 0
        fds = []
        for i in range(4):
            cls, issued, pool, over, cap = rows[i]
            if cls is None or cls != order[i]:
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

    CHECK_FNS = {
        "leg-brief-caption-cos-parity": fn_check_caption,
        "leg-brief-toa-page-reconcile": fn_check_toa,
        "leg-brief-wordcount-frap32": fn_check_frap,
        "leg-canspam-tcpa-consent-audit": fn_check_consent,
        "leg-captable-fully-diluted-tie": fn_check_cap,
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
    return CHECK_FNS


def _init_b1():
    def check_ccpa_poa(tid, d, u):
        fields = ("auth_type", "signer", "sig_present", "id_verified")
        if not isinstance(d, dict):
            return {"task_id": tid, "status": "invalid", "error": "bad_payload"}
        missing = []
        for f in fields:
            if f not in d:
                missing.append(f)
            elif d[f] is None:
                missing.append(f)
            elif isinstance(d[f], str) and d[f].strip() == "":
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        auth = d["auth_type"]
        if not isinstance(auth, str) or auth != "poa" and auth != "signed_permission":
            return {"task_id": tid, "status": "invalid", "error": "bad_auth_type"}
        if u.str_id(d["signer"], 80) is None:
            return u.inv(tid, "bad_signer")
        sig = d["sig_present"]
        ident = d["id_verified"]
        if not isinstance(sig, bool):
            return u.inv(tid, "bad_signature")
        if not isinstance(ident, bool):
            return u.inv(tid, "bad_identity")
        allowed = bool(sig and ident)
        return {"task_id": tid, "status": "valid", "authorized": allowed, "release_access": allowed, "signature_ok": sig, "identity_verified": ident}

    def check_counterpart(tid, d, u):
        keys = ("title_a", "title_b", "eff_a", "eff_b", "sig_a", "sig_b", "party_a", "party_b")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in keys:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        title1 = u.str_id(d["title_a"], 120)
        title2 = u.str_id(d["title_b"], 120)
        if title1 is None or title2 is None:
            return u.inv(tid, "bad_title")
        party1 = u.str_id(d["party_a"], 80)
        party2 = u.str_id(d["party_b"], 80)
        if party1 is None or party2 is None:
            return u.inv(tid, "bad_party")
        dates = []
        for key in ("eff_a", "eff_b", "sig_a", "sig_b"):
            val = u.parse_date(d[key])
            if val is None:
                return u.inv(tid, "bad_date")
            dates.append(val)
        title_ok = title1.strip().lower() == title2.strip().lower()
        eff_ok = dates[0] == dates[1]
        distinct = party1.strip().lower() != party2.strip().lower()
        complete = True
        return {"task_id": tid, "status": "valid", "title_match": title_ok, "effective_match": eff_ok, "parties_distinct": distinct, "dates_complete": complete, "reconciled": bool(title_ok and eff_ok and distinct and complete)}

    def check_cpi_uplift(tid, d, u):
        req = ("prior_cents", "pub_bps", "cap_bps", "clause_text", "clause_quote", "quoted_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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
        applied = min(pub, cap)
        uplift = u.div_he(prior * applied, 10000)
        expected = prior + uplift
        return {"task_id": tid, "status": "valid", "applied_bps": applied, "uplift_cents": uplift, "expected_cents": expected, "quote_ok": quoted == expected, "grounded": True}

    def check_cpra_loyalty(tid, d, u):
        req = ("terms_text", "val_quote", "mat_quote", "optin_quote", "withdraw_quote")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if missing:
            return u.need(tid, missing)
        text = u.str_id(d["terms_text"], 2000)
        quotes = []
        for k in ("val_quote", "mat_quote", "optin_quote", "withdraw_quote"):
            q = u.str_id(d[k], 500)
            if q is None:
                return u.inv(tid, "bad_text")
            quotes.append(q)
        if text is None:
            return u.inv(tid, "bad_text")
        for q in quotes:
            if q not in text:
                return u.inv(tid, "quote_not_grounded")
        return {"task_id": tid, "status": "valid", "valuation_ok": True, "terms_ok": True, "optin_ok": True, "withdrawal_ok": True, "audit_pass": True}

    def check_credit_covenants(tid, d, u):
        req = ("cov_text", "dscr_q", "lev_q", "rep_q", "cure_q", "dscr_bps", "lev_bps", "due_days", "cure_days")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        text = u.str_id(d["cov_text"], 2000)
        quotes = []
        for k in ("dscr_q", "lev_q", "rep_q", "cure_q"):
            q = u.str_id(d[k], 500)
            if q is None:
                return u.inv(tid, "bad_text")
            quotes.append(q)
        if text is None:
            return u.inv(tid, "bad_text")
        dscr = u.int_in(d["dscr_bps"], 1, 10000)
        lev = u.int_in(d["lev_bps"], 1, 10000)
        if dscr is None or lev is None:
            return u.inv(tid, "bad_ratio")
        due = u.int_in(d["due_days"], 1, 365)
        cd = u.int_in(d["cure_days"], 1, 365)
        if due is None or cd is None:
            return u.inv(tid, "bad_days")
        for q in quotes:
            if q not in text:
                return u.inv(tid, "quote_not_grounded")
        return {"task_id": tid, "status": "valid", "min_dscr_bps": dscr, "max_lev_bps": lev, "stmt_due_days": due, "cure_days": cd, "grounded": True, "bounds_ok": True}

    CHECK_FNS = {
        "leg-ccpa-authorized-agent-poa": check_ccpa_poa,
        "leg-counterpart-sig-reconcile": check_counterpart,
        "leg-cpi-uplift-cap-calc": check_cpi_uplift,
        "leg-cpra-loyalty-notice-audit": check_cpra_loyalty,
        "leg-credit-facility-covenants": check_credit_covenants,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_pipl(tid, d, u):
        allowed = {"sensitive_pi_count", "annual_pi_count"}
        req = ("annual_pi_count", "sensitive_pi_count")
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        miss = [f for f in req if f not in d or d[f] is None]
        if len(miss) > 0:
            return u.need(tid, miss)
        bad = [k for k in d.keys() if k not in allowed]
        if len(bad) > 0:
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

    def fn_check_cure(tid, d, u):
        allowed = {"convenience_notice_days", "breach_cure_days", "nonpayment_cure_days", "prepaid_fee_refund", "clause_ref"}
        req = ("convenience_notice_days", "breach_cure_days", "nonpayment_cure_days", "prepaid_fee_refund", "clause_ref")
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        miss = [f for f in req if f not in d or d[f] is None]
        if len(miss) > 0:
            return u.need(tid, miss)
        if any(k not in allowed for k in d):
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

    def fn_check_fx(tid, d, u):
        allowed = {"billing_currency", "fx_source", "fx_date", "wire_fee_bearer", "fx_adjustment_trigger", "clause_ref", "source_line"}
        req = ("billing_currency", "fx_source", "fx_date", "wire_fee_bearer", "fx_adjustment_trigger", "clause_ref", "source_line")
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        miss = [f for f in req if f not in d or d[f] is None]
        if len(miss) > 0:
            return u.need(tid, miss)
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_field")
        cur = u.str_id(d["billing_currency"], 3)
        src = u.str_id(d["fx_source"], 20)
        dt = u.parse_date(d["fx_date"])
        bearer = u.str_id(d["wire_fee_bearer"], 20)
        trig = u.str_id(d["fx_adjustment_trigger"], 30)
        ref = u.str_id(d["clause_ref"], 40)
        line = u.int_in(d["source_line"], 1, 10000)
        if cur is None or cur not in {"USD", "EUR", "CNY", "GBP", "JPY", "SGD", "HKD"} or src is None or src not in {"ECB", "PBOC", "FED", "BOE"}:
            return u.inv(tid, "invalid_field")
        if dt is None or bearer is None or bearer not in {"remitter", "beneficiary", "shared"} or ref is None or line is None:
            return u.inv(tid, "invalid_field")
        if trig is None or trig not in {"move_over_2pct", "move_over_3pct", "annual_review", "none"}:
            return u.inv(tid, "invalid_field")
        return {"task_id": tid, "status": "valid", "billing_currency": cur, "fx_source": src, "fx_date": dt.isoformat(), "wire_fee_bearer": bearer, "fx_adjustment_trigger": trig, "clause_ref": ref, "source_line": line}

    def fn_check_feed(tid, d, u):
        allowed = {"internal_use_only", "delayed_quote_minutes", "copyright_legend", "derived_data_owner"}
        req = ("internal_use_only", "delayed_quote_minutes", "copyright_legend", "derived_data_owner")
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        miss = [f for f in req if f not in d or d[f] is None]
        if len(miss) > 0:
            return u.need(tid, miss)
        if any(k not in allowed for k in d):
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

    def fn_check_res(tid, d, u):
        allowed = {"primary_region", "primary_country", "backup_region", "backup_country", "approved_countries", "contract_term_months"}
        req = ("primary_region", "primary_country", "backup_region", "backup_country", "approved_countries", "contract_term_months")
        if type(d) is not dict:
            return u.inv(tid, "invalid_field")
        miss = [f for f in req if f not in d or d[f] is None]
        if len(miss) > 0:
            return u.need(tid, miss)
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_field")
        pr = u.str_id(d["primary_region"], 40)
        pc = u.str_id(d["primary_country"], 32)
        br = u.str_id(d["backup_region"], 40)
        bc = u.str_id(d["backup_country"], 32)
        term = u.int_in(d["contract_term_months"], 1, 120)
        raw = d["approved_countries"]
        if pr is None or pc is None or br is None or bc is None or term is None or not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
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

    CHECK_FNS = {
        "leg-crossborder-pipl-scc-audit": fn_check_pipl,
        "leg-cure-period-matrix": fn_check_cure,
        "leg-currency-fx-fee-extract": fn_check_fx,
        "leg-data-feed-license-rules": fn_check_feed,
        "leg-data-residency-allowlist": fn_check_res,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_email(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("emails", "suppressed") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        em_src, sup_src = d["emails"], d["suppressed"]
        if type(em_src) is not list or len(em_src) > 200:
            return u.inv(tid, "bad_emails")
        if type(sup_src) is not list or len(sup_src) > 200:
            return u.inv(tid, "bad_suppressed")
        adj: dict[str, list[str]] = {}
        order_ids: list[str] = []
        for rec in em_src:
            if type(rec) is not dict:
                return u.inv(tid, "bad_emails")
            eid, refs = rec.get("id"), rec.get("refs")
            if type(eid) is not str or not (1 <= len(eid) <= 80):
                return u.inv(tid, "bad_emails")
            if type(refs) is not list or len(refs) > 50 or any(type(r) is not str or not (1 <= len(r) <= 80) for r in refs):
                return u.inv(tid, "bad_emails")
            if eid in adj:
                return u.inv(tid, "dup_id")
            adj[eid] = list(refs)
            order_ids.append(eid)
        sup_set: set[str] = set()
        for s_id in sup_src:
            if type(s_id) is not str or not (1 <= len(s_id) <= 80):
                return u.inv(tid, "bad_suppressed")
            if s_id not in adj:
                return u.inv(tid, "unknown_suppressed")
            sup_set.add(s_id)
        all_ids = set(order_ids)
        root_cnt = sum(1 for eid in order_ids if not any(r in all_ids for r in adj[eid]))
        reachable: set[str] = set()
        for start in order_ids:
            if start in sup_set:
                continue
            frontier = [r for r in adj[start] if r in all_ids]
            visited: set[str] = set()
            while frontier:
                cur = frontier.pop()
                if cur in visited:
                    continue
                visited.add(cur)
                reachable.add(cur)
                frontier.extend(r for r in adj[cur] if r in all_ids and r not in visited)
        missing_cov = sorted(s for s in sup_set if s not in reachable)
        return {
            "task_id": tid, "status": "valid", "emails": len(order_ids),
            "suppressed": len(sup_set), "roots": root_cnt,
            "covered": not missing_cov, "uncovered": missing_cov,
        }

    def fn_check_agreement(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        txt = d.get("clause")
        if txt is None:
            return u.need(tid, ["clause"])
        if type(txt) is not str or not txt.strip() or len(txt) > 600:
            return u.inv(tid, "bad_clause")
        low = txt.lower()
        po_kw = ("purchase order", "pre-printed", "preprinted", "po terms")
        po_neg = ("reject", "supersede", "shall not", "no pre-printed", "not binding", "override", "exclude")
        cw_kw = ("clickwrap", "browsewrap", "click-through", "click through")
        cw_neg = ("reject", "supersede", "shall not", "not binding", "no clickwrap", "waive", "modify")
        return {
            "task_id": tid, "status": "valid",
            "rejects_po_terms": any(w in low for w in po_kw) and any(w in low for w in po_neg),
            "rejects_clickwrap": any(w in low for w in cw_kw) and any(w in low for w in cw_neg),
            "quote": txt.strip()[:80],
        }

    def fn_check_entity(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("party_name", "party_state", "party_ein") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        if d.get("entities") is None and d.get("entities_csv") is None:
            return u.need(tid, ["entities", "entities_csv"])
        p_name, p_state, p_ein = d["party_name"], d["party_state"], d["party_ein"]
        if type(p_name) is not str or not (1 <= len(p_name) <= 120):
            return u.inv(tid, "bad_party")
        if type(p_state) is not str or not (1 <= len(p_state) <= 40):
            return u.inv(tid, "bad_party")
        if type(p_ein) is not str or not (1 <= len(p_ein) <= 40):
            return u.inv(tid, "bad_party")
        ein_ok = len(p_ein) == 10 and p_ein[2] == "-" and (p_ein[:2].isascii() and p_ein[:2].isdigit()) and (p_ein[3:].isascii() and p_ein[3:].isdigit())
        registry = []
        if d.get("entities") is not None:
            src = d["entities"]
            if type(src) is not list or len(src) > 50:
                return u.inv(tid, "bad_entities")
            for rec in src:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_entities")
                eid = u.int_in(rec.get("id"), 1, 1000000)
                en, es, ee, ea = rec.get("name"), rec.get("state"), rec.get("ein"), rec.get("active")
                if eid is None or type(ea) is not bool:
                    return u.inv(tid, "bad_entities")
                if type(en) is not str or not (1 <= len(en) <= 120):
                    return u.inv(tid, "bad_entities")
                if type(es) is not str or not (1 <= len(es) <= 40):
                    return u.inv(tid, "bad_entities")
                if type(ee) is not str or not (1 <= len(ee) <= 40):
                    return u.inv(tid, "bad_entities")
                registry.append((en, es, ee, ea))
        else:
            raw_c = d["entities_csv"]
            if type(raw_c) is not str or len(raw_c) > 4000:
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(raw_c, ("id", "name", "state", "ein", "active"), max_rows=50)
            if tbl is None:
                return u.inv(tid, "bad_csv")
            for row in tbl:
                if type(row) is not list or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                eid = u.csv_int(row[0], 1, 1000000)
                ea = u.csv_bool(row[4])
                en, es, ee = row[1], row[2], row[3]
                if eid is None or ea is None:
                    return u.inv(tid, "bad_csv")
                if type(en) is not str or not (1 <= len(en) <= 120):
                    return u.inv(tid, "bad_csv")
                if type(es) is not str or not (1 <= len(es) <= 40):
                    return u.inv(tid, "bad_csv")
                if type(ee) is not str or not (1 <= len(ee) <= 40):
                    return u.inv(tid, "bad_csv")
                registry.append((en, es, ee, ea))
        active_named = [(es, ee) for en, es, ee, ea in registry if ea and en == p_name]
        nm_hit = bool(active_named)
        st_hit = any(es == p_state for es, _ in active_named)
        ein_hit = any(ee == p_ein for _, ee in active_named)
        full_hit = any(es == p_state and ee == p_ein for es, ee in active_named)
        return {
            "task_id": tid, "status": "valid", "name_match": nm_hit,
            "state_match": st_hit, "ein_match": ein_hit,
            "ein_valid": ein_ok, "parity": full_hit and ein_ok,
        }

    def fn_check_lease(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("serials", "term_months", "monthly_cents", "buyout", "total_cents")
        lacking = [k for k in fields if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        sers = d["serials"]
        if type(sers) is not list or not (1 <= len(sers) <= 100) or any(type(s) is not str or not (1 <= len(s) <= 64) for s in sers):
            return u.inv(tid, "bad_serials")
        term_m = u.int_in(d["term_months"], 1, 600)
        if term_m is None:
            return u.inv(tid, "bad_term")
        rent_c = u.int_in(d["monthly_cents"], 1, 10**9)
        if rent_c is None:
            return u.inv(tid, "bad_rent")
        tot_c = u.int_in(d["total_cents"], 0, 10**12)
        if tot_c is None:
            return u.inv(tid, "bad_total")
        bo = d["buyout"]
        if type(bo) is not str or bo not in {"fmv", "one_dollar"}:
            return u.inv(tid, "bad_buyout")
        exp_tot = term_m * rent_c
        return {
            "task_id": tid, "status": "valid", "serial_count": len(sers),
            "serial_unique": len(set(sers)) == len(sers), "term_months": term_m,
            "monthly_cents": rent_c, "expected_total_cents": exp_tot,
            "tie_out": tot_c == exp_tot, "buyout": bo,
        }

    def fn_check_relief(tid, d, u):
        import re
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        txt = d.get("clause")
        if txt is None:
            return u.need(tid, ["clause"])
        if type(txt) is not str or not txt.strip() or len(txt) > 600:
            return u.inv(tid, "bad_clause")
        low = txt.lower()
        secs = sorted({m.group(1) for m in re.finditer(r"(?i)section\s+([0-9]+(?:\.[0-9]+)*)", txt)})
        return {
            "task_id": tid, "status": "valid",
            "irreparable_harm": any(p in low for p in ("irreparable harm", "irreparable injury")),
            "equitable_relief": any(p in low for p in ("injunctive relief", "equitable relief", "specific performance")),
            "bond_waiver": ("bond" in low) and any(p in low for p in ("waive", "waiver", "without posting", "not required", "no bond")),
            "sections": secs,
        }

    CHECK_FNS = {
        "leg-email-thread-inclusive-map": fn_check_email,
        "leg-entire-agreement-check": fn_check_agreement,
        "leg-entity-ein-registry-parity": fn_check_entity,
        "leg-equipment-lease-schedule": fn_check_lease,
        "leg-equitable-relief-bond-waiver": fn_check_relief,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Motion, Proposed Order & Certificate of Service to docket & party lint": "leg-brief-caption-cos-parity",
  "Court brief body pages + Table of Authorities to page & category audit": "leg-brief-toa-page-reconcile",
  "Appellate brief text by section to FRAP 32(a)(7) Type-Volume cert JSON": "leg-brief-wordcount-frap32",
  "SMS/email opt-in log CSV + copy to TCPA PEWC & CAN-SPAM 10d audit": "leg-canspam-tcpa-consent-audit",
  "Cap table ledger CSV (common, preferred, options, warrants) to 100% tie": "leg-captable-fully-diluted-tie",
  "Agent-submitted DSAR packet JSON to CCPA POA / signed-permission check": "leg-ccpa-authorized-agent-poa",
  "Multi-PDF counterpart signature pages to unified execution ledger JSON": "leg-counterpart-sig-reconcile",
  "Prior ACV + CPI index + cap clause to verified renewal price JSON": "leg-cpi-uplift-cap-calc",
  "Consumer loyalty-program terms text to CPRA Financial Incentive audit JSON": "leg-cpra-loyalty-notice-audit",
  "Loan/credit agreement text to DSCR floor, leverage max & reporting JSON": "leg-credit-facility-covenants",
  "China/APAC outbound data-transfer inventory to PIPL volume & SCC audit": "leg-crossborder-pipl-scc-audit",
  "Termination section text to convenience, breach cure & refund matrix JSON": "leg-cure-period-matrix",
  "Cross-border pricing schedule to currency, FX source & wire-fee JSON": "leg-currency-fx-fee-extract",
  "Market/alt-data feed license text to redistribution ban & attribution JSON": "leg-data-feed-license-rules",
  "Cloud contract hosting clause + region policy to residency pass/fail JSON": "leg-data-residency-allowlist",
  "Email collection JSON with Message-ID/References to inclusive dedupe map": "leg-email-thread-inclusive-map",
  "Integration clause text to PO-terms override & anti-clickwrap audit JSON": "leg-entire-agreement-check",
  "Contract party header + entity master CSV to exact name & EIN parity": "leg-entity-ein-registry-parity",
  "Hardware/equipment lease schedule to serial, buyout & payment tie-out": "leg-equipment-lease-schedule",
  "Remedies clause text to injunctive-relief & bond-waiver flags JSON": "leg-equitable-relief-bond-waiver"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        _has_esc = False
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            has_int = False
            for _rv in raw_pay.values():
                if type(_rv) is int:
                    has_int = True
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str and not has_esc:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
            if has_int:
                hints.append("Keep unquoted memo integers as JSON numbers, never quoted strings.")
            _has_esc = has_esc
        if not _has_esc:
            hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
