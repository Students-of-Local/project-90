#!/usr/bin/env python3
"""Clean-room independent verifier for ops-comms-meeting-action-carry."""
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
  "ops-comms-meeting-action-carry": "ops-comms-meeting-action-carry",
  "ops-comms-meeting-silent-read-time": "ops-comms-meeting-silent-read-time",
  "ops-comms-partner-co-brand-qa": "ops-comms-partner-co-brand-qa",
  "ops-comms-press-embargo-tz": "ops-comms-press-embargo-tz",
  "ops-comms-press-quote-verify": "ops-comms-press-quote-verify",
  "ops-comms-release-comms-matrix": "ops-comms-release-comms-matrix",
  "ops-comms-slack-bot-slash-audit": "ops-comms-slack-bot-slash-audit",
  "ops-comms-slack-channel-stale": "ops-comms-slack-channel-stale",
  "ops-comms-slack-emoji-react-tally": "ops-comms-slack-emoji-react-tally",
  "ops-comms-status-page-cadence": "ops-comms-status-page-cadence",
  "ops-comms-support-macro-var-lint": "ops-comms-support-macro-var-lint",
  "ops-comms-townhall-caption-sync": "ops-comms-townhall-caption-sync",
  "ops-comms-translation-glossary": "ops-comms-translation-glossary",
  "ops-comms-webhook-alert-noise": "ops-comms-webhook-alert-noise",
  "ops-comms-whatsapp-template-lint": "ops-comms-whatsapp-template-lint",
  "out-of-office-reply": "out-of-office-reply",
  "podcast-guest-prep-sheet": "podcast-guest-prep-sheet",
  "slack-thread-digest": "slack-thread-digest",
  "stakeholder-raci-map": "stakeholder-raci-map",
  "standup-rollup": "standup-rollup"
}
REQ_FIELDS = {
  "ops-comms-meeting-action-carry": [
    "prior_open",
    "closed_now",
    "stale_days"
  ],
  "ops-comms-meeting-silent-read-time": [
    "memo_words",
    "wpm_rate",
    "slot_min"
  ],
  "ops-comms-partner-co-brand-qa": [
    "tm_terms",
    "tm_marked",
    "banned_hits"
  ],
  "ops-comms-press-embargo-tz": [
    "utc_hour",
    "tz_offset",
    "cities"
  ],
  "ops-comms-press-quote-verify": [
    "quotes",
    "verbatim_ok",
    "signed_ok"
  ],
  "ops-comms-release-comms-matrix": [
    "releases",
    "req_chans",
    "sent_chans"
  ],
  "ops-comms-slack-bot-slash-audit": [
    "manifest_spec"
  ],
  "ops-comms-slack-channel-stale": [
    "channels",
    "stale_cnt",
    "notified"
  ],
  "ops-comms-slack-emoji-react-tally": [
    "raw_reacts",
    "dup_reacts",
    "voters"
  ],
  "ops-comms-status-page-cadence": [
    "updates",
    "gap_min",
    "sla_min"
  ],
  "ops-comms-support-macro-var-lint": [
    "macros",
    "undef_vars",
    "dead_links"
  ],
  "ops-comms-townhall-caption-sync": [
    "slides_spec",
    "captions_spec",
    "max_drift_ms"
  ],
  "ops-comms-translation-glossary": [
    "terms",
    "matched",
    "drifted"
  ],
  "ops-comms-webhook-alert-noise": [
    "alerts",
    "flap_cnt",
    "dup_cnt"
  ],
  "ops-comms-whatsapp-template-lint": [
    "body_chars",
    "params",
    "bad_idx"
  ],
  "out-of-office-reply": [
    "away_days",
    "backups",
    "lead_days"
  ],
  "podcast-guest-prep-sheet": [
    "bio_words",
    "links_ok",
    "tz_mins"
  ],
  "slack-thread-digest": [
    "replies",
    "decisions",
    "owned_dec"
  ],
  "stakeholder-raci-map": [
    "tasks",
    "acct_exact",
    "resp_ok"
  ],
  "standup-rollup": [
    "commits",
    "done_items",
    "blockers"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-comms-meeting-action-carry": [
    "closed_now",
    "prior_open",
    "stale_days"
  ],
  "ops-comms-meeting-silent-read-time": [
    "memo_words",
    "slot_min",
    "wpm_rate"
  ],
  "ops-comms-partner-co-brand-qa": [
    "banned_hits",
    "tm_marked",
    "tm_terms"
  ],
  "ops-comms-press-embargo-tz": [
    "cities",
    "tz_offset",
    "utc_hour"
  ],
  "ops-comms-press-quote-verify": [
    "quotes",
    "signed_ok",
    "verbatim_ok"
  ],
  "ops-comms-release-comms-matrix": [
    "releases",
    "req_chans",
    "sent_chans"
  ],
  "ops-comms-slack-bot-slash-audit": [
    "manifest_spec"
  ],
  "ops-comms-slack-channel-stale": [
    "channels",
    "notified",
    "stale_cnt"
  ],
  "ops-comms-slack-emoji-react-tally": [
    "dup_reacts",
    "raw_reacts",
    "voters"
  ],
  "ops-comms-status-page-cadence": [
    "gap_min",
    "sla_min",
    "updates"
  ],
  "ops-comms-support-macro-var-lint": [
    "dead_links",
    "macros",
    "undef_vars"
  ],
  "ops-comms-townhall-caption-sync": [
    "captions_spec",
    "max_drift_ms",
    "slides_spec"
  ],
  "ops-comms-translation-glossary": [
    "drifted",
    "matched",
    "terms"
  ],
  "ops-comms-webhook-alert-noise": [
    "alerts",
    "dup_cnt",
    "flap_cnt"
  ],
  "ops-comms-whatsapp-template-lint": [
    "bad_idx",
    "body_chars",
    "params"
  ],
  "out-of-office-reply": [
    "away_days",
    "backups",
    "lead_days"
  ],
  "podcast-guest-prep-sheet": [
    "bio_words",
    "links_ok",
    "tz_mins"
  ],
  "slack-thread-digest": [
    "decisions",
    "owned_dec",
    "replies"
  ],
  "stakeholder-raci-map": [
    "acct_exact",
    "resp_ok",
    "tasks"
  ],
  "standup-rollup": [
    "blockers",
    "commits",
    "done_items"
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
        "action_carry": "ops-comms-meeting-action-carry",
        "silent_read": "ops-comms-meeting-silent-read-time",
        "cobrand_qa": "ops-comms-partner-co-brand-qa",
        "embargo_tz": "ops-comms-press-embargo-tz",
        "quote_verify": "ops-comms-press-quote-verify",
    }

    def fn_check_action_carry(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["prior_open"], 1, 5000)
        done = u.int_in(d["closed_now"], 0, 5000)
        age = u.int_in(d["stale_days"], 0, 365)
        if any(v is None for v in (tot, done, age)) or done > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - done
        cbps = rhe(done * 10000, tot)
        warn = (rem > 0) and (age > 13)
        return {
            "task_id": tid,
            "status": "valid",
            "carried_over": rem,
            "close_bps": cbps,
            "stale_alert": warn,
        }

    def fn_check_silent_read(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        wds = u.int_in(d["memo_words"], 1, 100000)
        spd = u.int_in(d["wpm_rate"], 50, 600)
        bud = u.int_in(d["slot_min"], 1, 240)
        if any(x is None for x in (wds, spd, bud)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        q_m, r_m = divmod(wds, spd)
        mins = q_m + (1 if r_m else 0)
        rem = bud - mins
        ubps = rhe(mins * 10000, bud)
        return {
            "task_id": tid,
            "status": "valid",
            "read_min": mins,
            "spare_min": rem,
            "slot_util_bps": ubps,
            "fits_agenda": mins <= bud,
        }

    def fn_check_cobrand_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["tm_terms"], 1, 5000)
        hit = u.int_in(d["tm_marked"], 0, 5000)
        ban = u.int_in(d["banned_hits"], 0, 5000)
        if any(v is None for v in (tot, hit, ban)) or hit > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - hit
        bps = rhe(hit * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unmarked_tm": gap,
            "tm_bps": bps,
            "brand_pass": (gap == 0) and (ban == 0),
        }

    def fn_check_embargo_tz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        hr = u.int_in(d["utc_hour"], 0, 23)
        off = u.int_in(d["tz_offset"], -12, 14)
        cnt = u.int_in(d["cities"], 1, 200)
        if any(x is None for x in (hr, off, cnt)):
            return u.inv(tid, "bad_input")
        def wrap_day(total_h):
            d_s, l_h = divmod(total_h, 24)
            return d_s, l_h
        d_delta, l_hr = wrap_day(hr + off)
        in_biz = (l_hr >= 8) and (l_hr <= 18)
        return {
            "task_id": tid,
            "status": "valid",
            "local_hour": l_hr,
            "day_shift": d_delta,
            "city_slots": cnt,
            "biz_hours": in_biz,
        }

    def fn_check_quote_verify(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["quotes"], 1, 1000)
        exact = u.int_in(d["verbatim_ok"], 0, 1000)
        appr = u.int_in(d["signed_ok"], 0, 1000)
        if any(v is None for v in (tot, exact, appr)) or exact > tot or appr > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        alt = tot - exact
        uns = tot - appr
        lo = exact if exact < appr else appr
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "altered_quotes": alt,
            "unsigned_quotes": uns,
            "verified_bps": bps,
            "release_ok": (alt == 0) and (uns == 0),
        }

    CHECK_FNS = {
        "ops-comms-meeting-action-carry": fn_check_action_carry,
        "ops-comms-meeting-silent-read-time": fn_check_silent_read,
        "ops-comms-partner-co-brand-qa": fn_check_cobrand_qa,
        "ops-comms-press-embargo-tz": fn_check_embargo_tz,
        "ops-comms-press-quote-verify": fn_check_quote_verify,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "release_matrix": "ops-comms-release-comms-matrix",
        "slash_audit": "ops-comms-slack-bot-slash-audit",
        "channel_stale": "ops-comms-slack-channel-stale",
        "react_tally": "ops-comms-slack-emoji-react-tally",
        "status_cadence": "ops-comms-status-page-cadence",
    }

    def fn_check_release_matrix(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        n_rel = u.int_in(d["releases"], 1, 500)
        n_ch = u.int_in(d["req_chans"], 1, 50)
        done = u.int_in(d["sent_chans"], 0, 25000)
        if any(v is None for v in (n_rel, n_ch, done)):
            return u.inv(tid, "bad_input")
        need = n_rel * n_ch
        if done > need:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = need - done
        bps = rhe(done * 10000, need)
        return {
            "task_id": tid,
            "status": "valid",
            "total_posts": need,
            "pending_posts": rem,
            "sent_bps": bps,
            "matrix_complete": rem == 0,
        }

    def fn_check_slash_audit(tid, d, u):
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["manifest_spec"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        chunks = body.split("|")
        if len(chunks) > 100:
            return u.inv(tid, "bad_input")
        freq = {}
        plain = []
        for ch in chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 3 or not all(k in mp for k in ("app", "cmd", "url")):
                return u.inv(tid, "bad_input")
            ap, cm, ur = mp["app"], mp["cmd"], mp["url"]
            if len(ap) > 32 or " " in ap or cm[0] != "/" or len(cm) < 2 or len(cm) > 32 or " " in cm:
                return u.inv(tid, "bad_input")
            if " " in ur or (not ur.startswith("https://") and not ur.startswith("http://")):
                return u.inv(tid, "bad_input")
            rest = ur[8:] if ur.startswith("https://") else ur[7:]
            if not rest or rest[0] == "/":
                return u.inv(tid, "bad_input")
            freq[cm] = freq.get(cm, 0) + 1
            if ur.startswith("http://"):
                plain.append(ap + ":" + cm)
        dups = sorted(k for k, v in freq.items() if v >= 2)
        plain.sort()
        n_tot = len(chunks)
        n_ok = n_tot - len(plain)
        return {
            "task_id": tid,
            "status": "valid",
            "cmd_count": n_tot,
            "collisions": dups,
            "non_https_cmds": plain,
            "https_bps": rhe(n_ok * 10000, n_tot),
            "manifest_ok": (len(dups) == 0) and (len(plain) == 0),
        }

    def fn_check_channel_stale(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["channels"], 1, 50000)
        old = u.int_in(d["stale_cnt"], 0, 50000)
        sent = u.int_in(d["notified"], 0, 50000)
        if any(v is None for v in (tot, old, sent)) or old > tot or sent > old:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        left = old - sent
        sbps = rhe(old * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_notice": left,
            "stale_bps": sbps,
            "archive_ready": left == 0,
        }

    def fn_check_react_tally(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = u.int_in(d["raw_reacts"], 0, 100000)
        dup = u.int_in(d["dup_reacts"], 0, 100000)
        elig = u.int_in(d["voters"], 1, 100000)
        if any(x is None for x in (raw, dup, elig)) or dup > raw:
            return u.inv(tid, "bad_input")
        dedup = raw - dup
        if dedup > elig:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        tbps = rhe(dedup * 10000, elig)
        return {
            "task_id": tid,
            "status": "valid",
            "unique_votes": dedup,
            "turnout_bps": tbps,
            "had_dups": dup >= 1,
        }

    def fn_check_status_cadence(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["updates"], 1, 2000)
        gap = u.int_in(d["gap_min"], 0, 10000)
        cap = u.int_in(d["sla_min"], 5, 1440)
        if any(v is None for v in (cnt, gap, cap)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        breach = gap - cap if gap > cap else 0
        rbps = rhe(gap * 10000, cap)
        return {
            "task_id": tid,
            "status": "valid",
            "sla_over_min": breach,
            "gap_ratio_bps": rbps,
            "cadence_ok": (breach == 0) and (cnt > 1),
        }

    CHECK_FNS = {
        "ops-comms-release-comms-matrix": fn_check_release_matrix,
        "ops-comms-slack-bot-slash-audit": fn_check_slash_audit,
        "ops-comms-slack-channel-stale": fn_check_channel_stale,
        "ops-comms-slack-emoji-react-tally": fn_check_react_tally,
        "ops-comms-status-page-cadence": fn_check_status_cadence,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "macro_var_lint": "ops-comms-support-macro-var-lint",
        "caption_sync": "ops-comms-townhall-caption-sync",
        "trans_glossary": "ops-comms-translation-glossary",
        "alert_noise": "ops-comms-webhook-alert-noise",
        "wa_tpl_lint": "ops-comms-whatsapp-template-lint",
    }

    def fn_check_macro_var_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["macros"], 1, 50000)
        bad_v = u.int_in(d["undef_vars"], 0, 50000)
        bad_l = u.int_in(d["dead_links"], 0, 50000)
        if any(v is None for v in (tot, bad_v, bad_l)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        errs = bad_v + bad_l
        good = tot - errs if tot > errs else 0
        bps = rhe(good * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_issues": errs,
            "clean_bps": bps,
            "lint_pass": errs == 0,
        }

    def fn_check_caption_sync(tid, d, u):
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lim = u.int_in(d["max_drift_ms"], 0, 60000)
        s_raw, c_raw = d["slides_spec"], d["captions_spec"]
        if lim is None:
            return u.inv(tid, "bad_input")
        for txt in (s_raw, c_raw):
            if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            st = txt.strip()
            if len(st) < 1 or len(st) > 2000:
                return u.inv(tid, "bad_input")
        s_list = []
        s_names = set()
        last_s = -1
        s_chunks = s_raw.strip().split("|")
        if len(s_chunks) > 100:
            return u.inv(tid, "bad_input")
        for ch in s_chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 2 or "t" not in mp or "title" not in mp:
                return u.inv(tid, "bad_input")
            tm = u.csv_int(mp["t"], 0, 36000000)
            nm = mp["title"]
            if tm is None or tm <= last_s or len(nm) > 32 or " " in nm or nm in s_names:
                return u.inv(tid, "bad_input")
            last_s = tm
            s_names.add(nm)
            s_list.append((tm, nm))
        c_list = []
        last_c = -1
        c_chunks = c_raw.strip().split("|")
        if len(c_chunks) > 200:
            return u.inv(tid, "bad_input")
        for ch in c_chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 2 or "t" not in mp or "text" not in mp:
                return u.inv(tid, "bad_input")
            tm = u.csv_int(mp["t"], 0, 36000000)
            tx = mp["text"]
            if tm is None or tm < last_c or len(tx) > 80:
                return u.inv(tid, "bad_input")
            last_c = tm
            c_list.append((tm, tx))
        bad_s = []
        chaps = []
        worst = 0
        for st, nm in s_list:
            bd = None
            bt = ""
            for ct, tx in c_list:
                df = ct - st if ct >= st else st - ct
                if bd is None or df < bd:
                    bd = df
                    bt = tx
            if bd > worst:
                worst = bd
            if bd > lim:
                bad_s.append(nm)
            chaps.append("## " + nm + " (" + str(st) + "ms) - " + bt)
        n_s = len(s_list)
        n_ok = n_s - len(bad_s)
        return {
            "task_id": tid,
            "status": "valid",
            "slide_count": n_s,
            "synced_count": n_ok,
            "max_obs_drift_ms": worst,
            "sync_bps": rhe(n_ok * 10000, n_s),
            "unsynced_slides": sorted(bad_s),
            "chapters": chaps,
            "sync_pass": len(bad_s) == 0,
        }

    def fn_check_trans_glossary(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["terms"], 1, 50000)
        hit = u.int_in(d["matched"], 0, 50000)
        bad = u.int_in(d["drifted"], 0, 50000)
        if any(v is None for v in (tot, hit, bad)) or (hit + bad) > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (hit + bad)
        bps = rhe(hit * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unseen_terms": rem,
            "match_bps": bps,
            "glossary_ok": (bad == 0) and (rem == 0),
        }

    def fn_check_alert_noise(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["alerts"], 1, 500000)
        flp = u.int_in(d["flap_cnt"], 0, 500000)
        dup = u.int_in(d["dup_cnt"], 0, 500000)
        if any(x is None for x in (tot, flp, dup)):
            return u.inv(tid, "bad_input")
        bad = flp + dup
        if bad > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        sig = tot - bad
        nbps = rhe(bad * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "signal_alerts": sig,
            "noise_bps": nbps,
            "noisy_feed": nbps >= 2001,
        }

    def fn_check_wa_tpl_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ch = u.int_in(d["body_chars"], 1, 10000)
        pr = u.int_in(d["params"], 0, 100)
        err = u.int_in(d["bad_idx"], 0, 100)
        if any(v is None for v in (ch, pr, err)) or err > pr:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ov = ch - 1024 if ch > 1024 else 0
        ubps = rhe(ch * 10000, 1024)
        return {
            "task_id": tid,
            "status": "valid",
            "char_overflow": ov,
            "util_bps": ubps,
            "meta_pass": (ov == 0) and (err == 0),
        }

    CHECK_FNS = {
        "ops-comms-support-macro-var-lint": fn_check_macro_var_lint,
        "ops-comms-townhall-caption-sync": fn_check_caption_sync,
        "ops-comms-translation-glossary": fn_check_trans_glossary,
        "ops-comms-webhook-alert-noise": fn_check_alert_noise,
        "ops-comms-whatsapp-template-lint": fn_check_wa_tpl_lint,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "ooo_reply": "out-of-office-reply",
        "guest_prep": "podcast-guest-prep-sheet",
        "thread_digest": "slack-thread-digest",
        "raci_map": "stakeholder-raci-map",
        "standup_roll": "standup-rollup",
    }

    def fn_check_ooo_reply(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        days = u.int_in(d["away_days"], 1, 365)
        cov = u.int_in(d["backups"], 0, 20)
        adv = u.int_in(d["lead_days"], 0, 365)
        if any(v is None for v in (days, cov, adv)):
            return u.inv(tid, "bad_input")
        def calc_hrs(n_d):
            return n_d * 24
        hrs = calc_hrs(days)
        bk_ok = cov > 0
        return {
            "task_id": tid,
            "status": "valid",
            "away_hrs": hrs,
            "has_backup": bk_ok,
            "notice_ok": bk_ok and (adv > 1),
        }

    def fn_check_guest_prep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        wds = u.int_in(d["bio_words"], 1, 5000)
        urls = u.int_in(d["links_ok"], 0, 50)
        off = u.int_in(d["tz_mins"], -720, 840)
        if any(x is None for x in (wds, urls, off)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            an = -n if neg else n
            q0, r0 = divmod(an, q)
            if r0 * 2 > q or (r0 * 2 == q and q0 % 2 == 1):
                q0 += 1
            return -q0 if neg else q0
        over = wds - 150 if wds > 150 else 0
        chr_val = rhe(off * 100, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "bio_overflow": over,
            "tz_centi_hr": chr_val,
            "prep_ready": (over == 0) and (urls > 1),
        }

    def fn_check_thread_digest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["replies"], 1, 50000)
        dec = u.int_in(d["decisions"], 0, 50000)
        own = u.int_in(d["owned_dec"], 0, 50000)
        if any(v is None for v in (tot, dec, own)) or dec > tot or own > dec:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = dec - own
        bps = rhe(dec * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unowned_decisions": gap,
            "signal_bps": bps,
            "digest_clean": gap == 0,
        }

    def fn_check_raci_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["tasks"], 1, 5000)
        a_ok = u.int_in(d["acct_exact"], 0, 5000)
        r_ok = u.int_in(d["resp_ok"], 0, 5000)
        if any(x is None for x in (tot, a_ok, r_ok)) or a_ok > tot or r_ok > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ma = tot - a_ok
        mr = tot - r_ok
        lo = a_ok if a_ok < r_ok else r_ok
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_acct": ma,
            "bad_resp": mr,
            "raci_bps": bps,
            "raci_ok": (ma == 0) and (mr == 0),
        }

    def fn_check_standup_roll(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        git_n = u.int_in(d["commits"], 0, 5000)
        fin_n = u.int_in(d["done_items"], 1, 500)
        blk_n = u.int_in(d["blockers"], 0, 500)
        if any(v is None for v in (git_n, fin_n, blk_n)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        sum_u = fin_n + blk_n
        bps = rhe(blk_n * 10000, sum_u)
        return {
            "task_id": tid,
            "status": "valid",
            "total_updates": sum_u,
            "blocker_bps": bps,
            "concise_ok": (fin_n < 6) and (blk_n < 4),
        }

    CHECK_FNS = {
        "out-of-office-reply": fn_check_ooo_reply,
        "podcast-guest-prep-sheet": fn_check_guest_prep,
        "slack-thread-digest": fn_check_thread_digest,
        "stakeholder-raci-map": fn_check_raci_map,
        "standup-rollup": fn_check_standup_roll,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prior-week open action items vs current minutes to stale-carryover table": "ops-comms-meeting-action-carry",
  "Meeting pre-read memos + 200-WPM rate to agenda reading-block budget": "ops-comms-meeting-silent-read-time",
  "Co-marketing copy + partner brand rules JSON to trademark & banned-claim QA": "ops-comms-partner-co-brand-qa",
  "PR embargo UTC timestamp + journalist city list to local release matrix": "ops-comms-press-embargo-tz",
  "Draft press release quotes vs signed approval emails to verbatim check": "ops-comms-press-quote-verify",
  "Launch tier rules + product release list to required-channel comms table": "ops-comms-release-comms-matrix",
  "Slack app manifest & slash-command registry to collision & HTTPS audit": "ops-comms-slack-bot-slash-audit",
  "Workspace channel export JSON to inactive-archive & owner notice list": "ops-comms-slack-channel-stale",
  "Slack poll message reactions JSON to user-deduplicated vote tally table": "ops-comms-slack-emoji-react-tally",
  "Incident status updates JSON to SLA cadence-gap & missing-closeout audit": "ops-comms-status-page-cadence",
  "Helpdesk reply macro library to undefined placeholder & dead-link audit": "ops-comms-support-macro-var-lint",
  "Live event transcript + slide cue timestamps to chaptered recap Markdown": "ops-comms-townhall-caption-sync",
  "Bilingual product glossary + translated release docs to term-drift audit": "ops-comms-translation-glossary",
  "ChatOps alert log JSONL to flapping burst & duplicate-channel noise audit": "ops-comms-webhook-alert-noise",
  "WhatsApp notification templates JSON to Meta param-index & char-cap QA": "ops-comms-whatsapp-template-lint",
  "Auto-responder draft from dates & backup contact": "out-of-office-reply",
  "Guest bio, links & recording UTC time to timezone-verified prep card": "podcast-guest-prep-sheet",
  "Long chat thread to decision & owner digest": "slack-thread-digest",
  "Project role notes to valid RACI responsibility matrix JSON": "stakeholder-raci-map",
  "Git log & bullet notes to concise daily standup": "standup-rollup"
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
