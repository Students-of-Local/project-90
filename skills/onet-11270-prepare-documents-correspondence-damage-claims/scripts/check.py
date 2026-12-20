#!/usr/bin/env python3
"""Clean-room independent verifier for onet-11270-prepare-documents-correspondence-damage-claims."""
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
  "onet-11270-prepare-documents-correspondence-damage-claims": "onet-11270-prepare-documents-correspondence-damage-claims",
  "onet-11296-record-applications-loan-credit-loan": "onet-11296-record-applications-loan-credit-loan",
  "onet-11297-prepare-type-loan-applications-closing": "onet-11297-prepare-type-loan-applications-closing",
  "onet-11300-check-value-customer-collateral-held": "onet-11300-check-value-customer-collateral-held",
  "onet-11401-read-source-documents-canceled-checks": "onet-11401-read-source-documents-canceled-checks",
  "onet-1152-review-catalogs-industry-periodicals-directories": "onet-1152-review-catalogs-industry-periodicals-directories",
  "onet-1256-review-individual-commercial-customer-files": "onet-1256-review-individual-commercial-customer-files",
  "onet-12874-prepare-periodic-accounting-statements-clients": "onet-12874-prepare-periodic-accounting-statements-clients",
  "onet-13291-compute-prices-services-receive-payment": "onet-13291-compute-prices-services-receive-payment",
  "onet-15710-create-manage-automate-orders-invoices": "onet-15710-create-manage-automate-orders-invoices",
  "onet-15711-create-maintain-database-customer-accounts": "onet-15711-create-maintain-database-customer-accounts",
  "onet-15716-select-purchase-technical-web-services": "onet-15716-select-purchase-technical-web-services",
  "onet-15730-calculate-purchase-subtotals-taxes-shipping": "onet-15730-calculate-purchase-subtotals-taxes-shipping",
  "onet-15735-calculate-revenue-sales-expenses-financial": "onet-15735-calculate-revenue-sales-expenses-financial",
  "onet-16057-analyze-financial-data-detect-irregularities": "onet-16057-analyze-financial-data-detect-irregularities",
  "onet-17696-prepare-invoices-cost-quotations-freight": "onet-17696-prepare-invoices-cost-quotations-freight",
  "onet-18561-prepare-process-payroll": "onet-18561-prepare-process-payroll",
  "onet-18562-process-paperwork-new-employees-enter": "onet-18562-process-paperwork-new-employees-enter",
  "onet-18566-perform-bookkeeping-balancing-accounts-conducting": "onet-18566-perform-bookkeeping-balancing-accounts-conducting",
  "onet-18572-process-verify-maintain-personnel-documentation": "onet-18572-process-verify-maintain-personnel-documentation"
}
REQ_FIELDS = {
  "onet-11270-prepare-documents-correspondence-damage-claims": [
    "claim_cents",
    "deductible_cents",
    "coverage_bps",
    "cap_cents"
  ],
  "onet-11296-record-applications-loan-credit-loan": [
    "principal_cents",
    "orig_fee_bps",
    "escrow_cents"
  ],
  "onet-11297-prepare-type-loan-applications-closing": [
    "docs_req",
    "docs_signed",
    "notary_cents",
    "recording_cents"
  ],
  "onet-11300-check-value-customer-collateral-held": [
    "loan_cents",
    "appraised_cents",
    "haircut_bps",
    "max_ltv_bps"
  ],
  "onet-11401-read-source-documents-canceled-checks": [
    "checks_cents",
    "sales_cents",
    "bills_cents",
    "ledger_net_cents"
  ],
  "onet-1152-review-catalogs-industry-periodicals-directories": [
    "list_cents",
    "disc_bps",
    "qty",
    "budget_cents"
  ],
  "onet-1256-review-individual-commercial-customer-files": [
    "balance_cents",
    "days_past_due",
    "min_bal_cents",
    "min_dpd"
  ],
  "onet-12874-prepare-periodic-accounting-statements-clients": [
    "begin_cents",
    "charges_cents",
    "credits_cents",
    "payments_cents"
  ],
  "onet-13291-compute-prices-services-receive-payment": [
    "hours",
    "rate_cents",
    "tax_bps",
    "paid_cents"
  ],
  "onet-15710-create-manage-automate-orders-invoices": [
    "orders_cnt",
    "auto_cnt",
    "error_cnt",
    "min_auto_bps"
  ],
  "onet-15711-create-maintain-database-customer-accounts": [
    "active_accts",
    "new_accts",
    "churned_accts",
    "dup_accts"
  ],
  "onet-15716-select-purchase-technical-web-services": [
    "seats",
    "seat_cents_mo",
    "annual_disc_bps",
    "budget_cents"
  ],
  "onet-15730-calculate-purchase-subtotals-taxes-shipping": [
    "subtotal_cents",
    "tax_bps",
    "ship_cents",
    "free_ship_cents"
  ],
  "onet-15735-calculate-revenue-sales-expenses-financial": [
    "sales_cents",
    "other_rev_cents",
    "cogs_cents",
    "opex_cents"
  ],
  "onet-16057-analyze-financial-data-detect-irregularities": [
    "expected_cents",
    "actual_cents",
    "tol_bps"
  ],
  "onet-17696-prepare-invoices-cost-quotations-freight": [
    "miles",
    "cents_per_mile",
    "fuel_bps",
    "accessorial_cents"
  ],
  "onet-18561-prepare-process-payroll": [
    "reg_hrs",
    "ot_hrs",
    "rate_cents",
    "deduct_cents"
  ],
  "onet-18562-process-paperwork-new-employees-enter": [
    "annual_salary_cents",
    "pay_periods",
    "forms_req",
    "forms_done"
  ],
  "onet-18566-perform-bookkeeping-balancing-accounts-conducting": [
    "debits_cents",
    "credits_cents",
    "cash_drawer_cents",
    "pos_cash_cents"
  ],
  "onet-18572-process-verify-maintain-personnel-documentation": [
    "employees",
    "i9_verified",
    "w4_on_file",
    "handbook_signed"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-11270-prepare-documents-correspondence-damage-claims": [
    "cap_cents",
    "claim_cents",
    "coverage_bps",
    "deductible_cents"
  ],
  "onet-11296-record-applications-loan-credit-loan": [
    "escrow_cents",
    "orig_fee_bps",
    "principal_cents"
  ],
  "onet-11297-prepare-type-loan-applications-closing": [
    "docs_req",
    "docs_signed",
    "notary_cents",
    "recording_cents"
  ],
  "onet-11300-check-value-customer-collateral-held": [
    "appraised_cents",
    "haircut_bps",
    "loan_cents",
    "max_ltv_bps"
  ],
  "onet-11401-read-source-documents-canceled-checks": [
    "bills_cents",
    "checks_cents",
    "ledger_net_cents",
    "sales_cents"
  ],
  "onet-1152-review-catalogs-industry-periodicals-directories": [
    "budget_cents",
    "disc_bps",
    "list_cents",
    "qty"
  ],
  "onet-1256-review-individual-commercial-customer-files": [
    "balance_cents",
    "days_past_due",
    "min_bal_cents",
    "min_dpd"
  ],
  "onet-12874-prepare-periodic-accounting-statements-clients": [
    "begin_cents",
    "charges_cents",
    "credits_cents",
    "payments_cents"
  ],
  "onet-13291-compute-prices-services-receive-payment": [
    "hours",
    "paid_cents",
    "rate_cents",
    "tax_bps"
  ],
  "onet-15710-create-manage-automate-orders-invoices": [
    "auto_cnt",
    "error_cnt",
    "min_auto_bps",
    "orders_cnt"
  ],
  "onet-15711-create-maintain-database-customer-accounts": [
    "active_accts",
    "churned_accts",
    "dup_accts",
    "new_accts"
  ],
  "onet-15716-select-purchase-technical-web-services": [
    "annual_disc_bps",
    "budget_cents",
    "seat_cents_mo",
    "seats"
  ],
  "onet-15730-calculate-purchase-subtotals-taxes-shipping": [
    "free_ship_cents",
    "ship_cents",
    "subtotal_cents",
    "tax_bps"
  ],
  "onet-15735-calculate-revenue-sales-expenses-financial": [
    "cogs_cents",
    "opex_cents",
    "other_rev_cents",
    "sales_cents"
  ],
  "onet-16057-analyze-financial-data-detect-irregularities": [
    "actual_cents",
    "expected_cents",
    "tol_bps"
  ],
  "onet-17696-prepare-invoices-cost-quotations-freight": [
    "accessorial_cents",
    "cents_per_mile",
    "fuel_bps",
    "miles"
  ],
  "onet-18561-prepare-process-payroll": [
    "deduct_cents",
    "ot_hrs",
    "rate_cents",
    "reg_hrs"
  ],
  "onet-18562-process-paperwork-new-employees-enter": [
    "annual_salary_cents",
    "forms_done",
    "forms_req",
    "pay_periods"
  ],
  "onet-18566-perform-bookkeeping-balancing-accounts-conducting": [
    "cash_drawer_cents",
    "credits_cents",
    "debits_cents",
    "pos_cash_cents"
  ],
  "onet-18572-process-verify-maintain-personnel-documentation": [
    "employees",
    "handbook_signed",
    "i9_verified",
    "w4_on_file"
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

    def fn_check_dmg(tid, d, u):
        def he(n, q):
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
        c = u.int_in(d["claim_cents"], 1, 10**12)
        ded = u.int_in(d["deductible_cents"], 0, 10**12)
        bps = u.int_in(d["coverage_bps"], 0, 10000)
        lim = u.int_in(d["cap_cents"], 1, 10**12)
        if any(x is None for x in (c, ded, bps, lim)):
            return u.inv(tid, "bad_input")
        elig = c - ded if c > ded else 0
        raw = he(elig * bps, 10000)
        pay = lim if raw > lim else raw
        return {
            "task_id": tid,
            "status": "valid",
            "eligible_cents": elig,
            "payout_cents": pay,
            "capped": raw > lim,
        }

    def fn_check_lapp(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["principal_cents"], 1, 10**13)
        fb = u.int_in(d["orig_fee_bps"], 0, 2000)
        ec = u.int_in(d["escrow_cents"], 0, 10**12)
        if any(v is None for v in (p, fb, ec)):
            return u.inv(tid, "bad_input")
        f = bankers(p * fb, 10000)
        out = p - f - ec
        if out < 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "orig_fee_cents": f,
            "net_disburse_cents": out,
        }

    def fn_check_lclose(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tot = u.int_in(d["docs_req"], 1, 500)
        ok = u.int_in(d["docs_signed"], 0, 500)
        not_c = u.int_in(d["notary_cents"], 0, 10**9)
        rec_c = u.int_in(d["recording_cents"], 0, 10**9)
        if any(x is None for x in (tot, ok, not_c, rec_c)) or ok > tot:
            return u.inv(tid, "bad_input")
        rem = tot - ok
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned_docs": rem,
            "closing_fees_cents": sum((not_c, rec_c)),
            "ready_to_close": rem == 0,
        }

    def fn_check_collat(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["loan_cents"], 1, 10**13)
        ap = u.int_in(d["appraised_cents"], 1, 10**13)
        hc = u.int_in(d["haircut_bps"], 0, 9000)
        cap = u.int_in(d["max_ltv_bps"], 1, 10000)
        if any(v is None for v in (ln, ap, hc, cap)):
            return u.inv(tid, "bad_input")
        net_v = he(ap * (10000 - hc), 10000)
        if net_v <= 0:
            return u.inv(tid, "bad_input")
        ratio = he(ln * 10000, net_v)
        return {
            "task_id": tid,
            "status": "valid",
            "adjusted_value_cents": net_v,
            "ltv_bps": ratio,
            "sufficient": ratio <= cap,
        }

    def fn_check_sdocs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["checks_cents"], 0, 10**13)
        s = u.int_in(d["sales_cents"], 0, 10**13)
        b = u.int_in(d["bills_cents"], 0, 10**13)
        l = u.int_in(d["ledger_net_cents"], -10**13, 10**13)
        if any(v is None for v in (c, s, b, l)):
            return u.inv(tid, "bad_input")
        outflow = c + b
        net = s - outflow
        diff = net - l
        return {
            "task_id": tid,
            "status": "valid",
            "source_net_cents": net,
            "variance_cents": diff,
            "reconciled": diff == 0,
        }

    CHECK_FNS = {
        "onet-11270-prepare-documents-correspondence-damage-claims": fn_check_dmg,
        "onet-11296-record-applications-loan-credit-loan": fn_check_lapp,
        "onet-11297-prepare-type-loan-applications-closing": fn_check_lclose,
        "onet-11300-check-value-customer-collateral-held": fn_check_collat,
        "onet-11401-read-source-documents-canceled-checks": fn_check_sdocs,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_catp(tid, d, u):
        def he(n, q):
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
        p = u.int_in(d["list_cents"], 1, 10**10)
        dc = u.int_in(d["disc_bps"], 0, 9999)
        n = u.int_in(d["qty"], 1, 10**6)
        cap = u.int_in(d["budget_cents"], 1, 10**14)
        if any(x is None for x in (p, dc, n, cap)):
            return u.inv(tid, "bad_input")
        net = he(p * (10000 - dc), 10000)
        ext = net * n
        return {
            "task_id": tid,
            "status": "valid",
            "unit_net_cents": net,
            "total_cents": ext,
            "within_budget": ext <= cap,
        }

    def fn_check_delinq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        bal = u.int_in(d["balance_cents"], 0, 10**13)
        days = u.int_in(d["days_past_due"], 0, 3650)
        fl_b = u.int_in(d["min_bal_cents"], 1, 10**13)
        fl_d = u.int_in(d["min_dpd"], 1, 3650)
        if any(v is None for v in (bal, days, fl_b, fl_d)):
            return u.inv(tid, "bad_input")
        if days < 30:
            bkt = "0-29"
        elif days < 60:
            bkt = "30-59"
        elif days < 90:
            bkt = "60-89"
        else:
            bkt = "90+"
        return {
            "task_id": tid,
            "status": "valid",
            "aging_bucket": bkt,
            "send_to_collections": bal >= fl_b and days >= fl_d,
        }

    def fn_check_cstmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b0 = u.int_in(d["begin_cents"], -10**13, 10**13)
        add = u.int_in(d["charges_cents"], 0, 10**13)
        red = u.int_in(d["credits_cents"], 0, 10**13)
        pay = u.int_in(d["payments_cents"], 0, 10**13)
        if any(x is None for x in (b0, add, red, pay)):
            return u.inv(tid, "bad_input")
        delta = add - (red + pay)
        b1 = b0 + delta
        return {
            "task_id": tid,
            "status": "valid",
            "net_activity_cents": delta,
            "ending_balance_cents": b1,
            "credit_balance": b1 < 0,
        }

    def fn_check_sbill(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hours"], 1, 10000)
        r = u.int_in(d["rate_cents"], 1, 10**8)
        t = u.int_in(d["tax_bps"], 0, 3000)
        p = u.int_in(d["paid_cents"], 0, 10**13)
        if any(v is None for v in (h, r, t, p)):
            return u.inv(tid, "bad_input")
        base = h * r
        tx = bankers(base * t, 10000)
        due = base + tx
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_cents": base,
            "tax_cents": tx,
            "total_cents": due,
            "balance_due_cents": due - p,
            "paid_in_full": p >= due,
        }

    def fn_check_iauto(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["orders_cnt"], 1, 10**6)
        a = u.int_in(d["auto_cnt"], 0, 10**6)
        e = u.int_in(d["error_cnt"], 0, 10**6)
        fl = u.int_in(d["min_auto_bps"], 0, 10000)
        if any(v is None for v in (n, a, e, fl)) or a > n or e > a:
            return u.inv(tid, "bad_input")
        ok_a = a - e
        bps = he(ok_a * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "manual_cnt": n - a,
            "clean_auto_cnt": ok_a,
            "stp_bps": bps,
            "meets_sla": bps >= fl,
        }

    CHECK_FNS = {
        "onet-1152-review-catalogs-industry-periodicals-directories": fn_check_catp,
        "onet-1256-review-individual-commercial-customer-files": fn_check_delinq,
        "onet-12874-prepare-periodic-accounting-statements-clients": fn_check_cstmt,
        "onet-13291-compute-prices-services-receive-payment": fn_check_sbill,
        "onet-15710-create-manage-automate-orders-invoices": fn_check_iauto,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_cdb(tid, d, u):
        def he(n, q):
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
        a0 = u.int_in(d["active_accts"], 1, 10**8)
        nw = u.int_in(d["new_accts"], 0, 10**7)
        ch = u.int_in(d["churned_accts"], 0, 10**7)
        dp = u.int_in(d["dup_accts"], 0, 10**7)
        if any(x is None for x in (a0, nw, ch, dp)) or ch > a0 or dp > a0 + nw:
            return u.inv(tid, "bad_input")
        delta = nw - ch - dp
        return {
            "task_id": tid,
            "status": "valid",
            "ending_accts": a0 + delta,
            "net_change": delta,
            "churn_bps": he(ch * 10000, a0),
        }

    def fn_check_wbuy(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["seats"], 1, 100000)
        mo = u.int_in(d["seat_cents_mo"], 1, 10**8)
        db = u.int_in(d["annual_disc_bps"], 0, 9000)
        cap = u.int_in(d["budget_cents"], 1, 10**14)
        if any(v is None for v in (n, mo, db, cap)):
            return u.inv(tid, "bad_input")
        yr = 12 * n * mo
        net = bankers(yr * (10000 - db), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_annual_cents": yr,
            "net_annual_cents": net,
            "within_budget": net <= cap,
        }

    def fn_check_ocalc(tid, d, u):
        def he(n, q):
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
        sub = u.int_in(d["subtotal_cents"], 1, 10**12)
        rate = u.int_in(d["tax_bps"], 0, 3000)
        shp = u.int_in(d["ship_cents"], 0, 10**9)
        thr = u.int_in(d["free_ship_cents"], 1, 10**12)
        if any(x is None for x in (sub, rate, shp, thr)):
            return u.inv(tid, "bad_input")
        s_fee = 0 if sub >= thr else shp
        tx = he(sub * rate, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_cents": tx,
            "shipping_cents": s_fee,
            "grand_total_cents": sum((sub, tx, s_fee)),
            "free_shipping": s_fee == 0,
        }

    def fn_check_pnl(tid, d, u):
        def round_he(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sales_cents"], 0, 10**14)
        o = u.int_in(d["other_rev_cents"], 0, 10**14)
        c = u.int_in(d["cogs_cents"], 0, 10**14)
        x = u.int_in(d["opex_cents"], 0, 10**14)
        if any(v is None for v in (s, o, c, x)) or s + o == 0:
            return u.inv(tid, "bad_input")
        tot = s + o
        gross = tot - c
        ebit = gross - x
        return {
            "task_id": tid,
            "status": "valid",
            "total_rev_cents": tot,
            "gross_profit_cents": gross,
            "net_income_cents": ebit,
            "net_margin_bps": round_he(ebit * 10000, tot),
        }

    def fn_check_anom(tid, d, u):
        def round_he(n, q):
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
        e = u.int_in(d["expected_cents"], 1, 10**14)
        a = u.int_in(d["actual_cents"], 0, 10**14)
        t = u.int_in(d["tol_bps"], 0, 10000)
        if any(v is None for v in (e, a, t)):
            return u.inv(tid, "bad_input")
        delta = a - e
        bps = round_he(delta * 10000, e)
        return {
            "task_id": tid,
            "status": "valid",
            "variance_cents": delta,
            "dev_bps": bps,
            "flagged": bps > t or bps < -t,
        }

    CHECK_FNS = {
        "onet-15711-create-maintain-database-customer-accounts": fn_check_cdb,
        "onet-15716-select-purchase-technical-web-services": fn_check_wbuy,
        "onet-15730-calculate-purchase-subtotals-taxes-shipping": fn_check_ocalc,
        "onet-15735-calculate-revenue-sales-expenses-financial": fn_check_pnl,
        "onet-16057-analyze-financial-data-detect-irregularities": fn_check_anom,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_fquote(tid, d, u):
        def he(n, q):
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
        m = u.int_in(d["miles"], 1, 100000)
        r = u.int_in(d["cents_per_mile"], 1, 100000)
        f = u.int_in(d["fuel_bps"], 0, 5000)
        a = u.int_in(d["accessorial_cents"], 0, 10**9)
        if any(x is None for x in (m, r, f, a)):
            return u.inv(tid, "bad_input")
        lh = m * r
        fsc = he(lh * f, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "linehaul_cents": lh,
            "fuel_cents": fsc,
            "total_cents": sum((lh, fsc, a)),
        }

    def fn_check_pproc(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reg_hrs"], 0, 168)
        o = u.int_in(d["ot_hrs"], 0, 168)
        rt = u.int_in(d["rate_cents"], 1, 10**7)
        dd = u.int_in(d["deduct_cents"], 0, 10**11)
        if any(v is None for v in (r, o, rt, dd)):
            return u.inv(tid, "bad_input")
        g = r * rt + bankers(3 * o * rt, 2)
        n = g - dd if g > dd else 0
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": g,
            "net_cents": n,
            "deduction_capped": dd > g,
        }

    def fn_check_nhp(tid, d, u):
        def he(n, q):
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
        s = u.int_in(d["annual_salary_cents"], 1, 10**12)
        p = u.int_in(d["pay_periods"], 1, 52)
        r = u.int_in(d["forms_req"], 1, 50)
        dn = u.int_in(d["forms_done"], 0, 50)
        if any(x is None for x in (s, p, r, dn)) or dn > r:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "per_period_cents": he(s, p),
            "pending_forms": r - dn,
            "payroll_ready": dn == r,
        }

    def fn_check_naud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["debits_cents"], 0, 10**14)
        cr = u.int_in(d["credits_cents"], 0, 10**14)
        dw = u.int_in(d["cash_drawer_cents"], 0, 10**12)
        ps = u.int_in(d["pos_cash_cents"], 0, 10**12)
        if any(v is None for v in (dr, cr, dw, ps)):
            return u.inv(tid, "bad_input")
        g = dr - cr
        c = dw - ps
        return {
            "task_id": tid,
            "status": "valid",
            "gl_diff_cents": g,
            "cash_diff_cents": c,
            "audit_clean": g == 0 and c == 0,
        }

    def fn_check_hrd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["employees"], 1, 100000)
        a = u.int_in(d["i9_verified"], 0, 100000)
        b = u.int_in(d["w4_on_file"], 0, 100000)
        c = u.int_in(d["handbook_signed"], 0, 100000)
        if any(v is None for v in (n, a, b, c)) or max(a, b, c) > n:
            return u.inv(tid, "bad_input")
        m1 = n - a
        m2 = n - b
        tot = m1 + m2 + (n - c)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_i9": m1,
            "missing_w4": m2,
            "total_gaps": tot,
            "fully_compliant": tot == 0,
        }

    CHECK_FNS = {
        "onet-17696-prepare-invoices-cost-quotations-freight": fn_check_fquote,
        "onet-18561-prepare-process-payroll": fn_check_pproc,
        "onet-18562-process-paperwork-new-employees-enter": fn_check_nhp,
        "onet-18566-perform-bookkeeping-balancing-accounts-conducting": fn_check_naud,
        "onet-18572-process-verify-maintain-personnel-documentation": fn_check_hrd,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare documents and correspondence": "onet-11270-prepare-documents-correspondence-damage-claims",
  "Record applications for loan and credit, loan information, and disbursements of funds, using computers": "onet-11296-record-applications-loan-credit-loan",
  "Prepare and type loan applications, closing documents, legal documents, letters, forms, government notices": "onet-11297-prepare-type-loan-applications-closing",
  "Check value of customer collateral to be held as loan security": "onet-11300-check-value-customer-collateral-held",
  "Read source documents such as canceled checks, sales reports, or bills": "onet-11401-read-source-documents-canceled-checks",
  "Review catalogs, industry periodicals, directories, trade journals": "onet-1152-review-catalogs-industry-periodicals-directories",
  "Review individual or commercial customer files to identify and select delinquent accounts for collection": "onet-1256-review-individual-commercial-customer-files",
  "Prepare periodic accounting statements for clients": "onet-12874-prepare-periodic-accounting-statements-clients",
  "Compute prices for services and receive payment, or provide supervisors with billing information": "onet-13291-compute-prices-services-receive-payment",
  "Create, manage, or automate orders or invoices, using order management or invoicing software": "onet-15710-create-manage-automate-orders-invoices",
  "Create or maintain database of customer accounts": "onet-15711-create-maintain-database-customer-accounts",
  "Select and purchase technical web services": "onet-15716-select-purchase-technical-web-services",
  "Calculate purchase subtotals, taxes, and shipping costs for submission to customers": "onet-15730-calculate-purchase-subtotals-taxes-shipping",
  "Calculate revenue, sales, and expenses, using financial accounting or spreadsheet software": "onet-15735-calculate-revenue-sales-expenses-financial",
  "Analyze financial data to detect irregularities in areas such as billing trends, financial relationships": "onet-16057-analyze-financial-data-detect-irregularities",
  "Prepare invoices or cost quotations for freight transportation": "onet-17696-prepare-invoices-cost-quotations-freight",
  "Prepare and process payroll information": "onet-18561-prepare-process-payroll",
  "Process paperwork for new employees and enter employee information into the payroll system": "onet-18562-process-paperwork-new-employees-enter",
  "Perform bookkeeping activities, such as balancing accounts and conducting nightly audits": "onet-18566-perform-bookkeeping-balancing-accounts-conducting",
  "Process, verify, and maintain personnel related documentation": "onet-18572-process-verify-maintain-personnel-documentation"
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
