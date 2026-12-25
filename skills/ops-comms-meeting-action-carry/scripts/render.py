#!/usr/bin/env python3
"""Deterministic renderer for ops-comms-meeting-action-carry."""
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

    def fn_render_action_carry(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        po = u.int_in(d["prior_open"], 1, 5000)
        cl = u.int_in(d["closed_now"], 0, 5000)
        sd = u.int_in(d["stale_days"], 0, 365)
        if None in (po, cl, sd) or cl > po:
            return u.inv(tid, "bad_input")
        carried = po - cl
        close_bps = u.div_he(cl * 10000, po)
        return {
            "task_id": tid,
            "status": "valid",
            "carried_over": carried,
            "close_bps": close_bps,
            "stale_alert": carried > 0 and sd >= 14,
        }

    def fn_render_silent_read(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mw = u.int_in(d["memo_words"], 1, 100000)
        wp = u.int_in(d["wpm_rate"], 50, 600)
        sm = u.int_in(d["slot_min"], 1, 240)
        if None in (mw, wp, sm):
            return u.inv(tid, "bad_input")
        read_min = (mw + wp - 1) // wp
        spare = sm - read_min
        util_bps = u.div_he(read_min * 10000, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "read_min": read_min,
            "spare_min": spare,
            "slot_util_bps": util_bps,
            "fits_agenda": spare >= 0,
        }

    def fn_render_cobrand_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tm = u.int_in(d["tm_terms"], 1, 5000)
        mk = u.int_in(d["tm_marked"], 0, 5000)
        bh = u.int_in(d["banned_hits"], 0, 5000)
        if None in (tm, mk, bh) or mk > tm:
            return u.inv(tid, "bad_input")
        unmarked = tm - mk
        tm_bps = u.div_he(mk * 10000, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "unmarked_tm": unmarked,
            "tm_bps": tm_bps,
            "brand_pass": unmarked == 0 and bh == 0,
        }

    def fn_render_embargo_tz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        uh = u.int_in(d["utc_hour"], 0, 23)
        tz = u.int_in(d["tz_offset"], -12, 14)
        ct = u.int_in(d["cities"], 1, 200)
        if None in (uh, tz, ct):
            return u.inv(tid, "bad_input")
        raw_hr = uh + tz
        local_hr = raw_hr % 24
        day_shift = raw_hr // 24
        return {
            "task_id": tid,
            "status": "valid",
            "local_hour": local_hr,
            "day_shift": day_shift,
            "city_slots": ct,
            "biz_hours": 8 <= local_hr <= 18,
        }

    def fn_render_quote_verify(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        qt = u.int_in(d["quotes"], 1, 1000)
        vb = u.int_in(d["verbatim_ok"], 0, 1000)
        sg = u.int_in(d["signed_ok"], 0, 1000)
        if None in (qt, vb, sg) or vb > qt or sg > qt:
            return u.inv(tid, "bad_input")
        altered = qt - vb
        unsigned = qt - sg
        ver_bps = u.div_he(min(vb, sg) * 10000, qt)
        return {
            "task_id": tid,
            "status": "valid",
            "altered_quotes": altered,
            "unsigned_quotes": unsigned,
            "verified_bps": ver_bps,
            "release_ok": altered == 0 and unsigned == 0,
        }

    RENDER_FNS = {
        "ops-comms-meeting-action-carry": fn_render_action_carry,
        "ops-comms-meeting-silent-read-time": fn_render_silent_read,
        "ops-comms-partner-co-brand-qa": fn_render_cobrand_qa,
        "ops-comms-press-embargo-tz": fn_render_embargo_tz,
        "ops-comms-press-quote-verify": fn_render_quote_verify,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "release_matrix": "ops-comms-release-comms-matrix",
        "slash_audit": "ops-comms-slack-bot-slash-audit",
        "channel_stale": "ops-comms-slack-channel-stale",
        "react_tally": "ops-comms-slack-emoji-react-tally",
        "status_cadence": "ops-comms-status-page-cadence",
    }

    def fn_render_release_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rl = u.int_in(d["releases"], 1, 500)
        rc = u.int_in(d["req_chans"], 1, 50)
        sc = u.int_in(d["sent_chans"], 0, 25000)
        if None in (rl, rc, sc) or sc > rl * rc:
            return u.inv(tid, "bad_input")
        total_posts = rl * rc
        gap = total_posts - sc
        sent_bps = u.div_he(sc * 10000, total_posts)
        return {
            "task_id": tid,
            "status": "valid",
            "total_posts": total_posts,
            "pending_posts": gap,
            "sent_bps": sent_bps,
            "matrix_complete": gap == 0,
        }

    def fn_render_slash_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["manifest_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
            return u.inv(tid, "bad_input")
        recs = [p.strip() for p in raw.strip().split("|")]
        if not recs or len(recs) > 100 or any(not p for p in recs):
            return u.inv(tid, "bad_input")
        cmd_counts = {}
        non_https = []
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"app", "cmd", "url"}:
                return u.inv(tid, "bad_input")
            app, cmd, url = kv["app"], kv["cmd"], kv["url"]
            if len(app) > 32 or " " in app or not cmd.startswith("/") or not (2 <= len(cmd) <= 32) or " " in cmd:
                return u.inv(tid, "bad_input")
            if " " in url or not (url.startswith("https://") or url.startswith("http://")):
                return u.inv(tid, "bad_input")
            host_part = url.split("://", 1)[1]
            if not host_part or host_part.startswith("/"):
                return u.inv(tid, "bad_input")
            cmd_counts[cmd] = cmd_counts.get(cmd, 0) + 1
            if url.startswith("http://"):
                non_https.append(f"{app}:{cmd}")
        cols = sorted(c for c, n in cmd_counts.items() if n > 1)
        non_https.sort()
        tot = len(recs)
        https_n = tot - len(non_https)
        return {
            "task_id": tid,
            "status": "valid",
            "cmd_count": tot,
            "collisions": cols,
            "non_https_cmds": non_https,
            "https_bps": u.div_he(https_n * 10000, tot),
            "manifest_ok": (not cols) and (not non_https),
        }

    def fn_render_channel_stale(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ch = u.int_in(d["channels"], 1, 50000)
        st = u.int_in(d["stale_cnt"], 0, 50000)
        nt = u.int_in(d["notified"], 0, 50000)
        if None in (ch, st, nt) or st > ch or nt > st:
            return u.inv(tid, "bad_input")
        pending = st - nt
        stale_bps = u.div_he(st * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_notice": pending,
            "stale_bps": stale_bps,
            "archive_ready": pending == 0,
        }

    def fn_render_react_tally(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rr = u.int_in(d["raw_reacts"], 0, 100000)
        dr = u.int_in(d["dup_reacts"], 0, 100000)
        vt = u.int_in(d["voters"], 1, 100000)
        if None in (rr, dr, vt) or dr > rr or (rr - dr) > vt:
            return u.inv(tid, "bad_input")
        uniq = rr - dr
        turnout_bps = u.div_he(uniq * 10000, vt)
        return {
            "task_id": tid,
            "status": "valid",
            "unique_votes": uniq,
            "turnout_bps": turnout_bps,
            "had_dups": dr > 0,
        }

    def fn_render_status_cadence(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        up = u.int_in(d["updates"], 1, 2000)
        mg = u.int_in(d["gap_min"], 0, 10000)
        sl = u.int_in(d["sla_min"], 5, 1440)
        if None in (up, mg, sl):
            return u.inv(tid, "bad_input")
        over = max(0, mg - sl)
        gap_bps = u.div_he(mg * 10000, sl)
        return {
            "task_id": tid,
            "status": "valid",
            "sla_over_min": over,
            "gap_ratio_bps": gap_bps,
            "cadence_ok": over == 0 and up >= 2,
        }

    RENDER_FNS = {
        "ops-comms-release-comms-matrix": fn_render_release_matrix,
        "ops-comms-slack-bot-slash-audit": fn_render_slash_audit,
        "ops-comms-slack-channel-stale": fn_render_channel_stale,
        "ops-comms-slack-emoji-react-tally": fn_render_react_tally,
        "ops-comms-status-page-cadence": fn_render_status_cadence,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "macro_var_lint": "ops-comms-support-macro-var-lint",
        "caption_sync": "ops-comms-townhall-caption-sync",
        "trans_glossary": "ops-comms-translation-glossary",
        "alert_noise": "ops-comms-webhook-alert-noise",
        "wa_tpl_lint": "ops-comms-whatsapp-template-lint",
    }

    def fn_render_macro_var_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mc = u.int_in(d["macros"], 1, 50000)
        uv = u.int_in(d["undef_vars"], 0, 50000)
        dl = u.int_in(d["dead_links"], 0, 50000)
        if None in (mc, uv, dl):
            return u.inv(tid, "bad_input")
        issues = uv + dl
        clean = max(0, mc - issues)
        clean_bps = u.div_he(clean * 10000, mc)
        return {
            "task_id": tid,
            "status": "valid",
            "total_issues": issues,
            "clean_bps": clean_bps,
            "lint_pass": issues == 0,
        }

    def fn_render_caption_sync(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ss, cs = d["slides_spec"], d["captions_spec"]
        md = u.int_in(d["max_drift_ms"], 0, 60000)
        if md is None:
            return u.inv(tid, "bad_input")
        for raw in (ss, cs):
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
        slides = []
        seen_t = set()
        prev_st = -1
        srecs = [p.strip() for p in ss.strip().split("|")]
        if not srecs or len(srecs) > 100 or any(not p for p in srecs):
            return u.inv(tid, "bad_input")
        for rec in srecs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"t", "title"}:
                return u.inv(tid, "bad_input")
            st = u.csv_int(kv["t"], 0, 36000000)
            tl = kv["title"]
            if st is None or st <= prev_st or len(tl) > 32 or " " in tl or tl in seen_t:
                return u.inv(tid, "bad_input")
            prev_st = st
            seen_t.add(tl)
            slides.append((st, tl))
        caps = []
        prev_ct = -1
        crecs = [p.strip() for p in cs.strip().split("|")]
        if not crecs or len(crecs) > 200 or any(not p for p in crecs):
            return u.inv(tid, "bad_input")
        for rec in crecs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"t", "text"}:
                return u.inv(tid, "bad_input")
            ct = u.csv_int(kv["t"], 0, 36000000)
            tx = kv["text"]
            if ct is None or ct < prev_ct or len(tx) > 80:
                return u.inv(tid, "bad_input")
            prev_ct = ct
            caps.append((ct, tx))
        unsynced = []
        chapters = []
        max_obs = 0
        for st, tl in slides:
            best_d = None
            best_tx = ""
            for ct, tx in caps:
                df = abs(ct - st)
                if best_d is None or df < best_d:
                    best_d = df
                    best_tx = tx
            if best_d > max_obs:
                max_obs = best_d
            if best_d > md:
                unsynced.append(tl)
            chapters.append(f"## {tl} ({st}ms) - {best_tx}")
        tot = len(slides)
        sync_n = tot - len(unsynced)
        return {
            "task_id": tid,
            "status": "valid",
            "slide_count": tot,
            "synced_count": sync_n,
            "max_obs_drift_ms": max_obs,
            "sync_bps": u.div_he(sync_n * 10000, tot),
            "unsynced_slides": sorted(unsynced),
            "chapters": chapters,
            "sync_pass": len(unsynced) == 0,
        }

    def fn_render_trans_glossary(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tm = u.int_in(d["terms"], 1, 50000)
        mt = u.int_in(d["matched"], 0, 50000)
        dr = u.int_in(d["drifted"], 0, 50000)
        if None in (tm, mt, dr) or mt + dr > tm:
            return u.inv(tid, "bad_input")
        unseen = tm - mt - dr
        match_bps = u.div_he(mt * 10000, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "unseen_terms": unseen,
            "match_bps": match_bps,
            "glossary_ok": dr == 0 and unseen == 0,
        }

    def fn_render_alert_noise(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        al = u.int_in(d["alerts"], 1, 500000)
        fl = u.int_in(d["flap_cnt"], 0, 500000)
        dp = u.int_in(d["dup_cnt"], 0, 500000)
        if None in (al, fl, dp) or fl + dp > al:
            return u.inv(tid, "bad_input")
        signal = al - fl - dp
        noise_bps = u.div_he((fl + dp) * 10000, al)
        return {
            "task_id": tid,
            "status": "valid",
            "signal_alerts": signal,
            "noise_bps": noise_bps,
            "noisy_feed": noise_bps > 2000,
        }

    def fn_render_wa_tpl_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bc = u.int_in(d["body_chars"], 1, 10000)
        pm = u.int_in(d["params"], 0, 100)
        bi = u.int_in(d["bad_idx"], 0, 100)
        if None in (bc, pm, bi) or bi > pm:
            return u.inv(tid, "bad_input")
        over = max(0, bc - 1024)
        util_bps = u.div_he(bc * 10000, 1024)
        return {
            "task_id": tid,
            "status": "valid",
            "char_overflow": over,
            "util_bps": util_bps,
            "meta_pass": over == 0 and bi == 0,
        }

    RENDER_FNS = {
        "ops-comms-support-macro-var-lint": fn_render_macro_var_lint,
        "ops-comms-townhall-caption-sync": fn_render_caption_sync,
        "ops-comms-translation-glossary": fn_render_trans_glossary,
        "ops-comms-webhook-alert-noise": fn_render_alert_noise,
        "ops-comms-whatsapp-template-lint": fn_render_wa_tpl_lint,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "ooo_reply": "out-of-office-reply",
        "guest_prep": "podcast-guest-prep-sheet",
        "thread_digest": "slack-thread-digest",
        "raci_map": "stakeholder-raci-map",
        "standup_roll": "standup-rollup",
    }

    def fn_render_ooo_reply(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ad = u.int_in(d["away_days"], 1, 365)
        bk = u.int_in(d["backups"], 0, 20)
        ld = u.int_in(d["lead_days"], 0, 365)
        if None in (ad, bk, ld):
            return u.inv(tid, "bad_input")
        away_hrs = ad * 24
        return {
            "task_id": tid,
            "status": "valid",
            "away_hrs": away_hrs,
            "has_backup": bk >= 1,
            "notice_ok": ld >= 2 and bk >= 1,
        }

    def fn_render_guest_prep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bw = u.int_in(d["bio_words"], 1, 5000)
        lk = u.int_in(d["links_ok"], 0, 50)
        tz = u.int_in(d["tz_mins"], -720, 840)
        if None in (bw, lk, tz):
            return u.inv(tid, "bad_input")
        bio_over = max(0, bw - 150)
        tz_centi_hr = u.div_he(tz * 100, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "bio_overflow": bio_over,
            "tz_centi_hr": tz_centi_hr,
            "prep_ready": bio_over == 0 and lk >= 2,
        }

    def fn_render_thread_digest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rp = u.int_in(d["replies"], 1, 50000)
        dc = u.int_in(d["decisions"], 0, 50000)
        ow = u.int_in(d["owned_dec"], 0, 50000)
        if None in (rp, dc, ow) or dc > rp or ow > dc:
            return u.inv(tid, "bad_input")
        unowned = dc - ow
        sig_bps = u.div_he(dc * 10000, rp)
        return {
            "task_id": tid,
            "status": "valid",
            "unowned_decisions": unowned,
            "signal_bps": sig_bps,
            "digest_clean": unowned == 0,
        }

    def fn_render_raci_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tk = u.int_in(d["tasks"], 1, 5000)
        ac = u.int_in(d["acct_exact"], 0, 5000)
        rs = u.int_in(d["resp_ok"], 0, 5000)
        if None in (tk, ac, rs) or ac > tk or rs > tk:
            return u.inv(tid, "bad_input")
        bad_a = tk - ac
        bad_r = tk - rs
        raci_bps = u.div_he(min(ac, rs) * 10000, tk)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_acct": bad_a,
            "bad_resp": bad_r,
            "raci_bps": raci_bps,
            "raci_ok": bad_a == 0 and bad_r == 0,
        }

    def fn_render_standup_roll(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cm = u.int_in(d["commits"], 0, 5000)
        dn = u.int_in(d["done_items"], 1, 500)
        bl = u.int_in(d["blockers"], 0, 500)
        if None in (cm, dn, bl):
            return u.inv(tid, "bad_input")
        total_up = dn + bl
        blk_bps = u.div_he(bl * 10000, total_up)
        return {
            "task_id": tid,
            "status": "valid",
            "total_updates": total_up,
            "blocker_bps": blk_bps,
            "concise_ok": dn <= 5 and bl <= 3,
        }

    RENDER_FNS = {
        "out-of-office-reply": fn_render_ooo_reply,
        "podcast-guest-prep-sheet": fn_render_guest_prep,
        "slack-thread-digest": fn_render_thread_digest,
        "stakeholder-raci-map": fn_render_raci_map,
        "standup-rollup": fn_render_standup_roll,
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
