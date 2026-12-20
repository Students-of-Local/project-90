#!/usr/bin/env python3
"""Deterministic renderer for onet-21644-maintain-review-account-records-updating."""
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

    def fn_render_acat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dp = u.int_in(d["days_past"], 0, 3650)
        bl = u.int_in(d["bal_cents"], 0, 10**12)
        hd = u.int_in(d["hold_days"], 1, 365)
        if None in (dp, bl, hd):
            return u.inv(tid, "bad_input")
        if bl == 0 or dp == 0:
            tier = "current"
        elif dp < hd:
            tier = "past_due"
        else:
            tier = "on_hold"
        return {
            "task_id": tid,
            "status": "valid",
            "acct_tier": tier,
            "lock_acct": tier == "on_hold",
        }

    def fn_render_wcol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bal_cents"], 0, 10**12)
        dp = u.int_in(d["days_past"], 0, 3650)
        rb = u.int_in(d["rec_bps"], 0, 10000)
        if None in (bl, dp, rb):
            return u.inv(tid, "bad_input")
        writeoff = dp >= 180 and bl > 0
        est_rec = u.div_he(bl * rb, 10000) if writeoff else bl
        return {
            "task_id": tid,
            "status": "valid",
            "writeoff": writeoff,
            "est_rec": est_rec,
            "net_loss": bl - est_rec,
        }

    def fn_render_bacc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["billed"], 0, 10**12)
        ca = u.int_in(d["calc_amt"], 0, 10**12)
        tl = u.int_in(d["tol_cents"], 0, 10**8)
        if None in (bl, ca, tl):
            return u.inv(tid, "bad_input")
        diff = bl - ca
        return {
            "task_id": tid,
            "status": "valid",
            "diff_cents": diff,
            "abs_diff": abs(diff),
            "accurate": abs(diff) <= tl,
        }

    def fn_render_spay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["chk_cents"], 1, 10**11)
        fe = u.int_in(d["fee_cents"], 0, 10**7)
        cl = d["cleared"]
        if ch is None or fe is None or not isinstance(cl, bool):
            return u.inv(tid, "bad_input")
        blocked = not cl
        return {
            "task_id": tid,
            "status": "valid",
            "stopped": blocked,
            "saved_cents": (ch - fe) if blocked else -fe,
        }

    def fn_render_brev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["qty"], 0, 10**6)
        uc = u.int_in(d["unit_cents"], 1, 10**7)
        bc = u.int_in(d["billed_cents"], 0, 10**12)
        if None in (qt, uc, bc):
            return u.inv(tid, "bad_input")
        exp = qt * uc
        adj = exp - bc
        return {
            "task_id": tid,
            "status": "valid",
            "expected": exp,
            "adj_cents": adj,
            "needs_rev": adj != 0,
        }

    RENDER_FNS = {
        "onet-21644-maintain-review-account-records-updating": fn_render_acat,
        "onet-21646-review-accounts-write-offs-collection": fn_render_wcol,
        "onet-21647-review-billing-accuracy": fn_render_bacc,
        "onet-23237-post-stop-payment-notices-prevent": fn_render_spay,
        "onet-23238-verify-accuracy-billing-data-revise": fn_render_brev,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_sitm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ls = d["lines"]
        pb = u.int_in(d["prev_bal"], 0, 10**12)
        pm = u.int_in(d["payments"], 0, 10**12)
        if pb is None or pm is None or not isinstance(ls, list) or not (1 <= len(ls) <= 200):
            return u.inv(tid, "bad_input")
        new_c = 0
        for x in ls:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            new_c += xi
        due = pb - pm + new_c
        return {
            "task_id": tid,
            "status": "valid",
            "new_charges": new_c,
            "amount_due": due,
            "credit_bal": due < 0,
        }

    def fn_render_bkp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = d["debits"]
        cs = d["credits"]
        if not isinstance(ds, list) or not isinstance(cs, list) or len(ds) > 200 or len(cs) > 200:
            return u.inv(tid, "bad_input")
        sd, sc = 0, 0
        for x in ds:
            xi = u.int_in(x, 0, 10**11)
            if xi is None:
                return u.inv(tid, "bad_input")
            sd += xi
        for x in cs:
            xi = u.int_in(x, 0, 10**11)
            if xi is None:
                return u.inv(tid, "bad_input")
            sc += xi
        return {
            "task_id": tid,
            "status": "valid",
            "sum_dr": sd,
            "sum_cr": sc,
            "diff": sd - sc,
            "balanced": sd == sc,
        }

    def fn_render_porev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pq = u.int_in(d["po_qty"], 1, 10**6)
        sq = u.int_in(d["ship_qty"], 0, 10**6)
        uc = u.int_in(d["unit_cents"], 1, 10**7)
        if None in (pq, sq, uc):
            return u.inv(tid, "bad_input")
        short = pq - sq
        return {
            "task_id": tid,
            "status": "valid",
            "short_qty": short,
            "ship_cents": sq * uc,
            "complete": sq == pq,
        }

    def fn_render_srt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 500)
        oz = u.int_in(d["oz_page_x10"], 1, 50)
        cp = u.int_in(d["oz_cap_x10"], 1, 500)
        if None in (pg, oz, cp):
            return u.inv(tid, "bad_input")
        wt = pg * oz + 2
        return {
            "task_id": tid,
            "status": "valid",
            "weight_x10": wt,
            "extra_postage": wt > cp,
        }

    def fn_render_bcmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        se = u.int_in(d["stmt_end"], -10**12, 10**12)
        cp = u.int_in(d["chk_paid"], 0, 10**11)
        ci = u.int_in(d["chk_issued"], 0, 10**11)
        be = u.int_in(d["book_end"], -10**12, 10**12)
        if None in (se, cp, ci, be) or cp > ci:
            return u.inv(tid, "bad_input")
        out_c = ci - cp
        adj = se - out_c
        return {
            "task_id": tid,
            "status": "valid",
            "outstanding": out_c,
            "adj_stmt": adj,
            "reconciled": adj == be,
        }

    RENDER_FNS = {
        "onet-23240-prepare-itemized-statements-bills-invoices": fn_render_sitm,
        "onet-23241-perform-bookkeeping-posting-data-keeping": fn_render_bkp,
        "onet-23245-review-documents-purchase-orders-sales": fn_render_porev,
        "onet-23247-route-statements-mailing-over-counter": fn_render_srt,
        "onet-23251-compare-previously-prepared-bank-statements": fn_render_bcmp,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_jfee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hx = u.int_in(d["hrs_x10"], 0, 10**6)
        rc = u.int_in(d["rate_cents"], 1, 10**7)
        ex = u.int_in(d["exp_cents"], 0, 10**11)
        cp = u.int_in(d["cap_cents"], 1, 10**12)
        if None in (hx, rc, ex, cp):
            return u.inv(tid, "bad_input")
        labor = u.div_he(hx * rc, 10)
        raw = labor + ex
        bill = min(raw, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "labor_cents": labor,
            "raw_total": raw,
            "bill_cents": bill,
            "capped": raw > cp,
        }

    def fn_render_mupd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ol = u.int_in(d["old_rate"], 1, 10**9)
        cb = u.int_in(d["chg_bps"], -5000, 10000)
        if None in (ol, cb):
            return u.inv(tid, "bad_input")
        delta = u.div_he(ol * cb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "delta": delta,
            "new_rate": ol + delta,
        }

    def fn_render_ctrm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gd = u.int_in(d["goods"], 0, 10**11)
        db = u.int_in(d["disc_bps"], 0, 5000)
        sh = u.int_in(d["ship_cents"], 0, 10**9)
        if None in (gd, db, sh):
            return u.inv(tid, "bad_input")
        disc = u.div_he(gd * db, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": disc,
            "net_goods": gd - disc,
            "total_due": gd - disc + sh,
        }

    def fn_render_rset(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["op_cost"], 1, 10**12)
        un = u.int_in(d["units"], 1, 10**8)
        mb = u.int_in(d["markup_bps"], 0, 20000)
        if None in (oc, un, mb):
            return u.inv(tid, "bad_input")
        unit_c = u.div_he(oc, un)
        rate = u.div_he(unit_c * (10000 + mb), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "unit_cost": unit_c,
            "set_rate": rate,
        }

    def fn_render_cfac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lb = u.int_in(d["labor"], 0, 10**11)
        pr = u.int_in(d["prod"], 0, 10**11)
        st = u.int_in(d["storage"], 0, 10**11)
        eq = u.int_in(d["equip"], 0, 10**11)
        if None in (lb, pr, st, eq) or (lb + pr + st + eq) == 0:
            return u.inv(tid, "bad_input")
        tot = lb + pr + st + eq
        pairs = [("labor", lb), ("prod", pr), ("storage", st), ("equip", eq)]
        top_nm, top_v = max(pairs, key=lambda x: x[1])
        return {
            "task_id": tid,
            "status": "valid",
            "total_cost": tot,
            "top_factor": top_nm,
            "top_bps": u.div_he(top_v * 10000, tot),
        }

    RENDER_FNS = {
        "onet-23256-track-accumulated-hours-dollar-amounts": fn_render_jfee,
        "onet-23257-update-manuals-rates-rules-regulations": fn_render_mupd,
        "onet-23258-compute-credit-terms-discounts-shipment": fn_render_ctrm,
        "onet-23260-review-compiled-data-operating-costs": fn_render_rset,
        "onet-23263-compile-reports-cost-factors-labor": fn_render_cfac,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_cmem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["orig_cents"], 1, 10**11)
        rq = u.int_in(d["ret_qty"], 0, 10**6)
        uc = u.int_in(d["unit_cents"], 1, 10**7)
        rb = u.int_in(d["restock_bps"], 0, 5000)
        if None in (oc, rq, uc, rb) or rq * uc > oc:
            return u.inv(tid, "bad_input")
        gross = rq * uc
        fee = u.div_he(gross * rb, 10000)
        cred = gross - fee
        return {
            "task_id": tid,
            "status": "valid",
            "restock_fee": fee,
            "credit_memo": cred,
            "net_invoice": oc - cred,
        }

    def fn_render_lchk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ya = u.int_in(d["years_act"], 0, 100)
        vl = u.int_in(d["violations"], 0, 500)
        oc = u.int_in(d["open_cases"], 0, 500)
        if None in (ya, vl, oc):
            return u.inv(tid, "bad_input")
        clear = vl == 0 and oc == 0 and ya >= 1
        risk = vl * 4 + oc * 10
        return {
            "task_id": tid,
            "status": "valid",
            "risk_pts": risk,
            "good_standing": clear,
        }

    def fn_render_cinv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["on_time"], 0, 10000)
        tp = u.int_in(d["total_pmt"], 1, 10000)
        ub = u.int_in(d["util_bps"], 0, 10000)
        if None in (ot, tp, ub) or ot > tp:
            return u.inv(tid, "bad_input")
        pay_bps = u.div_he(ot * 10000, tp)
        if pay_bps >= 9500 and ub <= 3000:
            grade = "A"
        elif pay_bps >= 8500 and ub <= 6000:
            grade = "B"
        else:
            grade = "C"
        return {
            "task_id": tid,
            "status": "valid",
            "pay_bps": pay_bps,
            "grade": grade,
        }

    def fn_render_capr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["score"], 300, 850)
        inc = u.int_in(d["income"], 1, 10**12)
        db = u.int_in(d["debt"], 0, 10**12)
        rl = u.int_in(d["req_limit"], 1, 10**11)
        if None in (sc, inc, db, rl):
            return u.inv(tid, "bad_input")
        dti = u.div_he(db * 10000, inc)
        ok = sc >= 680 and dti <= 3600
        max_lim = u.div_he(inc, 5)
        approved = min(rl, max_lim) if ok else 0
        return {
            "task_id": tid,
            "status": "valid",
            "dti_bps": dti,
            "approved": ok,
            "grant_limit": approved,
        }

    def fn_render_ciss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = u.int_in(d["cards"], 1, 500)
        fe = u.int_in(d["fee_cents"], 0, 10**6)
        lm = u.int_in(d["limit_cents"], 1, 10**11)
        if None in (cd, fe, lm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "issue_fees": cd * fe,
            "total_exposure": cd * lm,
        }

    RENDER_FNS = {
        "onet-23264-create-billing-documents-shipping-labels": fn_render_cmem,
        "onet-23280-perform-record-checks-past-current": fn_render_lchk,
        "onet-23298-compile-analyze-credit-gathered-investigation": fn_render_cinv,
        "onet-23301-evaluate-customers-computerized-credit-records": fn_render_capr,
        "onet-23307-prepare-credit-cards-charge-account": fn_render_ciss,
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
