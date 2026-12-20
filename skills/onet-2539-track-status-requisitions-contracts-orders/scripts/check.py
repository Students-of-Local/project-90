#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2539-track-status-requisitions-contracts-orders."""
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

    def fn_check_rtrk(tid, d, u):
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
        t = u.int_in(d["tot_ord"], 1, 100000)
        c = u.int_in(d["closed_ord"], 0, 100000)
        l = u.int_in(d["late_ord"], 0, 100000)
        if any(x is None for x in (t, c, l)) or c > t or l > (t - c):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_ord": t - c,
            "close_bps": rhe(c * 10000, t),
            "on_track": l == 0,
        }

    def fn_check_bcp(tid, d, u):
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
        b = u.int_in(d["bill_cents"], 1, 10**10)
        p = u.int_in(d["po_cents"], 1, 10**10)
        t = u.int_in(d["tol_bps"], 0, 2000)
        if any(x is None for x in (b, p, t)):
            return u.inv(tid, "bad_input")
        df = b - p
        mag = -df if df < 0 else df
        vb = rhe(mag * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_cents": df,
            "var_bps": vb,
            "match_ok": vb <= t,
        }

    def fn_check_pos(tid, d, u):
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
        q = u.int_in(d["qty"], 1, 10000)
        p = u.int_in(d["unit_cents"], 1, 10**7)
        t = u.int_in(d["tax_bps"], 0, 2500)
        if any(x is None for x in (q, p, t)):
            return u.inv(tid, "bad_input")
        sb = q * p
        tx = rhe(sb * t, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_cents": sb,
            "tax_cents": tx,
            "total_cents": sb + tx,
        }

    def fn_check_lnr(tid, d, u):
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
        p = u.int_in(d["prin_cents"], 100, 10**10)
        pd = u.int_in(d["paid_cents"], 0, 10**10)
        r = u.int_in(d["rate_bps"], 0, 5000)
        if any(x is None for x in (p, pd, r)) or pd > p:
            return u.inv(tid, "bad_input")
        bl = p - pd
        return {
            "task_id": tid,
            "status": "valid",
            "bal_cents": bl,
            "mo_int_cents": rhe(bl * r, 120000),
            "paid_off": bl == 0,
        }

    def fn_check_svc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = d["kind"]
        v = d["id_verified"]
        n = u.int_in(d["days_notice"], 0, 365)
        if type(k) is not str or k not in ("addr_chg", "discontinue", "new_acct") or not isinstance(v, bool) or n is None:
            return u.inv(tid, "bad_input")
        ok_n = (n >= 30) if k == "discontinue" else True
        return {
            "task_id": tid,
            "status": "valid",
            "notice_ok": ok_n,
            "process_ok": v and ok_n,
        }

    CHECK_FNS = {
        "onet-2539-track-status-requisitions-contracts-orders": fn_check_rtrk,
        "onet-2542-compare-suppliers-bills-bids-purchase": fn_check_bcp,
        "onet-2553-enter-customers-transactions-computers-record": fn_check_pos,
        "onet-2567-process-maintain-records-customer-loans": fn_check_lnr,
        "onet-2584-complete-contract-forms-prepare-change": fn_check_svc,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_clsi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p, l = d["has_pii"], d["is_legal"]
        a = u.int_in(d["age_yr"], 0, 100)
        if not isinstance(p, bool) or not isinstance(l, bool) or a is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "class_tier": "restricted" if (p or l) else "internal",
            "archive_due": (a >= 7) and (not l),
        }

    def fn_check_gst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sev_lvl"], 1, 5)
        r, g = d["refund_req"], d["repeat_gst"]
        if s is None or not isinstance(r, bool) or not isinstance(g, bool):
            return u.inv(tid, "bad_input")
        mg = (s > 3) or r or g
        return {
            "task_id": tid,
            "status": "valid",
            "refer_mgr": mg,
            "sla_hrs": 4 if mg else 24,
        }

    def fn_check_ordr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_flds"], 1, 100)
        f = u.int_in(d["filled_flds"], 0, 100)
        s = d["sig_ok"]
        if r is None or f is None or f > r or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        rem = r - f
        ok = (rem == 0) and s
        return {
            "task_id": tid,
            "status": "valid",
            "missing_cnt": rem,
            "complete": ok,
            "route": "fulfill" if ok else "return_sender",
        }

    def fn_check_supl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["on_hand"], 0, 100000)
        q = u.int_in(d["order_qty"], 0, 100000)
        p = u.int_in(d["min_par"], 1, 100000)
        if any(x is None for x in (h, q, p)):
            return u.inv(tid, "bad_input")
        rem = h - q
        return {
            "task_id": tid,
            "status": "valid",
            "post_stock": rem,
            "notify_dept": rem < p,
        }

    def fn_check_ostt(tid, d, u):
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
        o = u.int_in(d["orders_cnt"], 1, 1000000)
        rv = u.int_in(d["rev_cents"], 0, 10**11)
        rt = u.int_in(d["ret_cnt"], 0, 1000000)
        if any(x is None for x in (o, rv, rt)) or rt > o:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "aov_cents": rhe(rv, o),
            "ret_bps": rhe(rt * 10000, o),
        }

    CHECK_FNS = {
        "onet-2597-sort-classify-according-guidelines-content": fn_check_clsi,
        "onet-2622-record-guest-comments-complaints-referring": fn_check_gst,
        "onet-2675-review-orders-completeness-according-reporting": fn_check_ordr,
        "onet-2684-notify-departments-supplies-low-orders": fn_check_supl,
        "onet-2686-calculate-compile-order-statistics-prepare": fn_check_ostt,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_apt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slots_tot"], 1, 500)
        b = u.int_in(d["booked"], 0, 500)
        c = u.int_in(d["confirmed"], 0, 500)
        if any(x is None for x in (s, b, c)) or b > s or c > b:
            return u.inv(tid, "bad_input")
        unc = b - c
        return {
            "task_id": tid,
            "status": "valid",
            "open_slots": s - b,
            "unconfirmed": unc,
            "all_confirmed": unc == 0,
        }

    def fn_check_sls(tid, d, u):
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
        i = u.int_in(d["items_cnt"], 1, 10000)
        s = u.int_in(d["sub_cents"], 1, 10**10)
        b = u.int_in(d["disc_bps"], 0, 5000)
        if any(x is None for x in (i, s, b)):
            return u.inv(tid, "bad_input")
        ds = rhe(s * b, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": ds,
            "net_cents": s - ds,
        }

    def fn_check_csh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["windows"], 1, 200)
        p = u.int_in(d["per_win_cents"], 10000, 10**8)
        v = u.int_in(d["vault_cents"], 0, 10**10)
        if any(x is None for x in (w, p, v)):
            return u.inv(tid, "bad_input")
        rq = w * p
        od = rq - v if rq > v else 0
        return {
            "task_id": tid,
            "status": "valid",
            "req_cents": rq,
            "order_cents": od,
            "needs_order": od >= 1,
        }

    def fn_check_dep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["dep_cents"], 0, 10**9)
        b = u.int_in(d["fee_cents"], 0, 10**8)
        p = u.int_in(d["paid_cents"], 0, 10**9)
        if any(x is None for x in (a, b, p)):
            return u.inv(tid, "bad_input")
        tot = a + b
        return {
            "task_id": tid,
            "status": "valid",
            "due_cents": tot,
            "change_cents": p - tot if p > tot else 0,
            "issue_receipt": p >= tot,
        }

    def fn_check_pub(tid, d, u):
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
        q = u.int_in(d["queries_cnt"], 1, 100000)
        r = u.int_in(d["resolved_cnt"], 0, 100000)
        m = u.int_in(d["avg_min"], 1, 1440)
        if any(x is None for x in (q, r, m)) or r > q:
            return u.inv(tid, "bad_input")
        rb = rhe(r * 10000, q)
        return {
            "task_id": tid,
            "status": "valid",
            "res_bps": rb,
            "open_cnt": q - r,
            "sla_ok": rb >= 9000 and m <= 30,
        }

    CHECK_FNS = {
        "onet-2801-schedule-confirm-appointments-clients-customers": fn_check_apt,
        "onet-4643-complete-forms-sales-orders": fn_check_sls,
        "onet-4666-cash-requirements-windows-order-currency": fn_check_csh,
        "onet-4728-collect-record-customer-deposits-fees": fn_check_dep,
        "onet-752-analyze-data-answers-questions-customers": fn_check_pub,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_strf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["certs_cnt"], 1, 10000)
        dl = u.int_in(d["deliv_cnt"], 0, 10000)
        t = u.int_in(d["t_plus_days"], 0, 30)
        if any(x is None for x in (c, dl, t)) or dl > c:
            return u.inv(tid, "bad_input")
        rem = c - dl
        return {
            "task_id": tid,
            "status": "valid",
            "pending_certs": rem,
            "t1_settled": rem == 0 and t <= 1,
        }

    def fn_check_wdr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bal_cents"], 0, 10**11)
        w = u.int_in(d["wdr_cents"], 1, 10**11)
        s = d["sig_match"]
        if b is None or w is None or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        go = s and (b >= w)
        return {
            "task_id": tid,
            "status": "valid",
            "approved": go,
            "post_bal": b - w if go else b,
        }

    def fn_check_div(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["shares"], 1, 1000000)
        p = u.int_in(d["price_cents"], 1, 10**8)
        dv = u.int_in(d["div_cents"], 0, 10**9)
        f = u.int_in(d["fee_cents"], 0, 10**8)
        if any(x is None for x in (s, p, dv, f)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "mkt_cents": s * p,
            "net_inc_cents": dv - f,
        }

    def fn_check_dtx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["buys_cents"], 0, 10**11)
        s = u.int_in(d["sells_cents"], 0, 10**11)
        e = u.int_in(d["earn_cents"], -10**10, 10**10)
        if any(x is None for x in (b, s, e)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "turnover_cents": b + s,
            "net_flow_cents": (s - b) + e,
        }

    def fn_check_strn(tid, d, u):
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
        s = u.int_in(d["staff_cnt"], 1, 10000)
        t = u.int_in(d["trained"], 0, 10000)
        a = u.int_in(d["avg_score"], 0, 100)
        if any(x is None for x in (s, t, a)) or t > s:
            return u.inv(tid, "bad_input")
        cb = rhe(t * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cb,
            "prog_pass": cb >= 9000 and a >= 80,
        }

    CHECK_FNS = {
        "onet-8147-schedule-coordinate-transfer-delivery-security": fn_check_strf,
        "onet-8148-prepare-forms-receipts-withdrawal-orders": fn_check_wdr,
        "onet-8151-compute-total-holdings-dividends-interest": fn_check_div,
        "onet-8152-prepare-reports-summarizing-daily-transactions": fn_check_dtx,
        "onet-9723-design-implement-evaluate-staff-training": fn_check_strn,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Track the status of requisitions, contracts, and orders": "onet-2539-track-status-requisitions-contracts-orders",
  "Compare suppliers' bills with bids and purchase orders to verify accuracy": "onet-2542-compare-suppliers-bills-bids-purchase",
  "Enter customers' transactions into computers to record transactions and issue computer-generated receipts": "onet-2553-enter-customers-transactions-computers-record",
  "Process and maintain records of customer loans": "onet-2567-process-maintain-records-customer-loans",
  "Complete contract forms, prepare change of address records, or issue service discontinuance orders, using computers": "onet-2584-complete-contract-forms-prepare-change",
  "Sort or classify information according to guidelines": "onet-2597-sort-classify-according-guidelines-content",
  "Record guest comments or complaints, referring customers to managers as necessary": "onet-2622-record-guest-comments-complaints-referring",
  "Review orders for completeness according to reporting procedures and forward incomplete orders": "onet-2675-review-orders-completeness-according-reporting",
  "Notify departments when supplies of specific items are low, or when orders would deplete available supplies": "onet-2684-notify-departments-supplies-low-orders",
  "Calculate and compile order-related statistics, and prepare reports for management": "onet-2686-calculate-compile-order-statistics-prepare",
  "Schedule and confirm appointments for clients, customers, or supervisors": "onet-2801-schedule-confirm-appointments-clients-customers",
  "Complete forms for sales orders": "onet-4643-complete-forms-sales-orders",
  "Determine cash requirements for windows and order all necessary currency, coins, or chips": "onet-4666-cash-requirements-windows-order-currency",
  "Collect and record customer deposits and fees and issue receipts, using computers": "onet-4728-collect-record-customer-deposits-fees",
  "Analyze data to determine answers to questions from customers or members of the public": "onet-752-analyze-data-answers-questions-customers",
  "Schedule and coordinate transfer and delivery of security certificates between companies, departments": "onet-8147-schedule-coordinate-transfer-delivery-security",
  "Prepare forms, such as receipts, withdrawal orders, transmittal papers, or transfer confirmations": "onet-8148-prepare-forms-receipts-withdrawal-orders",
  "Compute total holdings, dividends, interest, transfer taxes, brokerage fees": "onet-8151-compute-total-holdings-dividends-interest",
  "Prepare reports summarizing daily transactions and earnings for individual customer accounts": "onet-8152-prepare-reports-summarizing-daily-transactions",
  "Design, implement, or evaluate staff training and development programs, customer service initiatives": "onet-9723-design-implement-evaluate-staff-training"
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
