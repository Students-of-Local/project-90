#!/usr/bin/env python3
"""Deterministic renderer for onet-2539-track-status-requisitions-contracts-orders."""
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
  "onet-2539-track-status-requisitions-contracts-orders": "onet-2539-track-status-requisitions-contracts-orders",
  "onet-2542-compare-suppliers-bills-bids-purchase": "onet-2542-compare-suppliers-bills-bids-purchase",
  "onet-2553-enter-customers-transactions-computers-record": "onet-2553-enter-customers-transactions-computers-record",
  "onet-2567-process-maintain-records-customer-loans": "onet-2567-process-maintain-records-customer-loans",
  "onet-2584-complete-contract-forms-prepare-change": "onet-2584-complete-contract-forms-prepare-change",
  "onet-2597-sort-classify-according-guidelines-content": "onet-2597-sort-classify-according-guidelines-content",
  "onet-2622-record-guest-comments-complaints-referring": "onet-2622-record-guest-comments-complaints-referring",
  "onet-2675-review-orders-completeness-according-reporting": "onet-2675-review-orders-completeness-according-reporting",
  "onet-2684-notify-departments-supplies-low-orders": "onet-2684-notify-departments-supplies-low-orders",
  "onet-2686-calculate-compile-order-statistics-prepare": "onet-2686-calculate-compile-order-statistics-prepare",
  "onet-2801-schedule-confirm-appointments-clients-customers": "onet-2801-schedule-confirm-appointments-clients-customers",
  "onet-4643-complete-forms-sales-orders": "onet-4643-complete-forms-sales-orders",
  "onet-4666-cash-requirements-windows-order-currency": "onet-4666-cash-requirements-windows-order-currency",
  "onet-4728-collect-record-customer-deposits-fees": "onet-4728-collect-record-customer-deposits-fees",
  "onet-752-analyze-data-answers-questions-customers": "onet-752-analyze-data-answers-questions-customers",
  "onet-8147-schedule-coordinate-transfer-delivery-security": "onet-8147-schedule-coordinate-transfer-delivery-security",
  "onet-8148-prepare-forms-receipts-withdrawal-orders": "onet-8148-prepare-forms-receipts-withdrawal-orders",
  "onet-8151-compute-total-holdings-dividends-interest": "onet-8151-compute-total-holdings-dividends-interest",
  "onet-8152-prepare-reports-summarizing-daily-transactions": "onet-8152-prepare-reports-summarizing-daily-transactions",
  "onet-9723-design-implement-evaluate-staff-training": "onet-9723-design-implement-evaluate-staff-training"
}
REQ_FIELDS = {
  "onet-2539-track-status-requisitions-contracts-orders": [
    "tot_ord",
    "closed_ord",
    "late_ord"
  ],
  "onet-2542-compare-suppliers-bills-bids-purchase": [
    "bill_cents",
    "po_cents",
    "tol_bps"
  ],
  "onet-2553-enter-customers-transactions-computers-record": [
    "qty",
    "unit_cents",
    "tax_bps"
  ],
  "onet-2567-process-maintain-records-customer-loans": [
    "prin_cents",
    "paid_cents",
    "rate_bps"
  ],
  "onet-2584-complete-contract-forms-prepare-change": [
    "kind",
    "id_verified",
    "days_notice"
  ],
  "onet-2597-sort-classify-according-guidelines-content": [
    "has_pii",
    "is_legal",
    "age_yr"
  ],
  "onet-2622-record-guest-comments-complaints-referring": [
    "sev_lvl",
    "refund_req",
    "repeat_gst"
  ],
  "onet-2675-review-orders-completeness-according-reporting": [
    "req_flds",
    "filled_flds",
    "sig_ok"
  ],
  "onet-2684-notify-departments-supplies-low-orders": [
    "on_hand",
    "order_qty",
    "min_par"
  ],
  "onet-2686-calculate-compile-order-statistics-prepare": [
    "orders_cnt",
    "rev_cents",
    "ret_cnt"
  ],
  "onet-2801-schedule-confirm-appointments-clients-customers": [
    "slots_tot",
    "booked",
    "confirmed"
  ],
  "onet-4643-complete-forms-sales-orders": [
    "items_cnt",
    "sub_cents",
    "disc_bps"
  ],
  "onet-4666-cash-requirements-windows-order-currency": [
    "windows",
    "per_win_cents",
    "vault_cents"
  ],
  "onet-4728-collect-record-customer-deposits-fees": [
    "dep_cents",
    "fee_cents",
    "paid_cents"
  ],
  "onet-752-analyze-data-answers-questions-customers": [
    "queries_cnt",
    "resolved_cnt",
    "avg_min"
  ],
  "onet-8147-schedule-coordinate-transfer-delivery-security": [
    "certs_cnt",
    "deliv_cnt",
    "t_plus_days"
  ],
  "onet-8148-prepare-forms-receipts-withdrawal-orders": [
    "bal_cents",
    "wdr_cents",
    "sig_match"
  ],
  "onet-8151-compute-total-holdings-dividends-interest": [
    "shares",
    "price_cents",
    "div_cents",
    "fee_cents"
  ],
  "onet-8152-prepare-reports-summarizing-daily-transactions": [
    "buys_cents",
    "sells_cents",
    "earn_cents"
  ],
  "onet-9723-design-implement-evaluate-staff-training": [
    "staff_cnt",
    "trained",
    "avg_score"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2539-track-status-requisitions-contracts-orders": [
    "closed_ord",
    "late_ord",
    "tot_ord"
  ],
  "onet-2542-compare-suppliers-bills-bids-purchase": [
    "bill_cents",
    "po_cents",
    "tol_bps"
  ],
  "onet-2553-enter-customers-transactions-computers-record": [
    "qty",
    "tax_bps",
    "unit_cents"
  ],
  "onet-2567-process-maintain-records-customer-loans": [
    "paid_cents",
    "prin_cents",
    "rate_bps"
  ],
  "onet-2584-complete-contract-forms-prepare-change": [
    "days_notice",
    "id_verified",
    "kind"
  ],
  "onet-2597-sort-classify-according-guidelines-content": [
    "age_yr",
    "has_pii",
    "is_legal"
  ],
  "onet-2622-record-guest-comments-complaints-referring": [
    "refund_req",
    "repeat_gst",
    "sev_lvl"
  ],
  "onet-2675-review-orders-completeness-according-reporting": [
    "filled_flds",
    "req_flds",
    "sig_ok"
  ],
  "onet-2684-notify-departments-supplies-low-orders": [
    "min_par",
    "on_hand",
    "order_qty"
  ],
  "onet-2686-calculate-compile-order-statistics-prepare": [
    "orders_cnt",
    "ret_cnt",
    "rev_cents"
  ],
  "onet-2801-schedule-confirm-appointments-clients-customers": [
    "booked",
    "confirmed",
    "slots_tot"
  ],
  "onet-4643-complete-forms-sales-orders": [
    "disc_bps",
    "items_cnt",
    "sub_cents"
  ],
  "onet-4666-cash-requirements-windows-order-currency": [
    "per_win_cents",
    "vault_cents",
    "windows"
  ],
  "onet-4728-collect-record-customer-deposits-fees": [
    "dep_cents",
    "fee_cents",
    "paid_cents"
  ],
  "onet-752-analyze-data-answers-questions-customers": [
    "avg_min",
    "queries_cnt",
    "resolved_cnt"
  ],
  "onet-8147-schedule-coordinate-transfer-delivery-security": [
    "certs_cnt",
    "deliv_cnt",
    "t_plus_days"
  ],
  "onet-8148-prepare-forms-receipts-withdrawal-orders": [
    "bal_cents",
    "sig_match",
    "wdr_cents"
  ],
  "onet-8151-compute-total-holdings-dividends-interest": [
    "div_cents",
    "fee_cents",
    "price_cents",
    "shares"
  ],
  "onet-8152-prepare-reports-summarizing-daily-transactions": [
    "buys_cents",
    "earn_cents",
    "sells_cents"
  ],
  "onet-9723-design-implement-evaluate-staff-training": [
    "avg_score",
    "staff_cnt",
    "trained"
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

    def fn_render_rtrk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        to = u.int_in(d["tot_ord"], 1, 100000)
        co = u.int_in(d["closed_ord"], 0, 100000)
        lo = u.int_in(d["late_ord"], 0, 100000)
        if None in (to, co, lo) or co > to or lo > to - co:
            return u.inv(tid, "bad_input")
        open_c = to - co
        return {
            "task_id": tid,
            "status": "valid",
            "open_ord": open_c,
            "close_bps": u.div_he(co * 10000, to),
            "on_track": lo == 0,
        }

    def fn_render_bcp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bill_cents"], 1, 10**10)
        po = u.int_in(d["po_cents"], 1, 10**10)
        tb = u.int_in(d["tol_bps"], 0, 2000)
        if None in (bl, po, tb):
            return u.inv(tid, "bad_input")
        diff = bl - po
        abs_bps = u.div_he(abs(diff) * 10000, po)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_cents": diff,
            "var_bps": abs_bps,
            "match_ok": abs_bps <= tb,
        }

    def fn_render_pos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qy = u.int_in(d["qty"], 1, 10000)
        uc = u.int_in(d["unit_cents"], 1, 10**7)
        tb = u.int_in(d["tax_bps"], 0, 2500)
        if None in (qy, uc, tb):
            return u.inv(tid, "bad_input")
        sub = qy * uc
        tax = u.div_he(sub * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_cents": sub,
            "tax_cents": tax,
            "total_cents": sub + tax,
        }

    def fn_render_lnr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prin_cents"], 100, 10**10)
        pd = u.int_in(d["paid_cents"], 0, 10**10)
        rb = u.int_in(d["rate_bps"], 0, 5000)
        if None in (pr, pd, rb) or pd > pr:
            return u.inv(tid, "bad_input")
        rem = pr - pd
        mo_int = u.div_he(rem * rb, 120000)
        return {
            "task_id": tid,
            "status": "valid",
            "bal_cents": rem,
            "mo_int_cents": mo_int,
            "paid_off": rem == 0,
        }

    def fn_render_svc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kd = d["kind"]
        iv = d["id_verified"]
        dn = u.int_in(d["days_notice"], 0, 365)
        if not isinstance(kd, str) or kd not in ("addr_chg", "discontinue", "new_acct") or type(iv) is not bool or dn is None:
            return u.inv(tid, "bad_input")
        req_d = 30 if kd == "discontinue" else 0
        return {
            "task_id": tid,
            "status": "valid",
            "notice_ok": dn >= req_d,
            "process_ok": iv and (dn >= req_d),
        }

    RENDER_FNS = {
        "onet-2539-track-status-requisitions-contracts-orders": fn_render_rtrk,
        "onet-2542-compare-suppliers-bills-bids-purchase": fn_render_bcp,
        "onet-2553-enter-customers-transactions-computers-record": fn_render_pos,
        "onet-2567-process-maintain-records-customer-loans": fn_render_lnr,
        "onet-2584-complete-contract-forms-prepare-change": fn_render_svc,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_clsi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hp, il = d["has_pii"], d["is_legal"]
        ay = u.int_in(d["age_yr"], 0, 100)
        if type(hp) is not bool or type(il) is not bool or ay is None:
            return u.inv(tid, "bad_input")
        cls = "restricted" if (hp or il) else "internal"
        return {
            "task_id": tid,
            "status": "valid",
            "class_tier": cls,
            "archive_due": (not il) and (ay >= 7),
        }

    def fn_render_gst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = u.int_in(d["sev_lvl"], 1, 5)
        rr = d["refund_req"]
        rg = d["repeat_gst"]
        if sv is None or type(rr) is not bool or type(rg) is not bool:
            return u.inv(tid, "bad_input")
        esc = (sv >= 4) or rr or rg
        return {
            "task_id": tid,
            "status": "valid",
            "refer_mgr": esc,
            "sla_hrs": 4 if esc else 24,
        }

    def fn_render_ordr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rf = u.int_in(d["req_flds"], 1, 100)
        ff = u.int_in(d["filled_flds"], 0, 100)
        sg = d["sig_ok"]
        if None in (rf, ff) or ff > rf or type(sg) is not bool:
            return u.inv(tid, "bad_input")
        comp = (ff == rf) and sg
        return {
            "task_id": tid,
            "status": "valid",
            "missing_cnt": rf - ff,
            "complete": comp,
            "route": "fulfill" if comp else "return_sender",
        }

    def fn_render_supl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oh = u.int_in(d["on_hand"], 0, 100000)
        oq = u.int_in(d["order_qty"], 0, 100000)
        mp = u.int_in(d["min_par"], 1, 100000)
        if None in (oh, oq, mp):
            return u.inv(tid, "bad_input")
        post = oh - oq
        return {
            "task_id": tid,
            "status": "valid",
            "post_stock": post,
            "notify_dept": post < mp,
        }

    def fn_render_ostt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["orders_cnt"], 1, 1000000)
        rv = u.int_in(d["rev_cents"], 0, 10**11)
        rc = u.int_in(d["ret_cnt"], 0, 1000000)
        if None in (oc, rv, rc) or rc > oc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "aov_cents": u.div_he(rv, oc),
            "ret_bps": u.div_he(rc * 10000, oc),
        }

    RENDER_FNS = {
        "onet-2597-sort-classify-according-guidelines-content": fn_render_clsi,
        "onet-2622-record-guest-comments-complaints-referring": fn_render_gst,
        "onet-2675-review-orders-completeness-according-reporting": fn_render_ordr,
        "onet-2684-notify-departments-supplies-low-orders": fn_render_supl,
        "onet-2686-calculate-compile-order-statistics-prepare": fn_render_ostt,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["slots_tot"], 1, 500)
        bk = u.int_in(d["booked"], 0, 500)
        cf = u.int_in(d["confirmed"], 0, 500)
        if None in (st, bk, cf) or bk > st or cf > bk:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_slots": st - bk,
            "unconfirmed": bk - cf,
            "all_confirmed": cf == bk,
        }

    def fn_render_sls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["items_cnt"], 1, 10000)
        sb = u.int_in(d["sub_cents"], 1, 10**10)
        db = u.int_in(d["disc_bps"], 0, 5000)
        if None in (ic, sb, db):
            return u.inv(tid, "bad_input")
        disc = u.div_he(sb * db, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": disc,
            "net_cents": sb - disc,
        }

    def fn_render_csh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wn = u.int_in(d["windows"], 1, 200)
        pw = u.int_in(d["per_win_cents"], 10000, 10**8)
        vl = u.int_in(d["vault_cents"], 0, 10**10)
        if None in (wn, pw, vl):
            return u.inv(tid, "bad_input")
        req_c = wn * pw
        ord_c = max(0, req_c - vl)
        return {
            "task_id": tid,
            "status": "valid",
            "req_cents": req_c,
            "order_cents": ord_c,
            "needs_order": ord_c > 0,
        }

    def fn_render_dep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dp = u.int_in(d["dep_cents"], 0, 10**9)
        fe = u.int_in(d["fee_cents"], 0, 10**8)
        pd = u.int_in(d["paid_cents"], 0, 10**9)
        if None in (dp, fe, pd):
            return u.inv(tid, "bad_input")
        due = dp + fe
        return {
            "task_id": tid,
            "status": "valid",
            "due_cents": due,
            "change_cents": max(0, pd - due),
            "issue_receipt": pd >= due,
        }

    def fn_render_pub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qc = u.int_in(d["queries_cnt"], 1, 100000)
        rc = u.int_in(d["resolved_cnt"], 0, 100000)
        am = u.int_in(d["avg_min"], 1, 1440)
        if None in (qc, rc, am) or rc > qc:
            return u.inv(tid, "bad_input")
        bps = u.div_he(rc * 10000, qc)
        return {
            "task_id": tid,
            "status": "valid",
            "res_bps": bps,
            "open_cnt": qc - rc,
            "sla_ok": (bps >= 9000) and (am <= 30),
        }

    RENDER_FNS = {
        "onet-2801-schedule-confirm-appointments-clients-customers": fn_render_apt,
        "onet-4643-complete-forms-sales-orders": fn_render_sls,
        "onet-4666-cash-requirements-windows-order-currency": fn_render_csh,
        "onet-4728-collect-record-customer-deposits-fees": fn_render_dep,
        "onet-752-analyze-data-answers-questions-customers": fn_render_pub,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_strf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["certs_cnt"], 1, 10000)
        dc = u.int_in(d["deliv_cnt"], 0, 10000)
        tp = u.int_in(d["t_plus_days"], 0, 30)
        if None in (cc, dc, tp) or dc > cc:
            return u.inv(tid, "bad_input")
        pend = cc - dc
        return {
            "task_id": tid,
            "status": "valid",
            "pending_certs": pend,
            "t1_settled": (pend == 0) and (tp <= 1),
        }

    def fn_render_wdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bal_cents"], 0, 10**11)
        wd = u.int_in(d["wdr_cents"], 1, 10**11)
        sm = d["sig_match"]
        if None in (bl, wd) or type(sm) is not bool:
            return u.inv(tid, "bad_input")
        ok = sm and (wd <= bl)
        return {
            "task_id": tid,
            "status": "valid",
            "approved": ok,
            "post_bal": (bl - wd) if ok else bl,
        }

    def fn_render_div(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shares"], 1, 1000000)
        pr = u.int_in(d["price_cents"], 1, 10**8)
        dv = u.int_in(d["div_cents"], 0, 10**9)
        fe = u.int_in(d["fee_cents"], 0, 10**8)
        if None in (sh, pr, dv, fe):
            return u.inv(tid, "bad_input")
        mkt = sh * pr
        net_inc = dv - fe
        return {
            "task_id": tid,
            "status": "valid",
            "mkt_cents": mkt,
            "net_inc_cents": net_inc,
        }

    def fn_render_dtx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        by = u.int_in(d["buys_cents"], 0, 10**11)
        sl = u.int_in(d["sells_cents"], 0, 10**11)
        er = u.int_in(d["earn_cents"], -10**10, 10**10)
        if None in (by, sl, er):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "turnover_cents": by + sl,
            "net_flow_cents": sl - by + er,
        }

    def fn_render_strn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["staff_cnt"], 1, 10000)
        tr = u.int_in(d["trained"], 0, 10000)
        av = u.int_in(d["avg_score"], 0, 100)
        if None in (sc, tr, av) or tr > sc:
            return u.inv(tid, "bad_input")
        cov = u.div_he(tr * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cov,
            "prog_pass": (cov >= 9000) and (av >= 80),
        }

    RENDER_FNS = {
        "onet-8147-schedule-coordinate-transfer-delivery-security": fn_render_strf,
        "onet-8148-prepare-forms-receipts-withdrawal-orders": fn_render_wdr,
        "onet-8151-compute-total-holdings-dividends-interest": fn_render_div,
        "onet-8152-prepare-reports-summarizing-daily-transactions": fn_render_dtx,
        "onet-9723-design-implement-evaluate-staff-training": fn_render_strn,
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
