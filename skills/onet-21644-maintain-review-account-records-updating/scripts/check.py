#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21644-maintain-review-account-records-updating."""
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
  "onet-21644-maintain-review-account-records-updating": "onet-21644-maintain-review-account-records-updating",
  "onet-21646-review-accounts-write-offs-collection": "onet-21646-review-accounts-write-offs-collection",
  "onet-21647-review-billing-accuracy": "onet-21647-review-billing-accuracy",
  "onet-23237-post-stop-payment-notices-prevent": "onet-23237-post-stop-payment-notices-prevent",
  "onet-23238-verify-accuracy-billing-data-revise": "onet-23238-verify-accuracy-billing-data-revise",
  "onet-23240-prepare-itemized-statements-bills-invoices": "onet-23240-prepare-itemized-statements-bills-invoices",
  "onet-23241-perform-bookkeeping-posting-data-keeping": "onet-23241-perform-bookkeeping-posting-data-keeping",
  "onet-23245-review-documents-purchase-orders-sales": "onet-23245-review-documents-purchase-orders-sales",
  "onet-23247-route-statements-mailing-over-counter": "onet-23247-route-statements-mailing-over-counter",
  "onet-23251-compare-previously-prepared-bank-statements": "onet-23251-compare-previously-prepared-bank-statements",
  "onet-23256-track-accumulated-hours-dollar-amounts": "onet-23256-track-accumulated-hours-dollar-amounts",
  "onet-23257-update-manuals-rates-rules-regulations": "onet-23257-update-manuals-rates-rules-regulations",
  "onet-23258-compute-credit-terms-discounts-shipment": "onet-23258-compute-credit-terms-discounts-shipment",
  "onet-23260-review-compiled-data-operating-costs": "onet-23260-review-compiled-data-operating-costs",
  "onet-23263-compile-reports-cost-factors-labor": "onet-23263-compile-reports-cost-factors-labor",
  "onet-23264-create-billing-documents-shipping-labels": "onet-23264-create-billing-documents-shipping-labels",
  "onet-23280-perform-record-checks-past-current": "onet-23280-perform-record-checks-past-current",
  "onet-23298-compile-analyze-credit-gathered-investigation": "onet-23298-compile-analyze-credit-gathered-investigation",
  "onet-23301-evaluate-customers-computerized-credit-records": "onet-23301-evaluate-customers-computerized-credit-records",
  "onet-23307-prepare-credit-cards-charge-account": "onet-23307-prepare-credit-cards-charge-account"
}
REQ_FIELDS = {
  "onet-21644-maintain-review-account-records-updating": [
    "days_past",
    "bal_cents",
    "hold_days"
  ],
  "onet-21646-review-accounts-write-offs-collection": [
    "bal_cents",
    "days_past",
    "rec_bps"
  ],
  "onet-21647-review-billing-accuracy": [
    "billed",
    "calc_amt",
    "tol_cents"
  ],
  "onet-23237-post-stop-payment-notices-prevent": [
    "chk_cents",
    "fee_cents",
    "cleared"
  ],
  "onet-23238-verify-accuracy-billing-data-revise": [
    "qty",
    "unit_cents",
    "billed_cents"
  ],
  "onet-23240-prepare-itemized-statements-bills-invoices": [
    "lines",
    "prev_bal",
    "payments"
  ],
  "onet-23241-perform-bookkeeping-posting-data-keeping": [
    "debits",
    "credits"
  ],
  "onet-23245-review-documents-purchase-orders-sales": [
    "po_qty",
    "ship_qty",
    "unit_cents"
  ],
  "onet-23247-route-statements-mailing-over-counter": [
    "pages",
    "oz_page_x10",
    "oz_cap_x10"
  ],
  "onet-23251-compare-previously-prepared-bank-statements": [
    "stmt_end",
    "chk_paid",
    "chk_issued",
    "book_end"
  ],
  "onet-23256-track-accumulated-hours-dollar-amounts": [
    "hrs_x10",
    "rate_cents",
    "exp_cents",
    "cap_cents"
  ],
  "onet-23257-update-manuals-rates-rules-regulations": [
    "old_rate",
    "chg_bps"
  ],
  "onet-23258-compute-credit-terms-discounts-shipment": [
    "goods",
    "disc_bps",
    "ship_cents"
  ],
  "onet-23260-review-compiled-data-operating-costs": [
    "op_cost",
    "units",
    "markup_bps"
  ],
  "onet-23263-compile-reports-cost-factors-labor": [
    "labor",
    "prod",
    "storage",
    "equip"
  ],
  "onet-23264-create-billing-documents-shipping-labels": [
    "orig_cents",
    "ret_qty",
    "unit_cents",
    "restock_bps"
  ],
  "onet-23280-perform-record-checks-past-current": [
    "years_act",
    "violations",
    "open_cases"
  ],
  "onet-23298-compile-analyze-credit-gathered-investigation": [
    "on_time",
    "total_pmt",
    "util_bps"
  ],
  "onet-23301-evaluate-customers-computerized-credit-records": [
    "score",
    "income",
    "debt",
    "req_limit"
  ],
  "onet-23307-prepare-credit-cards-charge-account": [
    "cards",
    "fee_cents",
    "limit_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21644-maintain-review-account-records-updating": [
    "bal_cents",
    "days_past",
    "hold_days"
  ],
  "onet-21646-review-accounts-write-offs-collection": [
    "bal_cents",
    "days_past",
    "rec_bps"
  ],
  "onet-21647-review-billing-accuracy": [
    "billed",
    "calc_amt",
    "tol_cents"
  ],
  "onet-23237-post-stop-payment-notices-prevent": [
    "chk_cents",
    "cleared",
    "fee_cents"
  ],
  "onet-23238-verify-accuracy-billing-data-revise": [
    "billed_cents",
    "qty",
    "unit_cents"
  ],
  "onet-23240-prepare-itemized-statements-bills-invoices": [
    "lines",
    "payments",
    "prev_bal"
  ],
  "onet-23241-perform-bookkeeping-posting-data-keeping": [
    "credits",
    "debits"
  ],
  "onet-23245-review-documents-purchase-orders-sales": [
    "po_qty",
    "ship_qty",
    "unit_cents"
  ],
  "onet-23247-route-statements-mailing-over-counter": [
    "oz_cap_x10",
    "oz_page_x10",
    "pages"
  ],
  "onet-23251-compare-previously-prepared-bank-statements": [
    "book_end",
    "chk_issued",
    "chk_paid",
    "stmt_end"
  ],
  "onet-23256-track-accumulated-hours-dollar-amounts": [
    "cap_cents",
    "exp_cents",
    "hrs_x10",
    "rate_cents"
  ],
  "onet-23257-update-manuals-rates-rules-regulations": [
    "chg_bps",
    "old_rate"
  ],
  "onet-23258-compute-credit-terms-discounts-shipment": [
    "disc_bps",
    "goods",
    "ship_cents"
  ],
  "onet-23260-review-compiled-data-operating-costs": [
    "markup_bps",
    "op_cost",
    "units"
  ],
  "onet-23263-compile-reports-cost-factors-labor": [
    "equip",
    "labor",
    "prod",
    "storage"
  ],
  "onet-23264-create-billing-documents-shipping-labels": [
    "orig_cents",
    "restock_bps",
    "ret_qty",
    "unit_cents"
  ],
  "onet-23280-perform-record-checks-past-current": [
    "open_cases",
    "violations",
    "years_act"
  ],
  "onet-23298-compile-analyze-credit-gathered-investigation": [
    "on_time",
    "total_pmt",
    "util_bps"
  ],
  "onet-23301-evaluate-customers-computerized-credit-records": [
    "debt",
    "income",
    "req_limit",
    "score"
  ],
  "onet-23307-prepare-credit-cards-charge-account": [
    "cards",
    "fee_cents",
    "limit_cents"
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

    def fn_check_acat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        days = u.int_in(d["days_past"], 0, 3650)
        amt = u.int_in(d["bal_cents"], 0, 10**12)
        lim = u.int_in(d["hold_days"], 1, 365)
        if any(x is None for x in (days, amt, lim)):
            return u.inv(tid, "bad_input")
        if amt > 0 and days >= lim:
            st = "on_hold"
        elif amt > 0 and days > 0:
            st = "past_due"
        else:
            st = "current"
        return {
            "task_id": tid,
            "status": "valid",
            "acct_tier": st,
            "lock_acct": st == "on_hold",
        }

    def fn_check_wcol(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bal_cents"], 0, 10**12)
        age = u.int_in(d["days_past"], 0, 3650)
        r = u.int_in(d["rec_bps"], 0, 10000)
        if any(v is None for v in (b, age, r)):
            return u.inv(tid, "bad_input")
        wo = (age >= 180) and (b > 0)
        rec = rhe(b * r, 10000) if wo else b
        return {
            "task_id": tid,
            "status": "valid",
            "writeoff": wo,
            "est_rec": rec,
            "net_loss": b - rec,
        }

    def fn_check_bacc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["billed"], 0, 10**12)
        y = u.int_in(d["calc_amt"], 0, 10**12)
        t = u.int_in(d["tol_cents"], 0, 10**8)
        if any(v is None for v in (x, y, t)):
            return u.inv(tid, "bad_input")
        err = x - y
        mag = -err if err < 0 else err
        return {
            "task_id": tid,
            "status": "valid",
            "diff_cents": err,
            "abs_diff": mag,
            "accurate": mag <= t,
        }

    def fn_check_spay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        amt = u.int_in(d["chk_cents"], 1, 10**11)
        fee = u.int_in(d["fee_cents"], 0, 10**7)
        done = d["cleared"]
        if amt is None or fee is None or type(done) is not bool:
            return u.inv(tid, "bad_input")
        if done:
            ok = False
            net = -fee
        else:
            ok = True
            net = amt - fee
        return {
            "task_id": tid,
            "status": "valid",
            "stopped": ok,
            "saved_cents": net,
        }

    def fn_check_brev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["qty"], 0, 10**6)
        p = u.int_in(d["unit_cents"], 1, 10**7)
        b = u.int_in(d["billed_cents"], 0, 10**12)
        if any(x is None for x in (q, p, b)):
            return u.inv(tid, "bad_input")
        true_amt = q * p
        delta = true_amt - b
        return {
            "task_id": tid,
            "status": "valid",
            "expected": true_amt,
            "adj_cents": delta,
            "needs_rev": true_amt != b,
        }

    CHECK_FNS = {
        "onet-21644-maintain-review-account-records-updating": fn_check_acat,
        "onet-21646-review-accounts-write-offs-collection": fn_check_wcol,
        "onet-21647-review-billing-accuracy": fn_check_bacc,
        "onet-23237-post-stop-payment-notices-prevent": fn_check_spay,
        "onet-23238-verify-accuracy-billing-data-revise": fn_check_brev,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_sitm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        items = d["lines"]
        prev = u.int_in(d["prev_bal"], 0, 10**12)
        paid = u.int_in(d["payments"], 0, 10**12)
        if prev is None or paid is None or type(items) is not list or len(items) < 1 or len(items) > 200:
            return u.inv(tid, "bad_input")
        vals = []
        for elem in items:
            v = u.int_in(elem, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        chg = sum(vals)
        net = prev + chg - paid
        return {
            "task_id": tid,
            "status": "valid",
            "new_charges": chg,
            "amount_due": net,
            "credit_bal": net < 0,
        }

    def fn_check_bkp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dl = d["debits"]
        cl = d["credits"]
        if type(dl) is not list or type(cl) is not list or len(dl) > 200 or len(cl) > 200:
            return u.inv(tid, "bad_input")
        dr_v = []
        for item in dl:
            v = u.int_in(item, 0, 10**11)
            if v is None:
                return u.inv(tid, "bad_input")
            dr_v.append(v)
        cr_v = []
        for item in cl:
            v = u.int_in(item, 0, 10**11)
            if v is None:
                return u.inv(tid, "bad_input")
            cr_v.append(v)
        td = sum(dr_v)
        tc = sum(cr_v)
        return {
            "task_id": tid,
            "status": "valid",
            "sum_dr": td,
            "sum_cr": tc,
            "diff": td - tc,
            "balanced": td == tc,
        }

    def fn_check_porev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["po_qty"], 1, 10**6)
        s = u.int_in(d["ship_qty"], 0, 10**6)
        p = u.int_in(d["unit_cents"], 1, 10**7)
        if any(v is None for v in (o, s, p)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "short_qty": o - s,
            "ship_cents": s * p,
            "complete": o == s,
        }

    def fn_check_srt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["pages"], 1, 500)
        w = u.int_in(d["oz_page_x10"], 1, 50)
        lim = u.int_in(d["oz_cap_x10"], 1, 500)
        if any(x is None for x in (n, w, lim)):
            return u.inv(tid, "bad_input")
        tot = 2 + n * w
        return {
            "task_id": tid,
            "status": "valid",
            "weight_x10": tot,
            "extra_postage": tot > lim,
        }

    def fn_check_bcmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stmt_end"], -10**12, 10**12)
        p = u.int_in(d["chk_paid"], 0, 10**11)
        i = u.int_in(d["chk_issued"], 0, 10**11)
        b = u.int_in(d["book_end"], -10**12, 10**12)
        if any(v is None for v in (s, p, i, b)) or p > i:
            return u.inv(tid, "bad_input")
        unclr = i - p
        recon = s - unclr
        return {
            "task_id": tid,
            "status": "valid",
            "outstanding": unclr,
            "adj_stmt": recon,
            "reconciled": recon == b,
        }

    CHECK_FNS = {
        "onet-23240-prepare-itemized-statements-bills-invoices": fn_check_sitm,
        "onet-23241-perform-bookkeeping-posting-data-keeping": fn_check_bkp,
        "onet-23245-review-documents-purchase-orders-sales": fn_check_porev,
        "onet-23247-route-statements-mailing-over-counter": fn_check_srt,
        "onet-23251-compare-previously-prepared-bank-statements": fn_check_bcmp,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_jfee(tid, d, u):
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
        h = u.int_in(d["hrs_x10"], 0, 10**6)
        r = u.int_in(d["rate_cents"], 1, 10**7)
        e = u.int_in(d["exp_cents"], 0, 10**11)
        c = u.int_in(d["cap_cents"], 1, 10**12)
        if any(v is None for v in (h, r, e, c)):
            return u.inv(tid, "bad_input")
        fee = rhe(h * r, 10)
        tot = fee + e
        capped = tot > c
        return {
            "task_id": tid,
            "status": "valid",
            "labor_cents": fee,
            "raw_total": tot,
            "bill_cents": c if capped else tot,
            "capped": capped,
        }

    def fn_check_mupd(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["old_rate"], 1, 10**9)
        b = u.int_in(d["chg_bps"], -5000, 10000)
        if r is None or b is None:
            return u.inv(tid, "bad_input")
        chg = rhe(r * b, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "delta": chg,
            "new_rate": r + chg,
        }

    def fn_check_ctrm(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["goods"], 0, 10**11)
        b = u.int_in(d["disc_bps"], 0, 5000)
        s = u.int_in(d["ship_cents"], 0, 10**9)
        if any(x is None for x in (g, b, s)):
            return u.inv(tid, "bad_input")
        off = he(g * b, 10000)
        ng = g - off
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": off,
            "net_goods": ng,
            "total_due": ng + s,
        }

    def fn_check_rset(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["op_cost"], 1, 10**12)
        n = u.int_in(d["units"], 1, 10**8)
        m = u.int_in(d["markup_bps"], 0, 20000)
        if any(v is None for v in (c, n, m)):
            return u.inv(tid, "bad_input")
        uc = rhe(c, n)
        pr = rhe(uc * (10000 + m), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "unit_cost": uc,
            "set_rate": pr,
        }

    def fn_check_cfac(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["labor"], 0, 10**11)
        b = u.int_in(d["prod"], 0, 10**11)
        c = u.int_in(d["storage"], 0, 10**11)
        e = u.int_in(d["equip"], 0, 10**11)
        if any(x is None for x in (a, b, c, e)) or a + b + c + e <= 0:
            return u.inv(tid, "bad_input")
        s = a + b + c + e
        best_k, best_v = "labor", a
        for k, v in (("prod", b), ("storage", c), ("equip", e)):
            if v > best_v:
                best_k, best_v = k, v
        return {
            "task_id": tid,
            "status": "valid",
            "total_cost": s,
            "top_factor": best_k,
            "top_bps": he(best_v * 10000, s),
        }

    CHECK_FNS = {
        "onet-23256-track-accumulated-hours-dollar-amounts": fn_check_jfee,
        "onet-23257-update-manuals-rates-rules-regulations": fn_check_mupd,
        "onet-23258-compute-credit-terms-discounts-shipment": fn_check_ctrm,
        "onet-23260-review-compiled-data-operating-costs": fn_check_rset,
        "onet-23263-compile-reports-cost-factors-labor": fn_check_cfac,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_cmem(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        orig = u.int_in(d["orig_cents"], 1, 10**11)
        q = u.int_in(d["ret_qty"], 0, 10**6)
        p = u.int_in(d["unit_cents"], 1, 10**7)
        r = u.int_in(d["restock_bps"], 0, 5000)
        if any(v is None for v in (orig, q, p, r)) or q * p > orig:
            return u.inv(tid, "bad_input")
        ret_v = q * p
        rf = rhe(ret_v * r, 10000)
        cm = ret_v - rf
        return {
            "task_id": tid,
            "status": "valid",
            "restock_fee": rf,
            "credit_memo": cm,
            "net_invoice": orig - cm,
        }

    def fn_check_lchk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        y = u.int_in(d["years_act"], 0, 100)
        v = u.int_in(d["violations"], 0, 500)
        o = u.int_in(d["open_cases"], 0, 500)
        if any(x is None for x in (y, v, o)):
            return u.inv(tid, "bad_input")
        pts = 4 * v + 10 * o
        ok = (v == 0) and (o == 0) and (y > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_pts": pts,
            "good_standing": ok,
        }

    def fn_check_cinv(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["on_time"], 0, 10000)
        t = u.int_in(d["total_pmt"], 1, 10000)
        u_b = u.int_in(d["util_bps"], 0, 10000)
        if any(v is None for v in (o, t, u_b)) or o > t:
            return u.inv(tid, "bad_input")
        pb = he(o * 10000, t)
        g = "C"
        if pb >= 8500 and u_b <= 6000:
            g = "B"
        if pb >= 9500 and u_b <= 3000:
            g = "A"
        return {
            "task_id": tid,
            "status": "valid",
            "pay_bps": pb,
            "grade": g,
        }

    def fn_check_capr(tid, d, u):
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
        s = u.int_in(d["score"], 300, 850)
        y = u.int_in(d["income"], 1, 10**12)
        b = u.int_in(d["debt"], 0, 10**12)
        r = u.int_in(d["req_limit"], 1, 10**11)
        if any(x is None for x in (s, y, b, r)):
            return u.inv(tid, "bad_input")
        ratio = rhe(b * 10000, y)
        pass_c = (s >= 680) and (ratio <= 3600)
        cap = rhe(y, 5)
        grant = (cap if r > cap else r) if pass_c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "dti_bps": ratio,
            "approved": pass_c,
            "grant_limit": grant,
        }

    def fn_check_ciss(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["cards"], 1, 500)
        f = u.int_in(d["fee_cents"], 0, 10**6)
        l = u.int_in(d["limit_cents"], 1, 10**11)
        if any(v is None for v in (n, f, l)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "issue_fees": f * n,
            "total_exposure": l * n,
        }

    CHECK_FNS = {
        "onet-23264-create-billing-documents-shipping-labels": fn_check_cmem,
        "onet-23280-perform-record-checks-past-current": fn_check_lchk,
        "onet-23298-compile-analyze-credit-gathered-investigation": fn_check_cinv,
        "onet-23301-evaluate-customers-computerized-credit-records": fn_check_capr,
        "onet-23307-prepare-credit-cards-charge-account": fn_check_ciss,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maintain and review account records, updating and recategorizing them according to status changes": "onet-21644-maintain-review-account-records-updating",
  "Review accounts to determine write-offs for collection agencies": "onet-21646-review-accounts-write-offs-collection",
  "Review billing for accuracy": "onet-21647-review-billing-accuracy",
  "Post stop-payment notices to prevent payment of protested checks": "onet-23237-post-stop-payment-notices-prevent",
  "Verify accuracy of billing data and revise any errors": "onet-23238-verify-accuracy-billing-data-revise",
  "Prepare itemized statements, bills, or invoices and record amounts due for items purchased or services rendered": "onet-23240-prepare-itemized-statements-bills-invoices",
  "Perform bookkeeping work, including posting data or keeping other records concerning costs of goods or services or": "onet-23241-perform-bookkeeping-posting-data-keeping",
  "Review documents, such as purchase orders, sales tickets, charge slips, or hospital records": "onet-23245-review-documents-purchase-orders-sales",
  "Route statements for mailing or over-the-counter delivery to customers": "onet-23247-route-statements-mailing-over-counter",
  "Compare previously prepared bank statements with canceled checks and reconcile discrepancies": "onet-23251-compare-previously-prepared-bank-statements",
  "Track accumulated hours and dollar amounts charged to each client job to calculate client fees": "onet-23256-track-accumulated-hours-dollar-amounts",
  "Update manuals when rates, rules, or regulations are amended": "onet-23257-update-manuals-rates-rules-regulations",
  "Compute credit terms, discounts, shipment charges, or rates for goods or services to complete billing documents": "onet-23258-compute-credit-terms-discounts-shipment",
  "Review compiled data on operating costs and revenues to set rates": "onet-23260-review-compiled-data-operating-costs",
  "Compile reports of cost factors, such as labor, production, storage, and equipment": "onet-23263-compile-reports-cost-factors-labor",
  "Create billing documents, shipping labels, credit memorandums, or credit forms": "onet-23264-create-billing-documents-shipping-labels",
  "Perform record checks on past or current licensees, as required by investigations": "onet-23280-perform-record-checks-past-current",
  "Compile and analyze credit information gathered by investigation": "onet-23298-compile-analyze-credit-gathered-investigation",
  "Evaluate customers' computerized credit records and payment histories to decide whether to approve new credit": "onet-23301-evaluate-customers-computerized-credit-records",
  "Prepare credit cards or charge account plates": "onet-23307-prepare-credit-cards-charge-account"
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
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
