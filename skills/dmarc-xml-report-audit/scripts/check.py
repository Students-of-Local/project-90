#!/usr/bin/env python3
"""Clean-room independent verifier for dmarc-xml-report-audit."""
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
    def fn_check_dmarc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("rows",) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        recs = d["rows"]
        if not isinstance(recs, list):
            return u.inv(tid, "bad_rows")
        total = 0
        failed = 0
        bad_by_ip = {}
        for rec in recs:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_row")
            for key in ("ip", "count", "spf", "dkim"):
                if key not in rec:
                    return u.inv(tid, "bad_row")
            addr = rec["ip"]
            if not isinstance(addr, str) or len(addr) == 0 or len(addr) > 80:
                return u.inv(tid, "bad_ip")
            n = u.int_in(rec["count"], 0, 1000000000)
            if n is None:
                return u.inv(tid, "bad_count")
            a = rec["spf"]
            b = rec["dkim"]
            if not isinstance(a, bool) or not isinstance(b, bool):
                return u.inv(tid, "bad_auth")
            total = total + n
            if not (a is True and b is True):
                failed = failed + n
                bad_by_ip[addr] = bad_by_ip.get(addr, 0) + n
        out = []
        for addr in sorted(bad_by_ip.keys()):
            out.append({"ip": addr, "count": bad_by_ip[addr]})
        return {"task_id": tid, "status": "valid", "total": total, "fail_total": failed, "failures": out}

    def fn_check_attach(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("items",) if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        batch = d["items"]
        if not isinstance(batch, list):
            return u.inv(tid, "bad_items")
        total = 0
        seen_kinds = []
        manifest = []
        allowed_hex = "0123456789abcdefABCDEF"
        for obj in batch:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_item")
            if "name" not in obj or "kind" not in obj or "cents" not in obj or "sha" not in obj:
                return u.inv(tid, "bad_item")
            nm = obj["name"]
            if not isinstance(nm, str) or len(nm) == 0 or len(nm) > 120:
                return u.inv(tid, "bad_name")
            kd = obj["kind"]
            if not isinstance(kd, str) or kd not in ("pdf", "image", "csv"):
                return u.inv(tid, "bad_kind")
            money = u.int_in(obj["cents"], 0, 1000000000)
            if money is None:
                return u.inv(tid, "bad_cents")
            digest = obj["sha"]
            if not isinstance(digest, str) or len(digest) != 64:
                return u.inv(tid, "bad_sha")
            for ch in digest:
                if ch not in allowed_hex:
                    return u.inv(tid, "bad_sha")
            total = total + money
            if kd not in seen_kinds:
                seen_kinds.append(kd)
            manifest.append({"sha": digest.lower(), "kind": kd, "cents": money})
        manifest.sort(key=lambda e: (e["sha"], e["kind"], e["cents"]))
        return {"task_id": tid, "status": "valid", "count": len(batch), "total_cents": total, "kinds": sorted(seen_kinds), "manifest": manifest}

    def fn_check_billing(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need_keys = ("vendor", "amount_cents", "renewal_date", "card_last4")
        lacking = [k for k in need_keys if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        v = d["vendor"]
        if not isinstance(v, str) or len(v) == 0 or len(v) > 80:
            return u.inv(tid, "bad_vendor")
        amount = u.int_in(d["amount_cents"], 0, 1000000000)
        if amount is None:
            return u.inv(tid, "bad_amount")
        rtext = d["renewal_date"]
        if not isinstance(rtext, str):
            return u.inv(tid, "bad_renewal")
        rdate = u.parse_date(rtext)
        if rdate is None:
            return u.inv(tid, "bad_renewal")
        last4 = d["card_last4"]
        if not isinstance(last4, str) or len(last4) != 4:
            return u.inv(tid, "bad_card")
        for ch in last4:
            if ch not in "0123456789":
                return u.inv(tid, "bad_card")
        dl_iso = None
        if "action_deadline" in d and d["action_deadline"] is not None:
            dtext = d["action_deadline"]
            if not isinstance(dtext, str):
                return u.inv(tid, "bad_deadline")
            ddate = u.parse_date(dtext)
            if ddate is None:
                return u.inv(tid, "bad_deadline")
            dl_iso = ddate.isoformat()
        return {"task_id": tid, "status": "valid", "vendor": v, "amount_cents": amount, "renewal_date": rdate.isoformat(), "card_last4": last4, "action_deadline": dl_iso}

    def fn_check_bounce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("code", "recipient", "diagnostic") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sc = d["code"]
        if not isinstance(sc, str) or len(sc) < 5 or len(sc) > 9:
            return u.inv(tid, "bad_code")
        chunks = sc.split(".")
        if len(chunks) != 3:
            return u.inv(tid, "bad_code")
        if len(chunks[0]) != 1 or len(chunks[1]) < 1 or len(chunks[1]) > 3 or len(chunks[2]) < 1 or len(chunks[2]) > 3:
            return u.inv(tid, "bad_code")
        for ch in sc:
            if ch != "." and (ch < "0" or ch > "9"):
                return u.inv(tid, "bad_code")
        if chunks[0] != "4" and chunks[0] != "5":
            return u.inv(tid, "bad_code")
        addr = d["recipient"]
        if not isinstance(addr, str) or len(addr) == 0 or len(addr) > 254:
            return u.inv(tid, "bad_recipient")
        if addr.count("@") != 1 or addr[0] == "@" or addr[-1] == "@":
            return u.inv(tid, "bad_recipient")
        for ch in addr:
            if ch.isspace():
                return u.inv(tid, "bad_recipient")
        msg = d["diagnostic"]
        if not isinstance(msg, str) or len(msg) == 0 or len(msg) > 500:
            return u.inv(tid, "bad_diagnostic")
        if "attempts" in d and d["attempts"] is not None:
            if u.int_in(d["attempts"], 0, 1000) is None:
                return u.inv(tid, "bad_attempts")
        cls = "hard" if chunks[0] == "5" else "soft"
        return {"task_id": tid, "status": "valid", "code": sc, "bounce": cls, "recipient": addr, "diagnostic": msg}

    def fn_check_filter(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("format", "rules") if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        kind = d["format"]
        if not isinstance(kind, str) or kind not in ("gmail", "thunderbird"):
            return u.inv(tid, "bad_format")
        rlist = d["rules"]
        if not isinstance(rlist, list) or len(rlist) == 0 or len(rlist) > 50:
            return u.inv(tid, "bad_rules")

        def enc(x):
            return x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;")

        parsed = []
        for entry in rlist:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_rule")
            if "field" not in entry or "value" not in entry or "action" not in entry:
                return u.inv(tid, "bad_rule")
            f = entry["field"]
            if not isinstance(f, str) or f not in ("from", "to", "subject"):
                return u.inv(tid, "bad_field")
            v = entry["value"]
            if not isinstance(v, str) or len(v) == 0 or len(v) > 200:
                return u.inv(tid, "bad_value")
            for ch in v:
                if ord(ch) < 32 or ord(ch) == 127:
                    return u.inv(tid, "bad_value")
                if kind == "thunderbird" and ch in '(),\\"':
                    return u.inv(tid, "bad_value")
            a = entry["action"]
            if not isinstance(a, str) or a not in ("label", "archive", "delete"):
                return u.inv(tid, "bad_action")
            parsed.append((f, v, a))
        if kind == "gmail":
            pieces = ["<filters>"]
            for f, v, a in parsed:
                pieces.append('<filter field="%s" value="%s" action="%s"/>' % (enc(f), enc(v), enc(a)))
            pieces.append("</filters>")
            doc = "".join(pieces)
        else:
            out_lines = ['version="9"']
            num = 0
            for f, v, a in parsed:
                num += 1
                out_lines.append('name="rule %d"' % num)
                out_lines.append('enabled="yes"')
                out_lines.append('type="17"')
                out_lines.append('action="%s"' % a)
                out_lines.append('condition="AND (%s,contains,%s)"' % (f, v))
            doc = "\n".join(out_lines)
        return {"task_id": tid, "status": "valid", "format": kind, "rule_count": len(parsed), "compiled": doc}

    CHECK_FNS = {
        "dmarc-xml-report-audit": fn_check_dmarc,
        "email-attachment-harvest": fn_check_attach,
        "email-billing-notice-parse": fn_check_billing,
        "email-bounce-dsn-parse": fn_check_bounce,
        "email-client-filter-xml": fn_check_filter,
    }

    SHA_A = "a" * 64
    return CHECK_FNS


def _init_b1():
    def fn_check_cold(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ok = {"msgid", "from", "subject", "snippet"}
        for k in d:
            if not isinstance(k, str) or k not in ok:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in ("msgid", "from", "subject", "snippet"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        mid = u.str_id(d["msgid"])
        if mid is None:
            return u.inv(tid, "bad_msgid")
        vals = []
        for k in ("from", "subject", "snippet"):
            if not isinstance(d[k], str):
                return u.inv(tid, "bad_text")
            vals.append(d[k])
        low = (" ".join(vals)).lower()
        groups = (
            ("recruiter", ("recruiter", "recruiting", "hiring")),
            ("automated-alert", ("alert", "incident", "notification", "no-reply", "failed")),
            ("cold-sales", ("demo", "pricing", "sales", "partnership", "solutions")),
            ("newsletter", ("newsletter", "unsubscribe", "digest", "webinar")),
        )
        label = "direct-human"
        for name, words in groups:
            for w in words:
                if w in low:
                    label = name
                    break
            if label != "direct-human":
                break
        conf = {"direct-human": 82, "recruiter": 91, "automated-alert": 94, "cold-sales": 88, "newsletter": 90}[label]
        return {"task_id": tid, "status": "valid", "msgid": mid, "label": label, "confidence": conf}

    def fn_check_sync(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ok = {"source", "mailbox", "messages"}
        for k in d:
            if not isinstance(k, str) or k not in ok:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in ("source", "mailbox", "messages"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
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
            subj = m["subject"]
            if not isinstance(subj, str) or subj.strip() == "":
                return u.inv(tid, "bad_subject")
            low = subj.lower()
            label = "direct-human"
            groups = (
                ("recruiter", ("recruiter", "recruiting", "hiring")),
                ("automated-alert", ("alert", "incident", "notification", "no-reply", "failed")),
                ("cold-sales", ("demo", "pricing", "sales", "partnership", "solutions")),
                ("newsletter", ("newsletter", "unsubscribe", "digest", "webinar")),
            )
            for name, words in groups:
                for w in words:
                    if w in low:
                        label = name
                        break
                if label != "direct-human":
                    break
            folder = {"direct-human": "INBOX", "recruiter": "Recruiters", "automated-alert": "Alerts", "cold-sales": "Leads", "newsletter": "Newsletters"}[label]
            plan.append({"msgid": mid, "label": label, "folder": folder})
        return {"task_id": tid, "status": "valid", "source": source, "mailbox": mailbox, "plan": plan}

    def fn_check_escalation(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ok = {"messages"}
        for k in d:
            if not isinstance(k, str) or k not in ok:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in ("messages",):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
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
            start = 0
            i = 0
            while i < len(body):
                if body[i] in ".!?":
                    s = body[start:i + 1].strip()
                    if s:
                        sents.append(s)
                    start = i + 1
                i += 1
            tail = body[start:].strip()
            if tail:
                sents.append(tail)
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

    def fn_check_rules(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ok = {"rule", "samples"}
        for k in d:
            if not isinstance(k, str) or k not in ok:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in ("rule", "samples"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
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
        escaped_val = value.replace("\\", "\\\\").replace('"', '\\"')
        script = 'require ["fileinto"];\nif header :contains "' + header + '" "' + escaped_val + '" {\n  fileinto "' + folder + '";\n}'
        matched = []
        for mid, frm, subj, want in clean:
            hay = subj if field == "subject" else frm
            act = value.lower() in hay.lower()
            if act != want:
                return u.inv(tid, "sample_mismatch")
            if act:
                matched.append(mid)
        return {"task_id": tid, "status": "valid", "format": "sieve", "folder": folder, "matched": matched, "script": script}

    def fn_check_followup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ok = {"msgs"}
        for k in d:
            if not isinstance(k, str) or k not in ok:
                return u.inv(tid, "unknown_field")
        miss = []
        for k in ("msgs",):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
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

    CHECK_FNS = {
        "email-cold-outreach-filter": fn_check_cold,
        "email-connect-sync": fn_check_sync,
        "email-escalation-flag": fn_check_escalation,
        "email-folder-rules": fn_check_rules,
        "email-followup-radar": fn_check_followup,
    }
    return CHECK_FNS


def _init_b2():
    def check_header_audit(tid, d, u):
        names = ["from_domain", "reply_to_domain", "spf", "dkim", "dmarc"]
        got = []
        for name in names:
            s = u.str_id(d.get(name), 80)
            if s is None:
                return u.inv(tid, "bad_header")
            got.append(s)
        fd, rd, spf, dkim, dmarc = got[0], got[1], got[2], got[3], got[4]
        for v in (spf, dkim, dmarc):
            if v != "pass" and v != "fail" and v != "none":
                return u.inv(tid, "bad_auth")
        failed = []
        if spf != "pass":
            failed.append("spf")
        if dkim != "pass":
            failed.append("dkim")
        if dmarc != "pass":
            failed.append("dmarc")
        mismatch = fd.lower() != rd.lower()
        score = len(failed) + (1 if mismatch else 0)
        level = "high" if score >= 2 else ("medium" if score == 1 else "low")
        return {"task_id": tid, "status": "valid", "from_domain": fd,
                "reply_to_domain": rd, "reply_to_mismatch": mismatch,
                "failed_checks": failed, "risk_score": score, "risk_level": level}

    def check_imip_conflict(tid, d, u):
        start = u.int_in(d.get("start_min"), 0, 1439)
        dur = u.int_in(d.get("dur_min"), 1, 1440)
        if start is None or dur is None or start + dur > 1440:
            return u.inv(tid, "bad_time")
        busy = d.get("busy")
        if type(busy) is not list or len(busy) > 50:
            return u.inv(tid, "bad_busy")
        spans = []
        for row in busy:
            if type(row) is not dict or set(row.keys()) != {"s", "e"}:
                return u.inv(tid, "bad_busy")
            a = u.int_in(row["s"], 0, 1440)
            b = u.int_in(row["e"], 0, 1440)
            if a is None or b is None or a >= b:
                return u.inv(tid, "bad_busy")
            spans.append((a, b))
        end = start + dur
        ordered = sorted(spans)
        conflicts = [(a, b) for a, b in ordered if a < end and b > start]
        free = end
        for a, b in ordered:
            if b <= free:
                continue
            if a >= free + dur:
                break
            if a < free + dur:
                free = b
        free = free if free + dur <= 1440 else -1
        return {"task_id": tid, "status": "valid", "invite_start_min": start,
                "invite_end_min": end, "conflict_count": len(conflicts),
                "conflicts": [{"s": a, "e": b} for a, b in conflicts],
                "next_free_min": free}

    def check_list_split(tid, d, u):
        raw = d.get("digest")
        if type(raw) is not str or not raw or len(raw) > 8000:
            return u.inv(tid, "bad_digest")
        out = []
        for line in raw.split("\n"):
            if line == "":
                continue
            chunks = line.split(" || ")
            if len(chunks) != 3:
                return u.inv(tid, "bad_digest")
            title = u.str_id(chunks[0], 80)
            author = u.str_id(chunks[1], 80)
            link = u.str_id(chunks[2], 200)
            if title is None or author is None or link is None:
                return u.inv(tid, "bad_digest")
            if " " in link or not (link.startswith("https://") or link.startswith("http://")):
                return u.inv(tid, "bad_url")
            if link.split("://", 1)[1] == "":
                return u.inv(tid, "bad_url")
            out.append({"title": title, "author": author, "url": link})
            if len(out) > 20:
                return u.inv(tid, "bad_digest")
        if len(out) == 0:
            return u.inv(tid, "bad_digest")
        return {"task_id": tid, "status": "valid", "count": len(out), "items": out}

    def check_macro_select(tid, d, u):
        subject = u.str_id(d.get("subject"), 300)
        body = u.str_id(d.get("body"), 2000)
        ref = u.str_id(d.get("ref"), 80)
        if subject is None or body is None or ref is None:
            return u.inv(tid, "bad_email")
        lib = d.get("library")
        if type(lib) is not list or len(lib) < 1 or len(lib) > 20:
            return u.inv(tid, "bad_library")
        rows = []
        ids = set()
        for row in lib:
            if type(row) is not dict or set(row.keys()) != {"id", "kw", "slot"}:
                return u.inv(tid, "bad_library")
            tid_ = u.str_id(row.get("id"), 40)
            kw = u.str_id(row.get("kw"), 80)
            slot = u.str_id(row.get("slot"), 40)
            if tid_ is None or kw is None or slot is None or tid_ in ids:
                return u.inv(tid, "bad_library")
            ids.add(tid_)
            rows.append((tid_, kw, slot))
        chars = []
        for ch in (subject + " " + body).lower():
            chars.append(ch if (("a" <= ch <= "z") or ("0" <= ch <= "9")) else " ")
        hay = " " + " ".join("".join(chars).split()) + " "
        chosen_count = 0
        chosen_id = None
        chosen_slot = None
        for tid_, kw, slot in rows:
            kc = []
            for ch in kw.lower():
                kc.append(ch if (("a" <= ch <= "z") or ("0" <= ch <= "9")) else " ")
            key = " ".join("".join(kc).split())
            if not key:
                return u.inv(tid, "bad_library")
            n = hay.count(" " + key + " ")
            if n > 0 and (chosen_id is None or n > chosen_count or (n == chosen_count and tid_ < chosen_id)):
                chosen_count = n
                chosen_id = tid_
                chosen_slot = slot
        if chosen_id is None:
            return u.inv(tid, "no_template_match")
        return {"task_id": tid, "status": "valid", "template_id": chosen_id,
                "slot_name": chosen_slot, "slot_value": ref, "match_count": chosen_count}

    def check_news_digest(tid, d, u):
        msgs = d.get("messages")
        if type(msgs) is not list or not (1 <= len(msgs) <= 20):
            return u.inv(tid, "bad_messages")
        lines = []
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
            parts = sender.split("@")
            if not parts[0] or not parts[1]:
                return u.inv(tid, "bad_sender")
            if not (unsub.startswith("https://") or unsub.startswith("http://")) or " " in unsub:
                return u.inv(tid, "bad_unsub")
            if unsub.split("://", 1)[1] == "":
                return u.inv(tid, "bad_unsub")
            dom = parts[1]
            counts[dom] = counts.get(dom, 0) + 1
            lines.append({"sender": sender, "line": sender + ": " + subject, "unsub": unsub})
        clusters = [{"domain": dm, "count": counts[dm]} for dm in sorted(counts)]
        mute = [dm for dm in sorted(counts) if counts[dm] >= 2]
        return {"task_id": tid, "status": "valid", "count": len(lines),
                "clusters": clusters, "mute_domains": mute, "digest": lines}

    CHECK_FNS = {
        "email-header-audit": check_header_audit,
        "email-imip-conflict-check": check_imip_conflict,
        "email-list-digest-split": check_list_split,
        "email-macro-select": check_macro_select,
        "email-newsletter-digest": check_news_digest,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_plus_alias(tid, d, u):
        req = ("alias", "vendor_domain", "sender_domain", "folder")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        miss = sorted(k for k in req if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(type(d[k]) is not str or not d[k] or len(d[k]) > 200 for k in req):
            return u.inv(tid, "bad_value")
        a = d["alias"].lower()
        parts = a.split("@")
        if len(parts) != 2:
            return u.inv(tid, "bad_value")
        lparts = parts[0].split("+")
        if len(lparts) != 2 or not lparts[0] or not lparts[1]:
            return u.inv(tid, "bad_value")
        if any(c not in "abcdefghijklmnopqrstuvwxyz0123456789._-" for c in lparts[1]):
            return u.inv(tid, "bad_value")
        domains = [parts[1], d["vendor_domain"].lower(), d["sender_domain"].lower()]
        for dom in domains:
            if not dom or len(dom) > 253 or "." not in dom:
                return u.inv(tid, "bad_value")
            for lab in dom.split("."):
                if not lab or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in lab):
                    return u.inv(tid, "bad_value")
        if len(d["folder"]) > 80:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "tag": lparts[1], "folder": d["folder"], "mismatch": d["sender_domain"].lower() != d["vendor_domain"].lower()}

    def fn_check_preflight(tid, d, u):
        req = ("body", "attachment_count", "internal_domain", "cc_domains")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        miss = sorted(k for k in req if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        body = d["body"]
        ac = d["attachment_count"]
        internal = d["internal_domain"]
        cc = d["cc_domains"]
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
        todo = body.count("[TODO]")
        hits = 0
        if "akia" in low:
            hits += 1
        if "begin private key" in low:
            hits += 1
        if "password=" in low or "api_key=" in low:
            hits += 1
        blocked = bool((n == 0 and "attached" in low) or ext > 0 or todo > 0 or hits > 0)
        return {"task_id": tid, "status": "valid", "attached_without_file": (n == 0 and "attached" in low), "external_cc_count": ext, "todo_count": todo, "secret_hits": hits, "blocked": blocked}

    def fn_check_reschedule(tid, d, u):
        req = ("date", "time_hm", "offset_minutes", "duration_minutes")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        miss = sorted(k for k in req if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        ds = d["date"]
        th = d["time_hm"]
        off = d["offset_minutes"]
        dur = d["duration_minutes"]
        if type(ds) is not str or type(th) is not str or type(off) is not int or type(dur) is not int:
            return u.inv(tid, "bad_value")
        day = u.parse_date(ds)
        if day is None:
            return u.inv(tid, "bad_value")
        if len(th) != 5 or th[2] != ":" or any(c not in "0123456789" for c in th[0:2] + th[3:5]):
            return u.inv(tid, "bad_value")
        hh = int(th[:2])
        mm = int(th[3:])
        if hh > 23 or mm > 59:
            return u.inv(tid, "bad_value")
        o = u.int_in(off, -840, 840)
        n = u.int_in(dur, 1, 1440)
        if o is None or n is None:
            return u.inv(tid, "bad_value")
        import datetime
        local0 = datetime.datetime(day.year, day.month, day.day, hh, mm, 0)
        utc0 = local0 - datetime.timedelta(minutes=o)
        local1 = local0 + datetime.timedelta(minutes=n)
        utc1 = utc0 + datetime.timedelta(minutes=n)
        ao = -o if o < 0 else o
        tz = ("+" if o >= 0 else "-") + ("%02d:%02d" % (ao // 60, ao % 60))
        return {"task_id": tid, "status": "valid", "utc_start": utc0.strftime("%Y-%m-%dT%H:%M:%SZ"), "utc_end": utc1.strftime("%Y-%m-%dT%H:%M:%SZ"), "local_start": local0.strftime("%Y-%m-%dT%H:%M:%S") + tz, "local_end": local1.strftime("%Y-%m-%dT%H:%M:%S") + tz, "offset_minutes": o, "duration_minutes": n}

    def fn_check_actions(tid, d, u):
        req = ("sender_email", "owner_email", "task_text", "due_date", "ics_uid", "ics_dtstart")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        miss = sorted(k for k in req if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if any(type(d[k]) is not str or not d[k] or len(d[k]) > 300 for k in req):
            return u.inv(tid, "bad_value")
        se = d["sender_email"].lower()
        oe = d["owner_email"].lower()
        for addr in (se, oe):
            parts = addr.split("@")
            if len(parts) != 2 or not parts[0] or not parts[1] or len(parts[1]) > 253 or "." not in parts[1]:
                return u.inv(tid, "bad_value")
            for lab in parts[1].split("."):
                if not lab or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in lab):
                    return u.inv(tid, "bad_value")
        due = u.parse_date(d["due_date"])
        if due is None:
            return u.inv(tid, "bad_value")
        ics = d["ics_dtstart"]
        if len(ics) != 8 or any(c not in "0123456789" for c in ics):
            return u.inv(tid, "bad_value")
        ics_dash = ics[:4] + "-" + ics[4:6] + "-" + ics[6:]
        if u.parse_date(ics_dash) is None:
            return u.inv(tid, "bad_value")
        uid = d["ics_uid"]
        if any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_@." for c in uid):
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "owner": oe, "task": d["task_text"], "due": due.isoformat(), "owner_grounded": oe == se, "ics_valid": ics == due.strftime("%Y%m%d")}

    def fn_check_router(tid, d, u):
        req = ("message_id", "transaction_type", "has_attachment")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        miss = sorted(k for k in req if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        mid = d["message_id"]
        tt = d["transaction_type"]
        ha = d["has_attachment"]
        if type(mid) is not str or type(tt) is not str or type(ha) is not bool:
            return u.inv(tid, "bad_value")
        if not mid or len(mid) > 200 or any(c.isspace() for c in mid):
            return u.inv(tid, "bad_value")
        parts = mid.split("@")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            return u.inv(tid, "bad_value")
        if tt == "order" or tt == "shipping":
            folder = "Orders"
        elif tt == "invoice":
            folder = "Receipts"
        elif tt == "2fa":
            folder = "Auth"
        elif tt == "travel":
            folder = "Travel"
        else:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "message_id": mid, "folder": folder, "allowed": True, "auto_delete": False}

    CHECK_FNS = {
        "email-plus-alias-rules": fn_check_plus_alias,
        "email-preflight-pii-check": fn_check_preflight,
        "email-reschedule-slots": fn_check_reschedule,
        "email-to-actions": fn_check_actions,
        "email-transactional-router": fn_check_router,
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
