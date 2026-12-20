#!/usr/bin/env python3
"""Clean-room independent verifier for bug-duplicate-link."""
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
  "bug-duplicate-link": "bug-duplicate-link",
  "churn-reason-classify": "churn-reason-classify",
  "cx-1star-review-sla-tracker": "cx-1star-review-sla-tracker",
  "cx-2fa-recovery-evidence-qa": "cx-2fa-recovery-evidence-qa",
  "cx-a11y-accommodation-sla-route": "cx-a11y-accommodation-sla-route",
  "cx-a11y-bug-repro-aria-extract": "cx-a11y-bug-repro-aria-extract",
  "cx-account-merge-entitlement": "cx-account-merge-entitlement",
  "cx-agent-channel-capacity-calc": "cx-agent-channel-capacity-calc",
  "cx-agent-qa-rubric-score": "cx-agent-qa-rubric-score",
  "cx-agent-reply-policy-lint": "cx-agent-reply-policy-lint",
  "cx-agent-skill-matrix-coverage": "cx-agent-skill-matrix-coverage",
  "cx-ato-security-queue-flag": "cx-ato-security-queue-flag",
  "cx-autoresponder-loop-filter": "cx-autoresponder-loop-filter",
  "cx-beta-tester-bounty-ledger": "cx-beta-tester-bounty-ledger",
  "cx-billing-bug-feature-split": "cx-billing-bug-feature-split",
  "cx-billing-escalate-3way-tie": "cx-billing-escalate-3way-tie",
  "cx-bizhours-frt-sla-calc": "cx-bizhours-frt-sla-calc",
  "cx-carrier-exception-macro": "cx-carrier-exception-macro",
  "cx-champion-departure-alert": "cx-champion-departure-alert",
  "cx-csat-30d-cooldown-dedupe": "cx-csat-30d-cooldown-dedupe"
}
REQ_FIELDS = {
  "bug-duplicate-link": [
    "overlap_cnt",
    "min_overlap",
    "same_area"
  ],
  "churn-reason-classify": [
    "price_hit",
    "bug_hit",
    "missing_feat"
  ],
  "cx-1star-review-sla-tracker": [
    "stars",
    "reply_hrs",
    "replied"
  ],
  "cx-2fa-recovery-evidence-qa": [
    "id_match",
    "bill_match",
    "device_match"
  ],
  "cx-a11y-accommodation-sla-route": [
    "a11y_flag",
    "wait_min",
    "sla_min"
  ],
  "cx-a11y-bug-repro-aria-extract": [
    "has_sr",
    "has_os",
    "has_aria",
    "steps_cnt"
  ],
  "cx-account-merge-entitlement": [
    "lic_a",
    "lic_b",
    "ord_a",
    "ord_b"
  ],
  "cx-agent-channel-capacity-calc": [
    "chat_ag",
    "chat_conc",
    "phone_ag",
    "email_ag"
  ],
  "cx-agent-qa-rubric-score": [
    "pts_got",
    "pts_max",
    "auto_fail"
  ],
  "cx-agent-reply-policy-lint": [
    "unauth_ref",
    "ban_hits",
    "pii_leak"
  ],
  "cx-agent-skill-matrix-coverage": [
    "req_ag",
    "avail_ag",
    "tier_ok"
  ],
  "cx-ato-security-queue-flag": [
    "mfa_byp",
    "hijack",
    "phish_rep"
  ],
  "cx-autoresponder-loop-filter": [
    "is_ooo",
    "is_daemon",
    "loop_cnt"
  ],
  "cx-beta-tester-bounty-ledger": [
    "sev",
    "verified",
    "dup_rep"
  ],
  "cx-billing-bug-feature-split": [
    "inv_hit",
    "err_hit",
    "wish_hit"
  ],
  "cx-billing-escalate-3way-tie": [
    "crm_cents",
    "stripe_cents",
    "meter_cents"
  ],
  "cx-bizhours-frt-sla-calc": [
    "biz_min",
    "sla_min",
    "vip_tier"
  ],
  "cx-carrier-exception-macro": [
    "exc_code",
    "attempts"
  ],
  "cx-champion-departure-alert": [
    "is_sponsor",
    "arr_cents",
    "days_renew"
  ],
  "cx-csat-30d-cooldown-dedupe": [
    "days_since",
    "opted_out"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "bug-duplicate-link": [
    "min_overlap",
    "overlap_cnt",
    "same_area"
  ],
  "churn-reason-classify": [
    "bug_hit",
    "missing_feat",
    "price_hit"
  ],
  "cx-1star-review-sla-tracker": [
    "replied",
    "reply_hrs",
    "stars"
  ],
  "cx-2fa-recovery-evidence-qa": [
    "bill_match",
    "device_match",
    "id_match"
  ],
  "cx-a11y-accommodation-sla-route": [
    "a11y_flag",
    "sla_min",
    "wait_min"
  ],
  "cx-a11y-bug-repro-aria-extract": [
    "has_aria",
    "has_os",
    "has_sr",
    "steps_cnt"
  ],
  "cx-account-merge-entitlement": [
    "lic_a",
    "lic_b",
    "ord_a",
    "ord_b"
  ],
  "cx-agent-channel-capacity-calc": [
    "chat_ag",
    "chat_conc",
    "email_ag",
    "phone_ag"
  ],
  "cx-agent-qa-rubric-score": [
    "auto_fail",
    "pts_got",
    "pts_max"
  ],
  "cx-agent-reply-policy-lint": [
    "ban_hits",
    "pii_leak",
    "unauth_ref"
  ],
  "cx-agent-skill-matrix-coverage": [
    "avail_ag",
    "req_ag",
    "tier_ok"
  ],
  "cx-ato-security-queue-flag": [
    "hijack",
    "mfa_byp",
    "phish_rep"
  ],
  "cx-autoresponder-loop-filter": [
    "is_daemon",
    "is_ooo",
    "loop_cnt"
  ],
  "cx-beta-tester-bounty-ledger": [
    "dup_rep",
    "sev",
    "verified"
  ],
  "cx-billing-bug-feature-split": [
    "err_hit",
    "inv_hit",
    "wish_hit"
  ],
  "cx-billing-escalate-3way-tie": [
    "crm_cents",
    "meter_cents",
    "stripe_cents"
  ],
  "cx-bizhours-frt-sla-calc": [
    "biz_min",
    "sla_min",
    "vip_tier"
  ],
  "cx-carrier-exception-macro": [
    "attempts",
    "exc_code"
  ],
  "cx-champion-departure-alert": [
    "arr_cents",
    "days_renew",
    "is_sponsor"
  ],
  "cx-csat-30d-cooldown-dedupe": [
    "days_since",
    "opted_out"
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

    def fn_check_bugd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["overlap_cnt"], 0, 50)
        m = u.int_in(d["min_overlap"], 1, 50)
        s = d["same_area"]
        if o is None or m is None or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        dup = (o >= m) and s
        return {
            "task_id": tid,
            "status": "valid",
            "link_dup": dup,
            "action": "link" if dup else "triage",
        }

    def fn_check_chrn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p, b, f = d["price_hit"], d["bug_hit"], d["missing_feat"]
        if not (isinstance(p, bool) and isinstance(b, bool) and isinstance(f, bool)):
            return u.inv(tid, "bad_input")
        reason = "reliability" if b else ("pricing" if p else ("feature_gap" if f else "other"))
        hits = (1 if p else 0) + (1 if b else 0) + (1 if f else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "primary_reason": reason,
            "multi_factor": hits > 1,
        }

    def fn_check_1str(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stars"], 1, 5)
        h = u.int_in(d["reply_hrs"], 0, 720)
        r = d["replied"]
        if s is None or h is None or not isinstance(r, bool):
            return u.inv(tid, "bad_input")
        one = s == 1
        return {
            "task_id": tid,
            "status": "valid",
            "is_1star": one,
            "sla_met": True if (not one or (r and h <= 24)) else False,
        }

    def fn_check_2fa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i, b, dv = d["id_match"], d["bill_match"], d["device_match"]
        if not (isinstance(i, bool) and isinstance(b, bool) and isinstance(dv, bool)):
            return u.inv(tid, "bad_input")
        n = (1 if i else 0) + (1 if b else 0) + (1 if dv else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "proof_cnt": n,
            "unlock_ok": i and (b or dv),
        }

    def fn_check_a11y(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = d["a11y_flag"]
        w = u.int_in(d["wait_min"], 0, 10000)
        s = u.int_in(d["sla_min"], 5, 1440)
        if not isinstance(f, bool) or w is None or s is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "queue": "a11y_priority" if f else "standard",
            "breached": w > s,
        }

    CHECK_FNS = {
        "bug-duplicate-link": fn_check_bugd,
        "churn-reason-classify": fn_check_chrn,
        "cx-1star-review-sla-tracker": fn_check_1str,
        "cx-2fa-recovery-evidence-qa": fn_check_2fa,
        "cx-a11y-accommodation-sla-route": fn_check_a11y,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_aria(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a, b, c = d["has_sr"], d["has_os"], d["has_aria"]
        s = u.int_in(d["steps_cnt"], 0, 50)
        if not (isinstance(a, bool) and isinstance(b, bool) and isinstance(c, bool)) or s is None:
            return u.inv(tid, "bad_input")
        m = (1 if a else 0) + (1 if b else 0) + (1 if c else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "repro_ready": (m == 3) and (s >= 2),
            "meta_cnt": m,
        }

    def fn_check_accm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["lic_a"], 0, 1000)
        b = u.int_in(d["lic_b"], 0, 1000)
        c = u.int_in(d["ord_a"], 0, 10000)
        e = u.int_in(d["ord_b"], 0, 10000)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        lic = a + b
        return {
            "task_id": tid,
            "status": "valid",
            "merged_lic": lic,
            "merged_ord": c + e,
            "has_paid": lic >= 1,
        }

    def fn_check_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["chat_ag"], 0, 500)
        b = u.int_in(d["chat_conc"], 1, 10)
        c = u.int_in(d["phone_ag"], 0, 500)
        e = u.int_in(d["email_ag"], 0, 500)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        cs = a * b
        return {
            "task_id": tid,
            "status": "valid",
            "chat_slots": cs,
            "total_slots": cs + c + 5 * e,
        }

    def fn_check_qa(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["pts_got"], 0, 1000)
        m = u.int_in(d["pts_max"], 1, 1000)
        f = d["auto_fail"]
        if g is None or m is None or g > m or not isinstance(f, bool):
            return u.inv(tid, "bad_input")
        bps = 0 if f else rhe(g * 10000, m)
        return {
            "task_id": tid,
            "status": "valid",
            "score_bps": bps,
            "qa_pass": bps >= 8500,
        }

    def fn_check_repl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = d["unauth_ref"]
        h = u.int_in(d["ban_hits"], 0, 50)
        p = d["pii_leak"]
        if not isinstance(r, bool) or h is None or not isinstance(p, bool):
            return u.inv(tid, "bad_input")
        ok = (not r) and (not p) and (h == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "blocked": not ok,
            "send_ok": ok,
        }

    CHECK_FNS = {
        "cx-a11y-bug-repro-aria-extract": fn_check_aria,
        "cx-account-merge-entitlement": fn_check_accm,
        "cx-agent-channel-capacity-calc": fn_check_cap,
        "cx-agent-qa-rubric-score": fn_check_qa,
        "cx-agent-reply-policy-lint": fn_check_repl,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_skl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_ag"], 1, 500)
        a = u.int_in(d["avail_ag"], 0, 500)
        t = d["tier_ok"]
        if r is None or a is None or not isinstance(t, bool):
            return u.inv(tid, "bad_input")
        g = r - a if r > a else 0
        return {
            "task_id": tid,
            "status": "valid",
            "gap": g,
            "covered": g == 0 and t,
        }

    def fn_check_ato(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m, h, p = d["mfa_byp"], d["hijack"], d["phish_rep"]
        if not (isinstance(m, bool) and isinstance(h, bool) and isinstance(p, bool)):
            return u.inv(tid, "bad_input")
        sv = "p0" if (m or h) else ("p1" if p else "normal")
        return {
            "task_id": tid,
            "status": "valid",
            "route_soc": sv != "normal",
            "sev": sv,
        }

    def fn_check_ooo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o, dm = d["is_ooo"], d["is_daemon"]
        l = u.int_in(d["loop_cnt"], 0, 100)
        if not isinstance(o, bool) or not isinstance(dm, bool) or l is None:
            return u.inv(tid, "bad_input")
        ok = (not o) and (not dm) and (l < 3)
        return {
            "task_id": tid,
            "status": "valid",
            "drop_msg": not ok,
            "ingest_ok": ok,
        }

    def fn_check_bty(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["sev"]
        v = d["verified"]
        dp = d["dup_rep"]
        if type(s) is not str or s not in ("crit", "high", "med", "low") or not isinstance(v, bool) or not isinstance(dp, bool):
            return u.inv(tid, "bad_input")
        amt_map = (("crit", 250000), ("high", 100000), ("med", 30000), ("low", 10000))
        base = dict(amt_map)[s]
        el = v and (not dp)
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": el,
            "payout_cents": base if el else 0,
        }

    def fn_check_spl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a, b, c = d["inv_hit"], d["err_hit"], d["wish_hit"]
        if not (isinstance(a, bool) and isinstance(b, bool) and isinstance(c, bool)):
            return u.inv(tid, "bad_input")
        dq = "billing" if a else ("bug_report" if b else ("feature_request" if c else "general"))
        cnt = (1 if a else 0) + (1 if b else 0) + (1 if c else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "dest_queue": dq,
            "needs_split": cnt > 1,
        }

    CHECK_FNS = {
        "cx-agent-skill-matrix-coverage": fn_check_skl,
        "cx-ato-security-queue-flag": fn_check_ato,
        "cx-autoresponder-loop-filter": fn_check_ooo,
        "cx-beta-tester-bounty-ledger": fn_check_bty,
        "cx-billing-bug-feature-split": fn_check_spl,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_b3w(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["crm_cents"], 0, 10**10)
        b = u.int_in(d["stripe_cents"], 0, 10**10)
        c = u.int_in(d["meter_cents"], 0, 10**10)
        if any(x is None for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        hi = a if a >= b and a >= c else (b if b >= c else c)
        lo = a if a <= b and a <= c else (b if b <= c else c)
        sp = hi - lo
        return {
            "task_id": tid,
            "status": "valid",
            "spread_cents": sp,
            "tied": sp == 0,
        }

    def fn_check_frt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["biz_min"], 0, 10000)
        s = u.int_in(d["sla_min"], 5, 2880)
        v = d["vip_tier"]
        if b is None or s is None or not isinstance(v, bool):
            return u.inv(tid, "bad_input")
        lim = (s >> 1) if v else s
        return {
            "task_id": tid,
            "status": "valid",
            "eff_sla_min": lim,
            "frt_met": b <= lim,
        }

    def fn_check_cexc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = d["exc_code"]
        a = u.int_in(d["attempts"], 0, 10)
        if c == "addr_hold":
            step = "verify_address"
        elif c == "customs":
            step = "send_invoice"
        elif c == "rts":
            step = "reship_or_refund"
        else:
            return u.inv(tid, "bad_input")
        if a is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "macro_step": step,
            "escalate": (c == "rts") or (a >= 3),
        }

    def fn_check_chp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["is_sponsor"]
        a = u.int_in(d["arr_cents"], 100, 10**10)
        r = u.int_in(d["days_renew"], 1, 730)
        if not isinstance(s, bool) or a is None or r is None:
            return u.inv(tid, "bad_input")
        hi = s and ((r <= 90) or (a >= 5000000))
        return {
            "task_id": tid,
            "status": "valid",
            "alert_csm": s,
            "high_churn_risk": hi,
        }

    def fn_check_csat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dy = u.int_in(d["days_since"], 0, 1000)
        o = d["opted_out"]
        if dy is None or not isinstance(o, bool):
            return u.inv(tid, "bad_input")
        cd = dy <= 29
        return {
            "task_id": tid,
            "status": "valid",
            "in_cooldown": cd,
            "send_survey": (not cd) and (not o),
        }

    CHECK_FNS = {
        "cx-billing-escalate-3way-tie": fn_check_b3w,
        "cx-bizhours-frt-sla-calc": fn_check_frt,
        "cx-carrier-exception-macro": fn_check_cexc,
        "cx-champion-departure-alert": fn_check_chp,
        "cx-csat-30d-cooldown-dedupe": fn_check_csat,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Incoming ticket + known-issues list to exact known-bug link JSON": "bug-duplicate-link",
  "Cancellation exit-survey text to strict churn-reason taxonomy": "churn-reason-classify",
  "1-star App Store/Trustpilot reviews + reply timestamps to 24h response SLA log": "cx-1star-review-sla-tracker",
  "Locked-out 2FA account recovery ticket JSON to identity-proof checklist gate": "cx-2fa-recovery-evidence-qa",
  "Accessibility accommodation request queue to priority assistive-tech specialist": "cx-a11y-accommodation-sla-route",
  "Assistive-tech user ticket text to screen-reader, OS, ARIA state & repro JSON": "cx-a11y-bug-repro-aria-extract",
  "Duplicate user-account merge ticket to preserved licenses, orders & history map": "cx-account-merge-entitlement",
  "Support roster channel skills + chat/email/phone concurrency limits to shift slots": "cx-agent-channel-capacity-calc",
  "Resolved ticket transcript + weighted CX QA checklist to exact rubric scorecard": "cx-agent-qa-rubric-score",
  "Outbound agent draft reply to unauthorized refund promise & forbidden-phrase QA": "cx-agent-reply-policy-lint",
  "Hourly queue language/tier arrival vs agent skill-matrix roster to gap report": "cx-agent-skill-matrix-coverage",
  "Security-tagged tickets (hijacked login, MFA bypass, phish) to Tier-1 SOC triage": "cx-ato-security-queue-flag",
  "Helpdesk mail ingestion log to OOO auto-reply, mailer-daemon & ticket-loop filter": "cx-autoresponder-loop-filter",
  "Verified customer bug-bounty / beta feedback log to reward tier & payout ledger": "cx-beta-tester-bounty-ledger",
  "General contact-us inbox export to Billing, Bug-Report & Feature-Request router": "cx-billing-bug-feature-split",
  "CRM contract vs Stripe subscription vs usage meter JSON to billing dispute diff": "cx-billing-escalate-3way-tie",
  "Ticket create/reply UTC log + regional business-hour calendar to exact FRT minutes": "cx-bizhours-frt-sla-calc",
  "Carrier exception events (address hold, customs, RTS) to action-step reply JSON": "cx-carrier-exception-macro",
  "Workspace deactivated-user logs + CRM Executive Sponsor list to churn risk alert": "cx-champion-departure-alert",
  "Daily solved ticket batch + recent survey send log to 30-day CSAT cooldown list": "cx-csat-30d-cooldown-dedupe"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
