#!/usr/bin/env python3
"""Deterministic renderer for bug-duplicate-link."""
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

    def fn_render_bugd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ov = u.int_in(d["overlap_cnt"], 0, 50)
        mo = u.int_in(d["min_overlap"], 1, 50)
        sa = d["same_area"]
        if None in (ov, mo) or type(sa) is not bool:
            return u.inv(tid, "bad_input")
        link = sa and (ov >= mo)
        return {
            "task_id": tid,
            "status": "valid",
            "link_dup": link,
            "action": "link" if link else "triage",
        }

    def fn_render_chrn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr, bg, mf = d["price_hit"], d["bug_hit"], d["missing_feat"]
        if any(type(x) is not bool for x in (pr, bg, mf)):
            return u.inv(tid, "bad_input")
        if bg:
            cat = "reliability"
        elif pr:
            cat = "pricing"
        elif mf:
            cat = "feature_gap"
        else:
            cat = "other"
        return {
            "task_id": tid,
            "status": "valid",
            "primary_reason": cat,
            "multi_factor": (int(pr) + int(bg) + int(mf)) >= 2,
        }

    def fn_render_1str(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stars"], 1, 5)
        rh = u.int_in(d["reply_hrs"], 0, 720)
        rp = d["replied"]
        if None in (st, rh) or type(rp) is not bool:
            return u.inv(tid, "bad_input")
        crit = st == 1
        sla_ok = (not crit) or (rp and rh <= 24)
        return {
            "task_id": tid,
            "status": "valid",
            "is_1star": crit,
            "sla_met": sla_ok,
        }

    def fn_render_2fa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c = d["id_match"], d["bill_match"], d["device_match"]
        if any(type(x) is not bool for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        cnt = int(a) + int(b) + int(c)
        return {
            "task_id": tid,
            "status": "valid",
            "proof_cnt": cnt,
            "unlock_ok": a and cnt >= 2,
        }

    def fn_render_a11y(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        af = d["a11y_flag"]
        wm = u.int_in(d["wait_min"], 0, 10000)
        sm = u.int_in(d["sla_min"], 5, 1440)
        if type(af) is not bool or None in (wm, sm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "queue": "a11y_priority" if af else "standard",
            "breached": wm > sm,
        }

    RENDER_FNS = {
        "bug-duplicate-link": fn_render_bugd,
        "churn-reason-classify": fn_render_chrn,
        "cx-1star-review-sla-tracker": fn_render_1str,
        "cx-2fa-recovery-evidence-qa": fn_render_2fa,
        "cx-a11y-accommodation-sla-route": fn_render_a11y,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_aria(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sr, osf, ar = d["has_sr"], d["has_os"], d["has_aria"]
        st = u.int_in(d["steps_cnt"], 0, 50)
        if any(type(x) is not bool for x in (sr, osf, ar)) or st is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "repro_ready": sr and osf and ar and (st >= 2),
            "meta_cnt": int(sr) + int(osf) + int(ar),
        }

    def fn_render_accm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        la = u.int_in(d["lic_a"], 0, 1000)
        lb = u.int_in(d["lic_b"], 0, 1000)
        oa = u.int_in(d["ord_a"], 0, 10000)
        ob = u.int_in(d["ord_b"], 0, 10000)
        if None in (la, lb, oa, ob):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "merged_lic": la + lb,
            "merged_ord": oa + ob,
            "has_paid": (la + lb) > 0,
        }

    def fn_render_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ca = u.int_in(d["chat_ag"], 0, 500)
        cc = u.int_in(d["chat_conc"], 1, 10)
        pa = u.int_in(d["phone_ag"], 0, 500)
        ea = u.int_in(d["email_ag"], 0, 500)
        if None in (ca, cc, pa, ea):
            return u.inv(tid, "bad_input")
        chat_s = ca * cc
        tot = chat_s + pa + ea * 5
        return {
            "task_id": tid,
            "status": "valid",
            "chat_slots": chat_s,
            "total_slots": tot,
        }

    def fn_render_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pts_got"], 0, 1000)
        pm = u.int_in(d["pts_max"], 1, 1000)
        af = d["auto_fail"]
        if None in (pg, pm) or pg > pm or type(af) is not bool:
            return u.inv(tid, "bad_input")
        sc = 0 if af else u.div_he(pg * 10000, pm)
        return {
            "task_id": tid,
            "status": "valid",
            "score_bps": sc,
            "qa_pass": (not af) and (sc >= 8500),
        }

    def fn_render_repl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ur = d["unauth_ref"]
        bh = u.int_in(d["ban_hits"], 0, 50)
        pl = d["pii_leak"]
        if type(ur) is not bool or bh is None or type(pl) is not bool:
            return u.inv(tid, "bad_input")
        blk = ur or pl or (bh > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "blocked": blk,
            "send_ok": not blk,
        }

    RENDER_FNS = {
        "cx-a11y-bug-repro-aria-extract": fn_render_aria,
        "cx-account-merge-entitlement": fn_render_accm,
        "cx-agent-channel-capacity-calc": fn_render_cap,
        "cx-agent-qa-rubric-score": fn_render_qa,
        "cx-agent-reply-policy-lint": fn_render_repl,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_skl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_ag"], 1, 500)
        av = u.int_in(d["avail_ag"], 0, 500)
        to = d["tier_ok"]
        if None in (rq, av) or type(to) is not bool:
            return u.inv(tid, "bad_input")
        gap = max(0, rq - av)
        return {
            "task_id": tid,
            "status": "valid",
            "gap": gap,
            "covered": (gap == 0) and to,
        }

    def fn_render_ato(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c = d["mfa_byp"], d["hijack"], d["phish_rep"]
        if any(type(x) is not bool for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        soc = a or b or c
        sev = "p0" if (a or b) else ("p1" if c else "normal")
        return {
            "task_id": tid,
            "status": "valid",
            "route_soc": soc,
            "sev": sev,
        }

    def fn_render_ooo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oo, dm = d["is_ooo"], d["is_daemon"]
        lc = u.int_in(d["loop_cnt"], 0, 100)
        if type(oo) is not bool or type(dm) is not bool or lc is None:
            return u.inv(tid, "bad_input")
        drop = oo or dm or (lc >= 3)
        return {
            "task_id": tid,
            "status": "valid",
            "drop_msg": drop,
            "ingest_ok": not drop,
        }

    def fn_render_bty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = d["sev"]
        vr = d["verified"]
        dp = d["dup_rep"]
        tiers = {"crit": 250000, "high": 100000, "med": 30000, "low": 10000}
        if not isinstance(sv, str) or sv not in tiers or type(vr) is not bool or type(dp) is not bool:
            return u.inv(tid, "bad_input")
        pay = tiers[sv] if (vr and not dp) else 0
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": vr and (not dp),
            "payout_cents": pay,
        }

    def fn_render_spl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iv, er, ws = d["inv_hit"], d["err_hit"], d["wish_hit"]
        if any(type(x) is not bool for x in (iv, er, ws)):
            return u.inv(tid, "bad_input")
        if iv:
            q = "billing"
        elif er:
            q = "bug_report"
        elif ws:
            q = "feature_request"
        else:
            q = "general"
        return {
            "task_id": tid,
            "status": "valid",
            "dest_queue": q,
            "needs_split": (int(iv) + int(er) + int(ws)) >= 2,
        }

    RENDER_FNS = {
        "cx-agent-skill-matrix-coverage": fn_render_skl,
        "cx-ato-security-queue-flag": fn_render_ato,
        "cx-autoresponder-loop-filter": fn_render_ooo,
        "cx-beta-tester-bounty-ledger": fn_render_bty,
        "cx-billing-bug-feature-split": fn_render_spl,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_b3w(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["crm_cents"], 0, 10**10)
        st = u.int_in(d["stripe_cents"], 0, 10**10)
        mt = u.int_in(d["meter_cents"], 0, 10**10)
        if None in (cr, st, mt):
            return u.inv(tid, "bad_input")
        spread = max(cr, st, mt) - min(cr, st, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "spread_cents": spread,
            "tied": spread == 0,
        }

    def fn_render_frt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bm = u.int_in(d["biz_min"], 0, 10000)
        sm = u.int_in(d["sla_min"], 5, 2880)
        vp = d["vip_tier"]
        if None in (bm, sm) or type(vp) is not bool:
            return u.inv(tid, "bad_input")
        eff_sla = sm // 2 if vp else sm
        return {
            "task_id": tid,
            "status": "valid",
            "eff_sla_min": eff_sla,
            "frt_met": bm <= eff_sla,
        }

    def fn_render_cexc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = d["exc_code"]
        at = u.int_in(d["attempts"], 0, 10)
        acts = {"addr_hold": "verify_address", "customs": "send_invoice", "rts": "reship_or_refund"}
        if not isinstance(ec, str) or ec not in acts or at is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "macro_step": acts[ec],
            "escalate": ec == "rts" or at >= 3,
        }

    def fn_render_chp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = d["is_sponsor"]
        ar = u.int_in(d["arr_cents"], 100, 10**10)
        dr = u.int_in(d["days_renew"], 1, 730)
        if type(sp) is not bool or None in (ar, dr):
            return u.inv(tid, "bad_input")
        urg = sp and (dr <= 90 or ar >= 5000000)
        return {
            "task_id": tid,
            "status": "valid",
            "alert_csm": sp,
            "high_churn_risk": urg,
        }

    def fn_render_csat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["days_since"], 0, 1000)
        oo = d["opted_out"]
        if ds is None or type(oo) is not bool:
            return u.inv(tid, "bad_input")
        cool = ds < 30
        return {
            "task_id": tid,
            "status": "valid",
            "in_cooldown": cool,
            "send_survey": (not cool) and (not oo),
        }

    RENDER_FNS = {
        "cx-billing-escalate-3way-tie": fn_render_b3w,
        "cx-bizhours-frt-sla-calc": fn_render_frt,
        "cx-carrier-exception-macro": fn_render_cexc,
        "cx-champion-departure-alert": fn_render_chp,
        "cx-csat-30d-cooldown-dedupe": fn_render_csat,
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
