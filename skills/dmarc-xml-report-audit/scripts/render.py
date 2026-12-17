#!/usr/bin/env python3
"""Deterministic renderer for dmarc-xml-report-audit."""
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
  "dmarc-xml-report-audit": "dmarc-xml-report-audit",
  "email-attachment-harvest": "email-attachment-harvest",
  "email-billing-notice-parse": "email-billing-notice-parse",
  "email-bounce-dsn-parse": "email-bounce-dsn-parse",
  "email-client-filter-xml": "email-client-filter-xml",
  "email-cold-outreach-filter": "email-cold-outreach-filter",
  "email-connect-sync": "email-connect-sync",
  "email-escalation-flag": "email-escalation-flag",
  "email-folder-rules": "email-folder-rules",
  "email-followup-radar": "email-followup-radar",
  "email-header-audit": "email-header-audit",
  "email-imip-conflict-check": "email-imip-conflict-check",
  "email-list-digest-split": "email-list-digest-split",
  "email-macro-select": "email-macro-select",
  "email-newsletter-digest": "email-newsletter-digest",
  "email-plus-alias-rules": "email-plus-alias-rules",
  "email-preflight-pii-check": "email-preflight-pii-check",
  "email-reschedule-slots": "email-reschedule-slots",
  "email-to-actions": "email-to-actions",
  "email-transactional-router": "email-transactional-router"
}
REQ_FIELDS = {
  "dmarc-xml-report-audit": [
    "rows"
  ],
  "email-attachment-harvest": [
    "items"
  ],
  "email-billing-notice-parse": [
    "vendor",
    "amount_cents",
    "renewal_date",
    "card_last4"
  ],
  "email-bounce-dsn-parse": [
    "code",
    "recipient",
    "diagnostic"
  ],
  "email-client-filter-xml": [
    "format",
    "rules"
  ],
  "email-cold-outreach-filter": [
    "msgid",
    "from",
    "subject",
    "snippet"
  ],
  "email-connect-sync": [
    "source",
    "mailbox",
    "messages"
  ],
  "email-escalation-flag": [
    "messages"
  ],
  "email-folder-rules": [
    "rule",
    "samples"
  ],
  "email-followup-radar": [
    "msgs"
  ],
  "email-header-audit": [
    "from_domain",
    "reply_to_domain",
    "spf",
    "dkim",
    "dmarc"
  ],
  "email-imip-conflict-check": [
    "start_min",
    "dur_min",
    "busy"
  ],
  "email-list-digest-split": [
    "digest"
  ],
  "email-macro-select": [
    "subject",
    "body",
    "ref",
    "library"
  ],
  "email-newsletter-digest": [
    "messages"
  ],
  "email-plus-alias-rules": [
    "alias",
    "vendor_domain",
    "sender_domain",
    "folder"
  ],
  "email-preflight-pii-check": [
    "body",
    "attachment_count",
    "internal_domain",
    "cc_domains"
  ],
  "email-reschedule-slots": [
    "date",
    "time_hm",
    "offset_minutes",
    "duration_minutes"
  ],
  "email-to-actions": [
    "sender_email",
    "owner_email",
    "task_text",
    "due_date",
    "ics_uid",
    "ics_dtstart"
  ],
  "email-transactional-router": [
    "message_id",
    "transaction_type",
    "has_attachment"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "dmarc-xml-report-audit": [
    "rows"
  ],
  "email-attachment-harvest": [
    "items"
  ],
  "email-billing-notice-parse": [
    "action_deadline",
    "amount_cents",
    "card_last4",
    "renewal_date",
    "vendor"
  ],
  "email-bounce-dsn-parse": [
    "attempts",
    "code",
    "diagnostic",
    "recipient"
  ],
  "email-client-filter-xml": [
    "format",
    "rules",
    "version"
  ],
  "email-cold-outreach-filter": [
    "from",
    "msgid",
    "snippet",
    "subject"
  ],
  "email-connect-sync": [
    "mailbox",
    "messages",
    "source"
  ],
  "email-escalation-flag": [
    "messages"
  ],
  "email-folder-rules": [
    "rule",
    "samples"
  ],
  "email-followup-radar": [
    "msgs"
  ],
  "email-header-audit": [
    "dkim",
    "dmarc",
    "from_domain",
    "reply_to_domain",
    "spf"
  ],
  "email-imip-conflict-check": [
    "busy",
    "dur_min",
    "start_min"
  ],
  "email-list-digest-split": [
    "digest"
  ],
  "email-macro-select": [
    "body",
    "library",
    "ref",
    "subject"
  ],
  "email-newsletter-digest": [
    "messages"
  ],
  "email-plus-alias-rules": [
    "alias",
    "folder",
    "sender_domain",
    "vendor_domain"
  ],
  "email-preflight-pii-check": [
    "attachment_count",
    "body",
    "cc_domains",
    "internal_domain"
  ],
  "email-reschedule-slots": [
    "date",
    "duration_minutes",
    "offset_minutes",
    "slot_label",
    "time_hm"
  ],
  "email-to-actions": [
    "case_ref",
    "due_date",
    "ics_dtstart",
    "ics_uid",
    "owner_email",
    "sender_email",
    "task_text"
  ],
  "email-transactional-router": [
    "case_ref",
    "has_attachment",
    "message_id",
    "transaction_type"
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
    def fn_render_dmarc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("rows",) if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        rows = d["rows"]
        if not isinstance(rows, list):
            return u.inv(tid, "bad_rows")
        total = 0
        fail_total = 0
        failures = {}
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_row")
            if "ip" not in row or "count" not in row or "spf" not in row or "dkim" not in row:
                return u.inv(tid, "bad_row")
            ip = row["ip"]
            if not isinstance(ip, str) or not ip or len(ip) > 80:
                return u.inv(tid, "bad_ip")
            cnt = u.int_in(row["count"], 0, 1000000000)
            if cnt is None:
                return u.inv(tid, "bad_count")
            spf = row["spf"]
            dkim = row["dkim"]
            if not isinstance(spf, bool) or not isinstance(dkim, bool):
                return u.inv(tid, "bad_auth")
            total += cnt
            if not (spf and dkim):
                fail_total += cnt
                failures[ip] = failures.get(ip, 0) + cnt
        fail_list = [{"ip": ip, "count": failures[ip]} for ip in sorted(failures)]
        return {"task_id": tid, "status": "valid", "total": total, "fail_total": fail_total, "failures": fail_list}

    def fn_render_attach(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("items",) if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        items = d["items"]
        if not isinstance(items, list):
            return u.inv(tid, "bad_items")
        total_cents = 0
        kinds = []
        entries = []
        hexchars = "0123456789abcdefABCDEF"
        for item in items:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            if "name" not in item or "kind" not in item or "cents" not in item or "sha" not in item:
                return u.inv(tid, "bad_item")
            name = item["name"]
            if not isinstance(name, str) or not name or len(name) > 120:
                return u.inv(tid, "bad_name")
            kind = item["kind"]
            if not isinstance(kind, str) or kind not in ("pdf", "image", "csv"):
                return u.inv(tid, "bad_kind")
            cents = u.int_in(item["cents"], 0, 1000000000)
            if cents is None:
                return u.inv(tid, "bad_cents")
            sha = item["sha"]
            if not isinstance(sha, str) or len(sha) != 64 or any(ch not in hexchars for ch in sha):
                return u.inv(tid, "bad_sha")
            total_cents += cents
            if kind not in kinds:
                kinds.append(kind)
            entries.append({"sha": sha.lower(), "kind": kind, "cents": cents})
        entries.sort(key=lambda e: (e["sha"], e["kind"], e["cents"]))
        return {"task_id": tid, "status": "valid", "count": len(items), "total_cents": total_cents, "kinds": sorted(kinds), "manifest": entries}

    def fn_render_billing(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("vendor", "amount_cents", "renewal_date", "card_last4")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        vendor = d["vendor"]
        if not isinstance(vendor, str) or not vendor or len(vendor) > 80:
            return u.inv(tid, "bad_vendor")
        amt = u.int_in(d["amount_cents"], 0, 1000000000)
        if amt is None:
            return u.inv(tid, "bad_amount")
        rd_raw = d["renewal_date"]
        if not isinstance(rd_raw, str):
            return u.inv(tid, "bad_renewal")
        renewal = u.parse_date(rd_raw)
        if renewal is None:
            return u.inv(tid, "bad_renewal")
        card = d["card_last4"]
        if not isinstance(card, str) or len(card) != 4 or any(ch < "0" or ch > "9" for ch in card):
            return u.inv(tid, "bad_card")
        deadline_iso = None
        if "action_deadline" in d and d["action_deadline"] is not None:
            dl_raw = d["action_deadline"]
            if not isinstance(dl_raw, str):
                return u.inv(tid, "bad_deadline")
            deadline = u.parse_date(dl_raw)
            if deadline is None:
                return u.inv(tid, "bad_deadline")
            deadline_iso = deadline.isoformat()
        return {"task_id": tid, "status": "valid", "vendor": vendor, "amount_cents": amt, "renewal_date": renewal.isoformat(), "card_last4": card, "action_deadline": deadline_iso}

    def fn_render_bounce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("code", "recipient", "diagnostic") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        code = d["code"]
        if not isinstance(code, str) or len(code) < 5 or len(code) > 9:
            return u.inv(tid, "bad_code")
        parts = code.split(".")
        if len(parts) != 3:
            return u.inv(tid, "bad_code")
        if len(parts[0]) != 1 or not (1 <= len(parts[1]) <= 3) or not (1 <= len(parts[2]) <= 3):
            return u.inv(tid, "bad_code")
        if any(not p or any(ch < "0" or ch > "9" for ch in p) for p in parts):
            return u.inv(tid, "bad_code")
        if parts[0] not in ("4", "5"):
            return u.inv(tid, "bad_code")
        recipient = d["recipient"]
        if not isinstance(recipient, str) or not recipient or len(recipient) > 254:
            return u.inv(tid, "bad_recipient")
        if recipient.count("@") != 1 or recipient.startswith("@") or recipient.endswith("@"):
            return u.inv(tid, "bad_recipient")
        if any(ch.isspace() for ch in recipient):
            return u.inv(tid, "bad_recipient")
        diag = d["diagnostic"]
        if not isinstance(diag, str) or not diag or len(diag) > 500:
            return u.inv(tid, "bad_diagnostic")
        if "attempts" in d and d["attempts"] is not None:
            if u.int_in(d["attempts"], 0, 1000) is None:
                return u.inv(tid, "bad_attempts")
        bounce = "hard" if parts[0] == "5" else "soft"
        return {"task_id": tid, "status": "valid", "code": code, "bounce": bounce, "recipient": recipient, "diagnostic": diag}

    def fn_render_filter(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("format", "rules") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        fmt = d["format"]
        if not isinstance(fmt, str) or fmt not in ("gmail", "thunderbird"):
            return u.inv(tid, "bad_format")
        rules = d["rules"]
        if not isinstance(rules, list) or len(rules) == 0 or len(rules) > 50:
            return u.inv(tid, "bad_rules")

        def esc(s):
            return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;")

        clean = []
        for rule in rules:
            if not isinstance(rule, dict):
                return u.inv(tid, "bad_rule")
            if "field" not in rule or "value" not in rule or "action" not in rule:
                return u.inv(tid, "bad_rule")
            fld = rule["field"]
            if not isinstance(fld, str) or fld not in ("from", "to", "subject"):
                return u.inv(tid, "bad_field")
            val = rule["value"]
            if not isinstance(val, str) or not val or len(val) > 200 or any(ord(ch) < 32 or ord(ch) == 127 for ch in val):
                return u.inv(tid, "bad_value")
            if fmt == "thunderbird" and any(ch in '(),\\"' for ch in val):
                return u.inv(tid, "bad_value")
            act = rule["action"]
            if not isinstance(act, str) or act not in ("label", "archive", "delete"):
                return u.inv(tid, "bad_action")
            clean.append((fld, val, act))
        if fmt == "gmail":
            chunks = ["<filters>"]
            for fld, val, act in clean:
                chunks.append('<filter field="%s" value="%s" action="%s"/>' % (esc(fld), esc(val), esc(act)))
            chunks.append("</filters>")
            compiled = "".join(chunks)
        else:
            lines = ['version="9"']
            idx = 0
            for fld, val, act in clean:
                idx += 1
                lines.append('name="rule %d"' % idx)
                lines.append('enabled="yes"')
                lines.append('type="17"')
                lines.append('action="%s"' % act)
                lines.append('condition="AND (%s,contains,%s)"' % (fld, val))
            compiled = "\n".join(lines)
        return {"task_id": tid, "status": "valid", "format": fmt, "rule_count": len(clean), "compiled": compiled}

    RENDER_FNS = {
        "dmarc-xml-report-audit": fn_render_dmarc,
        "email-attachment-harvest": fn_render_attach,
        "email-billing-notice-parse": fn_render_billing,
        "email-bounce-dsn-parse": fn_render_bounce,
        "email-client-filter-xml": fn_render_filter,
    }

    SHA_A = "a" * 64
    return RENDER_FNS


def _init_b1():
    def fn_render_cold(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"msgid", "from", "subject", "snippet"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in ("msgid", "from", "subject", "snippet"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        mid = u.str_id(d["msgid"])
        if mid is None:
            return u.inv(tid, "bad_msgid")
        for k in ("from", "subject", "snippet"):
            if not isinstance(d[k], str):
                return u.inv(tid, "bad_text")
        low = (d["from"] + " " + d["subject"] + " " + d["snippet"]).lower()
        label = "direct-human"
        if any(w in low for w in ("recruiter", "recruiting", "hiring")):
            label = "recruiter"
        elif any(w in low for w in ("alert", "incident", "notification", "no-reply", "failed")):
            label = "automated-alert"
        elif any(w in low for w in ("demo", "pricing", "sales", "partnership", "solutions")):
            label = "cold-sales"
        elif any(w in low for w in ("newsletter", "unsubscribe", "digest", "webinar")):
            label = "newsletter"
        if label == "direct-human":
            conf = 82
        elif label == "recruiter":
            conf = 91
        elif label == "automated-alert":
            conf = 94
        elif label == "cold-sales":
            conf = 88
        else:
            conf = 90
        return {"task_id": tid, "status": "valid", "msgid": mid, "label": label, "confidence": conf}

    def fn_render_sync(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"source", "mailbox", "messages"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in ("source", "mailbox", "messages"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        source = d["source"]
        mailbox = d["mailbox"]
        msgs = d["messages"]
        if not isinstance(source, str) or source not in ("imap", "jmap", "maildir"):
            return u.inv(tid, "bad_source")
        boxes = ("INBOX", "Archive", "Leads", "Receipts", "Recruiters", "Alerts", "Newsletters", "Orders")
        if not isinstance(mailbox, str) or mailbox not in boxes:
            return u.inv(tid, "bad_mailbox")
        if not isinstance(msgs, list) or len(msgs) == 0 or len(msgs) > 20:
            return u.inv(tid, "bad_messages")
        plan = []
        for m in msgs:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_message")
            for k in m:
                if not isinstance(k, str) or k not in {"msgid", "subject"}:
                    return u.inv(tid, "bad_message")
            if "msgid" not in m or "subject" not in m:
                return u.inv(tid, "bad_message")
            mid = u.str_id(m["msgid"])
            if mid is None:
                return u.inv(tid, "bad_msgid")
            if not isinstance(m["subject"], str) or m["subject"].strip() == "":
                return u.inv(tid, "bad_subject")
            low = m["subject"].lower()
            if any(w in low for w in ("recruiter", "recruiting", "hiring")):
                label, folder = "recruiter", "Recruiters"
            elif any(w in low for w in ("alert", "incident", "notification", "no-reply", "failed")):
                label, folder = "automated-alert", "Alerts"
            elif any(w in low for w in ("demo", "pricing", "sales", "partnership", "solutions")):
                label, folder = "cold-sales", "Leads"
            elif any(w in low for w in ("newsletter", "unsubscribe", "digest", "webinar")):
                label, folder = "newsletter", "Newsletters"
            else:
                label, folder = "direct-human", "INBOX"
            plan.append({"msgid": mid, "label": label, "folder": folder})
        return {"task_id": tid, "status": "valid", "source": source, "mailbox": mailbox, "plan": plan}

    def fn_render_escalation(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"messages"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in ("messages",):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        msgs = d["messages"]
        if not isinstance(msgs, list) or len(msgs) == 0 or len(msgs) > 50:
            return u.inv(tid, "bad_messages")
        rules = (
            ("legal-threat", "critical", ("lawsuit", "attorney", "legal action", "sue", "lawyer", "court")),
            ("outage", "high", ("outage", "down", "not working", "service unavailable", "offline", "cannot access")),
            ("refund", "medium", ("refund", "money back", "chargeback", "reimburse")),
            ("missed-deadline", "medium", ("deadline", "overdue", "past due", "missed", "late")),
        )
        flags = []
        for m in msgs:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_message")
            for k in m:
                if not isinstance(k, str) or k not in {"msgid", "body"}:
                    return u.inv(tid, "bad_message")
            if "msgid" not in m or "body" not in m:
                return u.inv(tid, "bad_message")
            mid = u.str_id(m["msgid"])
            if mid is None:
                return u.inv(tid, "bad_msgid")
            body = m["body"]
            if not isinstance(body, str) or body.strip() == "":
                return u.inv(tid, "bad_body")
            sents = []
            cur = ""
            for ch in body:
                cur += ch
                if ch in ".!?":
                    s = cur.strip()
                    if s:
                        sents.append(s)
                    cur = ""
            s = cur.strip()
            if s:
                sents.append(s)
            found = None
            for cat, sev, words in rules:
                if found is not None:
                    break
                for sent in sents:
                    low = sent.lower()
                    hit = False
                    for w in words:
                        if w in low:
                            hit = True
                            break
                    if hit:
                        found = (cat, sev, sent)
                        break
            if found is not None:
                flags.append({"msgid": mid, "category": found[0], "severity": found[1], "quote": found[2]})
        return {"task_id": tid, "status": "valid", "flags": flags}

    def fn_render_rules(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"rule", "samples"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in ("rule", "samples"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        rule = d["rule"]
        samples = d["samples"]
        if not isinstance(rule, str) or rule.strip() == "":
            return u.inv(tid, "bad_rule")
        if not isinstance(samples, list) or len(samples) == 0 or len(samples) > 20:
            return u.inv(tid, "bad_samples")
        clean = []
        for s in samples:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_sample")
            for k in s:
                if not isinstance(k, str) or k not in {"mid", "frm", "subj", "want"}:
                    return u.inv(tid, "bad_sample")
            if "mid" not in s or "frm" not in s or "subj" not in s or "want" not in s:
                return u.inv(tid, "bad_sample")
            mid = u.str_id(s["mid"])
            if mid is None:
                return u.inv(tid, "bad_mid")
            if not isinstance(s["frm"], str) or s["frm"].strip() == "" or not isinstance(s["subj"], str) or s["subj"].strip() == "":
                return u.inv(tid, "bad_sample")
            if not isinstance(s["want"], bool):
                return u.inv(tid, "bad_want")
            clean.append((mid, s["frm"], s["subj"], s["want"]))
        low = rule.strip().lower()
        if not low.startswith("if") or "contains" not in low:
            return u.inv(tid, "bad_rule")
        prefix = low.split("contains", 1)[0]
        if "subject" in prefix:
            field = "subject"
        elif "from" in prefix:
            field = "from"
        else:
            return u.inv(tid, "bad_rule")
        if not ("file into" in low or "move to" in low or "label" in low):
            return u.inv(tid, "bad_action")
        quotes = []
        i = 0
        while i < len(rule):
            ch = rule[i]
            if ch == "'" or ch == '"':
                j = i + 1
                buf = ""
                while j < len(rule) and rule[j] != ch:
                    buf += rule[j]
                    j += 1
                if j >= len(rule):
                    return u.inv(tid, "bad_rule")
                quotes.append(buf)
                i = j + 1
            else:
                i += 1
        if len(quotes) != 2 or quotes[0].strip() == "" or quotes[1].strip() == "":
            return u.inv(tid, "bad_rule")
        value = quotes[0]
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            return u.inv(tid, "bad_rule")
        folder = quotes[1]
        folder_ok = ("INBOX", "Archive", "Leads", "Receipts", "Recruiters", "Alerts", "Newsletters", "Orders")
        if folder not in folder_ok:
            return u.inv(tid, "bad_folder")
        header = "Subject" if field == "subject" else "From"
        sieve_val = value.replace("\\", "\\\\").replace('"', '\\"')
        script = 'require ["fileinto"];\nif header :contains "' + header + '" "' + sieve_val + '" {\n  fileinto "' + folder + '";\n}'
        matched = []
        for mid, frm, subj, want in clean:
            hay = subj if field == "subject" else frm
            act = value.lower() in hay.lower()
            if act != want:
                return u.inv(tid, "sample_mismatch")
            if act:
                matched.append(mid)
        return {"task_id": tid, "status": "valid", "format": "sieve", "folder": folder, "matched": matched, "script": script}

    def fn_render_followup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"msgs"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = []
        for k in ("msgs",):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        msgs = d["msgs"]
        if not isinstance(msgs, list) or len(msgs) == 0 or len(msgs) > 50:
            return u.inv(tid, "bad_msgs")
        rows = []
        idx = 0
        for m in msgs:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_msg")
            for k in m:
                if not isinstance(k, str) or k not in {"tid", "mid", "dir", "ts", "body"}:
                    return u.inv(tid, "bad_msg")
            if "tid" not in m or "mid" not in m or "dir" not in m or "ts" not in m or "body" not in m:
                return u.inv(tid, "bad_msg")
            tidv = u.str_id(m["tid"])
            mid = u.str_id(m["mid"])
            if tidv is None or mid is None:
                return u.inv(tid, "bad_id")
            direction = m["dir"]
            if not isinstance(direction, str) or direction not in ("sent", "recv"):
                return u.inv(tid, "bad_dir")
            ts = m["ts"]
            if not isinstance(ts, str):
                return u.inv(tid, "bad_date")
            date = u.parse_date(ts)
            if date is None:
                return u.inv(tid, "bad_date")
            body = m["body"]
            if not isinstance(body, str) or body.strip() == "":
                return u.inv(tid, "bad_body")
            rows.append((date, idx, tidv, mid, direction, ts, body))
            idx += 1
        rows.sort(key=lambda x: (x[0], x[1]))
        latest = {}
        for row in rows:
            latest[row[2]] = row
        ordered = sorted(latest.values(), key=lambda x: (x[0], x[1]))
        awaiting = []
        for date, order, tidv, mid, direction, ts, body in ordered:
            b = body.strip().lower().rstrip(".! ")
            closure = b in ("thanks", "thank you", "cheers", "ok", "got it", "sounds good", "no problem") or (b.startswith("thank") and len(b) <= 24)
            if direction == "sent" and not closure:
                awaiting.append({"thread_id": tidv, "msgid": mid, "direction": direction, "timestamp": ts})
        return {"task_id": tid, "status": "valid", "awaiting": awaiting}

    RENDER_FNS = {
        "email-cold-outreach-filter": fn_render_cold,
        "email-connect-sync": fn_render_sync,
        "email-escalation-flag": fn_render_escalation,
        "email-folder-rules": fn_render_rules,
        "email-followup-radar": fn_render_followup,
    }
    return RENDER_FNS


def _init_b2():
    def render_header_audit(tid, d, u):
        vals = []
        for k in ("from_domain", "reply_to_domain", "spf", "dkim", "dmarc"):
            s = u.str_id(d.get(k), 80)
            if s is None:
                return u.inv(tid, "bad_header")
            vals.append(s)
        fd, rd, spf, dkim, dmarc = vals
        allowed = ("pass", "fail", "none")
        if spf not in allowed or dkim not in allowed or dmarc not in allowed:
            return u.inv(tid, "bad_auth")
        failed = []
        for name, val in (("spf", spf), ("dkim", dkim), ("dmarc", dmarc)):
            if val != "pass":
                failed.append(name)
        mismatch = fd.lower() != rd.lower()
        score = len(failed) + (1 if mismatch else 0)
        if score >= 2:
            level = "high"
        elif score == 1:
            level = "medium"
        else:
            level = "low"
        return {"task_id": tid, "status": "valid", "from_domain": fd,
                "reply_to_domain": rd, "reply_to_mismatch": mismatch,
                "failed_checks": failed, "risk_score": score, "risk_level": level}

    def render_imip_conflict(tid, d, u):
        start = u.int_in(d.get("start_min"), 0, 1439)
        dur = u.int_in(d.get("dur_min"), 1, 1440)
        if start is None or dur is None or start + dur > 1440:
            return u.inv(tid, "bad_time")
        busy = d.get("busy")
        if type(busy) is not list or len(busy) > 50:
            return u.inv(tid, "bad_busy")
        ivals = []
        for item in busy:
            if type(item) is not dict or set(item.keys()) != {"s", "e"}:
                return u.inv(tid, "bad_busy")
            bs = u.int_in(item["s"], 0, 1440)
            be = u.int_in(item["e"], 0, 1440)
            if bs is None or be is None or bs >= be:
                return u.inv(tid, "bad_busy")
            ivals.append((bs, be))
        end = start + dur
        conf = sorted((bs, be) for bs, be in ivals if bs < end and be > start)
        cand = end
        for bs, be in sorted(ivals):
            if be <= cand:
                continue
            if bs >= cand + dur:
                break
            if bs < cand + dur:
                cand = be
        nxt = cand if cand + dur <= 1440 else -1
        return {"task_id": tid, "status": "valid", "invite_start_min": start,
                "invite_end_min": end, "conflict_count": len(conf),
                "conflicts": [{"s": a, "e": b} for a, b in conf], "next_free_min": nxt}

    def render_list_split(tid, d, u):
        raw = d.get("digest")
        if type(raw) is not str or not raw or len(raw) > 8000:
            return u.inv(tid, "bad_digest")
        items = []
        for line in raw.split("\n"):
            if line == "":
                continue
            parts = line.split(" || ")
            if len(parts) != 3:
                return u.inv(tid, "bad_digest")
            t = u.str_id(parts[0], 80)
            a = u.str_id(parts[1], 80)
            url = u.str_id(parts[2], 200)
            if t is None or a is None or url is None:
                return u.inv(tid, "bad_digest")
            if not (url.startswith("https://") or url.startswith("http://")) or " " in url:
                return u.inv(tid, "bad_url")
            if not url.split("://", 1)[1]:
                return u.inv(tid, "bad_url")
            items.append({"title": t, "author": a, "url": url})
            if len(items) > 20:
                return u.inv(tid, "bad_digest")
        if not items:
            return u.inv(tid, "bad_digest")
        return {"task_id": tid, "status": "valid", "count": len(items), "items": items}

    def render_macro_select(tid, d, u):
        subject = u.str_id(d.get("subject"), 300)
        body = u.str_id(d.get("body"), 2000)
        ref = u.str_id(d.get("ref"), 80)
        if subject is None or body is None or ref is None:
            return u.inv(tid, "bad_email")
        lib = d.get("library")
        if type(lib) is not list or not (1 <= len(lib) <= 20):
            return u.inv(tid, "bad_library")
        entries = []
        seen = set()
        for it in lib:
            if type(it) is not dict or set(it.keys()) != {"id", "kw", "slot"}:
                return u.inv(tid, "bad_library")
            i = u.str_id(it.get("id"), 40)
            kw = u.str_id(it.get("kw"), 80)
            slot = u.str_id(it.get("slot"), 40)
            if i is None or kw is None or slot is None or i in seen:
                return u.inv(tid, "bad_library")
            seen.add(i)
            entries.append((i, kw, slot))
        chars = []
        for ch in (subject + " " + body).lower():
            if ("a" <= ch <= "z") or ("0" <= ch <= "9"):
                chars.append(ch)
            else:
                chars.append(" ")
        text = " " + " ".join("".join(chars).split()) + " "
        best = None
        for i, kw, slot in entries:
            kchars = []
            for ch in kw.lower():
                if ("a" <= ch <= "z") or ("0" <= ch <= "9"):
                    kchars.append(ch)
                else:
                    kchars.append(" ")
            k = " ".join("".join(kchars).split())
            if not k:
                return u.inv(tid, "bad_library")
            cnt = text.count(" " + k + " ")
            if cnt > 0 and (best is None or cnt > best[0] or (cnt == best[0] and i < best[1])):
                best = (cnt, i, slot)
        if best is None:
            return u.inv(tid, "no_template_match")
        return {"task_id": tid, "status": "valid", "template_id": best[1],
                "slot_name": best[2], "slot_value": ref, "match_count": best[0]}

    def render_news_digest(tid, d, u):
        msgs = d.get("messages")
        if type(msgs) is not list or not (1 <= len(msgs) <= 20):
            return u.inv(tid, "bad_messages")
        digest = []
        counts = {}
        for m in msgs:
            if type(m) is not dict or set(m.keys()) != {"sender", "subject", "unsub"}:
                return u.inv(tid, "bad_messages")
            sender = u.str_id(m.get("sender"), 120)
            subject = u.str_id(m.get("subject"), 160)
            unsub = u.str_id(m.get("unsub"), 200)
            if sender is None or subject is None or unsub is None:
                return u.inv(tid, "bad_messages")
            if sender.count("@") != 1:
                return u.inv(tid, "bad_sender")
            local, domain = sender.split("@", 1)
            if not local or not domain:
                return u.inv(tid, "bad_sender")
            if " " in unsub or not (unsub.startswith("https://") or unsub.startswith("http://")):
                return u.inv(tid, "bad_unsub")
            if not unsub.split("://", 1)[1]:
                return u.inv(tid, "bad_unsub")
            counts[domain] = counts.get(domain, 0) + 1
            digest.append({"sender": sender, "line": sender + ": " + subject, "unsub": unsub})
        clusters = [{"domain": dm, "count": counts[dm]} for dm in sorted(counts)]
        mute = [dm for dm in sorted(counts) if counts[dm] >= 2]
        return {"task_id": tid, "status": "valid", "count": len(digest),
                "clusters": clusters, "mute_domains": mute, "digest": digest}

    RENDER_FNS = {
        "email-header-audit": render_header_audit,
        "email-imip-conflict-check": render_imip_conflict,
        "email-list-digest-split": render_list_split,
        "email-macro-select": render_macro_select,
        "email-newsletter-digest": render_news_digest,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_plus_alias(tid, d, u):
        req = ("alias", "vendor_domain", "sender_domain", "folder")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        vals = {}
        for k in req:
            v = d.get(k)
            if type(v) is not str or not v or len(v) > 200:
                return u.inv(tid, "bad_value")
            vals[k] = v
        alias = vals["alias"].lower()
        if alias.count("@") != 1:
            return u.inv(tid, "bad_value")
        local, adom = alias.split("@")
        if local.count("+") != 1:
            return u.inv(tid, "bad_value")
        base, tag = local.split("+")
        if not base or not tag or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789._-" for c in tag):
            return u.inv(tid, "bad_value")
        vd = vals["vendor_domain"].lower()
        sd = vals["sender_domain"].lower()
        for dom in (adom, vd, sd):
            if not dom or len(dom) > 253 or "." not in dom:
                return u.inv(tid, "bad_value")
            for lab in dom.split("."):
                if not lab or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in lab):
                    return u.inv(tid, "bad_value")
        if len(vals["folder"]) > 80:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "tag": tag, "folder": vals["folder"], "mismatch": sd != vd}

    def fn_render_preflight(tid, d, u):
        req = ("body", "attachment_count", "internal_domain", "cc_domains")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        body = d.get("body")
        ac = d.get("attachment_count")
        internal = d.get("internal_domain")
        cc = d.get("cc_domains")
        if type(body) is not str or type(internal) is not str or type(cc) is not str or type(ac) is not int:
            return u.inv(tid, "bad_value")
        if not body or len(body) > 5000 or not internal or len(internal) > 253 or len(cc) > 1000:
            return u.inv(tid, "bad_value")
        n = u.int_in(ac, 0, 1000)
        if n is None:
            return u.inv(tid, "bad_value")
        idef = internal.lower()
        if "." not in idef:
            return u.inv(tid, "bad_value")
        for lab in idef.split("."):
            if not lab or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in lab):
                return u.inv(tid, "bad_value")
        ext = 0
        for raw in cc.split(","):
            x = raw.strip().lower()
            if not x:
                continue
            if len(x) > 253 or "." not in x:
                return u.inv(tid, "bad_value")
            for lab in x.split("."):
                if not lab or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in lab):
                    return u.inv(tid, "bad_value")
            if x != idef:
                ext += 1
        low = body.lower()
        attached = (n == 0 and "attached" in low)
        todo = body.count("[TODO]")
        secret = 0
        if "akia" in low:
            secret += 1
        if "begin private key" in low:
            secret += 1
        if "password=" in low or "api_key=" in low:
            secret += 1
        blocked = bool(attached or ext > 0 or todo > 0 or secret > 0)
        return {"task_id": tid, "status": "valid", "attached_without_file": attached, "external_cc_count": ext, "todo_count": todo, "secret_hits": secret, "blocked": blocked}

    def fn_render_reschedule(tid, d, u):
        req = ("date", "time_hm", "offset_minutes", "duration_minutes")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        ds = d.get("date")
        th = d.get("time_hm")
        off = d.get("offset_minutes")
        dur = d.get("duration_minutes")
        if type(ds) is not str or type(th) is not str or type(off) is not int or type(dur) is not int:
            return u.inv(tid, "bad_value")
        day = u.parse_date(ds)
        if day is None:
            return u.inv(tid, "bad_value")
        if len(th) != 5 or th[2] != ":" or any(c not in "0123456789" for c in th[0:2] + th[3:5]):
            return u.inv(tid, "bad_value")
        hh = int(th[0:2])
        mm = int(th[3:5])
        if hh > 23 or mm > 59:
            return u.inv(tid, "bad_value")
        o = u.int_in(off, -840, 840)
        n = u.int_in(dur, 1, 1440)
        if o is None or n is None:
            return u.inv(tid, "bad_value")
        import datetime
        start = datetime.datetime(day.year, day.month, day.day, hh, mm, 0)
        utc0 = start - datetime.timedelta(minutes=o)
        utc1 = utc0 + datetime.timedelta(minutes=n)
        loc1 = start + datetime.timedelta(minutes=n)
        ao = o if o >= 0 else -o
        tz = ("+" if o >= 0 else "-") + ("%02d:%02d" % (ao // 60, ao % 60))
        return {"task_id": tid, "status": "valid", "utc_start": utc0.strftime("%Y-%m-%dT%H:%M:%SZ"), "utc_end": utc1.strftime("%Y-%m-%dT%H:%M:%SZ"), "local_start": start.strftime("%Y-%m-%dT%H:%M:%S") + tz, "local_end": loc1.strftime("%Y-%m-%dT%H:%M:%S") + tz, "offset_minutes": o, "duration_minutes": n}

    def fn_render_actions(tid, d, u):
        req = ("sender_email", "owner_email", "task_text", "due_date", "ics_uid", "ics_dtstart")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        for k in req:
            v = d.get(k)
            if type(v) is not str or not v or len(v) > 300:
                return u.inv(tid, "bad_value")
        se = d["sender_email"].lower()
        oe = d["owner_email"].lower()
        for addr in (se, oe):
            if addr.count("@") != 1:
                return u.inv(tid, "bad_value")
            lo, dom = addr.split("@")
            if not lo or not dom or len(dom) > 253 or "." not in dom:
                return u.inv(tid, "bad_value")
            for lab in dom.split("."):
                if not lab or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in lab):
                    return u.inv(tid, "bad_value")
        due = u.parse_date(d["due_date"])
        if due is None:
            return u.inv(tid, "bad_value")
        ics = d["ics_dtstart"]
        if len(ics) != 8 or any(c not in "0123456789" for c in ics):
            return u.inv(tid, "bad_value")
        ics_dash = ics[0:4] + "-" + ics[4:6] + "-" + ics[6:8]
        if u.parse_date(ics_dash) is None:
            return u.inv(tid, "bad_value")
        uid = d["ics_uid"]
        if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_@." for c in uid):
            return u.inv(tid, "bad_value")
        ics_valid = (ics == due.strftime("%Y%m%d"))
        return {"task_id": tid, "status": "valid", "owner": oe, "task": d["task_text"], "due": due.isoformat(), "owner_grounded": oe == se, "ics_valid": ics_valid}

    def fn_render_router(tid, d, u):
        req = ("message_id", "transaction_type", "has_attachment")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = sorted(k for k in req if d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        mid = d.get("message_id")
        tt = d.get("transaction_type")
        ha = d.get("has_attachment")
        if type(mid) is not str or type(tt) is not str or type(ha) is not bool:
            return u.inv(tid, "bad_value")
        if not mid or len(mid) > 200 or mid.count("@") != 1 or any(c.isspace() for c in mid):
            return u.inv(tid, "bad_value")
        parts = mid.split("@")
        if not parts[0] or not parts[1]:
            return u.inv(tid, "bad_value")
        mapping = {"order": "Orders", "shipping": "Orders", "invoice": "Receipts", "2fa": "Auth", "travel": "Travel"}
        folder = mapping.get(tt)
        if folder is None:
            return u.inv(tid, "bad_value")
        allowed = ("Receipts", "Orders", "Travel", "Auth")
        return {"task_id": tid, "status": "valid", "message_id": mid, "folder": folder, "allowed": folder in allowed, "auto_delete": False}

    RENDER_FNS = {
        "email-plus-alias-rules": fn_render_plus_alias,
        "email-preflight-pii-check": fn_render_preflight,
        "email-reschedule-slots": fn_render_reschedule,
        "email-to-actions": fn_render_actions,
        "email-transactional-router": fn_render_router,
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
