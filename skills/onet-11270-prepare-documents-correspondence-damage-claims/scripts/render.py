#!/usr/bin/env python3
"""Deterministic renderer for onet-11270-prepare-documents-correspondence-damage-claims."""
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

    def fn_render_dmg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["claim_cents"], 1, 10**12)
        dd = u.int_in(d["deductible_cents"], 0, 10**12)
        cb = u.int_in(d["coverage_bps"], 0, 10000)
        cp = u.int_in(d["cap_cents"], 1, 10**12)
        if None in (cl, dd, cb, cp):
            return u.inv(tid, "bad_input")
        after_ded = max(0, cl - dd)
        covered = u.div_he(after_ded * cb, 10000)
        payout = min(covered, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "eligible_cents": after_ded,
            "payout_cents": payout,
            "capped": covered > cp,
        }

    def fn_render_lapp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["principal_cents"], 1, 10**13)
        of = u.int_in(d["orig_fee_bps"], 0, 2000)
        es = u.int_in(d["escrow_cents"], 0, 10**12)
        if None in (pr, of, es):
            return u.inv(tid, "bad_input")
        fee = u.div_he(pr * of, 10000)
        net_disb = pr - fee - es
        if net_disb < 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "orig_fee_cents": fee,
            "net_disburse_cents": net_disb,
        }

    def fn_render_lclose(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["docs_req"], 1, 500)
        ds = u.int_in(d["docs_signed"], 0, 500)
        nc = u.int_in(d["notary_cents"], 0, 10**9)
        rc = u.int_in(d["recording_cents"], 0, 10**9)
        if None in (dr, ds, nc, rc) or ds > dr:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned_docs": dr - ds,
            "closing_fees_cents": nc + rc,
            "ready_to_close": ds == dr,
        }

    def fn_render_collat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["loan_cents"], 1, 10**13)
        ac = u.int_in(d["appraised_cents"], 1, 10**13)
        hb = u.int_in(d["haircut_bps"], 0, 9000)
        ml = u.int_in(d["max_ltv_bps"], 1, 10000)
        if None in (lc, ac, hb, ml):
            return u.inv(tid, "bad_input")
        adj_val = u.div_he(ac * (10000 - hb), 10000)
        if adj_val < 1:
            return u.inv(tid, "bad_input")
        ltv = u.div_he(lc * 10000, adj_val)
        return {
            "task_id": tid,
            "status": "valid",
            "adjusted_value_cents": adj_val,
            "ltv_bps": ltv,
            "sufficient": ltv <= ml,
        }

    def fn_render_sdocs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["checks_cents"], 0, 10**13)
        sl = u.int_in(d["sales_cents"], 0, 10**13)
        bl = u.int_in(d["bills_cents"], 0, 10**13)
        lg = u.int_in(d["ledger_net_cents"], -10**13, 10**13)
        if None in (ch, sl, bl, lg):
            return u.inv(tid, "bad_input")
        src_net = sl - ch - bl
        var = src_net - lg
        return {
            "task_id": tid,
            "status": "valid",
            "source_net_cents": src_net,
            "variance_cents": var,
            "reconciled": var == 0,
        }

    RENDER_FNS = {
        "onet-11270-prepare-documents-correspondence-damage-claims": fn_render_dmg,
        "onet-11296-record-applications-loan-credit-loan": fn_render_lapp,
        "onet-11297-prepare-type-loan-applications-closing": fn_render_lclose,
        "onet-11300-check-value-customer-collateral-held": fn_render_collat,
        "onet-11401-read-source-documents-canceled-checks": fn_render_sdocs,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_catp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["list_cents"], 1, 10**10)
        db = u.int_in(d["disc_bps"], 0, 9999)
        qt = u.int_in(d["qty"], 1, 10**6)
        bd = u.int_in(d["budget_cents"], 1, 10**14)
        if None in (lc, db, qt, bd):
            return u.inv(tid, "bad_input")
        unit_net = u.div_he(lc * (10000 - db), 10000)
        tot = unit_net * qt
        return {
            "task_id": tid,
            "status": "valid",
            "unit_net_cents": unit_net,
            "total_cents": tot,
            "within_budget": tot <= bd,
        }

    def fn_render_delinq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["balance_cents"], 0, 10**13)
        dp = u.int_in(d["days_past_due"], 0, 3650)
        mb = u.int_in(d["min_bal_cents"], 1, 10**13)
        md = u.int_in(d["min_dpd"], 1, 3650)
        if None in (bl, dp, mb, md):
            return u.inv(tid, "bad_input")
        sel = (bl >= mb) and (dp >= md)
        bucket = "90+" if dp >= 90 else ("60-89" if dp >= 60 else ("30-59" if dp >= 30 else "0-29"))
        return {
            "task_id": tid,
            "status": "valid",
            "aging_bucket": bucket,
            "send_to_collections": sel,
        }

    def fn_render_cstmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["begin_cents"], -10**13, 10**13)
        ch = u.int_in(d["charges_cents"], 0, 10**13)
        cr = u.int_in(d["credits_cents"], 0, 10**13)
        pm = u.int_in(d["payments_cents"], 0, 10**13)
        if None in (bg, ch, cr, pm):
            return u.inv(tid, "bad_input")
        end_bal = bg + ch - cr - pm
        return {
            "task_id": tid,
            "status": "valid",
            "net_activity_cents": ch - cr - pm,
            "ending_balance_cents": end_bal,
            "credit_balance": end_bal < 0,
        }

    def fn_render_sbill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hr = u.int_in(d["hours"], 1, 10000)
        rt = u.int_in(d["rate_cents"], 1, 10**8)
        tb = u.int_in(d["tax_bps"], 0, 3000)
        pd = u.int_in(d["paid_cents"], 0, 10**13)
        if None in (hr, rt, tb, pd):
            return u.inv(tid, "bad_input")
        sub = hr * rt
        tax = u.div_he(sub * tb, 10000)
        tot = sub + tax
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_cents": sub,
            "tax_cents": tax,
            "total_cents": tot,
            "balance_due_cents": tot - pd,
            "paid_in_full": pd >= tot,
        }

    def fn_render_iauto(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["orders_cnt"], 1, 10**6)
        ac = u.int_in(d["auto_cnt"], 0, 10**6)
        ec = u.int_in(d["error_cnt"], 0, 10**6)
        ma = u.int_in(d["min_auto_bps"], 0, 10000)
        if None in (oc, ac, ec, ma) or ac > oc or ec > ac:
            return u.inv(tid, "bad_input")
        clean_auto = ac - ec
        stp_bps = u.div_he(clean_auto * 10000, oc)
        return {
            "task_id": tid,
            "status": "valid",
            "manual_cnt": oc - ac,
            "clean_auto_cnt": clean_auto,
            "stp_bps": stp_bps,
            "meets_sla": stp_bps >= ma,
        }

    RENDER_FNS = {
        "onet-1152-review-catalogs-industry-periodicals-directories": fn_render_catp,
        "onet-1256-review-individual-commercial-customer-files": fn_render_delinq,
        "onet-12874-prepare-periodic-accounting-statements-clients": fn_render_cstmt,
        "onet-13291-compute-prices-services-receive-payment": fn_render_sbill,
        "onet-15710-create-manage-automate-orders-invoices": fn_render_iauto,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_cdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["active_accts"], 1, 10**8)
        na = u.int_in(d["new_accts"], 0, 10**7)
        ca = u.int_in(d["churned_accts"], 0, 10**7)
        da = u.int_in(d["dup_accts"], 0, 10**7)
        if None in (ac, na, ca, da) or ca > ac or da > ac + na:
            return u.inv(tid, "bad_input")
        end_accts = ac + na - ca - da
        churn_bps = u.div_he(ca * 10000, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "ending_accts": end_accts,
            "net_change": end_accts - ac,
            "churn_bps": churn_bps,
        }

    def fn_render_wbuy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["seats"], 1, 100000)
        sm = u.int_in(d["seat_cents_mo"], 1, 10**8)
        ad = u.int_in(d["annual_disc_bps"], 0, 9000)
        bd = u.int_in(d["budget_cents"], 1, 10**14)
        if None in (st, sm, ad, bd):
            return u.inv(tid, "bad_input")
        gross_yr = st * sm * 12
        net_yr = u.div_he(gross_yr * (10000 - ad), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_annual_cents": gross_yr,
            "net_annual_cents": net_yr,
            "within_budget": net_yr <= bd,
        }

    def fn_render_ocalc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sb = u.int_in(d["subtotal_cents"], 1, 10**12)
        tb = u.int_in(d["tax_bps"], 0, 3000)
        sh = u.int_in(d["ship_cents"], 0, 10**9)
        fs = u.int_in(d["free_ship_cents"], 1, 10**12)
        if None in (sb, tb, sh, fs):
            return u.inv(tid, "bad_input")
        eff_ship = 0 if sb >= fs else sh
        tax = u.div_he(sb * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_cents": tax,
            "shipping_cents": eff_ship,
            "grand_total_cents": sb + tax + eff_ship,
            "free_shipping": eff_ship == 0,
        }

    def fn_render_pnl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["sales_cents"], 0, 10**14)
        ot = u.int_in(d["other_rev_cents"], 0, 10**14)
        cg = u.int_in(d["cogs_cents"], 0, 10**14)
        ox = u.int_in(d["opex_cents"], 0, 10**14)
        if None in (sl, ot, cg, ox) or sl + ot < 1:
            return u.inv(tid, "bad_input")
        rev = sl + ot
        gp = rev - cg
        net = gp - ox
        margin_bps = u.div_he(net * 10000, rev)
        return {
            "task_id": tid,
            "status": "valid",
            "total_rev_cents": rev,
            "gross_profit_cents": gp,
            "net_income_cents": net,
            "net_margin_bps": margin_bps,
        }

    def fn_render_anom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["expected_cents"], 1, 10**14)
        ac = u.int_in(d["actual_cents"], 0, 10**14)
        tb = u.int_in(d["tol_bps"], 0, 10000)
        if None in (ex, ac, tb):
            return u.inv(tid, "bad_input")
        diff = ac - ex
        dev_bps = u.div_he(diff * 10000, ex)
        return {
            "task_id": tid,
            "status": "valid",
            "variance_cents": diff,
            "dev_bps": dev_bps,
            "flagged": abs(dev_bps) > tb,
        }

    RENDER_FNS = {
        "onet-15711-create-maintain-database-customer-accounts": fn_render_cdb,
        "onet-15716-select-purchase-technical-web-services": fn_render_wbuy,
        "onet-15730-calculate-purchase-subtotals-taxes-shipping": fn_render_ocalc,
        "onet-15735-calculate-revenue-sales-expenses-financial": fn_render_pnl,
        "onet-16057-analyze-financial-data-detect-irregularities": fn_render_anom,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_fquote(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mi = u.int_in(d["miles"], 1, 100000)
        cm = u.int_in(d["cents_per_mile"], 1, 100000)
        fb = u.int_in(d["fuel_bps"], 0, 5000)
        ac = u.int_in(d["accessorial_cents"], 0, 10**9)
        if None in (mi, cm, fb, ac):
            return u.inv(tid, "bad_input")
        linehaul = mi * cm
        fuel = u.div_he(linehaul * fb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "linehaul_cents": linehaul,
            "fuel_cents": fuel,
            "total_cents": linehaul + fuel + ac,
        }

    def fn_render_pproc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rh = u.int_in(d["reg_hrs"], 0, 168)
        oh = u.int_in(d["ot_hrs"], 0, 168)
        rt = u.int_in(d["rate_cents"], 1, 10**7)
        dc = u.int_in(d["deduct_cents"], 0, 10**11)
        if None in (rh, oh, rt, dc):
            return u.inv(tid, "bad_input")
        gross = rh * rt + u.div_he(oh * rt * 3, 2)
        net = max(0, gross - dc)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": gross,
            "net_cents": net,
            "deduction_capped": dc > gross,
        }

    def fn_render_nhp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sal = u.int_in(d["annual_salary_cents"], 1, 10**12)
        pp = u.int_in(d["pay_periods"], 1, 52)
        fr = u.int_in(d["forms_req"], 1, 50)
        fd = u.int_in(d["forms_done"], 0, 50)
        if None in (sal, pp, fr, fd) or fd > fr:
            return u.inv(tid, "bad_input")
        per_period = u.div_he(sal, pp)
        return {
            "task_id": tid,
            "status": "valid",
            "per_period_cents": per_period,
            "pending_forms": fr - fd,
            "payroll_ready": fd == fr,
        }

    def fn_render_naud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        db = u.int_in(d["debits_cents"], 0, 10**14)
        cr = u.int_in(d["credits_cents"], 0, 10**14)
        cd = u.int_in(d["cash_drawer_cents"], 0, 10**12)
        pc = u.int_in(d["pos_cash_cents"], 0, 10**12)
        if None in (db, cr, cd, pc):
            return u.inv(tid, "bad_input")
        gl_diff = db - cr
        cash_diff = cd - pc
        return {
            "task_id": tid,
            "status": "valid",
            "gl_diff_cents": gl_diff,
            "cash_diff_cents": cash_diff,
            "audit_clean": (gl_diff == 0) and (cash_diff == 0),
        }

    def fn_render_hrd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        em = u.int_in(d["employees"], 1, 100000)
        i9 = u.int_in(d["i9_verified"], 0, 100000)
        w4 = u.int_in(d["w4_on_file"], 0, 100000)
        hb = u.int_in(d["handbook_signed"], 0, 100000)
        if None in (em, i9, w4, hb) or i9 > em or w4 > em or hb > em:
            return u.inv(tid, "bad_input")
        gaps = (em - i9) + (em - w4) + (em - hb)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_i9": em - i9,
            "missing_w4": em - w4,
            "total_gaps": gaps,
            "fully_compliant": gaps == 0,
        }

    RENDER_FNS = {
        "onet-17696-prepare-invoices-cost-quotations-freight": fn_render_fquote,
        "onet-18561-prepare-process-payroll": fn_render_pproc,
        "onet-18562-process-paperwork-new-employees-enter": fn_render_nhp,
        "onet-18566-perform-bookkeeping-balancing-accounts-conducting": fn_render_naud,
        "onet-18572-process-verify-maintain-personnel-documentation": fn_render_hrd,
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
