#!/usr/bin/env python3
"""Deterministic renderer for agenda-to-minutes-diff."""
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

    def fn_render_agenda_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pl = u.int_in(d["planned"], 1, 5000)
        cv = u.int_in(d["covered"], 0, 5000)
        ad = u.int_in(d["added"], 0, 5000)
        if None in (pl, cv, ad) or cv > pl:
            return u.inv(tid, "bad_input")
        deferred = pl - cv
        cov_bps = u.div_he(cv * 10000, pl)
        discussed = cv + ad
        return {
            "task_id": tid,
            "status": "valid",
            "deferred_topics": deferred,
            "coverage_bps": cov_bps,
            "total_discussed": discussed,
            "agenda_complete": deferred == 0,
        }

    def fn_render_announce_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sl = u.int_in(d["slack_len"], 1, 50000)
        em = u.int_in(d["email_len"], 1, 50000)
        xl = u.int_in(d["x_len"], 1, 50000)
        if None in (sl, em, xl):
            return u.inv(tid, "bad_input")
        x_over = max(0, xl - 280)
        sl_over = max(0, sl - 3000)
        em_over = max(0, em - 12000)
        x_util_bps = u.div_he(xl * 10000, 280)
        return {
            "task_id": tid,
            "status": "valid",
            "x_overflow": x_over,
            "slack_overflow": sl_over,
            "email_overflow": em_over,
            "x_util_bps": x_util_bps,
            "all_fit": x_over == 0 and sl_over == 0 and em_over == 0,
        }

    def fn_render_bug_fmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rs = u.int_in(d["repro_steps"], 0, 500)
        ll = u.int_in(d["log_lines"], 0, 50000)
        sr = u.int_in(d["sev_rank"], 1, 4)
        if None in (rs, ll, sr):
            return u.inv(tid, "bad_input")
        step_gap = max(0, 3 - rs)
        ready = rs >= 3 and ll >= 1
        urgent = sr <= 2
        return {
            "task_id": tid,
            "status": "valid",
            "step_gap": step_gap,
            "triage_ready": ready,
            "urgent_bug": urgent,
        }

    def fn_render_email_triage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        im = u.int_in(d["inbox_msgs"], 1, 100000)
        tg = u.int_in(d["tagged"], 0, 100000)
        p1 = u.int_in(d["p1_msgs"], 0, 100000)
        if None in (im, tg, p1) or tg > im or p1 > im:
            return u.inv(tid, "bad_input")
        untagged = im - tg
        tag_bps = u.div_he(tg * 10000, im)
        p1_bps = u.div_he(p1 * 10000, im)
        return {
            "task_id": tid,
            "status": "valid",
            "untagged_msgs": untagged,
            "tagged_bps": tag_bps,
            "p1_bps": p1_bps,
            "inbox_clean": untagged == 0,
        }

    def fn_render_retro_cluster(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        kp = u.int_in(d["keep_cnt"], 0, 5000)
        fx = u.int_in(d["change_cnt"], 0, 5000)
        tr = u.int_in(d["try_cnt"], 0, 5000)
        if None in (kp, fx, tr) or (kp + fx + tr) == 0:
            return u.inv(tid, "bad_input")
        total = kp + fx + tr
        fix_bps = u.div_he(fx * 10000, total)
        try_bps = u.div_he(tr * 10000, total)
        return {
            "task_id": tid,
            "status": "valid",
            "total_notes": total,
            "fix_bps": fix_bps,
            "try_bps": try_bps,
            "actionable": tr >= 1,
        }

    RENDER_FNS = {
        "agenda-to-minutes-diff": fn_render_agenda_diff,
        "announcement-channel-adapt": fn_render_announce_cap,
        "bug-report-format": fn_render_bug_fmt,
        "email-triage": fn_render_email_triage,
        "feedback-theme-cluster": fn_render_retro_cluster,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "followup_mail": "follow-up-draft",
        "shift_brief": "handoff-shift-brief",
        "pm_timeline": "incident-postmortem-timeline",
        "meet_actions": "meeting-actions",
        "news_links": "newsletter-link-check",
    }

    def fn_render_followup_mail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cb = u.int_in(d["call_bullets"], 1, 2000)
        ow = u.int_in(d["owners_set"], 0, 2000)
        dt = u.int_in(d["dates_set"], 0, 2000)
        if None in (cb, ow, dt) or ow > cb or dt > cb:
            return u.inv(tid, "bad_input")
        unowned = cb - ow
        undated = cb - dt
        ready_bps = u.div_he(min(ow, dt) * 10000, cb)
        return {
            "task_id": tid,
            "status": "valid",
            "unowned_bullets": unowned,
            "undated_bullets": undated,
            "ready_bps": ready_bps,
            "draft_ready": unowned == 0 and undated == 0,
        }

    def fn_render_shift_brief(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        oa = u.int_in(d["open_alerts"], 1, 10000)
        ak = u.int_in(d["acked"], 0, 10000)
        es = u.int_in(d["escalated"], 0, 10000)
        if None in (oa, ak, es) or ak > oa or es > oa:
            return u.inv(tid, "bad_input")
        unacked = oa - ak
        ack_bps = u.div_he(ak * 10000, oa)
        return {
            "task_id": tid,
            "status": "valid",
            "unacked_alerts": unacked,
            "ack_bps": ack_bps,
            "handoff_clean": unacked == 0 and es == 0,
        }

    def fn_render_pm_timeline(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ev = u.int_in(d["events"], 1, 50000)
        ut = u.int_in(d["utc_parsed"], 0, 50000)
        oo = u.int_in(d["misordered"], 0, 50000)
        if None in (ev, ut, oo) or ut > ev or oo > ev:
            return u.inv(tid, "bad_input")
        bad_tz = ev - ut
        chrono_bps = u.div_he((ev - oo) * 10000, ev)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_tz_events": bad_tz,
            "chrono_bps": chrono_bps,
            "timeline_ok": bad_tz == 0 and oo == 0,
        }

    def fn_render_meet_actions(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ac = u.int_in(d["actions"], 1, 5000)
        asg = u.int_in(d["assigned"], 0, 5000)
        ds = u.int_in(d["due_set"], 0, 5000)
        if None in (ac, asg, ds) or asg > ac or ds > ac:
            return u.inv(tid, "bad_input")
        no_owner = ac - asg
        no_due = ac - ds
        comp_bps = u.div_he(min(asg, ds) * 10000, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "no_owner": no_owner,
            "no_due": no_due,
            "complete_bps": comp_bps,
            "all_tracked": no_owner == 0 and no_due == 0,
        }

    def fn_render_news_links(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["draft_md"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in s.split(";") if p.strip()]
        if not parts:
            return u.inv(tid, "bad_input")
        link_cnt = 0
        insecure = []
        miss_utm = []
        has_sponsor = False
        has_disc = False
        for seg in parts:
            cols = [c.strip() for c in seg.split("|")]
            if cols[0] == "link":
                if len(cols) != 3:
                    return u.inv(tid, "bad_input")
                lbl, url = cols[1], cols[2]
                if not lbl or not url or any(c.isspace() for c in url):
                    return u.inv(tid, "bad_input")
                if not (url.startswith("https://") or url.startswith("http://")):
                    return u.inv(tid, "bad_input")
                link_cnt += 1
                if url.startswith("http://"):
                    insecure.append(lbl)
                qidx = url.find("?")
                q = url[qidx + 1:] if qidx != -1 else ""
                qkeys = {kv.split("=", 1)[0] for kv in q.split("&") if "=" in kv and kv.split("=", 1)[1]}
                if "utm_source" not in qkeys or "utm_campaign" not in qkeys:
                    miss_utm.append(lbl)
                if "sponsor" in lbl.lower() or "utm_medium=sponsor" in q.lower():
                    has_sponsor = True
            elif cols[0] == "text":
                if len(cols) != 2 or not cols[1]:
                    return u.inv(tid, "bad_input")
                low = cols[1].lower()
                if "sponsored" in low or "disclosure" in low:
                    has_disc = True
            else:
                return u.inv(tid, "bad_input")
        if link_cnt == 0:
            return u.inv(tid, "bad_input")
        insecure.sort()
        miss_utm.sort()
        disc_ok = (not has_sponsor) or has_disc
        return {
            "task_id": tid,
            "status": "valid",
            "link_count": link_cnt,
            "insecure_links": insecure,
            "missing_utm_links": miss_utm,
            "disclosure_ok": disc_ok,
            "send_ready": len(insecure) == 0 and len(miss_utm) == 0 and disc_ok,
        }

    RENDER_FNS = {
        "follow-up-draft": fn_render_followup_mail,
        "handoff-shift-brief": fn_render_shift_brief,
        "incident-postmortem-timeline": fn_render_pm_timeline,
        "meeting-actions": fn_render_meet_actions,
        "newsletter-link-check": fn_render_news_links,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "allhands_run": "ops-comms-allhands-slide-time",
        "board_redact": "ops-comms-board-observer-redact",
        "pager_roster": "ops-comms-broadcast-pager-roster",
        "case_study_qa": "ops-comms-customer-case-study-qa",
        "discord_perms": "ops-comms-discord-role-perm-diff",
    }

    def fn_render_allhands_run(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sg = u.int_in(d["segments"], 1, 200)
        tk = u.int_in(d["talk_sec"], 1, 86400)
        tr = u.int_in(d["trans_sec"], 0, 600)
        bg = u.int_in(d["budget_sec"], 1, 86400)
        if None in (sg, tk, tr, bg):
            return u.inv(tid, "bad_input")
        total_sec = tk + (sg - 1) * tr
        slack_sec = bg - total_sec
        avg_seg = u.div_he(tk, sg)
        return {
            "task_id": tid,
            "status": "valid",
            "total_sec": total_sec,
            "slack_sec": slack_sec,
            "avg_seg_sec": avg_seg,
            "fits_budget": slack_sec >= 0,
        }

    def fn_render_board_redact(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mt = u.int_in(d["mentions"], 1, 50000)
        rd = u.int_in(d["redacted"], 0, 50000)
        lk = u.int_in(d["leaked_terms"], 0, 50000)
        if None in (mt, rd, lk) or rd + lk > mt:
            return u.inv(tid, "bad_input")
        pending = mt - rd
        rd_bps = u.div_he(rd * 10000, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_redacts": pending,
            "redacted_bps": rd_bps,
            "safe_release": pending == 0 and lk == 0,
        }

    def fn_render_pager_roster(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["roster_ics"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        wh = u.int_in(d["window_hrs"], 1, 168)
        mc = u.int_in(d["max_consec_hrs"], 4, 24)
        if wh is None or mc is None:
            return u.inv(tid, "bad_input")
        entries = [e.strip() for e in s.split(";") if e.strip()]
        if not entries:
            return u.inv(tid, "bad_input")
        cov = [False] * wh
        by_eng = {}
        for ent in entries:
            cols = [c.strip() for c in ent.split("|")]
            if len(cols) != 3 or cols[0] != "VEVENT":
                return u.inv(tid, "bad_input")
            eng, span = cols[1], cols[2]
            if not eng or len(eng) > 32 or not all(ch.isalnum() or ch in "_-" for ch in eng) or "-" not in span:
                return u.inv(tid, "bad_input")
            sp = span.split("-")
            if len(sp) != 2:
                return u.inv(tid, "bad_input")
            st = u.csv_int(sp[0].strip(), 0, wh)
            en = u.csv_int(sp[1].strip(), 0, wh)
            if st is None or en is None or st >= en:
                return u.inv(tid, "bad_input")
            eb = by_eng.setdefault(eng, [False] * wh)
            for h in range(st, en):
                cov[h] = True
                eb[h] = True
        uncov = sum(1 for x in cov if not x)
        fatigued = []
        for eng, hours in by_eng.items():
            cur = 0
            best = 0
            for flag in hours:
                if flag:
                    cur += 1
                    if cur > best:
                        best = cur
                else:
                    cur = 0
            if best > mc:
                fatigued.append(eng)
        fatigued.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "shift_count": len(entries),
            "uncovered_hrs": uncov,
            "fatigued_engineers": fatigued,
            "roster_ok": uncov == 0 and len(fatigued) == 0,
        }

    def fn_render_case_study_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cl = u.int_in(d["claims"], 1, 5000)
        cn = u.int_in(d["consented"], 0, 5000)
        mk = u.int_in(d["metric_ok"], 0, 5000)
        if None in (cl, cn, mk) or cn > cl or mk > cl:
            return u.inv(tid, "bad_input")
        uncon = cl - cn
        unver = cl - mk
        qa_bps = u.div_he(min(cn, mk) * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "unconsented": uncon,
            "unverified": unver,
            "qa_bps": qa_bps,
            "publish_ok": uncon == 0 and unver == 0,
        }

    def fn_render_discord_perms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rl = u.int_in(d["roles"], 1, 2000)
        ad = u.int_in(d["admin_roles"], 0, 2000)
        cb = u.int_in(d["changed_bits"], 0, 50000)
        if None in (rl, ad, cb) or ad > rl:
            return u.inv(tid, "bad_input")
        non_ad = rl - ad
        ad_bps = u.div_he(ad * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "non_admin_roles": non_ad,
            "admin_bps": ad_bps,
            "low_risk": ad <= 2 and cb == 0,
        }

    RENDER_FNS = {
        "ops-comms-allhands-slide-time": fn_render_allhands_run,
        "ops-comms-board-observer-redact": fn_render_board_redact,
        "ops-comms-broadcast-pager-roster": fn_render_pager_roster,
        "ops-comms-customer-case-study-qa": fn_render_case_study_qa,
        "ops-comms-discord-role-perm-diff": fn_render_discord_perms,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "esc_handoff_tz": "ops-comms-escalation-handoff-tz",
        "exec_brief_cap": "ops-comms-executive-brief-caps",
        "rfc_voting": "ops-comms-internal-rfc-voting",
        "stream_chat_qa": "ops-comms-live-stream-chat-qa",
        "l10n_str_qa": "ops-comms-localization-string-qa",
    }

    def fn_render_esc_handoff_tz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rh = u.int_in(d["req_hrs"], 1, 744)
        ch = u.int_in(d["covered_hrs"], 0, 744)
        oh = u.int_in(d["overlap_hrs"], 0, 744)
        if None in (rh, ch, oh) or ch > rh or oh > ch:
            return u.inv(tid, "bad_input")
        gap = rh - ch
        cov_bps = u.div_he(ch * 10000, rh)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_hrs": gap,
            "coverage_bps": cov_bps,
            "handoff_ok": gap == 0 and oh >= 1,
        }

    def fn_render_exec_brief_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bl = u.int_in(d["bullets"], 1, 50)
        wc = u.int_in(d["word_cnt"], 1, 10000)
        cw = u.int_in(d["cap_words"], 10, 500)
        if None in (bl, wc, cw):
            return u.inv(tid, "bad_input")
        excess = max(0, wc - cw)
        wpb = u.div_he(wc, bl)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_words": excess,
            "words_per_bullet": wpb,
            "brief_ok": bl <= 3 and excess == 0,
        }

    def fn_render_rfc_voting(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vt = u.int_in(d["voters"], 1, 5000)
        ap = u.int_in(d["approvals"], 0, 5000)
        qn = u.int_in(d["quorum_need"], 1, 5000)
        if None in (vt, ap, qn) or ap > vt or qn > vt:
            return u.inv(tid, "bad_input")
        shortfall = max(0, qn - ap)
        ap_bps = u.div_he(ap * 10000, vt)
        return {
            "task_id": tid,
            "status": "valid",
            "quorum_shortfall": shortfall,
            "approval_bps": ap_bps,
            "quorum_met": shortfall == 0,
        }

    def fn_render_stream_chat_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ms = u.int_in(d["msgs"], 1, 500000)
        qs = u.int_in(d["questions"], 0, 500000)
        fo = u.int_in(d["filtered_out"], 0, 500000)
        if None in (ms, qs, fo) or qs > ms or fo > qs:
            return u.inv(tid, "bad_input")
        queued = qs - fo
        q_bps = u.div_he(queued * 10000, ms)
        return {
            "task_id": tid,
            "status": "valid",
            "queued_questions": queued,
            "queue_bps": q_bps,
            "has_queue": queued > 0,
        }

    def fn_render_l10n_str_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sc = u.int_in(d["src_chars"], 1, 500000)
        lc = u.int_in(d["loc_chars"], 1, 500000)
        bt = u.int_in(d["bad_tokens"], 0, 10000)
        if None in (sc, lc, bt):
            return u.inv(tid, "bad_input")
        ratio_bps = u.div_he(lc * 10000, sc)
        delta = lc - sc
        return {
            "task_id": tid,
            "status": "valid",
            "delta_chars": delta,
            "length_ratio_bps": ratio_bps,
            "qa_pass": bt == 0 and ratio_bps <= 13500,
        }

    RENDER_FNS = {
        "ops-comms-escalation-handoff-tz": fn_render_esc_handoff_tz,
        "ops-comms-executive-brief-caps": fn_render_exec_brief_cap,
        "ops-comms-internal-rfc-voting": fn_render_rfc_voting,
        "ops-comms-live-stream-chat-qa": fn_render_stream_chat_qa,
        "ops-comms-localization-string-qa": fn_render_l10n_str_qa,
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
