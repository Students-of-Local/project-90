#!/usr/bin/env python3
"""Deterministic renderer for onet-2583-charges-services-requested-collect-deposits."""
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

    def fn_render_sdep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["svc_cents"], 1, 10**11)
        db = u.int_in(d["dep_bps"], 0, 10000)
        pc = u.int_in(d["paid_cents"], 0, 10**11)
        if None in (sc, db, pc):
            return u.inv(tid, "bad_input")
        req_dep = u.div_he(sc * db, 10000)
        rem = max(0, sc - pc)
        return {
            "task_id": tid,
            "status": "valid",
            "req_dep": req_dep,
            "dep_met": pc >= req_dep,
            "bal_due": rem,
        }

    def fn_render_acrd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nt = u.int_in(d["nights"], 1, 365)
        nc = u.int_in(d["night_cents"], 1, 10**8)
        hc = u.int_in(d["hold_cents"], 0, 10**9)
        cl = u.int_in(d["card_limit"], 0, 10**11)
        if None in (nt, nc, hc, cl):
            return u.inv(tid, "bad_input")
        auth = nt * nc + hc
        return {
            "task_id": tid,
            "status": "valid",
            "auth_cents": auth,
            "approved": cl >= auth,
            "shortfall": max(0, auth - cl),
        }

    def fn_render_gchk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["room_cents"], 0, 10**10)
        ic = u.int_in(d["inc_cents"], 0, 10**10)
        dp = u.int_in(d["dep_cents"], 0, 10**10)
        if None in (rm, ic, dp):
            return u.inv(tid, "bad_input")
        folio = rm + ic
        net = folio - dp
        return {
            "task_id": tid,
            "status": "valid",
            "folio_total": folio,
            "net_due": net,
            "refund_due": net < 0,
        }

    def fn_render_rpst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["room"], 0, 10**10)
        fd = u.int_in(d["food"], 0, 10**10)
        ph = u.int_in(d["phone"], 0, 10**9)
        tb = u.int_in(d["tax_bps"], 0, 3000)
        if None in (rm, fd, ph, tb):
            return u.inv(tid, "bad_input")
        sub = rm + fd + ph
        tax = u.div_he(sub * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal": sub,
            "tax_cents": tax,
            "grand_total": sub + tax,
        }

    def fn_render_ishp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cartons"], 1, 10000)
        wt = u.int_in(d["wt_kg"], 1, 10000)
        rk = u.int_in(d["rate_kg"], 1, 10**7)
        df = u.int_in(d["doc_fee"], 0, 10**8)
        if None in (ct, wt, rk, df):
            return u.inv(tid, "bad_input")
        tot_wt = ct * wt
        frt = tot_wt * rk
        return {
            "task_id": tid,
            "status": "valid",
            "total_kg": tot_wt,
            "freight_cents": frt,
            "invoice_cents": frt + df,
        }

    RENDER_FNS = {
        "onet-2583-charges-services-requested-collect-deposits": fn_render_sdep,
        "onet-2611-verify-customers-credit-establish-how": fn_render_acrd,
        "onet-2616-review-accounts-charges-guests-during": fn_render_gchk,
        "onet-2617-post-charges-rooms-food-liquor": fn_render_rpst,
        "onet-2669-prepare-invoices-shipping-documents-contracts": fn_render_ishp,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_over(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["qty"], 1, 10**6)
        uc = u.int_in(d["unit_cents"], 1, 10**7)
        tb = u.int_in(d["tax_bps"], 0, 3000)
        ot = u.int_in(d["ord_total"], 0, 10**12)
        if None in (qt, uc, tb, ot):
            return u.inv(tid, "bad_input")
        sub = qt * uc
        calc = sub + u.div_he(sub * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "calc_total": calc,
            "diff_cents": ot - calc,
            "correct": ot == calc,
        }

    def fn_render_edat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        te = u.int_in(d["total_emp"], 1, 10**6)
        ma = u.int_in(d["missing_addr"], 0, 10**6)
        mt = u.int_in(d["missing_tax"], 0, 10**6)
        if None in (te, ma, mt) or ma > te or mt > te:
            return u.inv(tid, "bad_input")
        gaps = ma + mt
        return {
            "task_id": tid,
            "status": "valid",
            "total_gaps": gaps,
            "addr_ok_bps": u.div_he((te - ma) * 10000, te),
            "clean": gaps == 0,
        }

    def fn_render_einq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["tenure_mo"], 0, 600)
        pa = u.int_in(d["pto_accrued"], 0, 5000)
        pu = u.int_in(d["pto_used"], 0, 5000)
        if None in (tm, pa, pu) or pu > pa:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tenure_yrs": tm // 12,
            "pto_bal": pa - pu,
            "vested": tm >= 12,
        }

    def fn_render_hrpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["active"], 0, 10**6)
        lv = u.int_in(d["on_leave"], 0, 10**6)
        rq = u.int_in(d["open_reqs"], 0, 10**6)
        if None in (ac, lv, rq) or (ac + lv + rq) == 0:
            return u.inv(tid, "bad_input")
        auth = ac + lv + rq
        return {
            "task_id": tid,
            "status": "valid",
            "headcount": ac + lv,
            "authorized": auth,
            "vacancy_bps": u.div_he(rq * 10000, auth),
        }

    def fn_render_dbch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iv = u.int_in(d["inv_cnt"], 0, 10**5)
        rp = u.int_in(d["rpt_cnt"], 0, 10**5)
        lt = u.int_in(d["ltr_cnt"], 0, 10**5)
        mp = u.int_in(d["min_per_doc"], 1, 240)
        if None in (iv, rp, lt, mp):
            return u.inv(tid, "bad_input")
        docs = iv + rp + lt
        mins = docs * mp
        return {
            "task_id": tid,
            "status": "valid",
            "total_docs": docs,
            "total_min": mins,
            "hrs_ceil": (mins + 59) // 60 if mins > 0 else 0,
        }

    RENDER_FNS = {
        "onet-2672-verify-customer-order-correctness-checking": fn_render_over,
        "onet-2689-record-data-each-employee-addresses": fn_render_edat,
        "onet-2692-examine-employee-files-answer-inquiries": fn_render_einq,
        "onet-2697-compile-prepare-reports-documents-pertaining": fn_render_hrpt,
        "onet-2771-prepare-invoices-reports-memos-letters": fn_render_dbch,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_pchk3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 10000)
        ty = u.int_in(d["typos"], 0, 100000)
        fx = u.int_in(d["fixed"], 0, 100000)
        mo = u.int_in(d["max_open"], 0, 10000)
        if None in (pg, ty, fx, mo) or fx > ty:
            return u.inv(tid, "bad_input")
        op = ty - fx
        return {
            "task_id": tid,
            "status": "valid",
            "open_err": op,
            "err_per_100pg": u.div_he(op * 100, pg),
            "print_ready": op <= mo,
        }

    def fn_render_pfmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wd = u.int_in(d["words"], 1, 10**7)
        wp = u.int_in(d["words_pg"], 50, 2000)
        fg = u.int_in(d["figs"], 0, 1000)
        fp = u.int_in(d["fig_pg"], 1, 20)
        if None in (wd, wp, fg, fp):
            return u.inv(tid, "bad_input")
        txt_pg = (wd + wp - 1) // wp
        fig_p = (fg + fp - 1) // fp if fg > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "text_pages": txt_pg,
            "fig_pages": fig_p,
            "total_pages": txt_pg + fig_p,
        }

    def fn_render_dbdg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ys = u.int_in(d["ytd_spend"], 0, 10**12)
        me = u.int_in(d["mo_elap"], 1, 12)
        ab = u.int_in(d["ann_bdg"], 1, 10**12)
        if None in (ys, me, ab):
            return u.inv(tid, "bad_input")
        run_rate = u.div_he(ys * 12, me)
        return {
            "task_id": tid,
            "status": "valid",
            "run_rate": run_rate,
            "proj_var": run_rate - ab,
            "over_pace": run_rate > ab,
        }

    def fn_render_fres(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["proj_cost"], 1, 10**12)
        ch = u.int_in(d["cash_hand"], 0, 10**12)
        cl = u.int_in(d["credit_line"], 0, 10**12)
        if None in (pc, ch, cl):
            return u.inv(tid, "bad_input")
        avail = ch + cl
        short = max(0, pc - avail)
        return {
            "task_id": tid,
            "status": "valid",
            "total_avail": avail,
            "funding_gap": short,
            "fully_funded": short == 0,
        }

    def fn_render_drpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pd = u.int_in(d["past_due"], 1, 10**11)
        lb = u.int_in(d["late_bps"], 0, 5000)
        mf = u.int_in(d["min_fee"], 0, 10**8)
        if None in (pd, lb, mf):
            return u.inv(tid, "bad_input")
        pct_fee = u.div_he(pd * lb, 10000)
        fee = max(pct_fee, mf)
        return {
            "task_id": tid,
            "status": "valid",
            "late_fee": fee,
            "total_demand": pd + fee,
        }

    RENDER_FNS = {
        "onet-2815-check-preliminary-final-proofs-errors": fn_render_pchk3,
        "onet-3372-prepare-research-results-publication-form": fn_render_pfmt,
        "onet-3394-analyze-monthly-department-budgeting-accounting": fn_render_dbdg,
        "onet-3405-compile-analyze-accounting-records-data": fn_render_fres,
        "onet-3426-prepare-reports-send-customers-accounts": fn_render_drpt,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_tcol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        as_v = u.int_in(d["assessed"], 1, 10**12)
        cl = u.int_in(d["collected"], 0, 10**12)
        ic = u.int_in(d["inst_cnt"], 1, 120)
        if None in (as_v, cl, ic):
            return u.inv(tid, "bad_input")
        rem = max(0, as_v - cl)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining": rem,
            "per_inst": (rem + ic - 1) // ic if rem > 0 else 0,
            "settled": rem == 0,
        }

    def fn_render_tchg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ba = u.int_in(d["base_amt"], 1, 10**12)
        ob = u.int_in(d["old_bps"], 0, 6000)
        nb = u.int_in(d["new_bps"], 0, 6000)
        if None in (ba, ob, nb):
            return u.inv(tid, "bad_input")
        old_t = u.div_he(ba * ob, 10000)
        new_t = u.div_he(ba * nb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "old_tax": old_t,
            "new_tax": new_t,
            "impact": new_t - old_t,
        }

    def fn_render_clg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["calls"], 0, 1000)
        lt = u.int_in(d["letters"], 0, 1000)
        mc = u.int_in(d["min_contacts"], 1, 1000)
        if None in (cl, lt, mc):
            return u.inv(tid, "bad_input")
        tot = cl + lt
        return {
            "task_id": tid,
            "status": "valid",
            "total_contacts": tot,
            "shortfall": max(0, mc - tot),
            "threshold_met": tot >= mc,
        }

    def fn_render_dnot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        td = u.int_in(d["tax_due"], 1, 10**12)
        ml = u.int_in(d["mo_late"], 0, 120)
        pb = u.int_in(d["pen_bps_mo"], 0, 1000)
        cb = u.int_in(d["cap_bps"], 0, 5000)
        if None in (td, ml, pb, cb):
            return u.inv(tid, "bad_input")
        eff_bps = min(ml * pb, cb)
        pen = u.div_he(td * eff_bps, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": eff_bps,
            "penalty": pen,
            "total_due": td + pen,
        }

    def fn_render_onot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lb = u.int_in(d["liability"], 0, 10**12)
        pd = u.int_in(d["paid_amt"], 0, 10**12)
        if None in (lb, pd):
            return u.inv(tid, "bad_input")
        diff = pd - lb
        if diff > 0:
            act = "refund"
        elif diff < 0:
            act = "collect"
        else:
            act = "settled"
        return {
            "task_id": tid,
            "status": "valid",
            "delta": diff,
            "action": act,
            "abs_amt": abs(diff),
        }

    RENDER_FNS = {
        "onet-5288-collect-taxes-individuals-businesses-according": fn_render_tcol,
        "onet-5289-maintain-knowledge-tax-code-changes": fn_render_tchg,
        "onet-5290-maintain-records-each-case-contacts": fn_render_clg,
        "onet-5293-send-notices-taxpayers-accounts-delinquent": fn_render_dnot,
        "onet-5294-notify-taxpayers-any-overpayment-underpayment": fn_render_onot,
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
