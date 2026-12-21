#!/usr/bin/env python3
"""Clean-room independent verifier for agenda-to-minutes-diff."""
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
  "agenda-to-minutes-diff": "agenda-to-minutes-diff",
  "announcement-channel-adapt": "announcement-channel-adapt",
  "bug-report-format": "bug-report-format",
  "email-triage": "email-triage",
  "feedback-theme-cluster": "feedback-theme-cluster",
  "follow-up-draft": "follow-up-draft",
  "handoff-shift-brief": "handoff-shift-brief",
  "incident-postmortem-timeline": "incident-postmortem-timeline",
  "meeting-actions": "meeting-actions",
  "newsletter-link-check": "newsletter-link-check",
  "ops-comms-allhands-slide-time": "ops-comms-allhands-slide-time",
  "ops-comms-board-observer-redact": "ops-comms-board-observer-redact",
  "ops-comms-broadcast-pager-roster": "ops-comms-broadcast-pager-roster",
  "ops-comms-customer-case-study-qa": "ops-comms-customer-case-study-qa",
  "ops-comms-discord-role-perm-diff": "ops-comms-discord-role-perm-diff",
  "ops-comms-escalation-handoff-tz": "ops-comms-escalation-handoff-tz",
  "ops-comms-executive-brief-caps": "ops-comms-executive-brief-caps",
  "ops-comms-internal-rfc-voting": "ops-comms-internal-rfc-voting",
  "ops-comms-live-stream-chat-qa": "ops-comms-live-stream-chat-qa",
  "ops-comms-localization-string-qa": "ops-comms-localization-string-qa"
}
REQ_FIELDS = {
  "agenda-to-minutes-diff": [
    "planned",
    "covered",
    "added"
  ],
  "announcement-channel-adapt": [
    "slack_len",
    "email_len",
    "x_len"
  ],
  "bug-report-format": [
    "repro_steps",
    "log_lines",
    "sev_rank"
  ],
  "email-triage": [
    "inbox_msgs",
    "tagged",
    "p1_msgs"
  ],
  "feedback-theme-cluster": [
    "keep_cnt",
    "change_cnt",
    "try_cnt"
  ],
  "follow-up-draft": [
    "call_bullets",
    "owners_set",
    "dates_set"
  ],
  "handoff-shift-brief": [
    "open_alerts",
    "acked",
    "escalated"
  ],
  "incident-postmortem-timeline": [
    "events",
    "utc_parsed",
    "misordered"
  ],
  "meeting-actions": [
    "actions",
    "assigned",
    "due_set"
  ],
  "newsletter-link-check": [
    "draft_md"
  ],
  "ops-comms-allhands-slide-time": [
    "segments",
    "talk_sec",
    "trans_sec",
    "budget_sec"
  ],
  "ops-comms-board-observer-redact": [
    "mentions",
    "redacted",
    "leaked_terms"
  ],
  "ops-comms-broadcast-pager-roster": [
    "roster_ics",
    "window_hrs",
    "max_consec_hrs"
  ],
  "ops-comms-customer-case-study-qa": [
    "claims",
    "consented",
    "metric_ok"
  ],
  "ops-comms-discord-role-perm-diff": [
    "roles",
    "admin_roles",
    "changed_bits"
  ],
  "ops-comms-escalation-handoff-tz": [
    "req_hrs",
    "covered_hrs",
    "overlap_hrs"
  ],
  "ops-comms-executive-brief-caps": [
    "bullets",
    "word_cnt",
    "cap_words"
  ],
  "ops-comms-internal-rfc-voting": [
    "voters",
    "approvals",
    "quorum_need"
  ],
  "ops-comms-live-stream-chat-qa": [
    "msgs",
    "questions",
    "filtered_out"
  ],
  "ops-comms-localization-string-qa": [
    "src_chars",
    "loc_chars",
    "bad_tokens"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "agenda-to-minutes-diff": [
    "added",
    "covered",
    "planned"
  ],
  "announcement-channel-adapt": [
    "email_len",
    "slack_len",
    "x_len"
  ],
  "bug-report-format": [
    "log_lines",
    "repro_steps",
    "sev_rank"
  ],
  "email-triage": [
    "inbox_msgs",
    "p1_msgs",
    "tagged"
  ],
  "feedback-theme-cluster": [
    "change_cnt",
    "keep_cnt",
    "try_cnt"
  ],
  "follow-up-draft": [
    "call_bullets",
    "dates_set",
    "owners_set"
  ],
  "handoff-shift-brief": [
    "acked",
    "escalated",
    "open_alerts"
  ],
  "incident-postmortem-timeline": [
    "events",
    "misordered",
    "utc_parsed"
  ],
  "meeting-actions": [
    "actions",
    "assigned",
    "due_set"
  ],
  "newsletter-link-check": [
    "draft_md"
  ],
  "ops-comms-allhands-slide-time": [
    "budget_sec",
    "segments",
    "talk_sec",
    "trans_sec"
  ],
  "ops-comms-board-observer-redact": [
    "leaked_terms",
    "mentions",
    "redacted"
  ],
  "ops-comms-broadcast-pager-roster": [
    "max_consec_hrs",
    "roster_ics",
    "window_hrs"
  ],
  "ops-comms-customer-case-study-qa": [
    "claims",
    "consented",
    "metric_ok"
  ],
  "ops-comms-discord-role-perm-diff": [
    "admin_roles",
    "changed_bits",
    "roles"
  ],
  "ops-comms-escalation-handoff-tz": [
    "covered_hrs",
    "overlap_hrs",
    "req_hrs"
  ],
  "ops-comms-executive-brief-caps": [
    "bullets",
    "cap_words",
    "word_cnt"
  ],
  "ops-comms-internal-rfc-voting": [
    "approvals",
    "quorum_need",
    "voters"
  ],
  "ops-comms-live-stream-chat-qa": [
    "filtered_out",
    "msgs",
    "questions"
  ],
  "ops-comms-localization-string-qa": [
    "bad_tokens",
    "loc_chars",
    "src_chars"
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
        "agenda_diff": "agenda-to-minutes-diff",
        "announce_cap": "announcement-channel-adapt",
        "bug_fmt": "bug-report-format",
        "email_triage": "email-triage",
        "retro_cluster": "feedback-theme-cluster",
    }

    def fn_check_agenda_diff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot_p = u.int_in(d["planned"], 1, 5000)
        hit_p = u.int_in(d["covered"], 0, 5000)
        extra = u.int_in(d["added"], 0, 5000)
        if any(v is None for v in (tot_p, hit_p, extra)) or hit_p > tot_p:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot_p - hit_p
        rate = rhe(hit_p * 10000, tot_p)
        sum_d = hit_p + extra
        return {
            "task_id": tid,
            "status": "valid",
            "deferred_topics": rem,
            "coverage_bps": rate,
            "total_discussed": sum_d,
            "agenda_complete": rem == 0,
        }

    def fn_check_announce_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_ch = u.int_in(d["slack_len"], 1, 50000)
        e_ch = u.int_in(d["email_len"], 1, 50000)
        x_ch = u.int_in(d["x_len"], 1, 50000)
        if any(v is None for v in (s_ch, e_ch, x_ch)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        xo = x_ch - 280 if x_ch > 280 else 0
        so = s_ch - 3000 if s_ch > 3000 else 0
        eo = e_ch - 12000 if e_ch > 12000 else 0
        ubps = rhe(x_ch * 10000, 280)
        ok = (xo + so + eo) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "x_overflow": xo,
            "slack_overflow": so,
            "email_overflow": eo,
            "x_util_bps": ubps,
            "all_fit": ok,
        }

    def fn_check_bug_fmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        steps = u.int_in(d["repro_steps"], 0, 500)
        logs = u.int_in(d["log_lines"], 0, 50000)
        rank = u.int_in(d["sev_rank"], 1, 4)
        if any(x is None for x in (steps, logs, rank)):
            return u.inv(tid, "bad_input")
        def calc_gap(st):
            return 3 - st if st < 3 else 0
        gap = calc_gap(steps)
        ok_triage = (gap == 0) and (logs > 0)
        is_hi = rank < 3
        return {
            "task_id": tid,
            "status": "valid",
            "step_gap": gap,
            "triage_ready": ok_triage,
            "urgent_bug": is_hi,
        }

    def fn_check_email_triage(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["inbox_msgs"], 1, 100000)
        lbl = u.int_in(d["tagged"], 0, 100000)
        urg = u.int_in(d["p1_msgs"], 0, 100000)
        if any(v is None for v in (tot, lbl, urg)) or lbl > tot or urg > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - lbl
        tbps = rhe(lbl * 10000, tot)
        ubps = rhe(urg * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "untagged_msgs": rem,
            "tagged_bps": tbps,
            "p1_bps": ubps,
            "inbox_clean": rem == 0,
        }

    def fn_check_retro_cluster(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        k_n = u.int_in(d["keep_cnt"], 0, 5000)
        f_n = u.int_in(d["change_cnt"], 0, 5000)
        t_n = u.int_in(d["try_cnt"], 0, 5000)
        if any(x is None for x in (k_n, f_n, t_n)):
            return u.inv(tid, "bad_input")
        all_n = k_n + f_n + t_n
        if all_n < 1:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        fb = rhe(f_n * 10000, all_n)
        tb = rhe(t_n * 10000, all_n)
        return {
            "task_id": tid,
            "status": "valid",
            "total_notes": all_n,
            "fix_bps": fb,
            "try_bps": tb,
            "actionable": t_n > 0,
        }

    CHECK_FNS = {
        "agenda-to-minutes-diff": fn_check_agenda_diff,
        "announcement-channel-adapt": fn_check_announce_cap,
        "bug-report-format": fn_check_bug_fmt,
        "email-triage": fn_check_email_triage,
        "feedback-theme-cluster": fn_check_retro_cluster,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "followup_mail": "follow-up-draft",
        "shift_brief": "handoff-shift-brief",
        "pm_timeline": "incident-postmortem-timeline",
        "meet_actions": "meeting-actions",
        "news_links": "newsletter-link-check",
    }

    def fn_check_followup_mail(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["call_bullets"], 1, 2000)
        own = u.int_in(d["owners_set"], 0, 2000)
        due = u.int_in(d["dates_set"], 0, 2000)
        if any(v is None for v in (tot, own, due)) or own > tot or due > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        lo = own if own < due else due
        mo = tot - own
        md = tot - due
        rbps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unowned_bullets": mo,
            "undated_bullets": md,
            "ready_bps": rbps,
            "draft_ready": (mo == 0) and (md == 0),
        }

    def fn_check_shift_brief(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["open_alerts"], 1, 10000)
        yes = u.int_in(d["acked"], 0, 10000)
        esc = u.int_in(d["escalated"], 0, 10000)
        if any(v is None for v in (cnt, yes, esc)) or yes > cnt or esc > cnt:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = cnt - yes
        pct = rhe(yes * 10000, cnt)
        ok = (rem == 0) and (esc == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "unacked_alerts": rem,
            "ack_bps": pct,
            "handoff_clean": ok,
        }

    def fn_check_pm_timeline(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["events"], 1, 50000)
        utc = u.int_in(d["utc_parsed"], 0, 50000)
        ooo = u.int_in(d["misordered"], 0, 50000)
        if any(x is None for x in (tot, utc, ooo)) or utc > tot or ooo > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        tz_err = tot - utc
        in_ord = tot - ooo
        cbps = rhe(in_ord * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_tz_events": tz_err,
            "chrono_bps": cbps,
            "timeline_ok": (tz_err == 0) and (ooo == 0),
        }

    def fn_check_meet_actions(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["actions"], 1, 5000)
        own = u.int_in(d["assigned"], 0, 5000)
        due = u.int_in(d["due_set"], 0, 5000)
        if any(v is None for v in (tot, own, due)) or own > tot or due > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        miss_o = tot - own
        miss_d = tot - due
        bound = own if own <= due else due
        bps = rhe(bound * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "no_owner": miss_o,
            "no_due": miss_d,
            "complete_bps": bps,
            "all_tracked": (miss_o == 0) and (miss_d == 0),
        }

    def fn_check_news_links(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["draft_md"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        body = val.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in body.split(";") if x.strip()]
        if not items:
            return u.inv(tid, "bad_input")
        n_links = 0
        bad_http = []
        no_utm = []
        sp_link = False
        sp_note = False
        for it in items:
            flds = [c.strip() for c in it.split("|")]
            if flds[0] == "link":
                if len(flds) != 3:
                    return u.inv(tid, "bad_input")
                name, href = flds[1], flds[2]
                if not name or not href or (" " in href) or ("\t" in href):
                    return u.inv(tid, "bad_input")
                if not (href.startswith("https://") or href.startswith("http://")):
                    return u.inv(tid, "bad_input")
                n_links += 1
                if href.startswith("http://"):
                    bad_http.append(name)
                qs = href.split("?", 1)[1] if "?" in href else ""
                params = {}
                for pair in qs.split("&"):
                    if "=" in pair:
                        pk, pv = pair.split("=", 1)
                        if pv:
                            params[pk] = pv
                if "utm_source" not in params or "utm_campaign" not in params:
                    no_utm.append(name)
                if "sponsor" in name.lower() or "utm_medium=sponsor" in qs.lower():
                    sp_link = True
            elif flds[0] == "text":
                if len(flds) != 2 or not flds[1]:
                    return u.inv(tid, "bad_input")
                lw = flds[1].lower()
                if "sponsored" in lw or "disclosure" in lw:
                    sp_note = True
            else:
                return u.inv(tid, "bad_input")
        if n_links < 1:
            return u.inv(tid, "bad_input")
        dok = (not sp_link) or sp_note
        return {
            "task_id": tid,
            "status": "valid",
            "link_count": n_links,
            "insecure_links": sorted(bad_http),
            "missing_utm_links": sorted(no_utm),
            "disclosure_ok": dok,
            "send_ready": (not bad_http) and (not no_utm) and dok,
        }

    CHECK_FNS = {
        "follow-up-draft": fn_check_followup_mail,
        "handoff-shift-brief": fn_check_shift_brief,
        "incident-postmortem-timeline": fn_check_pm_timeline,
        "meeting-actions": fn_check_meet_actions,
        "newsletter-link-check": fn_check_news_links,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "allhands_run": "ops-comms-allhands-slide-time",
        "board_redact": "ops-comms-board-observer-redact",
        "pager_roster": "ops-comms-broadcast-pager-roster",
        "case_study_qa": "ops-comms-customer-case-study-qa",
        "discord_perms": "ops-comms-discord-role-perm-diff",
    }

    def fn_check_allhands_run(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        n_seg = u.int_in(d["segments"], 1, 200)
        t_s = u.int_in(d["talk_sec"], 1, 86400)
        x_s = u.int_in(d["trans_sec"], 0, 600)
        cap_s = u.int_in(d["budget_sec"], 1, 86400)
        if any(v is None for v in (n_seg, t_s, x_s, cap_s)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gaps = n_seg - 1
        run_s = t_s + gaps * x_s
        rem_s = cap_s - run_s
        mean_s = rhe(t_s, n_seg)
        return {
            "task_id": tid,
            "status": "valid",
            "total_sec": run_s,
            "slack_sec": rem_s,
            "avg_seg_sec": mean_s,
            "fits_budget": run_s <= cap_s,
        }

    def fn_check_board_redact(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["mentions"], 1, 50000)
        msk = u.int_in(d["redacted"], 0, 50000)
        exp = u.int_in(d["leaked_terms"], 0, 50000)
        if any(v is None for v in (tot, msk, exp)) or (msk + exp) > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        left = tot - msk
        pct = rhe(msk * 10000, tot)
        ok = (left == 0) and (exp == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_redacts": left,
            "redacted_bps": pct,
            "safe_release": ok,
        }

    def fn_check_pager_roster(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["roster_ics"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        body = val.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        win = u.int_in(d["window_hrs"], 1, 168)
        lim = u.int_in(d["max_consec_hrs"], 4, 24)
        if win is None or lim is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in body.split(";") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        all_h = set()
        eng_h = {}
        for r in rows:
            parts = [p.strip() for p in r.split("|")]
            if len(parts) != 3 or parts[0] != "VEVENT":
                return u.inv(tid, "bad_input")
            who, rng = parts[1], parts[2]
            if not who or len(who) > 32 or not all(ch.isalnum() or ch in ("_", "-") for ch in who):
                return u.inv(tid, "bad_input")
            if rng.count("-") != 1:
                return u.inv(tid, "bad_input")
            a_s, b_s = rng.split("-", 1)
            lo = u.csv_int(a_s.strip(), 0, win)
            hi = u.csv_int(b_s.strip(), 0, win)
            if lo is None or hi is None or lo >= hi:
                return u.inv(tid, "bad_input")
            hs = eng_h.setdefault(who, set())
            for hr in range(lo, hi):
                all_h.add(hr)
                hs.add(hr)
        gaps = win - len(all_h)
        tired = []
        for who, hs in eng_h.items():
            run = 0
            peak = 0
            for hr in range(win):
                if hr in hs:
                    run += 1
                    peak = run if run > peak else peak
                else:
                    run = 0
            if peak > lim:
                tired.append(who)
        tired_s = sorted(tired)
        return {
            "task_id": tid,
            "status": "valid",
            "shift_count": len(rows),
            "uncovered_hrs": gaps,
            "fatigued_engineers": tired_s,
            "roster_ok": (gaps == 0) and (not tired_s),
        }

    def fn_check_case_study_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["claims"], 1, 5000)
        leg = u.int_in(d["consented"], 0, 5000)
        ver = u.int_in(d["metric_ok"], 0, 5000)
        if any(v is None for v in (tot, leg, ver)) or leg > tot or ver > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        no_l = tot - leg
        no_v = tot - ver
        lo = leg if leg < ver else ver
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unconsented": no_l,
            "unverified": no_v,
            "qa_bps": bps,
            "publish_ok": (no_l == 0) and (no_v == 0),
        }

    def fn_check_discord_perms(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["roles"], 1, 2000)
        adm = u.int_in(d["admin_roles"], 0, 2000)
        chg = u.int_in(d["changed_bits"], 0, 50000)
        if any(x is None for x in (tot, adm, chg)) or adm > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        std = tot - adm
        bps = rhe(adm * 10000, tot)
        safe = (adm < 3) and (chg == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "non_admin_roles": std,
            "admin_bps": bps,
            "low_risk": safe,
        }

    CHECK_FNS = {
        "ops-comms-allhands-slide-time": fn_check_allhands_run,
        "ops-comms-board-observer-redact": fn_check_board_redact,
        "ops-comms-broadcast-pager-roster": fn_check_pager_roster,
        "ops-comms-customer-case-study-qa": fn_check_case_study_qa,
        "ops-comms-discord-role-perm-diff": fn_check_discord_perms,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "esc_handoff_tz": "ops-comms-escalation-handoff-tz",
        "exec_brief_cap": "ops-comms-executive-brief-caps",
        "rfc_voting": "ops-comms-internal-rfc-voting",
        "stream_chat_qa": "ops-comms-live-stream-chat-qa",
        "l10n_str_qa": "ops-comms-localization-string-qa",
    }

    def fn_check_esc_handoff_tz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        need_h = u.int_in(d["req_hrs"], 1, 744)
        cov_h = u.int_in(d["covered_hrs"], 0, 744)
        ov_h = u.int_in(d["overlap_hrs"], 0, 744)
        if any(v is None for v in (need_h, cov_h, ov_h)) or cov_h > need_h or ov_h > cov_h:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        miss_h = need_h - cov_h
        bps = rhe(cov_h * 10000, need_h)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_hrs": miss_h,
            "coverage_bps": bps,
            "handoff_ok": (miss_h == 0) and (ov_h > 0),
        }

    def fn_check_exec_brief_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pts = u.int_in(d["bullets"], 1, 50)
        wds = u.int_in(d["word_cnt"], 1, 10000)
        lim = u.int_in(d["cap_words"], 10, 500)
        if any(v is None for v in (pts, wds, lim)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        over = wds - lim if wds > lim else 0
        avg_w = rhe(wds, pts)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_words": over,
            "words_per_bullet": avg_w,
            "brief_ok": (pts < 4) and (over == 0),
        }

    def fn_check_rfc_voting(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["voters"], 1, 5000)
        yes = u.int_in(d["approvals"], 0, 5000)
        min_q = u.int_in(d["quorum_need"], 1, 5000)
        if any(x is None for x in (tot, yes, min_q)) or yes > tot or min_q > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = min_q - yes if min_q > yes else 0
        bps = rhe(yes * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "quorum_shortfall": gap,
            "approval_bps": bps,
            "quorum_met": yes >= min_q,
        }

    def fn_check_stream_chat_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["msgs"], 1, 500000)
        ask = u.int_in(d["questions"], 0, 500000)
        drop = u.int_in(d["filtered_out"], 0, 500000)
        if any(v is None for v in (tot, ask, drop)) or ask > tot or drop > ask:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        kept = ask - drop
        bps = rhe(kept * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "queued_questions": kept,
            "queue_bps": bps,
            "has_queue": kept >= 1,
        }

    def fn_check_l10n_str_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        en_c = u.int_in(d["src_chars"], 1, 500000)
        tr_c = u.int_in(d["loc_chars"], 1, 500000)
        err_t = u.int_in(d["bad_tokens"], 0, 10000)
        if any(x is None for x in (en_c, tr_c, err_t)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        diff = tr_c - en_c
        rbps = rhe(tr_c * 10000, en_c)
        ok = (err_t == 0) and (rbps < 13501)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_chars": diff,
            "length_ratio_bps": rbps,
            "qa_pass": ok,
        }

    CHECK_FNS = {
        "ops-comms-escalation-handoff-tz": fn_check_esc_handoff_tz,
        "ops-comms-executive-brief-caps": fn_check_exec_brief_cap,
        "ops-comms-internal-rfc-voting": fn_check_rfc_voting,
        "ops-comms-live-stream-chat-qa": fn_check_stream_chat_qa,
        "ops-comms-localization-string-qa": fn_check_l10n_str_qa,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Planned agenda vs meeting notes to covered/deferred topic ledger": "agenda-to-minutes-diff",
  "Core announcement fact-sheet to Slack, Email & X char-bounded copy": "announcement-channel-adapt",
  "Messy user complaint to structured bug report": "bug-report-format",
  "Inbox message triage, tagging & priority": "email-triage",
  "Retrospective/feedback bullets to categorized Keep/Fix/Try register": "feedback-theme-cluster",
  "Templated follow-up email from call bullets": "follow-up-draft",
  "On-call ticket & alert log to structured shift-handoff card": "handoff-shift-brief",
  "Chat + pager + deploy logs to UTC chronological postmortem table": "incident-postmortem-timeline",
  "Meeting notes to structured action items": "meeting-actions",
  "Draft newsletter Markdown/HTML to URL, UTM & sponsor-disclosure audit": "newsletter-link-check",
  "All-hands segment list + transition seconds to clock-exact run sheet": "ops-comms-allhands-slide-time",
  "Executive brief draft + restricted-entity list to safe redaction checklist": "ops-comms-board-observer-redact",
  "PagerDuty/Opsgenie override .ics export to uncovered-hour & fatigue audit": "ops-comms-broadcast-pager-roster",
  "Customer case study draft + legal consent JSON to claim & metric audit": "ops-comms-customer-case-study-qa",
  "Discord guild roles JSON to bitfield permission & risky-admin audit table": "ops-comms-discord-role-perm-diff",
  "Follow-the-sun regional shift table to handoff coverage-gap & overlap QA": "ops-comms-escalation-handoff-tz",
  "Verbose weekly project update to 3-bullet <=60-word executive status card": "ops-comms-executive-brief-caps",
  "Engineering RFC sign-off JSON to required-stakeholder quorum audit card": "ops-comms-internal-rfc-voting",
  "Livestream chat JSONL + question filters to host Q&A queue extraction": "ops-comms-live-stream-chat-qa",
  "Source EN i18n strings vs locale JSON/PO to placeholder & length-ratio QA": "ops-comms-localization-string-qa"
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
