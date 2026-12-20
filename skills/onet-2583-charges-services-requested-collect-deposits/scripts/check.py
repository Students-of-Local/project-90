#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2583-charges-services-requested-collect-deposits."""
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
  "onet-2583-charges-services-requested-collect-deposits": "onet-2583-charges-services-requested-collect-deposits",
  "onet-2611-verify-customers-credit-establish-how": "onet-2611-verify-customers-credit-establish-how",
  "onet-2616-review-accounts-charges-guests-during": "onet-2616-review-accounts-charges-guests-during",
  "onet-2617-post-charges-rooms-food-liquor": "onet-2617-post-charges-rooms-food-liquor",
  "onet-2669-prepare-invoices-shipping-documents-contracts": "onet-2669-prepare-invoices-shipping-documents-contracts",
  "onet-2672-verify-customer-order-correctness-checking": "onet-2672-verify-customer-order-correctness-checking",
  "onet-2689-record-data-each-employee-addresses": "onet-2689-record-data-each-employee-addresses",
  "onet-2692-examine-employee-files-answer-inquiries": "onet-2692-examine-employee-files-answer-inquiries",
  "onet-2697-compile-prepare-reports-documents-pertaining": "onet-2697-compile-prepare-reports-documents-pertaining",
  "onet-2771-prepare-invoices-reports-memos-letters": "onet-2771-prepare-invoices-reports-memos-letters",
  "onet-2815-check-preliminary-final-proofs-errors": "onet-2815-check-preliminary-final-proofs-errors",
  "onet-3372-prepare-research-results-publication-form": "onet-3372-prepare-research-results-publication-form",
  "onet-3394-analyze-monthly-department-budgeting-accounting": "onet-3394-analyze-monthly-department-budgeting-accounting",
  "onet-3405-compile-analyze-accounting-records-data": "onet-3405-compile-analyze-accounting-records-data",
  "onet-3426-prepare-reports-send-customers-accounts": "onet-3426-prepare-reports-send-customers-accounts",
  "onet-5288-collect-taxes-individuals-businesses-according": "onet-5288-collect-taxes-individuals-businesses-according",
  "onet-5289-maintain-knowledge-tax-code-changes": "onet-5289-maintain-knowledge-tax-code-changes",
  "onet-5290-maintain-records-each-case-contacts": "onet-5290-maintain-records-each-case-contacts",
  "onet-5293-send-notices-taxpayers-accounts-delinquent": "onet-5293-send-notices-taxpayers-accounts-delinquent",
  "onet-5294-notify-taxpayers-any-overpayment-underpayment": "onet-5294-notify-taxpayers-any-overpayment-underpayment"
}
REQ_FIELDS = {
  "onet-2583-charges-services-requested-collect-deposits": [
    "svc_cents",
    "dep_bps",
    "paid_cents"
  ],
  "onet-2611-verify-customers-credit-establish-how": [
    "nights",
    "night_cents",
    "hold_cents",
    "card_limit"
  ],
  "onet-2616-review-accounts-charges-guests-during": [
    "room_cents",
    "inc_cents",
    "dep_cents"
  ],
  "onet-2617-post-charges-rooms-food-liquor": [
    "room",
    "food",
    "phone",
    "tax_bps"
  ],
  "onet-2669-prepare-invoices-shipping-documents-contracts": [
    "cartons",
    "wt_kg",
    "rate_kg",
    "doc_fee"
  ],
  "onet-2672-verify-customer-order-correctness-checking": [
    "qty",
    "unit_cents",
    "tax_bps",
    "ord_total"
  ],
  "onet-2689-record-data-each-employee-addresses": [
    "total_emp",
    "missing_addr",
    "missing_tax"
  ],
  "onet-2692-examine-employee-files-answer-inquiries": [
    "tenure_mo",
    "pto_accrued",
    "pto_used"
  ],
  "onet-2697-compile-prepare-reports-documents-pertaining": [
    "active",
    "on_leave",
    "open_reqs"
  ],
  "onet-2771-prepare-invoices-reports-memos-letters": [
    "inv_cnt",
    "rpt_cnt",
    "ltr_cnt",
    "min_per_doc"
  ],
  "onet-2815-check-preliminary-final-proofs-errors": [
    "pages",
    "typos",
    "fixed",
    "max_open"
  ],
  "onet-3372-prepare-research-results-publication-form": [
    "words",
    "words_pg",
    "figs",
    "fig_pg"
  ],
  "onet-3394-analyze-monthly-department-budgeting-accounting": [
    "ytd_spend",
    "mo_elap",
    "ann_bdg"
  ],
  "onet-3405-compile-analyze-accounting-records-data": [
    "proj_cost",
    "cash_hand",
    "credit_line"
  ],
  "onet-3426-prepare-reports-send-customers-accounts": [
    "past_due",
    "late_bps",
    "min_fee"
  ],
  "onet-5288-collect-taxes-individuals-businesses-according": [
    "assessed",
    "collected",
    "inst_cnt"
  ],
  "onet-5289-maintain-knowledge-tax-code-changes": [
    "base_amt",
    "old_bps",
    "new_bps"
  ],
  "onet-5290-maintain-records-each-case-contacts": [
    "calls",
    "letters",
    "min_contacts"
  ],
  "onet-5293-send-notices-taxpayers-accounts-delinquent": [
    "tax_due",
    "mo_late",
    "pen_bps_mo",
    "cap_bps"
  ],
  "onet-5294-notify-taxpayers-any-overpayment-underpayment": [
    "liability",
    "paid_amt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2583-charges-services-requested-collect-deposits": [
    "dep_bps",
    "paid_cents",
    "svc_cents"
  ],
  "onet-2611-verify-customers-credit-establish-how": [
    "card_limit",
    "hold_cents",
    "night_cents",
    "nights"
  ],
  "onet-2616-review-accounts-charges-guests-during": [
    "dep_cents",
    "inc_cents",
    "room_cents"
  ],
  "onet-2617-post-charges-rooms-food-liquor": [
    "food",
    "phone",
    "room",
    "tax_bps"
  ],
  "onet-2669-prepare-invoices-shipping-documents-contracts": [
    "cartons",
    "doc_fee",
    "rate_kg",
    "wt_kg"
  ],
  "onet-2672-verify-customer-order-correctness-checking": [
    "ord_total",
    "qty",
    "tax_bps",
    "unit_cents"
  ],
  "onet-2689-record-data-each-employee-addresses": [
    "missing_addr",
    "missing_tax",
    "total_emp"
  ],
  "onet-2692-examine-employee-files-answer-inquiries": [
    "pto_accrued",
    "pto_used",
    "tenure_mo"
  ],
  "onet-2697-compile-prepare-reports-documents-pertaining": [
    "active",
    "on_leave",
    "open_reqs"
  ],
  "onet-2771-prepare-invoices-reports-memos-letters": [
    "inv_cnt",
    "ltr_cnt",
    "min_per_doc",
    "rpt_cnt"
  ],
  "onet-2815-check-preliminary-final-proofs-errors": [
    "fixed",
    "max_open",
    "pages",
    "typos"
  ],
  "onet-3372-prepare-research-results-publication-form": [
    "fig_pg",
    "figs",
    "words",
    "words_pg"
  ],
  "onet-3394-analyze-monthly-department-budgeting-accounting": [
    "ann_bdg",
    "mo_elap",
    "ytd_spend"
  ],
  "onet-3405-compile-analyze-accounting-records-data": [
    "cash_hand",
    "credit_line",
    "proj_cost"
  ],
  "onet-3426-prepare-reports-send-customers-accounts": [
    "late_bps",
    "min_fee",
    "past_due"
  ],
  "onet-5288-collect-taxes-individuals-businesses-according": [
    "assessed",
    "collected",
    "inst_cnt"
  ],
  "onet-5289-maintain-knowledge-tax-code-changes": [
    "base_amt",
    "new_bps",
    "old_bps"
  ],
  "onet-5290-maintain-records-each-case-contacts": [
    "calls",
    "letters",
    "min_contacts"
  ],
  "onet-5293-send-notices-taxpayers-accounts-delinquent": [
    "cap_bps",
    "mo_late",
    "pen_bps_mo",
    "tax_due"
  ],
  "onet-5294-notify-taxpayers-any-overpayment-underpayment": [
    "liability",
    "paid_amt"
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

    def fn_check_sdep(tid, d, u):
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
        s = u.int_in(d["svc_cents"], 1, 10**11)
        b = u.int_in(d["dep_bps"], 0, 10000)
        p = u.int_in(d["paid_cents"], 0, 10**11)
        if any(x is None for x in (s, b, p)):
            return u.inv(tid, "bad_input")
        need = rhe(s * b, 10000)
        due = s - p if s > p else 0
        return {
            "task_id": tid,
            "status": "valid",
            "req_dep": need,
            "dep_met": p >= need,
            "bal_due": due,
        }

    def fn_check_acrd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nights"], 1, 365)
        r = u.int_in(d["night_cents"], 1, 10**8)
        h = u.int_in(d["hold_cents"], 0, 10**9)
        l = u.int_in(d["card_limit"], 0, 10**11)
        if any(v is None for v in (n, r, h, l)):
            return u.inv(tid, "bad_input")
        req_a = n * r + h
        gap = req_a - l if req_a > l else 0
        return {
            "task_id": tid,
            "status": "valid",
            "auth_cents": req_a,
            "approved": l >= req_a,
            "shortfall": gap,
        }

    def fn_check_gchk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["room_cents"], 0, 10**10)
        b = u.int_in(d["inc_cents"], 0, 10**10)
        c = u.int_in(d["dep_cents"], 0, 10**10)
        if any(x is None for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        tot = a + b
        bal = tot - c
        return {
            "task_id": tid,
            "status": "valid",
            "folio_total": tot,
            "net_due": bal,
            "refund_due": c > tot,
        }

    def fn_check_rpst(tid, d, u):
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
        r = u.int_in(d["room"], 0, 10**10)
        f = u.int_in(d["food"], 0, 10**10)
        p = u.int_in(d["phone"], 0, 10**9)
        t = u.int_in(d["tax_bps"], 0, 3000)
        if any(v is None for v in (r, f, p, t)):
            return u.inv(tid, "bad_input")
        s = r + f + p
        tx = he(s * t, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal": s,
            "tax_cents": tx,
            "grand_total": s + tx,
        }

    def fn_check_ishp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cartons"], 1, 10000)
        w = u.int_in(d["wt_kg"], 1, 10000)
        r = u.int_in(d["rate_kg"], 1, 10**7)
        f = u.int_in(d["doc_fee"], 0, 10**8)
        if any(x is None for x in (c, w, r, f)):
            return u.inv(tid, "bad_input")
        kg = c * w
        ship = kg * r
        return {
            "task_id": tid,
            "status": "valid",
            "total_kg": kg,
            "freight_cents": ship,
            "invoice_cents": ship + f,
        }

    CHECK_FNS = {
        "onet-2583-charges-services-requested-collect-deposits": fn_check_sdep,
        "onet-2611-verify-customers-credit-establish-how": fn_check_acrd,
        "onet-2616-review-accounts-charges-guests-during": fn_check_gchk,
        "onet-2617-post-charges-rooms-food-liquor": fn_check_rpst,
        "onet-2669-prepare-invoices-shipping-documents-contracts": fn_check_ishp,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_over(tid, d, u):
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
        q = u.int_in(d["qty"], 1, 10**6)
        p = u.int_in(d["unit_cents"], 1, 10**7)
        r = u.int_in(d["tax_bps"], 0, 3000)
        o = u.int_in(d["ord_total"], 0, 10**12)
        if any(v is None for v in (q, p, r, o)):
            return u.inv(tid, "bad_input")
        s = q * p
        tot = s + rhe(s * r, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "calc_total": tot,
            "diff_cents": o - tot,
            "correct": o == tot,
        }

    def fn_check_edat(tid, d, u):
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
        n = u.int_in(d["total_emp"], 1, 10**6)
        a = u.int_in(d["missing_addr"], 0, 10**6)
        t = u.int_in(d["missing_tax"], 0, 10**6)
        if any(x is None for x in (n, a, t)) or a > n or t > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_gaps": a + t,
            "addr_ok_bps": he((n - a) * 10000, n),
            "clean": (a == 0) and (t == 0),
        }

    def fn_check_einq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["tenure_mo"], 0, 600)
        a = u.int_in(d["pto_accrued"], 0, 5000)
        us = u.int_in(d["pto_used"], 0, 5000)
        if any(v is None for v in (m, a, us)) or us > a:
            return u.inv(tid, "bad_input")
        yr, _ = divmod(m, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "tenure_yrs": yr,
            "pto_bal": a - us,
            "vested": yr >= 1,
        }

    def fn_check_hrpt(tid, d, u):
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
        a = u.int_in(d["active"], 0, 10**6)
        l = u.int_in(d["on_leave"], 0, 10**6)
        o = u.int_in(d["open_reqs"], 0, 10**6)
        if any(x is None for x in (a, l, o)) or a + l + o <= 0:
            return u.inv(tid, "bad_input")
        hc = a + l
        cap = hc + o
        return {
            "task_id": tid,
            "status": "valid",
            "headcount": hc,
            "authorized": cap,
            "vacancy_bps": rhe(o * 10000, cap),
        }

    def fn_check_dbch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inv_cnt"], 0, 10**5)
        r = u.int_in(d["rpt_cnt"], 0, 10**5)
        l = u.int_in(d["ltr_cnt"], 0, 10**5)
        m = u.int_in(d["min_per_doc"], 1, 240)
        if any(v is None for v in (i, r, l, m)):
            return u.inv(tid, "bad_input")
        cnt = i + r + l
        tm = cnt * m
        q, rem = divmod(tm, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "total_docs": cnt,
            "total_min": tm,
            "hrs_ceil": q + (1 if rem else 0),
        }

    CHECK_FNS = {
        "onet-2672-verify-customer-order-correctness-checking": fn_check_over,
        "onet-2689-record-data-each-employee-addresses": fn_check_edat,
        "onet-2692-examine-employee-files-answer-inquiries": fn_check_einq,
        "onet-2697-compile-prepare-reports-documents-pertaining": fn_check_hrpt,
        "onet-2771-prepare-invoices-reports-memos-letters": fn_check_dbch,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_pchk3(tid, d, u):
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
        p = u.int_in(d["pages"], 1, 10000)
        t = u.int_in(d["typos"], 0, 100000)
        f = u.int_in(d["fixed"], 0, 100000)
        m = u.int_in(d["max_open"], 0, 10000)
        if any(x is None for x in (p, t, f, m)) or f > t:
            return u.inv(tid, "bad_input")
        rem = t - f
        return {
            "task_id": tid,
            "status": "valid",
            "open_err": rem,
            "err_per_100pg": rhe(rem * 100, p),
            "print_ready": rem <= m,
        }

    def fn_check_pfmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["words"], 1, 10**7)
        wp = u.int_in(d["words_pg"], 50, 2000)
        fg = u.int_in(d["figs"], 0, 1000)
        fp = u.int_in(d["fig_pg"], 1, 20)
        if any(v is None for v in (w, wp, fg, fp)):
            return u.inv(tid, "bad_input")
        q1, r1 = divmod(w, wp)
        tp = q1 + (1 if r1 else 0)
        q2, r2 = divmod(fg, fp)
        gp = q2 + (1 if r2 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "text_pages": tp,
            "fig_pages": gp,
            "total_pages": tp + gp,
        }

    def fn_check_dbdg(tid, d, u):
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
        s = u.int_in(d["ytd_spend"], 0, 10**12)
        m = u.int_in(d["mo_elap"], 1, 12)
        b = u.int_in(d["ann_bdg"], 1, 10**12)
        if any(x is None for x in (s, m, b)):
            return u.inv(tid, "bad_input")
        proj = he(s * 12, m)
        return {
            "task_id": tid,
            "status": "valid",
            "run_rate": proj,
            "proj_var": proj - b,
            "over_pace": proj > b,
        }

    def fn_check_fres(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["proj_cost"], 1, 10**12)
        h = u.int_in(d["cash_hand"], 0, 10**12)
        l = u.int_in(d["credit_line"], 0, 10**12)
        if any(v is None for v in (c, h, l)):
            return u.inv(tid, "bad_input")
        pool = h + l
        gap = c - pool if c > pool else 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_avail": pool,
            "funding_gap": gap,
            "fully_funded": pool >= c,
        }

    def fn_check_drpt(tid, d, u):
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
        p = u.int_in(d["past_due"], 1, 10**11)
        r = u.int_in(d["late_bps"], 0, 5000)
        m = u.int_in(d["min_fee"], 0, 10**8)
        if any(x is None for x in (p, r, m)):
            return u.inv(tid, "bad_input")
        calc = rhe(p * r, 10000)
        chg = calc if calc >= m else m
        return {
            "task_id": tid,
            "status": "valid",
            "late_fee": chg,
            "total_demand": p + chg,
        }

    CHECK_FNS = {
        "onet-2815-check-preliminary-final-proofs-errors": fn_check_pchk3,
        "onet-3372-prepare-research-results-publication-form": fn_check_pfmt,
        "onet-3394-analyze-monthly-department-budgeting-accounting": fn_check_dbdg,
        "onet-3405-compile-analyze-accounting-records-data": fn_check_fres,
        "onet-3426-prepare-reports-send-customers-accounts": fn_check_drpt,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_tcol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["assessed"], 1, 10**12)
        c = u.int_in(d["collected"], 0, 10**12)
        n = u.int_in(d["inst_cnt"], 1, 120)
        if any(v is None for v in (a, c, n)):
            return u.inv(tid, "bad_input")
        bal = a - c if a > c else 0
        q, rem = divmod(bal, n)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining": bal,
            "per_inst": q + (1 if rem else 0),
            "settled": bal == 0,
        }

    def fn_check_tchg(tid, d, u):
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
        b = u.int_in(d["base_amt"], 1, 10**12)
        r1 = u.int_in(d["old_bps"], 0, 6000)
        r2 = u.int_in(d["new_bps"], 0, 6000)
        if any(x is None for x in (b, r1, r2)):
            return u.inv(tid, "bad_input")
        t1 = rhe(b * r1, 10000)
        t2 = rhe(b * r2, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "old_tax": t1,
            "new_tax": t2,
            "impact": t2 - t1,
        }

    def fn_check_clg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["calls"], 0, 1000)
        l = u.int_in(d["letters"], 0, 1000)
        m = u.int_in(d["min_contacts"], 1, 1000)
        if any(v is None for v in (c, l, m)):
            return u.inv(tid, "bad_input")
        s = c + l
        gap = m - s if m > s else 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_contacts": s,
            "shortfall": gap,
            "threshold_met": s >= m,
        }

    def fn_check_dnot(tid, d, u):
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
        t = u.int_in(d["tax_due"], 1, 10**12)
        m = u.int_in(d["mo_late"], 0, 120)
        r = u.int_in(d["pen_bps_mo"], 0, 1000)
        c = u.int_in(d["cap_bps"], 0, 5000)
        if any(x is None for x in (t, m, r, c)):
            return u.inv(tid, "bad_input")
        raw = m * r
        bps = c if raw > c else raw
        fine = he(t * bps, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": bps,
            "penalty": fine,
            "total_due": t + fine,
        }

    def fn_check_onot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["liability"], 0, 10**12)
        p = u.int_in(d["paid_amt"], 0, 10**12)
        if l is None or p is None:
            return u.inv(tid, "bad_input")
        net = p - l
        if p > l:
            mode, mag = "refund", p - l
        elif p < l:
            mode, mag = "collect", l - p
        else:
            mode, mag = "settled", 0
        return {
            "task_id": tid,
            "status": "valid",
            "delta": net,
            "action": mode,
            "abs_amt": mag,
        }

    CHECK_FNS = {
        "onet-5288-collect-taxes-individuals-businesses-according": fn_check_tcol,
        "onet-5289-maintain-knowledge-tax-code-changes": fn_check_tchg,
        "onet-5290-maintain-records-each-case-contacts": fn_check_clg,
        "onet-5293-send-notices-taxpayers-accounts-delinquent": fn_check_dnot,
        "onet-5294-notify-taxpayers-any-overpayment-underpayment": fn_check_onot,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Determine charges for services requested, collect deposits or payments, or arrange for billing": "onet-2583-charges-services-requested-collect-deposits",
  "Verify customers' credit, and establish how the customer will pay for the accommodation": "onet-2611-verify-customers-credit-establish-how",
  "Review accounts and charges with guests during the check out process": "onet-2616-review-accounts-charges-guests-during",
  "Post charges, such as those for rooms, food, liquor, or telephone calls, to ledgers, manually or by using computers": "onet-2617-post-charges-rooms-food-liquor",
  "Prepare invoices, shipping documents, and contracts": "onet-2669-prepare-invoices-shipping-documents-contracts",
  "Verify customer and order information for correctness": "onet-2672-verify-customer-order-correctness-checking",
  "Record data for each employee": "onet-2689-record-data-each-employee-addresses",
  "Examine employee files to answer inquiries and provide information for personnel actions": "onet-2692-examine-employee-files-answer-inquiries",
  "Compile and prepare reports and documents pertaining to personnel activities": "onet-2697-compile-prepare-reports-documents-pertaining",
  "Prepare invoices, reports, memos, letters, financial statements, and other documents": "onet-2771-prepare-invoices-reports-memos-letters",
  "Check preliminary and final proofs for errors and make necessary corrections": "onet-2815-check-preliminary-final-proofs-errors",
  "Prepare research results for publication in form of journals, books, manuals, and film": "onet-3372-prepare-research-results-publication-form",
  "Analyze monthly department budgeting and accounting reports to maintain expenditure controls": "onet-3394-analyze-monthly-department-budgeting-accounting",
  "Compile and analyze accounting records and other data to determine the financial resources required": "onet-3405-compile-analyze-accounting-records-data",
  "Prepare reports to send to customers whose accounts are delinquent": "onet-3426-prepare-reports-send-customers-accounts",
  "Collect taxes from individuals or businesses according to prescribed laws and regulations": "onet-5288-collect-taxes-individuals-businesses-according",
  "Maintain knowledge of tax code changes": "onet-5289-maintain-knowledge-tax-code-changes",
  "Maintain records for each case, including contacts, telephone numbers, and actions taken": "onet-5290-maintain-records-each-case-contacts",
  "Send notices to taxpayers when accounts are delinquent": "onet-5293-send-notices-taxpayers-accounts-delinquent",
  "Notify taxpayers of any overpayment or underpayment, and either issue a refund or request further payment": "onet-5294-notify-taxpayers-any-overpayment-underpayment"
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
