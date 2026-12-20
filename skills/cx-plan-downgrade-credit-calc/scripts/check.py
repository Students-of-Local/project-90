#!/usr/bin/env python3
"""Clean-room independent verifier for cx-plan-downgrade-credit-calc."""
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
  "cx-plan-downgrade-credit-calc": "cx-plan-downgrade-credit-calc",
  "cx-predispute-outreach-fill": "cx-predispute-outreach-fill",
  "cx-price-match-policy-eval": "cx-price-match-policy-eval",
  "cx-promo-voucher-reinstate": "cx-promo-voucher-reinstate",
  "cx-ref-customer-cooldown-gate": "cx-ref-customer-cooldown-gate",
  "cx-referral-abuse-ring-cluster": "cx-referral-abuse-ring-cluster",
  "cx-refund-receipt-reply-tie": "cx-refund-receipt-reply-tie",
  "cx-release-support-spike-map": "cx-release-support-spike-map",
  "cx-repeat-caller-cost-rollup": "cx-repeat-caller-cost-rollup",
  "cx-reseller-vs-enduser-split": "cx-reseller-vs-enduser-split",
  "cx-retro-tax-exempt-refund": "cx-retro-tax-exempt-refund",
  "cx-rma-damage-deduct-calc": "cx-rma-damage-deduct-calc",
  "cx-sandbox-prod-cutover-gate": "cx-sandbox-prod-cutover-gate",
  "cx-sla-downtime-credit-calc": "cx-sla-downtime-credit-calc",
  "cx-sla-policy-precedence-lint": "cx-sla-policy-precedence-lint",
  "cx-sla-prebreach-warn-queue": "cx-sla-prebreach-warn-queue",
  "cx-slack-connect-sla-audit": "cx-slack-connect-sla-audit",
  "cx-social-review-ticket-norm": "cx-social-review-ticket-norm",
  "cx-subpoena-intake-scope-qa": "cx-subpoena-intake-scope-qa",
  "cx-success-plan-kpi-tieout": "cx-success-plan-kpi-tieout"
}
REQ_FIELDS = {
  "cx-plan-downgrade-credit-calc": [
    "old_cents",
    "new_cents",
    "days_rem",
    "cycle_days"
  ],
  "cx-predispute-outreach-fill": [
    "amt_cents",
    "hrs_open",
    "max_hrs",
    "auto_ref_cap"
  ],
  "cx-price-match-policy-eval": [
    "paid_cents",
    "comp_cents",
    "days_ago",
    "in_stock"
  ],
  "cx-promo-voucher-reinstate": [
    "ord_cents",
    "canc_cents",
    "vouch_cents"
  ],
  "cx-ref-customer-cooldown-gate": [
    "calls_qtr",
    "max_qtr",
    "nps_score"
  ],
  "cx-referral-abuse-ring-cluster": [
    "shared_dev",
    "shared_ip",
    "shared_bin"
  ],
  "cx-refund-receipt-reply-tie": [
    "gw_cents",
    "msg_cents",
    "gw_last4",
    "msg_last4"
  ],
  "cx-release-support-spike-map": [
    "pre_daily",
    "post_daily",
    "thresh_x10"
  ],
  "cx-repeat-caller-cost-rollup": [
    "calls_cnt",
    "avg_min",
    "cents_min"
  ],
  "cx-reseller-vs-enduser-split": [
    "has_partner",
    "direct_ent",
    "sev1"
  ],
  "cx-retro-tax-exempt-refund": [
    "tax_cents",
    "inv_day",
    "cert_day"
  ],
  "cx-rma-damage-deduct-calc": [
    "paid_cents",
    "miss_cnt",
    "part_cents",
    "scuff_bps"
  ],
  "cx-sandbox-prod-cutover-gate": [
    "sso_ok",
    "hook_ok",
    "bill_ok",
    "sec_ok"
  ],
  "cx-sla-downtime-credit-calc": [
    "mrc_cents",
    "up_bps"
  ],
  "cx-sla-policy-precedence-lint": [
    "rules_cnt",
    "shadowed_cnt",
    "has_fallback"
  ],
  "cx-sla-prebreach-warn-queue": [
    "used_min",
    "budget_min"
  ],
  "cx-slack-connect-sla-audit": [
    "reply_min",
    "sla_min",
    "thread_msgs"
  ],
  "cx-social-review-ticket-norm": [
    "channel",
    "stars",
    "has_handle"
  ],
  "cx-subpoena-intake-scope-qa": [
    "has_court",
    "span_days",
    "max_days",
    "signed"
  ],
  "cx-success-plan-kpi-tieout": [
    "base_val",
    "cur_val",
    "target_val"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-plan-downgrade-credit-calc": [
    "cycle_days",
    "days_rem",
    "new_cents",
    "old_cents"
  ],
  "cx-predispute-outreach-fill": [
    "amt_cents",
    "auto_ref_cap",
    "hrs_open",
    "max_hrs"
  ],
  "cx-price-match-policy-eval": [
    "comp_cents",
    "days_ago",
    "in_stock",
    "paid_cents"
  ],
  "cx-promo-voucher-reinstate": [
    "canc_cents",
    "ord_cents",
    "vouch_cents"
  ],
  "cx-ref-customer-cooldown-gate": [
    "calls_qtr",
    "max_qtr",
    "nps_score"
  ],
  "cx-referral-abuse-ring-cluster": [
    "shared_bin",
    "shared_dev",
    "shared_ip"
  ],
  "cx-refund-receipt-reply-tie": [
    "gw_cents",
    "gw_last4",
    "msg_cents",
    "msg_last4"
  ],
  "cx-release-support-spike-map": [
    "post_daily",
    "pre_daily",
    "thresh_x10"
  ],
  "cx-repeat-caller-cost-rollup": [
    "avg_min",
    "calls_cnt",
    "cents_min"
  ],
  "cx-reseller-vs-enduser-split": [
    "direct_ent",
    "has_partner",
    "sev1"
  ],
  "cx-retro-tax-exempt-refund": [
    "cert_day",
    "inv_day",
    "tax_cents"
  ],
  "cx-rma-damage-deduct-calc": [
    "miss_cnt",
    "paid_cents",
    "part_cents",
    "scuff_bps"
  ],
  "cx-sandbox-prod-cutover-gate": [
    "bill_ok",
    "hook_ok",
    "sec_ok",
    "sso_ok"
  ],
  "cx-sla-downtime-credit-calc": [
    "mrc_cents",
    "up_bps"
  ],
  "cx-sla-policy-precedence-lint": [
    "has_fallback",
    "rules_cnt",
    "shadowed_cnt"
  ],
  "cx-sla-prebreach-warn-queue": [
    "budget_min",
    "used_min"
  ],
  "cx-slack-connect-sla-audit": [
    "reply_min",
    "sla_min",
    "thread_msgs"
  ],
  "cx-social-review-ticket-norm": [
    "channel",
    "has_handle",
    "stars"
  ],
  "cx-subpoena-intake-scope-qa": [
    "has_court",
    "max_days",
    "signed",
    "span_days"
  ],
  "cx-success-plan-kpi-tieout": [
    "base_val",
    "cur_val",
    "target_val"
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

    def fn_check_dwn(tid, d, u):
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
        o = u.int_in(d["old_cents"], 100, 10**9)
        n = u.int_in(d["new_cents"], 0, 10**9)
        r = u.int_in(d["days_rem"], 0, 366)
        c = u.int_in(d["cycle_days"], 28, 366)
        if any(x is None for x in (o, n, r, c)) or n >= o or r > c:
            return u.inv(tid, "bad_input")
        df = o - n
        return {
            "task_id": tid,
            "status": "valid",
            "diff_cents": df,
            "credit_cents": rhe(df * r, c),
        }

    def fn_check_pds(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["amt_cents"], 1, 10**8)
        h = u.int_in(d["hrs_open"], 0, 720)
        m = u.int_in(d["max_hrs"], 1, 168)
        c = u.int_in(d["auto_ref_cap"], 100, 10**7)
        if any(x is None for x in (a, h, m, c)):
            return u.inv(tid, "bad_input")
        w = h <= m
        return {
            "task_id": tid,
            "status": "valid",
            "within_win": w,
            "auto_refund": w and (a <= c),
        }

    def fn_check_pm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["paid_cents"], 100, 10**8)
        c = u.int_in(d["comp_cents"], 100, 10**8)
        dy = u.int_in(d["days_ago"], 0, 365)
        s = d["in_stock"]
        if any(x is None for x in (p, c, dy)) or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        ok = s and (dy <= 14) and (p > c)
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": ok,
            "refund_cents": p - c if ok else 0,
        }

    def fn_check_vch(tid, d, u):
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
        o = u.int_in(d["ord_cents"], 100, 10**8)
        c = u.int_in(d["canc_cents"], 1, 10**8)
        v = u.int_in(d["vouch_cents"], 1, 10**8)
        if any(x is None for x in (o, c, v)) or c > o or v > o:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "reinstate_cents": rhe(v * c, o),
            "full_cancel": c == o,
        }

    def fn_check_refc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["calls_qtr"], 0, 20)
        m = u.int_in(d["max_qtr"], 1, 10)
        n = u.int_in(d["nps_score"], 0, 10)
        if any(x is None for x in (c, m, n)):
            return u.inv(tid, "bad_input")
        sl = m - c if m > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "rem_slots": sl,
            "eligible": (sl >= 1) and (n >= 9),
        }

    CHECK_FNS = {
        "cx-plan-downgrade-credit-calc": fn_check_dwn,
        "cx-predispute-outreach-fill": fn_check_pds,
        "cx-price-match-policy-eval": fn_check_pm,
        "cx-promo-voucher-reinstate": fn_check_vch,
        "cx-ref-customer-cooldown-gate": fn_check_refc,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_rng(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["shared_dev"], 0, 500)
        b = u.int_in(d["shared_ip"], 0, 500)
        c = u.int_in(d["shared_bin"], 0, 500)
        if any(x is None for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        sc = 3 * a + 2 * b + c
        return {
            "task_id": tid,
            "status": "valid",
            "ring_score": sc,
            "clawback_flag": (sc >= 6) or (a >= 2),
        }

    def fn_check_rtie(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gw_cents"], 1, 10**9)
        m = u.int_in(d["msg_cents"], 1, 10**9)
        gl = d["gw_last4"]
        ml = d["msg_last4"]
        if g is None or m is None or type(gl) is not str or type(ml) is not str:
            return u.inv(tid, "bad_input")
        if len(gl) != 4 or len(ml) != 4 or any(ch < "0" or ch > "9" for ch in gl) or any(ch < "0" or ch > "9" for ch in ml):
            return u.inv(tid, "bad_input")
        ok1 = g == m
        ok2 = gl == ml
        return {
            "task_id": tid,
            "status": "valid",
            "amt_match": ok1,
            "last4_match": ok2,
            "reply_safe": ok1 and ok2,
        }

    def fn_check_rspk(tid, d, u):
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
        a = u.int_in(d["pre_daily"], 1, 100000)
        b = u.int_in(d["post_daily"], 0, 100000)
        t = u.int_in(d["thresh_x10"], 11, 200)
        if any(x is None for x in (a, b, t)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "spike_x10": rhe(b * 10, a),
            "rollback_alert": (b * 10) >= (a * t),
        }

    def fn_check_rroi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["calls_cnt"], 1, 100000)
        a = u.int_in(d["avg_min"], 1, 240)
        r = u.int_in(d["cents_min"], 1, 10000)
        if any(x is None for x in (c, a, r)):
            return u.inv(tid, "bad_input")
        tm = c * a
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": tm,
            "cost_cents": tm * r,
        }

    def fn_check_rspl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p, e, s = d["has_partner"], d["direct_ent"], d["sev1"]
        if not (isinstance(p, bool) and isinstance(e, bool) and isinstance(s, bool)):
            return u.inv(tid, "bad_input")
        res = p and (not e) and (not s)
        return {
            "task_id": tid,
            "status": "valid",
            "owner": "reseller" if res else "direct",
            "handoff_partner": res,
        }

    CHECK_FNS = {
        "cx-referral-abuse-ring-cluster": fn_check_rng,
        "cx-refund-receipt-reply-tie": fn_check_rtie,
        "cx-release-support-spike-map": fn_check_rspk,
        "cx-repeat-caller-cost-rollup": fn_check_rroi,
        "cx-reseller-vs-enduser-split": fn_check_rspl,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_taxr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tax_cents"], 1, 10**8)
        i = u.int_in(d["inv_day"], 1, 3660)
        c = u.int_in(d["cert_day"], 1, 3660)
        if any(x is None for x in (t, i, c)):
            return u.inv(tid, "bad_input")
        ok = i >= c
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": ok,
            "refund_cents": t if ok else 0,
        }

    def fn_check_rma(tid, d, u):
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
        p = u.int_in(d["paid_cents"], 100, 10**8)
        m = u.int_in(d["miss_cnt"], 0, 20)
        c = u.int_in(d["part_cents"], 0, 10**7)
        s = u.int_in(d["scuff_bps"], 0, 5000)
        if any(x is None for x in (p, m, c, s)):
            return u.inv(tid, "bad_input")
        dd = m * c + rhe(p * s, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "deduct_cents": dd,
            "net_refund": p - dd if p > dd else 0,
        }

    def fn_check_cut(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a, b, c, e = d["sso_ok"], d["hook_ok"], d["bill_ok"], d["sec_ok"]
        if not (isinstance(a, bool) and isinstance(b, bool) and isinstance(c, bool) and isinstance(e, bool)):
            return u.inv(tid, "bad_input")
        n = int(a) + int(b) + int(c) + int(e)
        return {
            "task_id": tid,
            "status": "valid",
            "gates_passed": n,
            "cutover_go": n == 4,
        }

    def fn_check_slac(tid, d, u):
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
        m = u.int_in(d["mrc_cents"], 100, 10**10)
        u_b = u.int_in(d["up_bps"], 0, 10000)
        if m is None or u_b is None:
            return u.inv(tid, "bad_input")
        pct = 0 if u_b >= 9990 else (1000 if u_b >= 9900 else (2500 if u_b >= 9500 else 5000))
        return {
            "task_id": tid,
            "status": "valid",
            "credit_bps": pct,
            "credit_cents": rhe(m * pct, 10000),
        }

    def fn_check_slal(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rules_cnt"], 1, 500)
        s = u.int_in(d["shadowed_cnt"], 0, 500)
        f = d["has_fallback"]
        if r is None or s is None or s >= r or not isinstance(f, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "active_rules": r - s,
            "policy_valid": s == 0 and f,
        }

    CHECK_FNS = {
        "cx-retro-tax-exempt-refund": fn_check_taxr,
        "cx-rma-damage-deduct-calc": fn_check_rma,
        "cx-sandbox-prod-cutover-gate": fn_check_cut,
        "cx-sla-downtime-credit-calc": fn_check_slac,
        "cx-sla-policy-precedence-lint": fn_check_slal,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_wrn(tid, d, u):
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
        u_m = u.int_in(d["used_min"], 0, 100000)
        b_m = u.int_in(d["budget_min"], 10, 100000)
        if u_m is None or b_m is None:
            return u.inv(tid, "bad_input")
        ratio = rhe(u_m * 10000, b_m)
        st = "breached" if u_m > b_m else ("crit_90" if ratio >= 9000 else ("warn_75" if ratio >= 7500 else "ok"))
        return {
            "task_id": tid,
            "status": "valid",
            "used_bps": ratio,
            "alert_lvl": st,
        }

    def fn_check_slk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reply_min"], 0, 10000)
        s = u.int_in(d["sla_min"], 5, 2880)
        t = u.int_in(d["thread_msgs"], 1, 500)
        if any(x is None for x in (r, s, t)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sla_met": r <= s,
            "long_thread": t > 9,
        }

    def fn_check_soc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = d["channel"]
        s = u.int_in(d["stars"], 0, 5)
        h = d["has_handle"]
        if type(c) is not str or c not in ("x_dm", "ig_dm", "trustpilot", "appstore") or s is None or not isinstance(h, bool):
            return u.inv(tid, "bad_input")
        sk = "dm" if (c == "x_dm" or c == "ig_dm") else "review"
        pr = "high" if (s == 1 or s == 2) else "normal"
        return {
            "task_id": tid,
            "status": "valid",
            "source_kind": sk,
            "priority": pr,
            "replyable": h,
        }

    def fn_check_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = d["has_court"]
        sp = u.int_in(d["span_days"], 1, 3650)
        mx = u.int_in(d["max_days"], 1, 3650)
        sg = d["signed"]
        if not isinstance(c, bool) or sp is None or mx is None or not isinstance(sg, bool):
            return u.inv(tid, "bad_input")
        ok = sp <= mx
        return {
            "task_id": tid,
            "status": "valid",
            "scope_ok": ok,
            "intake_valid": c and sg and ok,
        }

    def fn_check_kpi(tid, d, u):
        def rhe(n, q):
            neg = (n < 0) ^ (q < 0)
            an, aq = abs(n), abs(q)
            a, b = divmod(an, aq)
            if 2 * b > aq or (2 * b == aq and (a & 1)):
                a += 1
            return -a if neg else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_val"], 1, 10**8)
        c = u.int_in(d["cur_val"], 0, 10**8)
        t = u.int_in(d["target_val"], 1, 10**8)
        if any(x is None for x in (b, c, t)):
            return u.inv(tid, "bad_input")
        df = c - b
        return {
            "task_id": tid,
            "status": "valid",
            "delta": df,
            "delta_bps": rhe(df * 10000, b),
            "target_met": c >= t,
        }

    CHECK_FNS = {
        "cx-sla-prebreach-warn-queue": fn_check_wrn,
        "cx-slack-connect-sla-audit": fn_check_slk,
        "cx-social-review-ticket-norm": fn_check_soc,
        "cx-subpoena-intake-scope-qa": fn_check_sub,
        "cx-success-plan-kpi-tieout": fn_check_kpi,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Annual-to-monthly or Pro-to-Starter plan switch to exact prorated credit ledger": "cx-plan-downgrade-credit-calc",
  "Payment inquiry alert JSON to pre-chargeback customer resolution message check": "cx-predispute-outreach-fill",
  "Price-match support claim + competitor offer JSON to exact eligibility & refund": "cx-price-match-policy-eval",
  "Canceled order line items + redeemed voucher JSON to prorated credit reinstate": "cx-promo-voucher-reinstate",
  "Reference-eligible customer directory + call log to 2-calls/qtr cooldown filter": "cx-ref-customer-cooldown-gate",
  "Referral reward support claims to shared device-ID/IP/card-BIN abuse ring graph": "cx-referral-abuse-ring-cluster",
  "Gateway refund object JSON to customer confirmation message with cent & last4 tie": "cx-refund-receipt-reply-tie",
  "Daily feature-tagged tickets + release deploy dates to post-launch spike ratio": "cx-release-support-spike-map",
  "Support channel cost-per-minute + ticket handle logs to repeat-contact cost ROI": "cx-repeat-caller-cost-rollup",
  "B2B2C ticket thread + partner registry to reseller-owned vs direct-support split": "cx-reseller-vs-enduser-split",
  "Paid customer invoices + validated tax-exemption effective date to tax refund": "cx-retro-tax-exempt-refund",
  "Warehouse return inspection (missing parts/scuffs) to net partial-refund cents": "cx-rma-damage-deduct-calc",
  "Enterprise implementation cutover checklist JSON to SSO, webhook & billing gate": "cx-sandbox-prod-cutover-gate",
  "Monthly uptime % telemetry + enterprise SLA tiers to exact invoice credit cents": "cx-sla-downtime-credit-calc",
  "Ordered helpdesk SLA policy rules JSON to shadowed rule & missing fallback audit": "cx-sla-policy-precedence-lint",
  "Open tickets + remaining SLA minute budgets to 75%/90% pre-breach alert queue": "cx-sla-prebreach-warn-queue",
  "Enterprise shared Slack-Connect thread export to vendor response-time SLA audit": "cx-slack-connect-sla-audit",
  "X/Instagram DM, Trustpilot & App-Store reviews to unified helpdesk ticket schema": "cx-social-review-ticket-norm",
  "Law-enforcement / subpoena request metadata to jurisdiction & date-range check": "cx-subpoena-intake-scope-qa",
  "Mutual customer success plan baseline metrics vs current telemetry to ROI delta": "cx-success-plan-kpi-tieout"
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
