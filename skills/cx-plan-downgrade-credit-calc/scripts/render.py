#!/usr/bin/env python3
"""Deterministic renderer for cx-plan-downgrade-credit-calc."""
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

    def fn_render_dwn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["old_cents"], 100, 10**9)
        nc = u.int_in(d["new_cents"], 0, 10**9)
        dr = u.int_in(d["days_rem"], 0, 366)
        cd = u.int_in(d["cycle_days"], 28, 366)
        if None in (oc, nc, dr, cd) or nc >= oc or dr > cd:
            return u.inv(tid, "bad_input")
        diff = oc - nc
        cred = u.div_he(diff * dr, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_cents": diff,
            "credit_cents": cred,
        }

    def fn_render_pds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        am = u.int_in(d["amt_cents"], 1, 10**8)
        ho = u.int_in(d["hrs_open"], 0, 720)
        mh = u.int_in(d["max_hrs"], 1, 168)
        rc = u.int_in(d["auto_ref_cap"], 100, 10**7)
        if None in (am, ho, mh, rc):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "within_win": ho <= mh,
            "auto_refund": (am <= rc) and (ho <= mh),
        }

    def fn_render_pm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pd = u.int_in(d["paid_cents"], 100, 10**8)
        cp = u.int_in(d["comp_cents"], 100, 10**8)
        da = u.int_in(d["days_ago"], 0, 365)
        st = d["in_stock"]
        if None in (pd, cp, da) or type(st) is not bool:
            return u.inv(tid, "bad_input")
        elig = st and (da <= 14) and (cp < pd)
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": elig,
            "refund_cents": (pd - cp) if elig else 0,
        }

    def fn_render_vch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["ord_cents"], 100, 10**8)
        cc = u.int_in(d["canc_cents"], 1, 10**8)
        vc = u.int_in(d["vouch_cents"], 1, 10**8)
        if None in (oc, cc, vc) or cc > oc or vc > oc:
            return u.inv(tid, "bad_input")
        rein = u.div_he(vc * cc, oc)
        return {
            "task_id": tid,
            "status": "valid",
            "reinstate_cents": rein,
            "full_cancel": cc == oc,
        }

    def fn_render_refc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cq = u.int_in(d["calls_qtr"], 0, 20)
        mq = u.int_in(d["max_qtr"], 1, 10)
        np = u.int_in(d["nps_score"], 0, 10)
        if None in (cq, mq, np):
            return u.inv(tid, "bad_input")
        elig = (cq < mq) and (np >= 9)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_slots": max(0, mq - cq),
            "eligible": elig,
        }

    RENDER_FNS = {
        "cx-plan-downgrade-credit-calc": fn_render_dwn,
        "cx-predispute-outreach-fill": fn_render_pds,
        "cx-price-match-policy-eval": fn_render_pm,
        "cx-promo-voucher-reinstate": fn_render_vch,
        "cx-ref-customer-cooldown-gate": fn_render_refc,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_rng(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sd = u.int_in(d["shared_dev"], 0, 500)
        si = u.int_in(d["shared_ip"], 0, 500)
        sb = u.int_in(d["shared_bin"], 0, 500)
        if None in (sd, si, sb):
            return u.inv(tid, "bad_input")
        score = sd * 3 + si * 2 + sb
        return {
            "task_id": tid,
            "status": "valid",
            "ring_score": score,
            "clawback_flag": score >= 6 or sd >= 2,
        }

    def fn_render_rtie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gc = u.int_in(d["gw_cents"], 1, 10**9)
        mc = u.int_in(d["msg_cents"], 1, 10**9)
        gl = d["gw_last4"]
        ml = d["msg_last4"]
        if None in (gc, mc) or not isinstance(gl, str) or not isinstance(ml, str):
            return u.inv(tid, "bad_input")
        if len(gl) != 4 or len(ml) != 4 or any(not ("0" <= ch <= "9") for ch in gl + ml):
            return u.inv(tid, "bad_input")
        a_ok = gc == mc
        l_ok = gl == ml
        return {
            "task_id": tid,
            "status": "valid",
            "amt_match": a_ok,
            "last4_match": l_ok,
            "reply_safe": a_ok and l_ok,
        }

    def fn_render_rspk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["pre_daily"], 1, 100000)
        po = u.int_in(d["post_daily"], 0, 100000)
        th = u.int_in(d["thresh_x10"], 11, 200)
        if None in (pr, po, th):
            return u.inv(tid, "bad_input")
        ratio = u.div_he(po * 10, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "spike_x10": ratio,
            "rollback_alert": po * 10 >= pr * th,
        }

    def fn_render_rroi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["calls_cnt"], 1, 100000)
        am = u.int_in(d["avg_min"], 1, 240)
        cm = u.int_in(d["cents_min"], 1, 10000)
        if None in (cc, am, cm):
            return u.inv(tid, "bad_input")
        mins = cc * am
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": mins,
            "cost_cents": mins * cm,
        }

    def fn_render_rspl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hp, de, s1 = d["has_partner"], d["direct_ent"], d["sev1"]
        if any(type(x) is not bool for x in (hp, de, s1)):
            return u.inv(tid, "bad_input")
        owner = "direct" if (de or s1 or not hp) else "reseller"
        return {
            "task_id": tid,
            "status": "valid",
            "owner": owner,
            "handoff_partner": owner == "reseller",
        }

    RENDER_FNS = {
        "cx-referral-abuse-ring-cluster": fn_render_rng,
        "cx-refund-receipt-reply-tie": fn_render_rtie,
        "cx-release-support-spike-map": fn_render_rspk,
        "cx-repeat-caller-cost-rollup": fn_render_rroi,
        "cx-reseller-vs-enduser-split": fn_render_rspl,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_taxr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tax_cents"], 1, 10**8)
        iv = u.int_in(d["inv_day"], 1, 3660)
        cd = u.int_in(d["cert_day"], 1, 3660)
        if None in (tc, iv, cd):
            return u.inv(tid, "bad_input")
        elig = iv >= cd
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": elig,
            "refund_cents": tc if elig else 0,
        }

    def fn_render_rma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pd = u.int_in(d["paid_cents"], 100, 10**8)
        mc = u.int_in(d["miss_cnt"], 0, 20)
        pc = u.int_in(d["part_cents"], 0, 10**7)
        sb = u.int_in(d["scuff_bps"], 0, 5000)
        if None in (pd, mc, pc, sb):
            return u.inv(tid, "bad_input")
        ded = mc * pc + u.div_he(pd * sb, 10000)
        net = max(0, pd - ded)
        return {
            "task_id": tid,
            "status": "valid",
            "deduct_cents": ded,
            "net_refund": net,
        }

    def fn_render_cut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vals = (d["sso_ok"], d["hook_ok"], d["bill_ok"], d["sec_ok"])
        if any(type(v) is not bool for v in vals):
            return u.inv(tid, "bad_input")
        passed = sum(1 for v in vals if v)
        return {
            "task_id": tid,
            "status": "valid",
            "gates_passed": passed,
            "cutover_go": passed == 4,
        }

    def fn_render_slac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mr = u.int_in(d["mrc_cents"], 100, 10**10)
        up = u.int_in(d["up_bps"], 0, 10000)
        if None in (mr, up):
            return u.inv(tid, "bad_input")
        if up >= 9990:
            cbps = 0
        elif up >= 9900:
            cbps = 1000
        elif up >= 9500:
            cbps = 2500
        else:
            cbps = 5000
        return {
            "task_id": tid,
            "status": "valid",
            "credit_bps": cbps,
            "credit_cents": u.div_he(mr * cbps, 10000),
        }

    def fn_render_slal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rules_cnt"], 1, 500)
        sc = u.int_in(d["shadowed_cnt"], 0, 500)
        fb = d["has_fallback"]
        if None in (rc, sc) or sc >= rc or type(fb) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "active_rules": rc - sc,
            "policy_valid": (sc == 0) and fb,
        }

    RENDER_FNS = {
        "cx-retro-tax-exempt-refund": fn_render_taxr,
        "cx-rma-damage-deduct-calc": fn_render_rma,
        "cx-sandbox-prod-cutover-gate": fn_render_cut,
        "cx-sla-downtime-credit-calc": fn_render_slac,
        "cx-sla-policy-precedence-lint": fn_render_slal,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_wrn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        um = u.int_in(d["used_min"], 0, 100000)
        bm = u.int_in(d["budget_min"], 10, 100000)
        if None in (um, bm):
            return u.inv(tid, "bad_input")
        bps = u.div_he(um * 10000, bm)
        if um > bm:
            lvl = "breached"
        elif bps >= 9000:
            lvl = "crit_90"
        elif bps >= 7500:
            lvl = "warn_75"
        else:
            lvl = "ok"
        return {
            "task_id": tid,
            "status": "valid",
            "used_bps": bps,
            "alert_lvl": lvl,
        }

    def fn_render_slk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["reply_min"], 0, 10000)
        sm = u.int_in(d["sla_min"], 5, 2880)
        tm = u.int_in(d["thread_msgs"], 1, 500)
        if None in (rm, sm, tm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sla_met": rm <= sm,
            "long_thread": tm >= 10,
        }

    def fn_render_soc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = d["channel"]
        st = u.int_in(d["stars"], 0, 5)
        hh = d["has_handle"]
        if not isinstance(ch, str) or ch not in ("x_dm", "ig_dm", "trustpilot", "appstore") or st is None or type(hh) is not bool:
            return u.inv(tid, "bad_input")
        prio = "high" if st in (1, 2) else "normal"
        return {
            "task_id": tid,
            "status": "valid",
            "source_kind": "dm" if ch in ("x_dm", "ig_dm") else "review",
            "priority": prio,
            "replyable": hh,
        }

    def fn_render_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hc = d["has_court"]
        sd = u.int_in(d["span_days"], 1, 3650)
        md = u.int_in(d["max_days"], 1, 3650)
        sg = d["signed"]
        if type(hc) is not bool or None in (sd, md) or type(sg) is not bool:
            return u.inv(tid, "bad_input")
        sc_ok = sd <= md
        return {
            "task_id": tid,
            "status": "valid",
            "scope_ok": sc_ok,
            "intake_valid": hc and sg and sc_ok,
        }

    def fn_render_kpi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bv = u.int_in(d["base_val"], 1, 10**8)
        cv = u.int_in(d["cur_val"], 0, 10**8)
        tv = u.int_in(d["target_val"], 1, 10**8)
        if None in (bv, cv, tv):
            return u.inv(tid, "bad_input")
        delta = cv - bv
        delta_bps = u.div_he(delta * 10000, bv)
        return {
            "task_id": tid,
            "status": "valid",
            "delta": delta,
            "delta_bps": delta_bps,
            "target_met": cv >= tv,
        }

    RENDER_FNS = {
        "cx-sla-prebreach-warn-queue": fn_render_wrn,
        "cx-slack-connect-sla-audit": fn_render_slk,
        "cx-social-review-ticket-norm": fn_render_soc,
        "cx-subpoena-intake-scope-qa": fn_render_sub,
        "cx-success-plan-kpi-tieout": fn_render_kpi,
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
