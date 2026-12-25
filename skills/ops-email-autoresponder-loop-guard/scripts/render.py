#!/usr/bin/env python3
"""Deterministic renderer for ops-email-autoresponder-loop-guard."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "ops-email-autoresponder-loop-guard": "ops-email-autoresponder-loop-guard",
  "ops-email-calendar-attendee-tz": "ops-email-calendar-attendee-tz",
  "ops-email-calendar-cancel-sync": "ops-email-calendar-cancel-sync",
  "ops-email-campaign-utm-audit": "ops-email-campaign-utm-audit",
  "ops-email-charset-rfc2047-decode": "ops-email-charset-rfc2047-decode",
  "ops-email-dkim-selector-check": "ops-email-dkim-selector-check",
  "ops-email-dmarc-policy-eval": "ops-email-dmarc-policy-eval",
  "ops-email-gmail-label-tree-norm": "ops-email-gmail-label-tree-norm",
  "ops-email-mta-sts-tlsrpt-audit": "ops-email-mta-sts-tlsrpt-audit",
  "ops-email-newsletter-dedupe-url": "ops-email-newsletter-dedupe-url",
  "ops-email-newsletter-topic-digest": "ops-email-newsletter-topic-digest",
  "ops-email-phishing-lookalike-scan": "ops-email-phishing-lookalike-scan",
  "ops-email-quote-chain-strip": "ops-email-quote-chain-strip",
  "ops-email-receipt-warranty-index": "ops-email-receipt-warranty-index",
  "ops-email-recurring-digest-cron": "ops-email-recurring-digest-cron",
  "ops-email-shared-inbox-assign": "ops-email-shared-inbox-assign",
  "ops-email-shipping-tracking-parse": "ops-email-shipping-tracking-parse",
  "ops-email-sieve-rule-conflict": "ops-email-sieve-rule-conflict",
  "ops-email-sla-business-clock": "ops-email-sla-business-clock",
  "ops-email-smtp-relay-hop-trace": "ops-email-smtp-relay-hop-trace"
}
REQ_FIELDS = {
  "ops-email-autoresponder-loop-guard": [
    "auto_hdr",
    "bulk_prec",
    "cool_min"
  ],
  "ops-email-calendar-attendee-tz": [
    "attendees",
    "off_hours",
    "tz_span_hr"
  ],
  "ops-email-calendar-cancel-sync": [
    "cancels",
    "seq_match",
    "stale_seq"
  ],
  "ops-email-campaign-utm-audit": [
    "html_links"
  ],
  "ops-email-charset-rfc2047-decode": [
    "headers_spec"
  ],
  "ops-email-dkim-selector-check": [
    "dkim_sig",
    "dns_txt"
  ],
  "ops-email-dmarc-policy-eval": [
    "dmarc_txt",
    "msg_auth"
  ],
  "ops-email-gmail-label-tree-norm": [
    "labels_json"
  ],
  "ops-email-mta-sts-tlsrpt-audit": [
    "sessions",
    "tls_ok",
    "sts_enforced"
  ],
  "ops-email-newsletter-dedupe-url": [
    "digest_items"
  ],
  "ops-email-newsletter-topic-digest": [
    "articles",
    "linked_src",
    "topics_n"
  ],
  "ops-email-phishing-lookalike-scan": [
    "msgs",
    "spoof_hit",
    "homo_hit"
  ],
  "ops-email-quote-chain-strip": [
    "raw_lines",
    "quote_ln",
    "turns_n"
  ],
  "ops-email-receipt-warranty-index": [
    "item_cts",
    "ret_days",
    "days_ago"
  ],
  "ops-email-recurring-digest-cron": [
    "prefs_spec",
    "max_per_slot"
  ],
  "ops-email-shared-inbox-assign": [
    "threads",
    "owners",
    "stale_n"
  ],
  "ops-email-shipping-tracking-parse": [
    "email_spec"
  ],
  "ops-email-sieve-rule-conflict": [
    "rules",
    "unreach_r",
    "syntax_e"
  ],
  "ops-email-sla-business-clock": [
    "elap_min",
    "off_min",
    "sla_min"
  ],
  "ops-email-smtp-relay-hop-trace": [
    "hops",
    "tls_hops",
    "delay_sec"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-email-autoresponder-loop-guard": [
    "auto_hdr",
    "bulk_prec",
    "cool_min"
  ],
  "ops-email-calendar-attendee-tz": [
    "attendees",
    "off_hours",
    "tz_span_hr"
  ],
  "ops-email-calendar-cancel-sync": [
    "cancels",
    "seq_match",
    "stale_seq"
  ],
  "ops-email-campaign-utm-audit": [
    "html_links"
  ],
  "ops-email-charset-rfc2047-decode": [
    "headers_spec"
  ],
  "ops-email-dkim-selector-check": [
    "dkim_sig",
    "dns_txt"
  ],
  "ops-email-dmarc-policy-eval": [
    "dmarc_txt",
    "msg_auth"
  ],
  "ops-email-gmail-label-tree-norm": [
    "labels_json"
  ],
  "ops-email-mta-sts-tlsrpt-audit": [
    "sessions",
    "sts_enforced",
    "tls_ok"
  ],
  "ops-email-newsletter-dedupe-url": [
    "digest_items"
  ],
  "ops-email-newsletter-topic-digest": [
    "articles",
    "linked_src",
    "topics_n"
  ],
  "ops-email-phishing-lookalike-scan": [
    "homo_hit",
    "msgs",
    "spoof_hit"
  ],
  "ops-email-quote-chain-strip": [
    "quote_ln",
    "raw_lines",
    "turns_n"
  ],
  "ops-email-receipt-warranty-index": [
    "days_ago",
    "item_cts",
    "ret_days"
  ],
  "ops-email-recurring-digest-cron": [
    "max_per_slot",
    "prefs_spec"
  ],
  "ops-email-shared-inbox-assign": [
    "owners",
    "stale_n",
    "threads"
  ],
  "ops-email-shipping-tracking-parse": [
    "email_spec"
  ],
  "ops-email-sieve-rule-conflict": [
    "rules",
    "syntax_e",
    "unreach_r"
  ],
  "ops-email-sla-business-clock": [
    "elap_min",
    "off_min",
    "sla_min"
  ],
  "ops-email-smtp-relay-hop-trace": [
    "delay_sec",
    "hops",
    "tls_hops"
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
    ROUTES = {
        "loop_grd": "ops-email-autoresponder-loop-guard",
        "cal_tz": "ops-email-calendar-attendee-tz",
        "cal_cnc": "ops-email-calendar-cancel-sync",
        "utm_aud": "ops-email-campaign-utm-audit",
        "rfc2047": "ops-email-charset-rfc2047-decode",
    }

    def fn_render_loop_grd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ah = u.int_in(d["auto_hdr"], 0, 1)
        bp = u.int_in(d["bulk_prec"], 0, 1)
        cm = u.int_in(d["cool_min"], 0, 10080)
        if None in (ah, bp, cm):
            return u.inv(tid, "bad_input")
        suppress = ah == 1 or bp == 1 or cm < 60
        return {
            "task_id": tid,
            "status": "valid",
            "suppress_reply": suppress,
            "loop_safe": suppress or cm >= 60,
        }

    def fn_render_cal_tz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        at = u.int_in(d["attendees"], 1, 500)
        oh = u.int_in(d["off_hours"], 0, 500)
        ts = u.int_in(d["tz_span_hr"], 0, 23)
        if None in (at, oh, ts) or oh > at:
            return u.inv(tid, "bad_input")
        pain_bps = u.div_he(oh * 10000, at)
        return {
            "task_id": tid,
            "status": "valid",
            "in_hours_cnt": at - oh,
            "pain_bps": pain_bps,
            "fair_slot": pain_bps <= 2000,
        }

    def fn_render_cal_cnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cn = u.int_in(d["cancels"], 1, 10000)
        sm = u.int_in(d["seq_match"], 0, 10000)
        ss = u.int_in(d["stale_seq"], 0, 10000)
        if None in (cn, sm, ss) or sm + ss > cn:
            return u.inv(tid, "bad_input")
        orphan = cn - sm - ss
        sync_bps = u.div_he(sm * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "orphan_cancels": orphan,
            "synced_bps": sync_bps,
            "calendar_synced": orphan == 0 and ss == 0,
        }

    def fn_render_utm_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["html_links"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        hrefs = []
        i, n = 0, len(raw)
        while i < n:
            pos = raw.find("<a ", i)
            if pos == -1:
                break
            end = raw.find(">", pos)
            if end == -1:
                return u.inv(tid, "bad_html")
            tag = raw[pos:end]
            hp = tag.find("href='")
            if hp == -1:
                return u.inv(tid, "bad_html")
            q1 = hp + 6
            q2 = tag.find("'", q1)
            if q2 == -1:
                return u.inv(tid, "bad_html")
            hrefs.append(tag[q1:q2])
            i = end + 1
        if not hrefs:
            return u.inv(tid, "no_links")
        http_n = 0
        skip_n = 0
        ok_n = 0
        bad_q = 0
        miss_tags = set()
        req_utm = ("utm_source", "utm_medium", "utm_campaign")
        for url in hrefs:
            low = url.lower()
            if low.startswith("mailto:") or low.startswith("tel:") or low.startswith("#"):
                skip_n += 1
                continue
            if not (low.startswith("http://") or low.startswith("https://")):
                return u.inv(tid, "bad_url")
            http_n += 1
            if " " in url or url.count("?") > 1:
                bad_q += 1
                continue
            if "?" not in url:
                miss_tags.update(req_utm)
                continue
            qstr = url.split("?", 1)[1].split("#", 1)[0]
            if not qstr:
                bad_q += 1
                continue
            params = {}
            mal = False
            for seg in qstr.split("&"):
                if not seg or "=" not in seg:
                    mal = True
                    break
                k, v = seg.split("=", 1)
                if not k or not v:
                    mal = True
                    break
                params[k] = v
            if mal:
                bad_q += 1
                continue
            m_here = [t for t in req_utm if t not in params]
            if m_here:
                miss_tags.update(m_here)
            else:
                ok_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "http_links": http_n,
            "skipped_links": skip_n,
            "complete_utm_links": ok_n,
            "malformed_links": bad_q,
            "missing_tags": sorted(miss_tags),
            "campaign_ready": http_n > 0 and bad_q == 0 and ok_n == http_n,
        }

    def fn_render_rfc2047(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["headers_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        b64_alpha = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        b64_map = {ch: i for i, ch in enumerate(b64_alpha)}
        hex_map = {ch: i for i, ch in enumerate("0123456789abcdef")}
        def _dec_b(s):
            if not s or len(s) % 4 != 0:
                return None
            out = bytearray()
            for j in range(0, len(s), 4):
                grp = s[j:j + 4]
                pad = grp.count("=")
                if pad > 2 or (pad and j + 4 != len(s)):
                    return None
                vals = []
                seen_pad = False
                for ch in grp:
                    if ch == "=":
                        seen_pad = True
                        vals.append(0)
                    elif seen_pad:
                        return None
                    elif ch in b64_map:
                        vals.append(b64_map[ch])
                    else:
                        return None
                num = (vals[0] << 18) | (vals[1] << 12) | (vals[2] << 6) | vals[3]
                out.append((num >> 16) & 255)
                if pad < 2:
                    out.append((num >> 8) & 255)
                if pad < 1:
                    out.append(num & 255)
            return bytes(out)
        def _dec_q(s):
            out = bytearray()
            k = 0
            while k < len(s):
                c = s[k]
                if c == "_":
                    out.append(32)
                    k += 1
                elif c == "=":
                    if k + 2 >= len(s):
                        return None
                    h1, h2 = s[k + 1].lower(), s[k + 2].lower()
                    if h1 not in hex_map or h2 not in hex_map:
                        return None
                    out.append(hex_map[h1] * 16 + hex_map[h2])
                    k += 3
                else:
                    if ord(c) > 127:
                        return None
                    out.append(ord(c))
                    k += 1
            return bytes(out)
        entries = []
        tot_ew = 0
        for rec in raw.split("|"):
            if "=" not in rec:
                return u.inv(tid, "bad_header")
            hk, hv = rec.split("=", 1)
            hk = hk.strip().lower()
            if not hk or not hv:
                return u.inv(tid, "bad_header")
            out_parts = []
            ew_here = 0
            pos = 0
            last_was_ew = False
            while pos < len(hv):
                st = hv.find("=?", pos)
                if st == -1:
                    out_parts.append(hv[pos:])
                    break
                between = hv[pos:st]
                if not (last_was_ew and between.strip() == ""):
                    out_parts.append(between)
                end = hv.find("?=", st + 2)
                if end == -1:
                    return u.inv(tid, "bad_rfc2047")
                body = hv[st + 2:end]
                ps = body.split("?")
                if len(ps) != 3:
                    return u.inv(tid, "bad_rfc2047")
                cs, enc, txt = ps[0].lower(), ps[1].upper(), ps[2]
                if cs not in ("utf-8", "iso-8859-1", "us-ascii"):
                    return u.inv(tid, "bad_charset")
                if enc == "B":
                    bts = _dec_b(txt)
                elif enc == "Q":
                    bts = _dec_q(txt)
                else:
                    return u.inv(tid, "bad_rfc2047")
                if bts is None:
                    return u.inv(tid, "bad_rfc2047")
                try:
                    dec_s = bts.decode(cs)
                except Exception:
                    return u.inv(tid, "bad_rfc2047")
                out_parts.append(dec_s)
                ew_here += 1
                tot_ew += 1
                last_was_ew = True
                pos = end + 2
            entries.append({"decoded": "".join(out_parts), "encoded_words": ew_here, "key": hk})
        return {
            "task_id": tid,
            "status": "valid",
            "entries": entries,
            "total_encoded_words": tot_ew,
            "mime_headers_ok": True,
        }

    RENDER_FNS = {
        "ops-email-autoresponder-loop-guard": fn_render_loop_grd,
        "ops-email-calendar-attendee-tz": fn_render_cal_tz,
        "ops-email-calendar-cancel-sync": fn_render_cal_cnc,
        "ops-email-campaign-utm-audit": fn_render_utm_aud,
        "ops-email-charset-rfc2047-decode": fn_render_rfc2047,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "dkim_chk": "ops-email-dkim-selector-check",
        "dmarc_ev": "ops-email-dmarc-policy-eval",
        "gmail_lb": "ops-email-gmail-label-tree-norm",
        "mta_sts": "ops-email-mta-sts-tlsrpt-audit",
        "news_url": "ops-email-newsletter-dedupe-url",
    }

    def fn_render_dkim_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sig_s = u.str_id(d["dkim_sig"], 220)
        dns_s = u.str_id(d["dns_txt"], 220)
        if None in (sig_s, dns_s):
            return u.inv(tid, "bad_input")
        def _parse_kv(raw):
            out = {}
            for part in raw.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return None
                k, v = p.split("=", 1)
                k = k.strip().lower()
                if not k or k in out:
                    return None
                out[k] = v.strip()
            return out
        sig = _parse_kv(sig_s)
        dns = _parse_kv(dns_s)
        if sig is None or dns is None:
            return u.inv(tid, "bad_syntax")
        if sig.get("v") != "1" or not all(k in sig and sig[k] for k in ("a", "d", "s", "h", "bh", "b")):
            return u.inv(tid, "bad_sig")
        if dns.get("v", "DKIM1").upper() != "DKIM1" or "p" not in dns:
            return u.inv(tid, "bad_dns")
        b64_map = {ch: i for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")}
        def _b64(s):
            c = "".join(s.split())
            if not c or len(c) % 4 != 0:
                return None
            out = bytearray()
            for j in range(0, len(c), 4):
                grp = c[j:j + 4]
                pad = grp.count("=")
                if pad > 2 or (pad and j + 4 != len(c)):
                    return None
                vs = []
                seen_pad = False
                for ch in grp:
                    if ch == "=":
                        seen_pad = True
                        vs.append(0)
                    elif seen_pad:
                        return None
                    elif ch in b64_map:
                        vs.append(b64_map[ch])
                    else:
                        return None
                num = (vs[0] << 18) | (vs[1] << 12) | (vs[2] << 6) | vs[3]
                out.append((num >> 16) & 255)
                if pad < 2:
                    out.append((num >> 8) & 255)
                if pad < 1:
                    out.append(num & 255)
            return bytes(out)
        def _der_len(buf, off):
            if off >= len(buf):
                return None, off
            b0 = buf[off]
            if b0 < 0x80:
                return b0, off + 1
            nb = b0 & 0x7F
            if nb == 0 or nb > 2 or off + 1 + nb > len(buf):
                return None, off
            val = 0
            for x in buf[off + 1:off + 1 + nb]:
                val = (val << 8) | x
            return val, off + 1 + nb
        ktype = dns.get("k", "rsa").lower()
        if ktype not in ("rsa", "ed25519"):
            return u.inv(tid, "bad_dns")
        finds = []
        alg = sig["a"].lower()
        if alg not in ("rsa-sha256", "rsa-sha1", "ed25519-sha256"):
            return u.inv(tid, "bad_sig")
        if alg == "rsa-sha1":
            finds.append("weak_hash")
        hdrs = [x.strip().lower() for x in sig["h"].split(":") if x.strip()]
        if "from" not in hdrs:
            finds.append("missing_from_h")
        if "y" in [x.strip().lower() for x in dns.get("t", "").split(":") if x.strip()]:
            finds.append("testing_mode")
        pkey = dns["p"]
        key_bits = 0
        if not pkey:
            finds.append("key_revoked")
        else:
            kb = _b64(pkey)
            if kb is None:
                return u.inv(tid, "bad_key")
            if ktype == "ed25519":
                if len(kb) != 32:
                    return u.inv(tid, "bad_key")
                key_bits = 256
            else:
                if len(kb) < 8 or kb[0] != 0x30:
                    return u.inv(tid, "bad_key")
                _, p0 = _der_len(kb, 1)
                if p0 >= len(kb) or kb[p0] != 0x30:
                    return u.inv(tid, "bad_key")
                oid_len, p1 = _der_len(kb, p0 + 1)
                if oid_len is None or p1 + oid_len >= len(kb):
                    return u.inv(tid, "bad_key")
                p2 = p1 + oid_len
                if kb[p2] != 0x03:
                    return u.inv(tid, "bad_key")
                _, p3 = _der_len(kb, p2 + 1)
                if p3 + 2 >= len(kb) or kb[p3] != 0x00 or kb[p3 + 1] != 0x30:
                    return u.inv(tid, "bad_key")
                _, p4 = _der_len(kb, p3 + 2)
                if p4 >= len(kb) or kb[p4] != 0x02:
                    return u.inv(tid, "bad_key")
                mlen, p5 = _der_len(kb, p4 + 1)
                if mlen is None or mlen < 64:
                    return u.inv(tid, "bad_key")
                if p5 < len(kb) and kb[p5] == 0x00:
                    mlen -= 1
                key_bits = mlen * 8
                if key_bits < 2048:
                    finds.append("weak_rsa_key")
        finds.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "selector": sig["s"],
            "domain": sig["d"].lower(),
            "key_type": ktype,
            "key_bits": key_bits,
            "findings": finds,
            "dkim_ready": len(finds) == 0,
        }

    def fn_render_dmarc_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dt = u.str_id(d["dmarc_txt"], 220)
        ma = u.str_id(d["msg_auth"], 220)
        if None in (dt, ma):
            return u.inv(tid, "bad_input")
        def _kv(s):
            out = {}
            for p in s.split(";"):
                p = p.strip()
                if not p:
                    continue
                if "=" not in p:
                    return None
                k, v = p.split("=", 1)
                kl = k.strip().lower()
                if not kl or kl in out:
                    return None
                out[kl] = v.strip().lower()
            return out
        dm = _kv(dt)
        au = _kv(ma)
        if dm is None or au is None:
            return u.inv(tid, "bad_syntax")
        if dm.get("v") != "dmarc1" or dm.get("p") not in ("none", "quarantine", "reject"):
            return u.inv(tid, "bad_dmarc")
        sp = dm.get("sp", dm["p"])
        if sp not in ("none", "quarantine", "reject"):
            return u.inv(tid, "bad_dmarc")
        adkim = dm.get("adkim", "r")
        aspf = dm.get("aspf", "r")
        if adkim not in ("r", "s") or aspf not in ("r", "s"):
            return u.inv(tid, "bad_dmarc")
        pct = u.csv_int(dm.get("pct", "100"), 0, 100)
        if pct is None:
            return u.inv(tid, "bad_dmarc")
        fdom = au.get("from_dom", "")
        sres = au.get("spf_res", "")
        sdom = au.get("spf_dom", "")
        dres = au.get("dkim_res", "")
        ddom = au.get("dkim_dom", "")
        is_sub = au.get("is_sub", "false")
        def _valid_dom(dom):
            if not dom or len(dom) > 253 or "." not in dom:
                return False
            ps = dom.split(".")
            if len(ps) < 2:
                return False
            for lab in ps:
                if not lab or len(lab) > 63 or lab[0] == "-" or lab[-1] == "-":
                    return False
                if not all(("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "-" for ch in lab):
                    return False
            return True
        if not _valid_dom(fdom) or sres not in ("pass", "fail", "none") or dres not in ("pass", "fail", "none") or is_sub not in ("true", "false"):
            return u.inv(tid, "bad_auth")
        _multi_psl = {
            "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au",
            "co.jp", "ne.jp", "or.jp", "co.nz", "com.br", "com.mx", "co.in", "co.za",
        }
        def _org(dom):
            ps = dom.split(".")
            if len(ps) >= 3 and ".".join(ps[-2:]) in _multi_psl:
                return ".".join(ps[-3:])
            return ".".join(ps[-2:]) if len(ps) >= 2 else dom
        def _align(d1, d2, mode):
            if not _valid_dom(d2):
                return False
            return d1 == d2 if mode == "s" else _org(d1) == _org(d2)
        spf_al = sres == "pass" and _align(fdom, sdom, aspf)
        dkim_al = dres == "pass" and _align(fdom, ddom, adkim)
        ok = spf_al or dkim_al
        eff_pol = sp if is_sub == "true" else dm["p"]
        verdict = "pass" if ok else eff_pol
        return {
            "task_id": tid,
            "status": "valid",
            "spf_aligned": spf_al,
            "dkim_aligned": dkim_al,
            "dmarc_pass": ok,
            "effective_policy": eff_pol,
            "verdict": verdict,
            "full_enforcement": pct == 100,
        }

    def fn_render_gmail_lb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["labels_json"], 2000)
        if raw is None:
            return u.inv(tid, "bad_input")
        try:
            arr = u.loads(raw)
        except Exception:
            return u.inv(tid, "bad_json")
        if type(arr) is not list or not (1 <= len(arr) <= 50):
            return u.inv(tid, "bad_json")
        canon = {}
        max_d = 0
        for item in arr:
            if type(item) is not dict or set(item.keys()) != {"path", "messages"}:
                return u.inv(tid, "bad_json")
            p_raw = u.str_id(item["path"], 120)
            msg_n = u.int_in(item["messages"], 0, 1000000)
            if p_raw is None or msg_n is None or p_raw.startswith("/") or p_raw.endswith("/"):
                return u.inv(tid, "bad_json")
            segs = p_raw.split("/")
            norm_segs = []
            for sg in segs:
                st = sg.strip().lower()
                if not st:
                    return u.inv(tid, "bad_json")
                out_ch = []
                prev_dash = False
                for ch in st:
                    if ch in (" ", "_", "\t", "-"):
                        if not prev_dash:
                            out_ch.append("-")
                            prev_dash = True
                    elif ch.isascii() and ch.isalnum():
                        out_ch.append(ch)
                        prev_dash = False
                    else:
                        return u.inv(tid, "bad_json")
                ns = "".join(out_ch).strip("-")
                if not ns:
                    return u.inv(tid, "bad_json")
                norm_segs.append(ns)
            cp = "/".join(norm_segs)
            if cp in canon:
                return u.inv(tid, "dup_label")
            canon[cp] = (msg_n, len(norm_segs))
            if len(norm_segs) > max_d:
                max_d = len(norm_segs)
        all_p = sorted(canon)
        empty_p = sorted(k for k, v in canon.items() if v[0] == 0)
        deep_p = sorted(k for k, v in canon.items() if v[1] > 3)
        return {
            "task_id": tid,
            "status": "valid",
            "label_count": len(canon),
            "max_depth": max_d,
            "canonical_paths": all_p,
            "empty_labels": empty_p,
            "deep_labels": deep_p,
            "tree_tidy": len(empty_p) == 0 and max_d <= 3,
        }

    def fn_render_mta_sts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ss = u.int_in(d["sessions"], 1, 1000000)
        to = u.int_in(d["tls_ok"], 0, 1000000)
        se = u.int_in(d["sts_enforced"], 0, 1)
        if None in (ss, to, se) or to > ss:
            return u.inv(tid, "bad_input")
        failed = ss - to
        tls_bps = u.div_he(to * 10000, ss)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_tls": failed,
            "tls_bps": tls_bps,
            "sts_healthy": failed == 0 and se == 1,
        }

    def fn_render_news_url(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["digest_items"], 2400)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = raw.split("|")
        if not (1 <= len(recs) <= 30):
            return u.inv(tid, "bad_url")
        drop_q = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "yclid"}
        by_url = {}
        utm_n = 0
        for rec in recs:
            if "::" not in rec:
                return u.inv(tid, "bad_url")
            iss, u_raw = rec.split("::", 1)
            iss, u_raw = iss.strip(), u_raw.strip()
            if not (1 <= len(iss) <= 32) or not all(c.isascii() and (c.isalnum() or c in "._-") for c in iss):
                return u.inv(tid, "bad_url")
            if not u_raw or any(c.isspace() for c in u_raw):
                return u.inv(tid, "bad_url")
            low = u_raw.lower()
            if low.startswith("https://"):
                scheme, rest = "https", u_raw[8:]
            elif low.startswith("http://"):
                scheme, rest = "http", u_raw[7:]
            else:
                return u.inv(tid, "bad_url")
            hash_i = rest.find("#")
            if hash_i != -1:
                rest = rest[:hash_i]
            q_i = rest.find("?")
            if q_i != -1:
                hp, q_str = rest[:q_i], rest[q_i + 1:]
            else:
                hp, q_str = rest, ""
            sl_i = hp.find("/")
            if sl_i != -1:
                auth, path = hp[:sl_i], hp[sl_i:]
            else:
                auth, path = hp, "/"
            if not auth or "@" in auth:
                return u.inv(tid, "bad_url")
            if ":" in auth:
                if auth.count(":") > 1:
                    return u.inv(tid, "bad_url")
                host, port_s = auth.split(":", 1)
                if not u.digits(port_s) or not (1 <= int(port_s) <= 65535):
                    return u.inv(tid, "bad_url")
                port_v = int(port_s)
            else:
                host, port_v = auth, None
            host = host.lower()
            if "." not in host or host.startswith(".") or host.endswith(".") or ".." in host:
                return u.inv(tid, "bad_url")
            for lb in host.split("."):
                if not lb or lb[0] == "-" or lb[-1] == "-" or not all(c.isascii() and (c.isalnum() or c == "-") for c in lb):
                    return u.inv(tid, "bad_url")
            port_part = ""
            if port_v is not None and not ((scheme == "http" and port_v == 80) or (scheme == "https" and port_v == 443)):
                port_part = f":{port_v}"
            while "//" in path:
                path = path.replace("//", "/")
            if len(path) > 1 and path.endswith("/"):
                path = path[:-1]
            kept_q = []
            if q_str:
                for kv in q_str.split("&"):
                    if not kv:
                        continue
                    qk = kv.split("=", 1)[0].lower()
                    if qk.startswith("utm_") or qk in drop_q:
                        utm_n += 1
                    else:
                        kept_q.append(kv)
                kept_q.sort()
            canon_u = f"{scheme}://{host}{port_part}{path}" + (f"?{'&'.join(kept_q)}" if kept_q else "")
            by_url.setdefault(canon_u, set()).add(iss)
        entries = [{"url": k, "sources": sorted(by_url[k])} for k in sorted(by_url)]
        dup_rem = len(recs) - len(entries)
        return {
            "task_id": tid,
            "status": "valid",
            "total_links": len(recs),
            "unique_urls": len(entries),
            "dup_removed": dup_rem,
            "utm_stripped": utm_n,
            "entries": entries,
            "deduped": dup_rem > 0,
        }

    RENDER_FNS = {
        "ops-email-dkim-selector-check": fn_render_dkim_chk,
        "ops-email-dmarc-policy-eval": fn_render_dmarc_ev,
        "ops-email-gmail-label-tree-norm": fn_render_gmail_lb,
        "ops-email-mta-sts-tlsrpt-audit": fn_render_mta_sts,
        "ops-email-newsletter-dedupe-url": fn_render_news_url,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "topic_dig": "ops-email-newsletter-topic-digest",
        "phish_lka": "ops-email-phishing-lookalike-scan",
        "quote_str": "ops-email-quote-chain-strip",
        "rcpt_warr": "ops-email-receipt-warranty-index",
        "dig_cron": "ops-email-recurring-digest-cron",
    }

    def fn_render_topic_dig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ar = u.int_in(d["articles"], 1, 5000)
        ls = u.int_in(d["linked_src"], 0, 5000)
        tp = u.int_in(d["topics_n"], 1, 100)
        if None in (ar, ls, tp) or ls > ar:
            return u.inv(tid, "bad_input")
        unlinked = ar - ls
        src_bps = u.div_he(ls * 10000, ar)
        return {
            "task_id": tid,
            "status": "valid",
            "unlinked_articles": unlinked,
            "linked_bps": src_bps,
            "digest_cited": unlinked == 0,
        }

    def fn_render_phish_lka(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ms = u.int_in(d["msgs"], 1, 100000)
        sp = u.int_in(d["spoof_hit"], 0, 100000)
        hm = u.int_in(d["homo_hit"], 0, 100000)
        if None in (ms, sp, hm) or sp > ms or hm > ms:
            return u.inv(tid, "bad_input")
        flags = sp + hm
        clean_est = max(0, ms - flags)
        clean_bps = u.div_he(clean_est * 10000, ms)
        return {
            "task_id": tid,
            "status": "valid",
            "phish_flags": flags,
            "clean_bps": clean_bps,
            "inbox_safe": flags == 0,
        }

    def fn_render_quote_str(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rl = u.int_in(d["raw_lines"], 1, 100000)
        ql = u.int_in(d["quote_ln"], 0, 100000)
        tn = u.int_in(d["turns_n"], 1, 500)
        if None in (rl, ql, tn) or ql > rl:
            return u.inv(tid, "bad_input")
        body = rl - ql
        saved_bps = u.div_he(ql * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "body_lines": body,
            "quote_saved_bps": saved_bps,
        }

    def fn_render_rcpt_warr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ic = u.int_in(d["item_cts"], 1, 10000000)
        rd = u.int_in(d["ret_days"], 1, 365)
        da = u.int_in(d["days_ago"], 0, 3650)
        if None in (ic, rd, da):
            return u.inv(tid, "bad_input")
        rem = max(0, rd - da)
        return {
            "task_id": tid,
            "status": "valid",
            "return_days_left": rem,
            "return_open": da <= rd,
        }

    def fn_render_dig_cron(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["prefs_spec"], 2000)
        cap = u.int_in(d["max_per_slot"], 1, 1000)
        if raw is None or cap is None:
            return u.inv(tid, "bad_input")
        recs = raw.split("|")
        if not (1 <= len(recs) <= 40):
            return u.inv(tid, "bad_pref")
        seen_u = set()
        slots = {}
        for rec in recs:
            cols = rec.split(",")
            if len(cols) != 3:
                return u.inv(tid, "bad_pref")
            uid, tz_s, hm_s = (c.strip() for c in cols)
            if not (1 <= len(uid) <= 32) or uid in seen_u or not all(c.isascii() and (c.isalnum() or c in "_-") for c in uid):
                return u.inv(tid, "bad_pref")
            if not tz_s:
                return u.inv(tid, "bad_tz")
            sgn = 1
            body = tz_s
            if body[0] in ("+", "-"):
                sgn = -1 if body[0] == "-" else 1
                body = body[1:]
            if not u.digits(body) or len(body) > 4:
                return u.inv(tid, "bad_tz")
            tz_m = sgn * int(body)
            if not (-720 <= tz_m <= 840) or (tz_m % 15) != 0:
                return u.inv(tid, "bad_tz")
            if len(hm_s) != 5 or hm_s[2] != ":" or not (u.digits(hm_s[:2]) and u.digits(hm_s[3:])):
                return u.inv(tid, "bad_pref")
            hh, mm = int(hm_s[:2]), int(hm_s[3:])
            if not (0 <= hh <= 23 and 0 <= mm <= 59):
                return u.inv(tid, "bad_pref")
            seen_u.add(uid)
            utc_m = (hh * 60 + mm - tz_m) % 1440
            slots.setdefault(utc_m, []).append(uid)
        batches = []
        over = []
        max_sz = 0
        for um in sorted(slots):
            us_list = sorted(slots[um])
            uh, umin = divmod(um, 60)
            hhmm = f"{uh:02d}:{umin:02d}"
            batches.append({"cron": f"{umin} {uh} * * *", "utc_hhmm": hhmm, "users": us_list})
            if len(us_list) > max_sz:
                max_sz = len(us_list)
            if len(us_list) > cap:
                over.append(hhmm)
        return {
            "task_id": tid,
            "status": "valid",
            "user_count": len(seen_u),
            "batch_count": len(batches),
            "max_batch_size": max_sz,
            "batches": batches,
            "overloaded_slots": over,
            "schedule_ok": len(over) == 0,
        }

    RENDER_FNS = {
        "ops-email-newsletter-topic-digest": fn_render_topic_dig,
        "ops-email-phishing-lookalike-scan": fn_render_phish_lka,
        "ops-email-quote-chain-strip": fn_render_quote_str,
        "ops-email-receipt-warranty-index": fn_render_rcpt_warr,
        "ops-email-recurring-digest-cron": fn_render_dig_cron,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sh_inbox": "ops-email-shared-inbox-assign",
        "ship_trk": "ops-email-shipping-tracking-parse",
        "sieve_rl": "ops-email-sieve-rule-conflict",
        "sla_clk": "ops-email-sla-business-clock",
        "smtp_hop": "ops-email-smtp-relay-hop-trace",
    }

    def fn_render_sh_inbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        th = u.int_in(d["threads"], 1, 50000)
        ow = u.int_in(d["owners"], 1, 500)
        st = u.int_in(d["stale_n"], 0, 50000)
        if None in (th, ow, st) or st > th:
            return u.inv(tid, "bad_input")
        max_load = (th + ow - 1) // ow
        stale_bps = u.div_he(st * 10000, th)
        return {
            "task_id": tid,
            "status": "valid",
            "max_owner_load": max_load,
            "stale_bps": stale_bps,
            "queue_healthy": st == 0,
        }

    def fn_render_ship_trk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["email_spec"], 600)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for rec in raw.split("|"):
            if "=" not in rec:
                return u.inv(tid, "bad_email")
            k, v = rec.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_email")
            kv[k] = v
        if set(kv.keys()) != {"order_id", "tracking"}:
            return u.inv(tid, "bad_email")
        oid = kv["order_id"]
        if not (3 <= len(oid) <= 32) or not all(c.isascii() and (c.isalnum() or c in "_-") for c in oid):
            return u.inv(tid, "bad_email")
        code = "".join(c for c in kv["tracking"].upper() if c not in (" ", "-"))
        if not (8 <= len(code) <= 40) or not all(c.isascii() and c.isalnum() for c in code):
            return u.inv(tid, "bad_code")
        carrier = "unknown"
        chk_ok = False
        if code.startswith("1Z") and len(code) == 18 and u.digits(code[17]):
            carrier = "ups"
            body = code[2:17]
            s_even = 0
            s_odd = 0
            for idx, ch in enumerate(body):
                val = int(ch) if ("0" <= ch <= "9") else ((ord(ch) - 63) % 10)
                if idx % 2 == 0:
                    s_even += val
                else:
                    s_odd += val
            exp = (10 - ((s_even + 2 * s_odd) % 10)) % 10
            chk_ok = (exp == int(code[17]))
        elif u.digits(code) and len(code) in (20, 22) and code[:2] in ("92", "93", "94"):
            carrier = "usps"
            payload = code[:-1]
            tot = 0
            for i, ch in enumerate(reversed(payload)):
                tot += int(ch) * (3 if i % 2 == 0 else 1)
            exp = (10 - (tot % 10)) % 10
            chk_ok = (exp == int(code[-1]))
        elif u.digits(code) and len(code) == 12:
            carrier = "fedex"
            wts = (3, 1, 7, 3, 1, 7, 3, 1, 7, 3, 1)
            tot = sum(int(code[i]) * wts[i] for i in range(11))
            exp = (tot % 11) % 10
            chk_ok = (exp == int(code[11]))
        elif u.digits(code) and len(code) == 10:
            carrier = "dhl"
            chk_ok = (int(code[:9]) % 7 == int(code[9]))
        return {
            "task_id": tid,
            "status": "valid",
            "order_id": oid,
            "carrier": carrier,
            "tracking_code": code,
            "checksum_ok": chk_ok,
            "tracking_clean": carrier != "unknown" and chk_ok,
        }

    def fn_render_sieve_rl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rl = u.int_in(d["rules"], 1, 5000)
        ur = u.int_in(d["unreach_r"], 0, 5000)
        se = u.int_in(d["syntax_e"], 0, 5000)
        if None in (rl, ur, se) or ur + se > rl:
            return u.inv(tid, "bad_input")
        active = rl - ur - se
        act_bps = u.div_he(active * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "reachable_rules": active,
            "reachable_bps": act_bps,
            "sieve_clean": ur == 0 and se == 0,
        }

    def fn_render_sla_clk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        em = u.int_in(d["elap_min"], 1, 100000)
        om = u.int_in(d["off_min"], 0, 100000)
        sm = u.int_in(d["sla_min"], 5, 10000)
        if None in (em, om, sm) or om > em:
            return u.inv(tid, "bad_input")
        net_min = em - om
        margin = sm - net_min
        return {
            "task_id": tid,
            "status": "valid",
            "net_biz_min": net_min,
            "sla_margin_min": margin,
            "sla_met": net_min <= sm,
        }

    def fn_render_smtp_hop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hp = u.int_in(d["hops"], 1, 50)
        th = u.int_in(d["tls_hops"], 0, 50)
        ds = u.int_in(d["delay_sec"], 0, 86400)
        if None in (hp, th, ds) or th > hp:
            return u.inv(tid, "bad_input")
        clear_hops = hp - th
        tls_bps = u.div_he(th * 10000, hp)
        return {
            "task_id": tid,
            "status": "valid",
            "plaintext_hops": clear_hops,
            "tls_bps": tls_bps,
            "relay_clean": clear_hops == 0 and ds <= 300,
        }

    RENDER_FNS = {
        "ops-email-shared-inbox-assign": fn_render_sh_inbox,
        "ops-email-shipping-tracking-parse": fn_render_ship_trk,
        "ops-email-sieve-rule-conflict": fn_render_sieve_rl,
        "ops-email-sla-business-clock": fn_render_sla_clk,
        "ops-email-smtp-relay-hop-trace": fn_render_smtp_hop,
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
