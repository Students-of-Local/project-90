#!/usr/bin/env python3
"""Clean-room independent verifier for ops-email-autoresponder-loop-guard."""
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

    def fn_check_loop_grd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        a_h = u.int_in(d["auto_hdr"], 0, 1)
        b_p = u.int_in(d["bulk_prec"], 0, 1)
        cld = u.int_in(d["cool_min"], 0, 10080)
        if any(v is None for v in (a_h, b_p, cld)):
            return u.inv(tid, "bad_input")
        blk = (a_h == 1) or (b_p == 1) or (cld < 60)
        return {
            "task_id": tid,
            "status": "valid",
            "suppress_reply": blk,
            "loop_safe": blk or (cld >= 60),
        }

    def fn_check_cal_tz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["attendees"], 1, 500)
        off = u.int_in(d["off_hours"], 0, 500)
        spn = u.int_in(d["tz_span_hr"], 0, 23)
        if any(v is None for v in (tot, off, spn)) or off > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        bps = rhe(off * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "in_hours_cnt": tot - off,
            "pain_bps": bps,
            "fair_slot": bps <= 2000,
        }

    def fn_check_cal_cnc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["cancels"], 1, 10000)
        mat = u.int_in(d["seq_match"], 0, 10000)
        stl = u.int_in(d["stale_seq"], 0, 10000)
        if any(v is None for v in (tot, mat, stl)) or mat + stl > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - (mat + stl)
        bps = rhe(mat * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "orphan_cancels": rem,
            "synced_bps": bps,
            "calendar_synced": (rem == 0) and (stl == 0),
        }

    def fn_check_utm_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        html = u.str_id(d["html_links"], 220)
        if html is None:
            return u.inv(tid, "bad_input")
        urls = []
        idx = 0
        while True:
            st = html.find("<a ", idx)
            if st < 0:
                break
            gt = html.find(">", st)
            if gt < 0:
                return u.inv(tid, "bad_html")
            chunk = html[st:gt]
            h0 = chunk.find("href='")
            if h0 < 0:
                return u.inv(tid, "bad_html")
            h1 = chunk.find("'", h0 + 6)
            if h1 < 0:
                return u.inv(tid, "bad_html")
            urls.append(chunk[h0 + 6:h1])
            idx = gt + 1
        if len(urls) == 0:
            return u.inv(tid, "no_links")
        n_http = 0
        n_skip = 0
        n_ok = 0
        n_mal = 0
        gaps = set()
        need_k = ("utm_source", "utm_medium", "utm_campaign")
        for link in urls:
            ll = link.lower()
            if ll.startswith(("mailto:", "tel:", "#")):
                n_skip += 1
                continue
            if not ll.startswith(("http://", "https://")):
                return u.inv(tid, "bad_url")
            n_http += 1
            if " " in link or link.count("?") >= 2:
                n_mal += 1
                continue
            qpos = link.find("?")
            if qpos < 0:
                for rk in need_k:
                    gaps.add(rk)
                continue
            qs = link[qpos + 1:]
            hpos = qs.find("#")
            if hpos >= 0:
                qs = qs[:hpos]
            if not qs:
                n_mal += 1
                continue
            kv = {}
            err = False
            for pair in qs.split("&"):
                eq = pair.find("=")
                if eq <= 0 or eq == len(pair) - 1:
                    err = True
                    break
                kv[pair[:eq]] = pair[eq + 1:]
            if err:
                n_mal += 1
                continue
            absent_k = [rk for rk in need_k if rk not in kv]
            if absent_k:
                for rk in absent_k:
                    gaps.add(rk)
            else:
                n_ok += 1
        return {
            "task_id": tid,
            "status": "valid",
            "http_links": n_http,
            "skipped_links": n_skip,
            "complete_utm_links": n_ok,
            "malformed_links": n_mal,
            "missing_tags": sorted(gaps),
            "campaign_ready": (n_http >= 1) and (n_mal == 0) and (n_ok == n_http),
        }

    def fn_check_rfc2047(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        spec = u.str_id(d["headers_spec"], 220)
        if spec is None:
            return u.inv(tid, "bad_input")
        tab = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        def b_decode(src):
            if len(src) == 0 or len(src) % 4 != 0:
                return None
            res = bytearray()
            for idx in range(0, len(src), 4):
                q = src[idx:idx + 4]
                eqs = 0
                acc = 0
                for ch in q:
                    if ch == "=":
                        eqs += 1
                        acc <<= 6
                    else:
                        if eqs > 0:
                            return None
                        v = tab.find(ch)
                        if v < 0:
                            return None
                        acc = (acc << 6) | v
                if eqs > 2 or (eqs > 0 and idx + 4 < len(src)):
                    return None
                res.append((acc >> 16) & 0xFF)
                if eqs < 2:
                    res.append((acc >> 8) & 0xFF)
                if eqs == 0:
                    res.append(acc & 0xFF)
            return bytes(res)
        def q_decode(src):
            res = bytearray()
            j = 0
            while j < len(src):
                ch = src[j]
                if ch == "_":
                    res.append(0x20)
                    j += 1
                elif ch == "=":
                    if j + 2 >= len(src):
                        return None
                    hx = src[j + 1:j + 3]
                    if not all(c in "0123456789abcdefABCDEF" for c in hx):
                        return None
                    res.append(int(hx, 16))
                    j += 3
                else:
                    if ord(ch) > 127:
                        return None
                    res.append(ord(ch))
                    j += 1
            return bytes(res)
        rows = []
        ew_tot = 0
        for seg in spec.split("|"):
            eq = seg.find("=")
            if eq <= 0 or eq == len(seg) - 1:
                return u.inv(tid, "bad_header")
            nm = seg[:eq].strip().lower()
            val = seg[eq + 1:]
            if not nm:
                return u.inv(tid, "bad_header")
            buf = []
            cnt = 0
            p = 0
            prev_ew = False
            while p < len(val):
                s0 = val.find("=?", p)
                if s0 < 0:
                    buf.append(val[p:])
                    break
                gap = val[p:s0]
                if not (prev_ew and gap.strip() == ""):
                    buf.append(gap)
                e0 = val.find("?=", s0 + 2)
                if e0 < 0:
                    return u.inv(tid, "bad_rfc2047")
                parts = val[s0 + 2:e0].split("?")
                if len(parts) != 3:
                    return u.inv(tid, "bad_rfc2047")
                cset, mode, payload = parts[0].lower(), parts[1].upper(), parts[2]
                if cset not in {"utf-8", "iso-8859-1", "us-ascii"}:
                    return u.inv(tid, "bad_charset")
                raw_b = b_decode(payload) if mode == "B" else (q_decode(payload) if mode == "Q" else None)
                if raw_b is None:
                    return u.inv(tid, "bad_rfc2047")
                try:
                    buf.append(raw_b.decode(cset))
                except Exception:
                    return u.inv(tid, "bad_rfc2047")
                cnt += 1
                ew_tot += 1
                prev_ew = True
                p = e0 + 2
            rows.append({"decoded": "".join(buf), "encoded_words": cnt, "key": nm})
        return {
            "task_id": tid,
            "status": "valid",
            "entries": rows,
            "total_encoded_words": ew_tot,
            "mime_headers_ok": True,
        }

    CHECK_FNS = {
        "ops-email-autoresponder-loop-guard": fn_check_loop_grd,
        "ops-email-calendar-attendee-tz": fn_check_cal_tz,
        "ops-email-calendar-cancel-sync": fn_check_cal_cnc,
        "ops-email-campaign-utm-audit": fn_check_utm_aud,
        "ops-email-charset-rfc2047-decode": fn_check_rfc2047,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "dkim_chk": "ops-email-dkim-selector-check",
        "dmarc_ev": "ops-email-dmarc-policy-eval",
        "gmail_lb": "ops-email-gmail-label-tree-norm",
        "mta_sts": "ops-email-mta-sts-tlsrpt-audit",
        "news_url": "ops-email-newsletter-dedupe-url",
    }

    def fn_check_dkim_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_txt = u.str_id(d["dkim_sig"], 220)
        d_txt = u.str_id(d["dns_txt"], 220)
        if s_txt is None or d_txt is None:
            return u.inv(tid, "bad_input")
        def split_tags(txt):
            mp = {}
            for item in txt.split(";"):
                s = item.strip()
                if not s:
                    continue
                eq = s.find("=")
                if eq <= 0:
                    return None
                k = s[:eq].strip().lower()
                if k in mp:
                    return None
                mp[k] = s[eq + 1:].strip()
            return mp
        sm = split_tags(s_txt)
        dm = split_tags(d_txt)
        if sm is None or dm is None:
            return u.inv(tid, "bad_syntax")
        if sm.get("v") != "1":
            return u.inv(tid, "bad_sig")
        for req_k in ("a", "d", "s", "h", "bh", "b"):
            if not sm.get(req_k):
                return u.inv(tid, "bad_sig")
        if dm.get("v", "DKIM1").upper() != "DKIM1" or "p" not in dm:
            return u.inv(tid, "bad_dns")
        kt = dm.get("k", "rsa").lower()
        if kt not in {"rsa", "ed25519"}:
            return u.inv(tid, "bad_dns")
        al = sm["a"].lower()
        if al not in {"rsa-sha256", "rsa-sha1", "ed25519-sha256"}:
            return u.inv(tid, "bad_sig")
        tab = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        def dec_b64(src):
            clean = src.replace(" ", "")
            if not clean or len(clean) % 4 != 0:
                return None
            buf = bytearray()
            for i in range(0, len(clean), 4):
                q = clean[i:i + 4]
                pad = 0
                acc = 0
                for ch in q:
                    if ch == "=":
                        pad += 1
                        acc <<= 6
                    else:
                        if pad:
                            return None
                        v = tab.find(ch)
                        if v < 0:
                            return None
                        acc = (acc << 6) | v
                if pad > 2 or (pad and i + 4 < len(clean)):
                    return None
                buf.append((acc >> 16) & 255)
                if pad < 2:
                    buf.append((acc >> 8) & 255)
                if pad == 0:
                    buf.append(acc & 255)
            return bytes(buf)
        def read_len(b, pos):
            if pos >= len(b):
                return None, pos
            first = b[pos]
            if first < 128:
                return first, pos + 1
            cnt = first - 128
            if cnt < 1 or cnt > 2 or pos + 1 + cnt > len(b):
                return None, pos
            n = 0
            for idx in range(cnt):
                n = n * 256 + b[pos + 1 + idx]
            return n, pos + 1 + cnt
        errs = []
        if al == "rsa-sha1":
            errs.append("weak_hash")
        if "from" not in {x.strip().lower() for x in sm["h"].split(":") if x.strip()}:
            errs.append("missing_from_h")
        if "y" in {x.strip().lower() for x in dm.get("t", "").split(":") if x.strip()}:
            errs.append("testing_mode")
        bits = 0
        if dm["p"] == "":
            errs.append("key_revoked")
        else:
            raw_k = dec_b64(dm["p"])
            if raw_k is None:
                return u.inv(tid, "bad_key")
            if kt == "ed25519":
                if len(raw_k) != 32:
                    return u.inv(tid, "bad_key")
                bits = 256
            else:
                if len(raw_k) < 8 or raw_k[0] != 48:
                    return u.inv(tid, "bad_key")
                _, i0 = read_len(raw_k, 1)
                if i0 >= len(raw_k) or raw_k[i0] != 48:
                    return u.inv(tid, "bad_key")
                l_oid, i1 = read_len(raw_k, i0 + 1)
                if l_oid is None or i1 + l_oid >= len(raw_k):
                    return u.inv(tid, "bad_key")
                i2 = i1 + l_oid
                if raw_k[i2] != 3:
                    return u.inv(tid, "bad_key")
                _, i3 = read_len(raw_k, i2 + 1)
                if i3 + 2 >= len(raw_k) or raw_k[i3] != 0 or raw_k[i3 + 1] != 48:
                    return u.inv(tid, "bad_key")
                _, i4 = read_len(raw_k, i3 + 2)
                if i4 >= len(raw_k) or raw_k[i4] != 2:
                    return u.inv(tid, "bad_key")
                ml, i5 = read_len(raw_k, i4 + 1)
                if ml is None or ml < 64:
                    return u.inv(tid, "bad_key")
                if i5 < len(raw_k) and raw_k[i5] == 0:
                    ml -= 1
                bits = ml * 8
                if bits < 2048:
                    errs.append("weak_rsa_key")
        errs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "selector": sm["s"],
            "domain": sm["d"].lower(),
            "key_type": kt,
            "key_bits": bits,
            "findings": errs,
            "dkim_ready": len(errs) == 0,
        }

    def fn_check_dmarc_ev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        d_raw = u.str_id(d["dmarc_txt"], 220)
        a_raw = u.str_id(d["msg_auth"], 220)
        if d_raw is None or a_raw is None:
            return u.inv(tid, "bad_input")
        def parse_semi(s):
            res = {}
            for tok in s.split(";"):
                t = tok.strip()
                if not t:
                    continue
                eq = t.find("=")
                if eq <= 0:
                    return None
                kl = t[:eq].strip().lower()
                if not kl or kl in res:
                    return None
                res[kl] = t[eq + 1:].strip().lower()
            return res
        pol = parse_semi(d_raw)
        auth = parse_semi(a_raw)
        if pol is None or auth is None:
            return u.inv(tid, "bad_syntax")
        p_val = pol.get("p", "")
        if pol.get("v") != "dmarc1" or p_val not in {"none", "quarantine", "reject"}:
            return u.inv(tid, "bad_dmarc")
        sp_val = pol.get("sp", p_val)
        if sp_val not in {"none", "quarantine", "reject"}:
            return u.inv(tid, "bad_dmarc")
        ak = pol.get("adkim", "r")
        af = pol.get("aspf", "r")
        if ak not in {"r", "s"} or af not in {"r", "s"}:
            return u.inv(tid, "bad_dmarc")
        pct_n = u.csv_int(pol.get("pct", "100"), 0, 100)
        if pct_n is None:
            return u.inv(tid, "bad_dmarc")
        frm = auth.get("from_dom", "")
        sr = auth.get("spf_res", "")
        sd = auth.get("spf_dom", "")
        dr = auth.get("dkim_res", "")
        dd = auth.get("dkim_dom", "")
        sub = auth.get("is_sub", "false")
        def valid_dom(h):
            if not h or len(h) > 253 or "." not in h:
                return False
            parts = h.split(".")
            if len(parts) < 2:
                return False
            for part in parts:
                if not part or len(part) > 63 or part[0] == "-" or part[-1] == "-":
                    return False
                if not all(("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "-" for ch in part):
                    return False
            return True
        if not valid_dom(frm) or sr not in {"pass", "fail", "none"} or dr not in {"pass", "fail", "none"} or sub not in {"true", "false"}:
            return u.inv(tid, "bad_auth")
        multi_psl = {
            "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au",
            "co.jp", "ne.jp", "or.jp", "co.nz", "com.br", "com.mx", "co.in", "co.za",
        }
        def org_dom(h):
            segs = h.split(".")
            if len(segs) >= 3 and ".".join(segs[-2:]) in multi_psl:
                return ".".join(segs[-3:])
            return segs[-2] + "." + segs[-1] if len(segs) >= 2 else h
        def is_al(a, b, md):
            if not valid_dom(b):
                return False
            return (a == b) if md == "s" else (org_dom(a) == org_dom(b))
        sa = (sr == "pass") and is_al(frm, sd, af)
        da = (dr == "pass") and is_al(frm, dd, ak)
        passed = sa or da
        ep = sp_val if sub == "true" else p_val
        return {
            "task_id": tid,
            "status": "valid",
            "spf_aligned": sa,
            "dkim_aligned": da,
            "dmarc_pass": passed,
            "effective_policy": ep,
            "verdict": "pass" if passed else ep,
            "full_enforcement": pct_n == 100,
        }

    def fn_check_gmail_lb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        j_txt = u.str_id(d["labels_json"], 2000)
        if j_txt is None:
            return u.inv(tid, "bad_input")
        try:
            rows = u.loads(j_txt)
        except Exception:
            return u.inv(tid, "bad_json")
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "bad_json")
        seen_paths = {}
        deepest = 0
        for rec in rows:
            if not isinstance(rec, dict) or frozenset(rec.keys()) != frozenset(("path", "messages")):
                return u.inv(tid, "bad_json")
            raw_p = u.str_id(rec["path"], 120)
            cnt = u.int_in(rec["messages"], 0, 1000000)
            if raw_p is None or cnt is None or raw_p[0] == "/" or raw_p[-1] == "/":
                return u.inv(tid, "bad_json")
            parts = []
            for seg in raw_p.split("/"):
                s_low = seg.strip().lower()
                if not s_low:
                    return u.inv(tid, "bad_json")
                buf = []
                for ch in s_low:
                    if ch in (" ", "_", "\t"):
                        if not buf or buf[-1] != "-":
                            buf.append("-")
                    elif ch.isascii() and (ch.isalnum() or ch == "-"):
                        if ch == "-" and buf and buf[-1] == "-":
                            continue
                        buf.append(ch)
                    else:
                        return u.inv(tid, "bad_json")
                slug = "".join(buf).strip("-")
                if not slug:
                    return u.inv(tid, "bad_json")
                parts.append(slug)
            full_p = "/".join(parts)
            if full_p in seen_paths:
                return u.inv(tid, "dup_label")
            depth = len(parts)
            seen_paths[full_p] = (cnt, depth)
            if depth > deepest:
                deepest = depth
        canon_all = sorted(seen_paths.keys())
        empties = [k for k in canon_all if seen_paths[k][0] == 0]
        deeps = [k for k in canon_all if seen_paths[k][1] > 3]
        return {
            "task_id": tid,
            "status": "valid",
            "label_count": len(canon_all),
            "max_depth": deepest,
            "canonical_paths": canon_all,
            "empty_labels": empties,
            "deep_labels": deeps,
            "tree_tidy": (len(empties) == 0) and (deepest <= 3),
        }

    def fn_check_mta_sts(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["sessions"], 1, 1000000)
        ok_s = u.int_in(d["tls_ok"], 0, 1000000)
        enf = u.int_in(d["sts_enforced"], 0, 1)
        if any(v is None for v in (tot, ok_s, enf)) or ok_s > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        err = tot - ok_s
        bps = rhe(ok_s * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_tls": err,
            "tls_bps": bps,
            "sts_healthy": (err == 0) and (enf == 1),
        }

    def fn_check_news_url(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["digest_items"], 2400)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = txt.split("|")
        if len(rows) == 0 or len(rows) > 30:
            return u.inv(tid, "bad_url")
        trk_keys = frozenset(("fbclid", "gclid", "mc_cid", "mc_eid", "ref", "yclid"))
        grouped = {}
        stripped = 0
        for row in rows:
            sep = row.find("::")
            if sep <= 0:
                return u.inv(tid, "bad_url")
            src = row[:sep].strip()
            link = row[sep + 2:].strip()
            if not src or len(src) > 32:
                return u.inv(tid, "bad_url")
            for ch in src:
                if not ch.isascii() or not (ch.isalnum() or ch in "._-"):
                    return u.inv(tid, "bad_url")
            if not link:
                return u.inv(tid, "bad_url")
            for ch in link:
                if ch.isspace():
                    return u.inv(tid, "bad_url")
            if link[:8].lower() == "https://":
                sch, tail = "https", link[8:]
            elif link[:7].lower() == "http://":
                sch, tail = "http", link[7:]
            else:
                return u.inv(tid, "bad_url")
            if "#" in tail:
                tail = tail.split("#", 1)[0]
            if "?" in tail:
                base, qpart = tail.split("?", 1)
            else:
                base, qpart = tail, ""
            if "/" in base:
                idx_s = base.find("/")
                auth, pth = base[:idx_s], base[idx_s:]
            else:
                auth, pth = base, "/"
            if not auth or "@" in auth:
                return u.inv(tid, "bad_url")
            p_num = None
            if ":" in auth:
                col_i = auth.find(":")
                if auth.find(":", col_i + 1) != -1:
                    return u.inv(tid, "bad_url")
                h_raw, p_raw = auth[:col_i], auth[col_i + 1:]
                if not u.digits(p_raw):
                    return u.inv(tid, "bad_url")
                p_num = int(p_raw)
                if p_num < 1 or p_num > 65535:
                    return u.inv(tid, "bad_url")
            else:
                h_raw = auth
            hst = h_raw.lower()
            if "." not in hst or hst[0] == "." or hst[-1] == ".":
                return u.inv(tid, "bad_url")
            for seg in hst.split("."):
                if not seg or seg[0] == "-" or seg[-1] == "-":
                    return u.inv(tid, "bad_url")
                for ch in seg:
                    if not ch.isascii() or not (ch.isalnum() or ch == "-"):
                        return u.inv(tid, "bad_url")
            p_sfx = ""
            if p_num is not None:
                if not ((sch == "http" and p_num == 80) or (sch == "https" and p_num == 443)):
                    p_sfx = ":" + str(p_num)
            p_buf = []
            for ch in pth:
                if ch == "/" and p_buf and p_buf[-1] == "/":
                    continue
                p_buf.append(ch)
            pth_n = "".join(p_buf)
            if len(pth_n) > 1 and pth_n.endswith("/"):
                pth_n = pth_n[:-1]
            q_kept = []
            if qpart:
                for tok in qpart.split("&"):
                    if not tok:
                        continue
                    eq = tok.find("=")
                    k_low = (tok[:eq] if eq >= 0 else tok).lower()
                    if k_low.startswith("utm_") or k_low in trk_keys:
                        stripped += 1
                    else:
                        q_kept.append(tok)
                q_kept.sort()
            norm = sch + "://" + hst + p_sfx + pth_n + (("?" + "&".join(q_kept)) if q_kept else "")
            if norm not in grouped:
                grouped[norm] = set()
            grouped[norm].add(src)
        out_entries = [{"url": u_k, "sources": sorted(grouped[u_k])} for u_k in sorted(grouped)]
        dups = len(rows) - len(out_entries)
        return {
            "task_id": tid,
            "status": "valid",
            "total_links": len(rows),
            "unique_urls": len(out_entries),
            "dup_removed": dups,
            "utm_stripped": stripped,
            "entries": out_entries,
            "deduped": dups > 0,
        }

    CHECK_FNS = {
        "ops-email-dkim-selector-check": fn_check_dkim_chk,
        "ops-email-dmarc-policy-eval": fn_check_dmarc_ev,
        "ops-email-gmail-label-tree-norm": fn_check_gmail_lb,
        "ops-email-mta-sts-tlsrpt-audit": fn_check_mta_sts,
        "ops-email-newsletter-dedupe-url": fn_check_news_url,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "topic_dig": "ops-email-newsletter-topic-digest",
        "phish_lka": "ops-email-phishing-lookalike-scan",
        "quote_str": "ops-email-quote-chain-strip",
        "rcpt_warr": "ops-email-receipt-warranty-index",
        "dig_cron": "ops-email-recurring-digest-cron",
    }

    def fn_check_topic_dig(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["articles"], 1, 5000)
        lnk = u.int_in(d["linked_src"], 0, 5000)
        top = u.int_in(d["topics_n"], 1, 100)
        if any(v is None for v in (tot, lnk, top)) or lnk > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - lnk
        bps = rhe(lnk * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unlinked_articles": rem,
            "linked_bps": bps,
            "digest_cited": rem == 0,
        }

    def fn_check_phish_lka(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["msgs"], 1, 100000)
        spf = u.int_in(d["spoof_hit"], 0, 100000)
        hmg = u.int_in(d["homo_hit"], 0, 100000)
        if any(v is None for v in (tot, spf, hmg)) or spf > tot or hmg > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        flg = spf + hmg
        ok_m = tot - flg if tot > flg else 0
        bps = rhe(ok_m * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "phish_flags": flg,
            "clean_bps": bps,
            "inbox_safe": flg == 0,
        }

    def fn_check_quote_str(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["raw_lines"], 1, 100000)
        qts = u.int_in(d["quote_ln"], 0, 100000)
        trn = u.int_in(d["turns_n"], 1, 500)
        if any(v is None for v in (tot, qts, trn)) or qts > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        net = tot - qts
        bps = rhe(qts * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "body_lines": net,
            "quote_saved_bps": bps,
        }

    def fn_check_rcpt_warr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        amt = u.int_in(d["item_cts"], 1, 10000000)
        win = u.int_in(d["ret_days"], 1, 365)
        age = u.int_in(d["days_ago"], 0, 3650)
        if any(v is None for v in (amt, win, age)):
            return u.inv(tid, "bad_input")
        lft = win - age if win > age else 0
        return {
            "task_id": tid,
            "status": "valid",
            "return_days_left": lft,
            "return_open": age <= win,
        }

    def fn_check_dig_cron(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        spec_s = u.str_id(d["prefs_spec"], 2000)
        lim = u.int_in(d["max_per_slot"], 1, 1000)
        if spec_s is None or lim is None:
            return u.inv(tid, "bad_input")
        items = spec_s.split("|")
        if len(items) == 0 or len(items) > 40:
            return u.inv(tid, "bad_pref")
        users_seen = set()
        buckets = {}
        for row in items:
            parts = row.split(",")
            if len(parts) != 3:
                return u.inv(tid, "bad_pref")
            u_id = parts[0].strip()
            off_s = parts[1].strip()
            tm_s = parts[2].strip()
            if not u_id or len(u_id) > 32 or u_id in users_seen:
                return u.inv(tid, "bad_pref")
            for ch in u_id:
                if not ch.isascii() or not (ch.isalnum() or ch in "_-"):
                    return u.inv(tid, "bad_pref")
            if not off_s:
                return u.inv(tid, "bad_tz")
            neg = False
            dig = off_s
            if dig[0] == "-":
                neg = True
                dig = dig[1:]
            elif dig[0] == "+":
                dig = dig[1:]
            if not u.digits(dig) or len(dig) > 4:
                return u.inv(tid, "bad_tz")
            off_v = -int(dig) if neg else int(dig)
            if off_v < -720 or off_v > 840 or (off_v % 15) != 0:
                return u.inv(tid, "bad_tz")
            if len(tm_s) != 5 or tm_s[2] != ":" or not (u.digits(tm_s[0:2]) and u.digits(tm_s[3:5])):
                return u.inv(tid, "bad_pref")
            hr, mn = int(tm_s[0:2]), int(tm_s[3:5])
            if hr > 23 or mn > 59:
                return u.inv(tid, "bad_pref")
            users_seen.add(u_id)
            tot_m = (hr * 60 + mn - off_v) % 1440
            buckets.setdefault(tot_m, []).append(u_id)
        out_b = []
        ov_slots = []
        peak = 0
        for key_m in sorted(buckets):
            u_arr = sorted(buckets[key_m])
            h_u = key_m // 60
            m_u = key_m % 60
            lbl = f"{h_u:02d}:{m_u:02d}"
            out_b.append({"cron": f"{m_u} {h_u} * * *", "utc_hhmm": lbl, "users": u_arr})
            if len(u_arr) > peak:
                peak = len(u_arr)
            if len(u_arr) > lim:
                ov_slots.append(lbl)
        return {
            "task_id": tid,
            "status": "valid",
            "user_count": len(users_seen),
            "batch_count": len(out_b),
            "max_batch_size": peak,
            "batches": out_b,
            "overloaded_slots": ov_slots,
            "schedule_ok": not ov_slots,
        }

    CHECK_FNS = {
        "ops-email-newsletter-topic-digest": fn_check_topic_dig,
        "ops-email-phishing-lookalike-scan": fn_check_phish_lka,
        "ops-email-quote-chain-strip": fn_check_quote_str,
        "ops-email-receipt-warranty-index": fn_check_rcpt_warr,
        "ops-email-recurring-digest-cron": fn_check_dig_cron,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sh_inbox": "ops-email-shared-inbox-assign",
        "ship_trk": "ops-email-shipping-tracking-parse",
        "sieve_rl": "ops-email-sieve-rule-conflict",
        "sla_clk": "ops-email-sla-business-clock",
        "smtp_hop": "ops-email-smtp-relay-hop-trace",
    }

    def fn_check_sh_inbox(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["threads"], 1, 50000)
        own = u.int_in(d["owners"], 1, 500)
        stl = u.int_in(d["stale_n"], 0, 50000)
        if any(v is None for v in (tot, own, stl)) or stl > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        q, r = divmod(tot, own)
        mx = q + (1 if r > 0 else 0)
        bps = rhe(stl * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "max_owner_load": mx,
            "stale_bps": bps,
            "queue_healthy": stl == 0,
        }

    def fn_check_ship_trk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        es = u.str_id(d["email_spec"], 600)
        if es is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in es.split("|"):
            eq = seg.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_email")
            kk, vv = seg[:eq].strip(), seg[eq + 1:].strip()
            if not kk or not vv or kk in mp:
                return u.inv(tid, "bad_email")
            mp[kk] = vv
        if frozenset(mp.keys()) != frozenset(("order_id", "tracking")):
            return u.inv(tid, "bad_email")
        order_id = mp["order_id"]
        if len(order_id) < 3 or len(order_id) > 32:
            return u.inv(tid, "bad_email")
        for ch in order_id:
            if not ch.isascii() or not (ch.isalnum() or ch in "_-"):
                return u.inv(tid, "bad_email")
        norm_c = mp["tracking"].replace(" ", "").replace("-", "").upper()
        if len(norm_c) < 8 or len(norm_c) > 40:
            return u.inv(tid, "bad_code")
        for ch in norm_c:
            if not ch.isascii() or not ch.isalnum():
                return u.inv(tid, "bad_code")
        car = "unknown"
        ok_chk = False
        n_c = len(norm_c)
        if n_c == 18 and norm_c[0:2] == "1Z" and u.digits(norm_c[17]):
            car = "ups"
            ups_tbl = "23456789012345678901234567"
            acc = 0
            for pos in range(15):
                ch = norm_c[2 + pos]
                dv = ord(ch) - 48 if ("0" <= ch <= "9") else int(ups_tbl[ord(ch) - 65])
                acc += dv if (pos & 1) == 0 else dv * 2
            ok_chk = ((10 - (acc % 10)) % 10 == (ord(norm_c[17]) - 48))
        elif u.digits(norm_c) and n_c in (20, 22) and norm_c[:2] in ("92", "93", "94"):
            car = "usps"
            acc = 0
            w = 3
            for pos in range(n_c - 2, -1, -1):
                acc += (ord(norm_c[pos]) - 48) * w
                w = 1 if w == 3 else 3
            ok_chk = ((10 - (acc % 10)) % 10 == (ord(norm_c[n_c - 1]) - 48))
        elif u.digits(norm_c) and n_c == 12:
            car = "fedex"
            acc = 0
            seq = (3, 1, 7)
            for pos in range(11):
                acc += (ord(norm_c[pos]) - 48) * seq[pos % 3]
            ok_chk = (((acc % 11) % 10) == (ord(norm_c[11]) - 48))
        elif u.digits(norm_c) and n_c == 10:
            car = "dhl"
            ok_chk = ((int(norm_c[:9]) % 7) == int(norm_c[9]))
        return {
            "task_id": tid,
            "status": "valid",
            "order_id": order_id,
            "carrier": car,
            "tracking_code": norm_c,
            "checksum_ok": ok_chk,
            "tracking_clean": (car != "unknown") and ok_chk,
        }

    def fn_check_sieve_rl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["rules"], 1, 5000)
        unr = u.int_in(d["unreach_r"], 0, 5000)
        syn = u.int_in(d["syntax_e"], 0, 5000)
        if any(v is None for v in (tot, unr, syn)) or unr + syn > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        live = tot - (unr + syn)
        bps = rhe(live * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "reachable_rules": live,
            "reachable_bps": bps,
            "sieve_clean": (unr == 0) and (syn == 0),
        }

    def fn_check_sla_clk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        elp = u.int_in(d["elap_min"], 1, 100000)
        off = u.int_in(d["off_min"], 0, 100000)
        lim = u.int_in(d["sla_min"], 5, 10000)
        if any(v is None for v in (elp, off, lim)) or off > elp:
            return u.inv(tid, "bad_input")
        biz = elp - off
        mrg = lim - biz
        return {
            "task_id": tid,
            "status": "valid",
            "net_biz_min": biz,
            "sla_margin_min": mrg,
            "sla_met": mrg >= 0,
        }

    def fn_check_smtp_hop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["hops"], 1, 50)
        enc = u.int_in(d["tls_hops"], 0, 50)
        dly = u.int_in(d["delay_sec"], 0, 86400)
        if any(v is None for v in (tot, enc, dly)) or enc > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        clr = tot - enc
        bps = rhe(enc * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "plaintext_hops": clr,
            "tls_bps": bps,
            "relay_clean": (clr == 0) and (dly <= 300),
        }

    CHECK_FNS = {
        "ops-email-shared-inbox-assign": fn_check_sh_inbox,
        "ops-email-shipping-tracking-parse": fn_check_ship_trk,
        "ops-email-sieve-rule-conflict": fn_check_sieve_rl,
        "ops-email-sla-business-clock": fn_check_sla_clk,
        "ops-email-smtp-relay-hop-trace": fn_check_smtp_hop,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Auto-reply rules + inbound headers to mail-loop prevention audit JSON": "ops-email-autoresponder-loop-guard",
  "Recurring cross-region team invite + attendee TZ list to pain-index score": "ops-email-calendar-attendee-tz",
  "iMIP METHOD:CANCEL & SEQUENCE updates to calendar reconciliation ledger": "ops-email-calendar-cancel-sync",
  "HTML email draft links to UTM tag completeness & malformed-query audit": "ops-email-campaign-utm-audit",
  "Raw RFC 2047 MIME encoded-word subjects & filenames to clean UTF-8 index": "ops-email-charset-rfc2047-decode",
  "Raw DKIM-Signature & DNS TXT key dump to RSA bit-length & tag audit": "ops-email-dkim-selector-check",
  "DMARC TXT policy + SPF/DKIM alignment inputs to RFC 7489 verdict JSON": "ops-email-dmarc-policy-eval",
  "Nested IMAP/Gmail label export JSON to flat taxonomy & empty-label plan": "ops-email-gmail-label-tree-norm",
  "MTA-STS policy text + TLS-RPT JSON reports to failed-TLS summary JSON": "ops-email-mta-sts-tlsrpt-audit",
  "Multi-issue email digests to deduplicated canonical URL & source citation": "ops-email-newsletter-dedupe-url",
  "Substack & industry newsletter emails to source-linked topic digest JSON": "ops-email-newsletter-topic-digest",
  "Inbound display-name & From/Reply-To headers to spoofing & homoglyph flags": "ops-email-phishing-lookalike-scan",
  "Nested reply-chain email text to deduplicated chronological turn JSON": "ops-email-quote-chain-strip",
  "Purchase confirmation email batch to merchant, SKU, cents & return-window": "ops-email-receipt-warranty-index",
  "User timezone digest preferences to conflict-free UTC batch send schedule": "ops-email-recurring-digest-cron",
  "Shared ops@ inbox thread log to balanced owner routing & stale queue": "ops-email-shared-inbox-assign",
  "Carrier shipment emails to order ID, carrier enum & checksum-checked code": "ops-email-shipping-tracking-parse",
  "RFC 5228 Sieve filter script + test headers to unreachable-rule trace": "ops-email-sieve-rule-conflict",
  "Email ticket timestamps + shift/holiday calendar to net SLA response mins": "ops-email-sla-business-clock",
  "Raw email Received header chain to hop-by-hop UTC delay & TLS audit JSON": "ops-email-smtp-relay-hop-trace"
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
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            has_mime = False
            for _rv in raw_pay.values():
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
                    if "=?" in _sv and "?=" in _sv:
                        has_mime = True
            if has_mime:
                hints.append("Copy MIME encoded words exactly: keep every `=?` and `?=` in order and keep any trailing base64 `=` padding before the closing `?=` (never drop or reorder `=`/`?`).")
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
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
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
