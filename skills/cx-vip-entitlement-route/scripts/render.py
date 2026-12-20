#!/usr/bin/env python3
"""Deterministic renderer for cx-vip-entitlement-route."""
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
  "cx-vip-entitlement-route": "cx-vip-entitlement-route",
  "cx-vuln-report-intake-triage": "cx-vuln-report-intake-triage",
  "first-response-template-qa": "first-response-template-qa",
  "kb-freshness-audit": "kb-freshness-audit",
  "macro-var-fill-check": "macro-var-fill-check",
  "onboarding-ticket-route": "onboarding-ticket-route",
  "onet-11307-review-customer-accounts-whether-payments": "onet-11307-review-customer-accounts-whether-payments",
  "onet-11363-review-documents-production-schedules-orders": "onet-11363-review-documents-production-schedules-orders",
  "onet-11370-distribute-production-schedules-orders-department": "onet-11370-distribute-production-schedules-orders-department",
  "onet-11371-compile-production-rates-progress-inventories": "onet-11371-compile-production-rates-progress-inventories",
  "onet-11377-compile-prepare-documentation-production-sequence": "onet-11377-compile-prepare-documentation-production-sequence",
  "onet-13288-read-job-orders-type-done": "onet-13288-read-job-orders-type-done",
  "onet-20438-schedule-tests-patients-lab-rays": "onet-20438-schedule-tests-patients-lab-rays",
  "onet-21078-prepare-proofread-process-legal-documents": "onet-21078-prepare-proofread-process-legal-documents",
  "onet-23275-prepare-issue-orders-court-probation": "onet-23275-prepare-issue-orders-court-probation",
  "onet-23278-record-case-dispositions-court-orders": "onet-23278-record-case-dispositions-court-orders",
  "onet-2474-record-about-financial-status-customers": "onet-2474-record-about-financial-status-customers",
  "onet-2480-perform-various-administrative-functions-assigned": "onet-2480-perform-various-administrative-functions-assigned",
  "onet-2531-prepare-purchase-orders-send-copies": "onet-2531-prepare-purchase-orders-send-copies",
  "onet-2536-review-requisition-orders-verify-accuracy": "onet-2536-review-requisition-orders-verify-accuracy"
}
REQ_FIELDS = {
  "cx-vip-entitlement-route": [
    "arr_cents",
    "vip_min",
    "tam_avail"
  ],
  "cx-vuln-report-intake-triage": [
    "cvss_x10",
    "has_asset",
    "ack_hrs"
  ],
  "first-response-template-qa": [
    "greet_ok",
    "next_step",
    "tone_hits"
  ],
  "kb-freshness-audit": [
    "art_cnt",
    "stale_cnt",
    "broken_cmd"
  ],
  "macro-var-fill-check": [
    "vars_tot",
    "vars_filled",
    "raw_braces"
  ],
  "onboarding-ticket-route": [
    "seats",
    "sso_req",
    "mig_req"
  ],
  "onet-11307-review-customer-accounts-whether-payments": [
    "due_cents",
    "paid_cents",
    "days_past"
  ],
  "onet-11363-review-documents-production-schedules-orders": [
    "orders_cnt",
    "staff_cnt",
    "cap_per_staff"
  ],
  "onet-11370-distribute-production-schedules-orders-department": [
    "depts_req",
    "depts_sent",
    "acked"
  ],
  "onet-11371-compile-production-rates-progress-inventories": [
    "units_made",
    "hours_run",
    "mat_start",
    "mat_used"
  ],
  "onet-11377-compile-prepare-documentation-production-sequence": [
    "steps_cnt",
    "docs_done",
    "trans_ok"
  ],
  "onet-13288-read-job-orders-type-done": [
    "qty",
    "mat_per_u",
    "stock_avail"
  ],
  "onet-20438-schedule-tests-patients-lab-rays": [
    "has_order",
    "fasting_ok",
    "slot_min"
  ],
  "onet-21078-prepare-proofread-process-legal-documents": [
    "pages",
    "typos",
    "citations_ok"
  ],
  "onet-23275-prepare-issue-orders-court-probation": [
    "judge_sign",
    "sealed",
    "days_due"
  ],
  "onet-23278-record-case-dispositions-court-orders": [
    "fee_cents",
    "paid_cents",
    "plan_months"
  ],
  "onet-2474-record-about-financial-status-customers": [
    "owed_cents",
    "coll_cents",
    "dunning_step"
  ],
  "onet-2480-perform-various-administrative-functions-assigned": [
    "accts_cnt",
    "tasks_done",
    "tasks_tot"
  ],
  "onet-2531-prepare-purchase-orders-send-copies": [
    "po_cnt",
    "sent_sup",
    "sent_dept"
  ],
  "onet-2536-review-requisition-orders-verify-accuracy": [
    "lines_cnt",
    "acc_ok",
    "spec_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-vip-entitlement-route": [
    "arr_cents",
    "tam_avail",
    "vip_min"
  ],
  "cx-vuln-report-intake-triage": [
    "ack_hrs",
    "cvss_x10",
    "has_asset"
  ],
  "first-response-template-qa": [
    "greet_ok",
    "next_step",
    "tone_hits"
  ],
  "kb-freshness-audit": [
    "art_cnt",
    "broken_cmd",
    "stale_cnt"
  ],
  "macro-var-fill-check": [
    "raw_braces",
    "vars_filled",
    "vars_tot"
  ],
  "onboarding-ticket-route": [
    "mig_req",
    "seats",
    "sso_req"
  ],
  "onet-11307-review-customer-accounts-whether-payments": [
    "days_past",
    "due_cents",
    "paid_cents"
  ],
  "onet-11363-review-documents-production-schedules-orders": [
    "cap_per_staff",
    "orders_cnt",
    "staff_cnt"
  ],
  "onet-11370-distribute-production-schedules-orders-department": [
    "acked",
    "depts_req",
    "depts_sent"
  ],
  "onet-11371-compile-production-rates-progress-inventories": [
    "hours_run",
    "mat_start",
    "mat_used",
    "units_made"
  ],
  "onet-11377-compile-prepare-documentation-production-sequence": [
    "docs_done",
    "steps_cnt",
    "trans_ok"
  ],
  "onet-13288-read-job-orders-type-done": [
    "mat_per_u",
    "qty",
    "stock_avail"
  ],
  "onet-20438-schedule-tests-patients-lab-rays": [
    "fasting_ok",
    "has_order",
    "slot_min"
  ],
  "onet-21078-prepare-proofread-process-legal-documents": [
    "citations_ok",
    "pages",
    "typos"
  ],
  "onet-23275-prepare-issue-orders-court-probation": [
    "days_due",
    "judge_sign",
    "sealed"
  ],
  "onet-23278-record-case-dispositions-court-orders": [
    "fee_cents",
    "paid_cents",
    "plan_months"
  ],
  "onet-2474-record-about-financial-status-customers": [
    "coll_cents",
    "dunning_step",
    "owed_cents"
  ],
  "onet-2480-perform-various-administrative-functions-assigned": [
    "accts_cnt",
    "tasks_done",
    "tasks_tot"
  ],
  "onet-2531-prepare-purchase-orders-send-copies": [
    "po_cnt",
    "sent_dept",
    "sent_sup"
  ],
  "onet-2536-review-requisition-orders-verify-accuracy": [
    "acc_ok",
    "lines_cnt",
    "spec_ok"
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

    def fn_render_vip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["arr_cents"], 0, 10**11)
        vm = u.int_in(d["vip_min"], 100, 10**11)
        ta = d["tam_avail"]
        if None in (ar, vm) or type(ta) is not bool:
            return u.inv(tid, "bad_input")
        vip = ar >= vm
        return {
            "task_id": tid,
            "status": "valid",
            "is_vip": vip,
            "route": "tam_fast" if (vip and ta) else ("vip_queue" if vip else "standard"),
        }

    def fn_render_vln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cv = u.int_in(d["cvss_x10"], 0, 100)
        ha = d["has_asset"]
        ah = u.int_in(d["ack_hrs"], 0, 720)
        if cv is None or type(ha) is not bool or ah is None:
            return u.inv(tid, "bad_input")
        sev = "crit" if cv >= 90 else ("high" if cv >= 70 else ("med" if cv >= 40 else "low"))
        return {
            "task_id": tid,
            "status": "valid",
            "sev": sev,
            "ack_sla_ok": ah <= 24,
            "intake_ok": ha and (ah <= 24),
        }

    def fn_render_frq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gr, ns = d["greet_ok"], d["next_step"]
        th = u.int_in(d["tone_hits"], 0, 20)
        if type(gr) is not bool or type(ns) is not bool or th is None:
            return u.inv(tid, "bad_input")
        score = (40 if gr else 0) + (40 if ns else 0) + max(0, 20 - th * 10)
        return {
            "task_id": tid,
            "status": "valid",
            "qa_score": score,
            "send_ready": gr and ns and (th == 0),
        }

    def fn_render_kbf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["art_cnt"], 1, 10000)
        sc = u.int_in(d["stale_cnt"], 0, 10000)
        bc = u.int_in(d["broken_cmd"], 0, 10000)
        if None in (ac, sc, bc) or sc > ac:
            return u.inv(tid, "bad_input")
        fresh_bps = u.div_he((ac - sc) * 10000, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "fresh_bps": fresh_bps,
            "kb_healthy": (fresh_bps >= 9000) and (bc == 0),
        }

    def fn_render_mac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vt = u.int_in(d["vars_tot"], 0, 100)
        vf = u.int_in(d["vars_filled"], 0, 100)
        rb = u.int_in(d["raw_braces"], 0, 100)
        if None in (vt, vf, rb) or vf > vt:
            return u.inv(tid, "bad_input")
        unfilled = vt - vf
        return {
            "task_id": tid,
            "status": "valid",
            "unfilled": unfilled,
            "zero_placeholder": (unfilled == 0) and (rb == 0),
        }

    RENDER_FNS = {
        "cx-vip-entitlement-route": fn_render_vip,
        "cx-vuln-report-intake-triage": fn_render_vln,
        "first-response-template-qa": fn_render_frq,
        "kb-freshness-audit": fn_render_kbf,
        "macro-var-fill-check": fn_render_mac,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_onbr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["seats"], 1, 50000)
        ss = d["sso_req"]
        mg = d["mig_req"]
        if st is None or type(ss) is not bool or type(mg) is not bool:
            return u.inv(tid, "bad_input")
        if st >= 100 or (ss and mg):
            q = "enterprise_impl"
        elif st >= 20 or ss or mg:
            q = "guided_impl"
        else:
            q = "self_serve"
        return {
            "task_id": tid,
            "status": "valid",
            "impl_queue": q,
            "milestones": 3 + (1 if ss else 0) + (1 if mg else 0),
        }

    def fn_render_payc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        du = u.int_in(d["due_cents"], 1, 10**10)
        pd = u.int_in(d["paid_cents"], 0, 10**10)
        dp = u.int_in(d["days_past"], 0, 3650)
        if None in (du, pd, dp):
            return u.inv(tid, "bad_input")
        bal = max(0, du - pd)
        return {
            "task_id": tid,
            "status": "valid",
            "bal_cents": bal,
            "paid_full": bal == 0,
            "delinquent": (bal > 0) and (dp >= 30),
        }

    def fn_render_psch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["orders_cnt"], 1, 100000)
        sc = u.int_in(d["staff_cnt"], 1, 5000)
        cp = u.int_in(d["cap_per_staff"], 1, 500)
        if None in (oc, sc, cp):
            return u.inv(tid, "bad_input")
        cap = sc * cp
        return {
            "task_id": tid,
            "status": "valid",
            "shift_cap": cap,
            "backlog": max(0, oc - cap),
            "staffed_ok": cap >= oc,
        }

    def fn_render_odst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["depts_req"], 1, 100)
        ds = u.int_in(d["depts_sent"], 0, 100)
        ak = u.int_in(d["acked"], 0, 100)
        if None in (dr, ds, ak) or ds > dr or ak > ds:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unsent": dr - ds,
            "unacked": dr - ak,
            "dist_complete": ak == dr,
        }

    def fn_render_pcmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        um = u.int_in(d["units_made"], 0, 10**7)
        hr = u.int_in(d["hours_run"], 1, 10000)
        ms = u.int_in(d["mat_start"], 1, 10**7)
        mu = u.int_in(d["mat_used"], 0, 10**7)
        if None in (um, hr, ms, mu) or mu > ms:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "uph": u.div_he(um, hr),
            "mat_rem": ms - mu,
        }

    RENDER_FNS = {
        "onboarding-ticket-route": fn_render_onbr,
        "onet-11307-review-customer-accounts-whether-payments": fn_render_payc,
        "onet-11363-review-documents-production-schedules-orders": fn_render_psch,
        "onet-11370-distribute-production-schedules-orders-department": fn_render_odst,
        "onet-11371-compile-production-rates-progress-inventories": fn_render_pcmp,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_seqd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["steps_cnt"], 1, 500)
        dd = u.int_in(d["docs_done"], 0, 500)
        to = d["trans_ok"]
        if None in (sc, dd) or dd > sc or type(to) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_docs": sc - dd,
            "seq_ready": (dd == sc) and to,
        }

    def fn_render_jobo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qy = u.int_in(d["qty"], 1, 100000)
        mp = u.int_in(d["mat_per_u"], 1, 10000)
        sa = u.int_in(d["stock_avail"], 0, 10**9)
        if None in (qy, mp, sa):
            return u.inv(tid, "bad_input")
        need_m = qy * mp
        return {
            "task_id": tid,
            "status": "valid",
            "mat_needed": need_m,
            "shortage": max(0, need_m - sa),
            "can_start": sa >= need_m,
        }

    def fn_render_patt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ho = d["has_order"]
        fo = d["fasting_ok"]
        sm = u.int_in(d["slot_min"], 10, 240)
        if type(ho) is not bool or type(fo) is not bool or sm is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "bookable": ho and fo,
            "slot_min": sm,
        }

    def fn_render_legd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 2000)
        ty = u.int_in(d["typos"], 0, 1000)
        co = d["citations_ok"]
        if None in (pg, ty) or type(co) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "proof_clean": ty == 0,
            "file_ready": (ty == 0) and co,
        }

    def fn_render_crto(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        js = d["judge_sign"]
        sl = d["sealed"]
        dd = u.int_in(d["days_due"], 0, 365)
        if type(js) is not bool or type(sl) is not bool or dd is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "issuable": js and sl,
            "urgent": dd <= 3,
        }

    RENDER_FNS = {
        "onet-11377-compile-prepare-documentation-production-sequence": fn_render_seqd,
        "onet-13288-read-job-orders-type-done": fn_render_jobo,
        "onet-20438-schedule-tests-patients-lab-rays": fn_render_patt,
        "onet-21078-prepare-proofread-process-legal-documents": fn_render_legd,
        "onet-23275-prepare-issue-orders-court-probation": fn_render_crto,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_cfee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fee_cents"], 100, 10**8)
        pc = u.int_in(d["paid_cents"], 0, 10**8)
        pm = u.int_in(d["plan_months"], 1, 60)
        if None in (fc, pc, pm) or pc > fc:
            return u.inv(tid, "bad_input")
        bal = fc - pc
        mo = u.div_he(bal, pm) if bal > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "bal_cents": bal,
            "monthly_cents": mo,
            "settled": bal == 0,
        }

    def fn_render_colr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ow = u.int_in(d["owed_cents"], 1, 10**10)
        cl = u.int_in(d["coll_cents"], 0, 10**10)
        ds = u.int_in(d["dunning_step"], 0, 5)
        if None in (ow, cl, ds) or cl > ow:
            return u.inv(tid, "bad_input")
        rec_bps = u.div_he(cl * 10000, ow)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cents": ow - cl,
            "rec_bps": rec_bps,
            "escalate_agency": (ow - cl > 0) and (ds >= 4),
        }

    def fn_render_adma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["accts_cnt"], 1, 1000)
        td = u.int_in(d["tasks_done"], 0, 10000)
        tt = u.int_in(d["tasks_tot"], 1, 10000)
        if None in (ac, td, tt) or td > tt:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_tasks": tt - td,
            "done_bps": u.div_he(td * 10000, tt),
            "all_clear": td == tt,
        }

    def fn_render_pos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        po = u.int_in(d["po_cnt"], 1, 5000)
        ss = u.int_in(d["sent_sup"], 0, 5000)
        sd = u.int_in(d["sent_dept"], 0, 5000)
        if None in (po, ss, sd) or ss > po or sd > po:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sup_rem": po - ss,
            "dept_rem": po - sd,
            "copies_done": (ss == po) and (sd == po),
        }

    def fn_render_reqv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["lines_cnt"], 1, 1000)
        ao = d["acc_ok"]
        so = d["spec_ok"]
        if lc is None or type(ao) is not bool or type(so) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "verified": ao and so,
            "lines_cnt": lc,
        }

    RENDER_FNS = {
        "onet-23278-record-case-dispositions-court-orders": fn_render_cfee,
        "onet-2474-record-about-financial-status-customers": fn_render_colr,
        "onet-2480-perform-various-administrative-functions-assigned": fn_render_adma,
        "onet-2531-prepare-purchase-orders-send-copies": fn_render_pos,
        "onet-2536-review-requisition-orders-verify-accuracy": fn_render_reqv,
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
