#!/usr/bin/env python3
"""Deterministic renderer for fin-gl-toast-pos-delivery-3p."""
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
  "fin-gl-toast-pos-delivery-3p": "fin-gl-toast-pos-delivery-3p",
  "fin-gl-undeposited-funds-age": "fin-gl-undeposited-funds-age",
  "fin-gl-utp-asc740-10-reserve": "fin-gl-utp-asc740-10-reserve",
  "fin-gl-warranty-reserve-asc460": "fin-gl-warranty-reserve-asc460",
  "fin-gl-wip-job-cost-rollforward": "fin-gl-wip-job-cost-rollforward",
  "fin-gl-yearend-closing-re-je": "fin-gl-yearend-closing-re-je",
  "fin-lease-asc842-5-criteria-test": "fin-lease-asc842-5-criteria-test",
  "fin-lease-asc842-5yr-maturity": "fin-lease-asc842-5yr-maturity",
  "fin-lease-asc842-build-to-suit": "fin-lease-asc842-build-to-suit",
  "fin-lease-asc842-curr-noncurr": "fin-lease-asc842-curr-noncurr",
  "fin-lease-asc842-early-term-exit": "fin-lease-asc842-early-term-exit",
  "fin-lease-asc842-embedded-check": "fin-lease-asc842-embedded-check",
  "fin-lease-asc842-evergreen-notice": "fin-lease-asc842-evergreen-notice",
  "fin-lease-asc842-finance-sched": "fin-lease-asc842-finance-sched",
  "fin-lease-asc842-fleet-pool-adj": "fin-lease-asc842-fleet-pool-adj",
  "fin-lease-asc842-fx-foreign-rou": "fin-lease-asc842-fx-foreign-rou",
  "fin-lease-asc842-holdover-term": "fin-lease-asc842-holdover-term",
  "fin-lease-asc842-idc-vs-legal-exp": "fin-lease-asc842-idc-vs-legal-exp",
  "fin-lease-asc842-mod-remeasure": "fin-lease-asc842-mod-remeasure",
  "fin-lease-asc842-nonlease-split": "fin-lease-asc842-nonlease-split"
}
REQ_FIELDS = {
  "fin-gl-toast-pos-delivery-3p": [
    "cash_cents",
    "card_cents",
    "dd_gross",
    "dd_comm",
    "dd_promo",
    "ue_gross",
    "ue_comm",
    "ue_promo",
    "tax_cents",
    "tips_cents"
  ],
  "fin-gl-undeposited-funds-age": [
    "batch_id",
    "sale_date",
    "as_of_date",
    "clearing_cents",
    "bank_cents"
  ],
  "fin-gl-utp-asc740-10-reserve": [
    "outcomes",
    "as_of_date",
    "statute_end",
    "interest_bps",
    "penalty_bps"
  ],
  "fin-gl-warranty-reserve-asc460": [
    "begin_reserve",
    "warranty_sales",
    "accrual_bps",
    "parts_cents",
    "labor_cents",
    "est_change"
  ],
  "fin-gl-wip-job-cost-rollforward": [
    "job_id",
    "begin_wip",
    "material",
    "labor",
    "overhead",
    "completed"
  ],
  "fin-gl-yearend-closing-re-je": [
    "revenue_cents",
    "cogs_cents",
    "opex_cents",
    "tax_cents",
    "dividends_cents"
  ],
  "fin-lease-asc842-5-criteria-test": [
    "title_transfer",
    "bargain_purchase_option",
    "lease_term_months",
    "economic_life_months",
    "pv_payments_cents",
    "fair_value_cents",
    "specialized_asset"
  ],
  "fin-lease-asc842-5yr-maturity": [
    "year1_cents",
    "year2_cents",
    "year3_cents",
    "year4_cents",
    "year5_cents",
    "thereafter_cents",
    "imputed_interest_cents",
    "bs_liability_cents"
  ],
  "fin-lease-asc842-build-to-suit": [
    "lessee_controls_construction",
    "lessee_bears_cost_overruns",
    "lessee_legal_title",
    "lessor_funding_cents",
    "construction_cost_cents"
  ],
  "fin-lease-asc842-curr-noncurr": [
    "leases"
  ],
  "fin-lease-asc842-early-term-exit": [
    "rou_asset_cents",
    "lease_liability_cents",
    "termination_penalty_cents",
    "effective_date"
  ],
  "fin-lease-asc842-embedded-check": [
    "identified_asset",
    "substitution_right",
    "economic_control",
    "total_contract_cents",
    "nonlease_service_cents",
    "discount_rate_bps"
  ],
  "fin-lease-asc842-evergreen-notice": [
    "start_date",
    "as_of_date",
    "term_months",
    "renewal_months",
    "notice_days",
    "monthly_payment_cents"
  ],
  "fin-lease-asc842-finance-sched": [
    "lease_liability_cents",
    "rou_asset_cents",
    "annual_rate_bps",
    "term_months",
    "useful_life_months",
    "monthly_payment_cents",
    "bpo_or_title_transfer"
  ],
  "fin-lease-asc842-fleet-pool-adj": [
    "portfolio_liability_cents",
    "individual_liability_pv_cents",
    "portfolio_rou_cents",
    "individual_rou_pv_cents"
  ],
  "fin-lease-asc842-fx-foreign-rou": [
    "currency",
    "liability_fc_cents",
    "rou_asset_fc_cents",
    "commence_fx_micro",
    "closing_fx_micro"
  ],
  "fin-lease-asc842-holdover-term": [
    "monthly_rent_cents",
    "unamortized_lhi_cents",
    "lhi_remaining_months",
    "notice_months"
  ],
  "fin-lease-asc842-idc-vs-legal-exp": [
    "broker_commission_cents",
    "signing_commission_cents",
    "internal_legal_cents"
  ],
  "fin-lease-asc842-mod-remeasure": [
    "old_liability_cents",
    "old_rou_cents",
    "new_liability_cents",
    "retained_bps"
  ],
  "fin-lease-asc842-nonlease-split": [
    "total_consideration_cents",
    "lease_ssp_cents",
    "maintenance_ssp_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-gl-toast-pos-delivery-3p": [
    "card_cents",
    "cash_cents",
    "dd_comm",
    "dd_gross",
    "dd_promo",
    "tax_cents",
    "tips_cents",
    "ue_comm",
    "ue_gross",
    "ue_promo"
  ],
  "fin-gl-undeposited-funds-age": [
    "as_of_date",
    "bank_cents",
    "batch_id",
    "clearing_cents",
    "deposit_date",
    "sale_date"
  ],
  "fin-gl-utp-asc740-10-reserve": [
    "as_of_date",
    "interest_bps",
    "outcomes",
    "penalty_bps",
    "statute_end"
  ],
  "fin-gl-warranty-reserve-asc460": [
    "accrual_bps",
    "begin_reserve",
    "est_change",
    "labor_cents",
    "parts_cents",
    "warranty_sales"
  ],
  "fin-gl-wip-job-cost-rollforward": [
    "begin_wip",
    "completed",
    "job_id",
    "labor",
    "material",
    "overhead"
  ],
  "fin-gl-yearend-closing-re-je": [
    "cogs_cents",
    "dividends_cents",
    "opex_cents",
    "revenue_cents",
    "tax_cents"
  ],
  "fin-lease-asc842-5-criteria-test": [
    "bargain_purchase_option",
    "economic_life_months",
    "fair_value_cents",
    "lease_term_months",
    "pv_payments_cents",
    "specialized_asset",
    "title_transfer"
  ],
  "fin-lease-asc842-5yr-maturity": [
    "bs_liability_cents",
    "imputed_interest_cents",
    "thereafter_cents",
    "year1_cents",
    "year2_cents",
    "year3_cents",
    "year4_cents",
    "year5_cents"
  ],
  "fin-lease-asc842-build-to-suit": [
    "construction_cost_cents",
    "lessee_bears_cost_overruns",
    "lessee_controls_construction",
    "lessee_legal_title",
    "lessor_funding_cents"
  ],
  "fin-lease-asc842-curr-noncurr": [
    "leases"
  ],
  "fin-lease-asc842-early-term-exit": [
    "effective_date",
    "lease_liability_cents",
    "rou_asset_cents",
    "termination_penalty_cents"
  ],
  "fin-lease-asc842-embedded-check": [
    "discount_rate_bps",
    "economic_control",
    "identified_asset",
    "nonlease_service_cents",
    "substitution_right",
    "total_contract_cents"
  ],
  "fin-lease-asc842-evergreen-notice": [
    "as_of_date",
    "monthly_payment_cents",
    "notice_days",
    "renewal_months",
    "start_date",
    "term_months"
  ],
  "fin-lease-asc842-finance-sched": [
    "annual_rate_bps",
    "bpo_or_title_transfer",
    "lease_liability_cents",
    "monthly_payment_cents",
    "rou_asset_cents",
    "term_months",
    "useful_life_months"
  ],
  "fin-lease-asc842-fleet-pool-adj": [
    "individual_liability_pv_cents",
    "individual_rou_pv_cents",
    "portfolio_liability_cents",
    "portfolio_rou_cents"
  ],
  "fin-lease-asc842-fx-foreign-rou": [
    "closing_fx_micro",
    "commence_fx_micro",
    "currency",
    "liability_fc_cents",
    "rou_asset_fc_cents"
  ],
  "fin-lease-asc842-holdover-term": [
    "lhi_remaining_months",
    "monthly_rent_cents",
    "notice_months",
    "unamortized_lhi_cents"
  ],
  "fin-lease-asc842-idc-vs-legal-exp": [
    "broker_commission_cents",
    "internal_legal_cents",
    "signing_commission_cents"
  ],
  "fin-lease-asc842-mod-remeasure": [
    "new_liability_cents",
    "old_liability_cents",
    "old_rou_cents",
    "retained_bps"
  ],
  "fin-lease-asc842-nonlease-split": [
    "lease_ssp_cents",
    "maintenance_ssp_cents",
    "total_consideration_cents"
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
        return _H.need(tid, list(req))
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k != jf and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _r_fin_gl_toast_pos_delivery_3p(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    req = (
        "cash_cents", "card_cents", "dd_gross", "dd_comm", "dd_promo",
        "ue_gross", "ue_comm", "ue_promo", "tax_cents", "tips_cents",
    )
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    x = {}
    for k in req:
        v = u.int_in(d[k], 0, 10**12)
        if v is None:
            return u.inv(tid, "BAD_INPUT")
        x[k] = v
    dd_net = x["dd_gross"] - x["dd_comm"] - x["dd_promo"]
    ue_net = x["ue_gross"] - x["ue_comm"] - x["ue_promo"]
    if dd_net < 0 or ue_net < 0:
        return u.inv(tid, "BAD_INPUT")
    dine = x["cash_cents"] + x["card_cents"]
    sales = dine + x["dd_gross"] + x["ue_gross"]
    fees = x["dd_comm"] + x["dd_promo"] + x["ue_comm"] + x["ue_promo"]
    clearing = dine + dd_net + ue_net
    return {
        "task_id": tid, "status": "valid",
        "dine_in_total_cents": dine,
        "doordash_net_cents": dd_net,
        "ubereats_net_cents": ue_net,
        "marketplace_net_cents": dd_net + ue_net,
        "total_sales_cents": sales,
        "total_fees_cents": fees,
        "sales_tax_cents": x["tax_cents"],
        "clearing_deposit_cents": clearing,
        "tip_je_cents": x["tips_cents"],
        "total_collected_cents": clearing + x["tax_cents"],
    }

def _r_fin_gl_undeposited_funds_age(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    req = ("batch_id", "sale_date", "as_of_date", "clearing_cents", "bank_cents")
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    if u.str_id(d["batch_id"]) is None:
        return u.inv(tid, "BAD_INPUT")
    sale = u.parse_date(d["sale_date"])
    asof = u.parse_date(d["as_of_date"])
    clearing = u.int_in(d["clearing_cents"], 0, 10**12)
    bank = u.int_in(d["bank_cents"], 0, 10**12)
    if sale is None or asof is None or clearing is None or bank is None:
        return u.inv(tid, "BAD_INPUT")
    if asof < sale or bank > clearing:
        return u.inv(tid, "BAD_INPUT")
    dep = None
    raw_dep = d.get("deposit_date")
    if raw_dep is not None and raw_dep != "":
        dep = u.parse_date(raw_dep)
        if dep is None or dep < sale or dep > asof:
            return u.inv(tid, "BAD_INPUT")

    def bdays(a, b):
        s = a.toordinal()
        e = b.toordinal()
        if e <= s:
            return 0
        weeks, rem = divmod(e - s, 7)
        n = weeks * 5
        wd = a.weekday()
        for i in range(1, rem + 1):
            if (wd + i) % 7 < 5:
                n += 1
        return n

    open_amt = clearing - bank
    if dep is None:
        age = bdays(sale, asof)
        aged = open_amt > 0 and age > 3
    elif open_amt > 0:
        age = bdays(sale, asof)
        aged = age > 3
    else:
        age = bdays(sale, dep)
        aged = False
    return {
        "task_id": tid, "status": "valid",
        "clearing_debit_cents": clearing,
        "bank_credit_cents": bank,
        "open_cents": open_amt,
        "age_business_days": age,
        "aged_flag": aged,
        "aged_over_3_cents": open_amt if aged else 0,
        "has_deposit": dep is not None,
    }

def _r_fin_gl_utp_asc740_10_reserve(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    req = ("outcomes", "as_of_date", "statute_end", "interest_bps", "penalty_bps")
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    asof = u.parse_date(d["as_of_date"])
    end = u.parse_date(d["statute_end"])
    ir = u.int_in(d["interest_bps"], 0, 10000)
    pr = u.int_in(d["penalty_bps"], 0, 10000)
    if asof is None or end is None or ir is None or pr is None:
        return u.inv(tid, "BAD_INPUT")
    o = d["outcomes"]
    if not isinstance(o, list) or len(o) == 0:
        return u.inv(tid, "BAD_INPUT")
    rows = []
    tot = 0
    for it in o:
        if not isinstance(it, (list, tuple)) or len(it) != 2:
            return u.inv(tid, "BAD_INPUT")
        amt = u.int_in(it[0], 0, 10**12)
        prob = u.int_in(it[1], 0, 10000)
        if amt is None or prob is None:
            return u.inv(tid, "BAD_INPUT")
        rows.append((amt, prob))
        tot += prob
    if tot != 10000:
        return u.inv(tid, "BAD_INPUT")
    rows.sort(key=lambda z: z[0], reverse=True)
    cum = 0
    measured = 0
    recognized = False
    for amt, prob in rows:
        cum += prob
        measured = amt
        if cum > 5000:
            recognized = True
            break
    days = (end - asof).days
    if days <= 0:
        return {
            "task_id": tid, "status": "valid", "recognized": recognized,
            "measured_benefit_cents": measured, "days_to_lapse": 0,
            "lapsed": True, "interest_cents": 0, "penalty_cents": 0,
            "total_reserve_cents": 0,
        }
    interest = u.div_he(measured * ir * days, 10000 * 365)
    penalty = u.div_he(measured * pr, 10000)
    return {
        "task_id": tid, "status": "valid", "recognized": recognized,
        "measured_benefit_cents": measured, "days_to_lapse": days,
        "lapsed": False, "interest_cents": interest,
        "penalty_cents": penalty,
        "total_reserve_cents": measured + interest + penalty,
    }

def _r_fin_gl_warranty_reserve_asc460(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    req = (
        "begin_reserve", "warranty_sales", "accrual_bps", "parts_cents",
        "labor_cents", "est_change",
    )
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    beg = u.int_in(d["begin_reserve"], 0, 10**12)
    sales = u.int_in(d["warranty_sales"], 0, 10**12)
    bps = u.int_in(d["accrual_bps"], 0, 10000)
    parts = u.int_in(d["parts_cents"], 0, 10**12)
    labor = u.int_in(d["labor_cents"], 0, 10**12)
    est = u.int_in(d["est_change"], -10**12, 10**12)
    if any(v is None for v in (beg, sales, bps, parts, labor, est)):
        return u.inv(tid, "BAD_INPUT")
    accrual = u.div_he(sales * bps, 10000)
    actual = parts + labor
    ending = beg + accrual - actual + est
    if ending < 0:
        return u.inv(tid, "BAD_INPUT")
    return {
        "task_id": tid, "status": "valid",
        "accrual_cents": accrual,
        "actual_repairs_cents": actual,
        "ending_reserve_cents": ending,
        "net_change_cents": ending - beg,
    }

def _r_fin_gl_wip_job_cost_rollforward(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    req = ("job_id", "begin_wip", "material", "labor", "overhead", "completed")
    miss = [k for k in req if d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    jid = u.str_id(d["job_id"])
    beg = u.int_in(d["begin_wip"], 0, 10**12)
    mat = u.int_in(d["material"], 0, 10**12)
    lab = u.int_in(d["labor"], 0, 10**12)
    oh = u.int_in(d["overhead"], 0, 10**12)
    comp = d["completed"]
    if jid is None or any(v is None for v in (beg, mat, lab, oh)):
        return u.inv(tid, "BAD_INPUT")
    if not isinstance(comp, bool):
        return u.inv(tid, "BAD_INPUT")
    added = mat + lab + oh
    total = beg + added
    wip = 0 if comp else total
    fg = total if comp else 0
    return {
        "task_id": tid, "status": "valid",
        "completed": comp,
        "costs_added_cents": added,
        "total_job_cost_cents": total,
        "ending_wip_cents": wip,
        "fg_cogs_cents": fg,
        "tied_out": (beg + added) == (wip + fg),
    }

def _r_fin_gl_yearend_closing_re_je(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("revenue_cents", "cogs_cents", "opex_cents", "tax_cents", "dividends_cents")
    missing = []
    for k in req:
        if k not in d or d[k] is None:
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    vals = []
    for k in req:
        x = u.int_in(d[k], 0, 1000000000000000)
        if x is None:
            return u.inv(tid, "bad_int")
        vals.append(x)
    rev, cogs, opex, tax, div = vals
    ni = rev - cogs - opex - tax
    total = rev + cogs + opex + tax + abs(ni) + div
    return {
        "task_id": tid,
        "status": "valid",
        "net_income_cents": ni,
        "income_summary_balance_cents": 0,
        "re_carryforward_cents": ni - div,
        "post_close_pl_cents": 0,
        "je_debit_total_cents": total,
        "je_credit_total_cents": total,
        "balanced": True,
    }

def _r_fin_lease_asc842_5_criteria_test(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("title_transfer", "bargain_purchase_option", "lease_term_months", "economic_life_months", "pv_payments_cents", "fair_value_cents", "specialized_asset")
    missing = []
    for k in req:
        if k not in d or d[k] is None:
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    flags = ("title_transfer", "bargain_purchase_option", "specialized_asset")
    b = {}
    for k in flags:
        if not isinstance(d[k], bool):
            return u.inv(tid, "bad_type")
        b[k] = d[k]
    lt = u.int_in(d["lease_term_months"], 1, 12000)
    if lt is None:
        return u.inv(tid, "bad_int")
    el = u.int_in(d["economic_life_months"], 1, 12000)
    if el is None:
        return u.inv(tid, "bad_int")
    pv = u.int_in(d["pv_payments_cents"], 0, 1000000000000000)
    if pv is None:
        return u.inv(tid, "bad_int")
    fv = u.int_in(d["fair_value_cents"], 1, 1000000000000000)
    if fv is None:
        return u.inv(tid, "bad_int")
    t1 = b["title_transfer"]
    t2 = b["bargain_purchase_option"]
    t5 = b["specialized_asset"]
    t3 = lt * 4 >= el * 3
    t4 = pv * 10 >= fv * 9
    fin = bool(t1 or t2 or t3 or t4 or t5)
    return {
        "task_id": tid,
        "status": "valid",
        "classification": "finance" if fin else "operating",
        "finance_lease": fin,
        "title_test": t1,
        "bpo_test": t2,
        "term_life_test": t3,
        "pv_fv_test": t4,
        "specialized_test": t5,
        "term_life_pct_bps": u.div_he(lt * 10000, el),
        "pv_fv_pct_bps": u.div_he(pv * 10000, fv),
    }

def _r_fin_lease_asc842_5yr_maturity(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("year1_cents", "year2_cents", "year3_cents", "year4_cents", "year5_cents", "thereafter_cents", "imputed_interest_cents", "bs_liability_cents")
    missing = []
    for k in req:
        if k not in d or d[k] is None:
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    vals = []
    for k in req:
        x = u.int_in(d[k], 0, 1000000000000000)
        if x is None:
            return u.inv(tid, "bad_int")
        vals.append(x)
    y1, y2, y3, y4, y5, there, interest, bs = vals
    total = y1 + y2 + y3 + y4 + y5 + there
    if total - interest != bs:
        return u.inv(tid, "unbalanced")
    return {
        "task_id": tid,
        "status": "valid",
        "year1_cents": y1,
        "year2_cents": y2,
        "year3_cents": y3,
        "year4_cents": y4,
        "year5_cents": y5,
        "thereafter_cents": there,
        "undiscounted_total_cents": total,
        "imputed_interest_cents": interest,
        "bs_liability_cents": bs,
        "proven": True,
    }

def _r_fin_lease_asc842_build_to_suit(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("lessee_controls_construction", "lessee_bears_cost_overruns", "lessee_legal_title", "lessor_funding_cents", "construction_cost_cents")
    missing = []
    for k in req:
        if k not in d or d[k] is None:
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    flags = ("lessee_controls_construction", "lessee_bears_cost_overruns", "lessee_legal_title")
    b = {}
    for k in flags:
        if not isinstance(d[k], bool):
            return u.inv(tid, "bad_type")
        b[k] = d[k]
    fund = u.int_in(d["lessor_funding_cents"], 0, 1000000000000000)
    if fund is None:
        return u.inv(tid, "bad_int")
    cost = u.int_in(d["construction_cost_cents"], 1, 1000000000000000)
    if cost is None:
        return u.inv(tid, "bad_int")
    if fund > cost:
        return u.inv(tid, "bad_funding")
    count = int(b["lessee_controls_construction"]) + int(b["lessee_bears_cost_overruns"]) + int(b["lessee_legal_title"])
    controls = count > 0
    if controls:
        model = "build_to_suit_lessee_asset"
        asset = cost
        liab = fund
        standard = False
    else:
        model = "standard_lease"
        asset = 0
        liab = 0
        standard = True
    return {
        "task_id": tid,
        "status": "valid",
        "accounting_model": model,
        "lessee_accounting_owner": controls,
        "control_flag_count": count,
        "asset_under_construction_cents": asset,
        "financing_obligation_cents": liab,
        "standard_commencement_lease": standard,
    }

def _r_fin_lease_asc842_curr_noncurr(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    if "leases" not in d or d["leases"] is None:
        return u.need(tid, ["leases"])
    leases = d["leases"]
    if not isinstance(leases, list) or len(leases) == 0:
        return u.inv(tid, "bad_type")
    cur = 0
    noncur = 0
    total = 0
    tint = 0
    tpay = 0
    for item in leases:
        if not isinstance(item, dict):
            return u.inv(tid, "bad_type")
        for k in ("balance_cents", "payment_cents", "rate_bps"):
            if k not in item or item[k] is None:
                return u.inv(tid, "bad_elem")
        bal = u.int_in(item["balance_cents"], 0, 1000000000000000)
        if bal is None:
            return u.inv(tid, "bad_int")
        pay = u.int_in(item["payment_cents"], 0, 1000000000000000)
        if pay is None:
            return u.inv(tid, "bad_int")
        rate = u.int_in(item["rate_bps"], 0, 100000)
        if rate is None:
            return u.inv(tid, "bad_int")
        interest = u.div_he(bal * rate, 10000)
        principal = pay - interest
        if principal < 0 or principal > bal:
            return u.inv(tid, "bad_amortization")
        cur += principal
        noncur += bal - principal
        total += bal
        tint += interest
        tpay += pay
    return {
        "task_id": tid,
        "status": "valid",
        "lease_count": len(leases),
        "current_liability_cents": cur,
        "noncurrent_liability_cents": noncur,
        "total_liability_cents": total,
        "total_interest_cents": tint,
        "total_payment_cents": tpay,
        "split_proven": cur + noncur == total,
    }

def _r_fin_lease_asc842_early_term_exit(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("rou_asset_cents", "lease_liability_cents", "termination_penalty_cents", "effective_date")
    missing = []
    for k in req:
        if k not in d or d[k] is None or d[k] == "":
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    rou = u.int_in(d["rou_asset_cents"], 0, 10**15)
    liab = u.int_in(d["lease_liability_cents"], 0, 10**15)
    pen = u.int_in(d["termination_penalty_cents"], 0, 10**15)
    eff = u.parse_date(d["effective_date"]) if type(d["effective_date"]) is str else None
    if rou is None or liab is None or pen is None or eff is None:
        return u.inv(tid, "bad_amount")
    pnl = liab - rou - pen
    return {
        "task_id": tid,
        "status": "valid",
        "effective_date_ordinal": eff.toordinal(),
        "pnl_amount_cents": pnl,
        "rou_derecognized_cents": rou,
        "liability_derecognized_cents": liab,
        "termination_penalty_cents": pen,
        "journal_balanced": True,
    }

def _r_fin_lease_asc842_embedded_check(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("identified_asset", "substitution_right", "economic_control", "total_contract_cents", "nonlease_service_cents", "discount_rate_bps")
    missing = []
    for k in req:
        if k not in d or d[k] is None or d[k] == "":
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    ident = d["identified_asset"]
    sub = d["substitution_right"]
    econ = d["economic_control"]
    if type(ident) is not bool or type(sub) is not bool or type(econ) is not bool:
        return u.inv(tid, "bad_flag")
    total = u.int_in(d["total_contract_cents"], 0, 10**15)
    nonlease = u.int_in(d["nonlease_service_cents"], 0, 10**15)
    bps = u.int_in(d["discount_rate_bps"], 0, 10000)
    if total is None or nonlease is None or bps is None or nonlease > total:
        return u.inv(tid, "bad_flag")
    lease_payment = total - nonlease
    embedded = ident and (not sub) and econ
    pv = u.div_he(lease_payment * 10000, 10000 + bps) if embedded else 0
    return {
        "task_id": tid,
        "status": "valid",
        "is_embedded_lease": embedded,
        "lease_payment_cents": lease_payment if embedded else 0,
        "service_cost_cents": nonlease if embedded else total,
        "pv_lease_cents": pv,
        "discount_rate_bps": bps,
    }

def _r_fin_lease_asc842_evergreen_notice(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("start_date", "as_of_date", "term_months", "renewal_months", "notice_days", "monthly_payment_cents")
    missing = []
    for k in req:
        if k not in d or d[k] is None or d[k] == "":
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    start = u.parse_date(d["start_date"]) if type(d["start_date"]) is str else None
    asof = u.parse_date(d["as_of_date"]) if type(d["as_of_date"]) is str else None
    term = u.int_in(d["term_months"], 1, 600)
    renew = u.int_in(d["renewal_months"], 1, 600)
    notice = u.int_in(d["notice_days"], 0, 366)
    pay = u.int_in(d["monthly_payment_cents"], 0, 10**15)
    if start is None or asof is None or term is None or renew is None or notice is None or pay is None:
        return u.inv(tid, "bad_date")
    import calendar
    import datetime
    def add_months(dt0, months):
        m0 = dt0.month - 1 + months
        y = dt0.year + m0 // 12
        m = m0 % 12 + 1
        return dt0.replace(year=y, month=m, day=min(dt0.day, calendar.monthrange(y, m)[1]))
    end = add_months(start, term)
    renewals = 0
    while asof > end - datetime.timedelta(days=notice):
        renewals += 1
        if renewals > 600:
            return u.inv(tid, "bad_date")
        end = add_months(end, renew)
    months = term + renewals * renew
    return {
        "task_id": tid,
        "status": "valid",
        "termination_date_ordinal": end.toordinal(),
        "renewal_periods": renewals,
        "enforceable_months": months,
        "enforceable_payment_cents": months * pay,
    }

def _r_fin_lease_asc842_finance_sched(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("lease_liability_cents", "rou_asset_cents", "annual_rate_bps", "term_months", "useful_life_months", "monthly_payment_cents", "bpo_or_title_transfer")
    missing = []
    for k in req:
        if k not in d or d[k] is None or d[k] == "":
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    bpo = d["bpo_or_title_transfer"]
    if type(bpo) is not bool:
        return u.inv(tid, "bad_input")
    liab = u.int_in(d["lease_liability_cents"], 0, 10**15)
    rou = u.int_in(d["rou_asset_cents"], 0, 10**15)
    bps = u.int_in(d["annual_rate_bps"], 0, 10000)
    term = u.int_in(d["term_months"], 1, 600)
    life = u.int_in(d["useful_life_months"], 1, 600)
    pay = u.int_in(d["monthly_payment_cents"], 0, 10**15)
    if liab is None or rou is None or bps is None or term is None or life is None or pay is None:
        return u.inv(tid, "bad_input")
    amort_months = life if bpo else term
    rou_amort = u.div_he(rou, amort_months)
    interest = u.div_he(liab * bps, 120000)
    return {
        "task_id": tid,
        "status": "valid",
        "amortization_months": amort_months,
        "rou_amort_month_cents": rou_amort,
        "interest_month1_cents": interest,
        "principal_reduction_month1_cents": pay - interest,
        "liability_after_month1_cents": liab + interest - pay,
        "monthly_payment_cents": pay,
        "bpo_or_title_transfer": bpo,
    }

def _r_fin_lease_asc842_fleet_pool_adj(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("portfolio_liability_cents", "individual_liability_pv_cents", "portfolio_rou_cents", "individual_rou_pv_cents")
    missing = []
    for k in req:
        if k not in d or d[k] is None or d[k] == "":
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    pl = u.int_in(d["portfolio_liability_cents"], 0, 10**15)
    il = u.int_in(d["individual_liability_pv_cents"], 0, 10**15)
    pr = u.int_in(d["portfolio_rou_cents"], 0, 10**15)
    ir = u.int_in(d["individual_rou_pv_cents"], 0, 10**15)
    if pl is None or il is None or pr is None or ir is None:
        return u.inv(tid, "bad_amount")
    ld = pl - il
    rd = pr - ir
    if il == 0:
        l_ok = (pl == 0)
        lbps = 0 if ld == 0 else 10000
    else:
        l_ok = abs(ld) * 100 < il
        lbps = u.div_he(abs(ld) * 10000, il)
    if ir == 0:
        r_ok = (pr == 0)
        rbps = 0 if rd == 0 else 10000
    else:
        r_ok = abs(rd) * 100 < ir
        rbps = u.div_he(abs(rd) * 10000, ir)
    return {
        "task_id": tid,
        "status": "valid",
        "within_tolerance": l_ok and r_ok,
        "liability_diff_cents": ld,
        "rou_diff_cents": rd,
        "max_diff_bps": lbps if lbps >= rbps else rbps,
    }

def _r_fin_lease_asc842_fx_foreign_rou(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    if u.str_id(d.get("currency"), 12) is None:
        return u.inv(tid, "bad_currency")
    vals = {}
    for k, lo, hi, code in (
        ("liability_fc_cents", 0, 1000000000000, "bad_liability_fc_cents"),
        ("rou_asset_fc_cents", 0, 1000000000000, "bad_rou_asset_fc_cents"),
        ("commence_fx_micro", 1, 100000000, "bad_commence_fx_micro"),
        ("closing_fx_micro", 1, 100000000, "bad_closing_fx_micro"),
    ):
        v = u.int_in(d.get(k), lo, hi)
        if v is None:
            return u.inv(tid, code)
        vals[k] = v
    liab = vals["liability_fc_cents"]
    rou = vals["rou_asset_fc_cents"]
    hist_fx = vals["commence_fx_micro"]
    spot_fx = vals["closing_fx_micro"]
    liab_hist = u.div_he(liab * hist_fx, 1000000)
    liab_spot = u.div_he(liab * spot_fx, 1000000)
    rou_hist = u.div_he(rou * hist_fx, 1000000)
    return {
        "task_id": tid,
        "status": "valid",
        "liability_hist_cents": liab_hist,
        "liability_spot_cents": liab_spot,
        "rou_asset_hist_cents": rou_hist,
        "fx_gain_loss_cents": liab_hist - liab_spot,
    }

def _r_fin_lease_asc842_holdover_term(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    vals = {}
    for k, lo, hi, code in (
        ("monthly_rent_cents", 1, 1000000000000, "bad_monthly_rent_cents"),
        ("unamortized_lhi_cents", 0, 1000000000000, "bad_unamortized_lhi_cents"),
        ("lhi_remaining_months", 1, 600, "bad_lhi_remaining_months"),
        ("notice_months", 1, 120, "bad_notice_months"),
    ):
        v = u.int_in(d.get(k), lo, hi)
        if v is None:
            return u.inv(tid, code)
        vals[k] = v
    rent = vals["monthly_rent_cents"]
    lhi = vals["unamortized_lhi_cents"]
    lhi_months = vals["lhi_remaining_months"]
    notice = vals["notice_months"]
    material = lhi > rent * 3
    term = max(notice, lhi_months) if material else notice
    return {
        "task_id": tid,
        "status": "valid",
        "penalty_material": material,
        "enforceable_term_months": term,
        "abandonment_penalty_cents": lhi,
        "lhi_amort_months": lhi_months,
    }

def _r_fin_lease_asc842_idc_vs_legal_exp(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    vals = {}
    for k, code in (
        ("broker_commission_cents", "bad_broker_commission_cents"),
        ("signing_commission_cents", "bad_signing_commission_cents"),
        ("internal_legal_cents", "bad_internal_legal_cents"),
    ):
        v = u.int_in(d.get(k), 0, 1000000000000)
        if v is None:
            return u.inv(tid, code)
        vals[k] = v
    idc = vals["broker_commission_cents"] + vals["signing_commission_cents"]
    exp = vals["internal_legal_cents"]
    total = idc + exp
    ratio = u.div_he(idc * 10000, total) if total > 0 else 0
    return {
        "task_id": tid,
        "status": "valid",
        "idc_capitalized_cents": idc,
        "expense_day1_cents": exp,
        "total_origination_cents": total,
        "idc_ratio_bps": ratio,
    }

def _r_fin_lease_asc842_mod_remeasure(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    vals = {}
    for k, lo, hi, code in (
        ("old_liability_cents", 0, 1000000000000, "bad_old_liability_cents"),
        ("old_rou_cents", 0, 1000000000000, "bad_old_rou_cents"),
        ("new_liability_cents", 0, 1000000000000, "bad_new_liability_cents"),
        ("retained_bps", 0, 10000, "bad_retained_bps"),
    ):
        v = u.int_in(d.get(k), lo, hi)
        if v is None:
            return u.inv(tid, code)
        vals[k] = v
    old_l = vals["old_liability_cents"]
    old_r = vals["old_rou_cents"]
    new_l = vals["new_liability_cents"]
    bps = vals["retained_bps"]
    rou_keep = u.div_he(old_r * bps, 10000)
    liab_keep = u.div_he(old_l * bps, 10000)
    rou_cut = old_r - rou_keep
    liab_derec = old_l - liab_keep
    rou_new = rou_keep + (new_l - liab_keep)
    gain = liab_derec - rou_cut
    return {
        "task_id": tid,
        "status": "valid",
        "liability_new_cents": new_l,
        "rou_new_cents": rou_new,
        "rou_reduction_cents": rou_cut,
        "liability_derecognized_cents": liab_derec,
        "gain_loss_cents": gain,
    }

def _r_fin_lease_asc842_nonlease_split(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    vals = {}
    for k, lo, hi, code in (
        ("total_consideration_cents", 0, 1000000000000, "bad_total_consideration_cents"),
        ("lease_ssp_cents", 1, 1000000000000, "bad_lease_ssp_cents"),
        ("maintenance_ssp_cents", 1, 1000000000000, "bad_maintenance_ssp_cents"),
    ):
        v = u.int_in(d.get(k), lo, hi)
        if v is None:
            return u.inv(tid, code)
        vals[k] = v
    total = vals["total_consideration_cents"]
    lssp = vals["lease_ssp_cents"]
    mssp = vals["maintenance_ssp_cents"]
    lease_alloc = u.div_he(total * lssp, lssp + mssp)
    nonlease_alloc = total - lease_alloc
    return {
        "task_id": tid,
        "status": "valid",
        "lease_component_cents": lease_alloc,
        "nonlease_component_cents": nonlease_alloc,
        "expedient_lease_cents": total,
        "capitalization_difference_cents": nonlease_alloc,
    }

HANDLERS = {
    "fin-gl-toast-pos-delivery-3p": _r_fin_gl_toast_pos_delivery_3p,
    "fin-gl-undeposited-funds-age": _r_fin_gl_undeposited_funds_age,
    "fin-gl-utp-asc740-10-reserve": _r_fin_gl_utp_asc740_10_reserve,
    "fin-gl-warranty-reserve-asc460": _r_fin_gl_warranty_reserve_asc460,
    "fin-gl-wip-job-cost-rollforward": _r_fin_gl_wip_job_cost_rollforward,
    "fin-gl-yearend-closing-re-je": _r_fin_gl_yearend_closing_re_je,
    "fin-lease-asc842-5-criteria-test": _r_fin_lease_asc842_5_criteria_test,
    "fin-lease-asc842-5yr-maturity": _r_fin_lease_asc842_5yr_maturity,
    "fin-lease-asc842-build-to-suit": _r_fin_lease_asc842_build_to_suit,
    "fin-lease-asc842-curr-noncurr": _r_fin_lease_asc842_curr_noncurr,
    "fin-lease-asc842-early-term-exit": _r_fin_lease_asc842_early_term_exit,
    "fin-lease-asc842-embedded-check": _r_fin_lease_asc842_embedded_check,
    "fin-lease-asc842-evergreen-notice": _r_fin_lease_asc842_evergreen_notice,
    "fin-lease-asc842-finance-sched": _r_fin_lease_asc842_finance_sched,
    "fin-lease-asc842-fleet-pool-adj": _r_fin_lease_asc842_fleet_pool_adj,
    "fin-lease-asc842-fx-foreign-rou": _r_fin_lease_asc842_fx_foreign_rou,
    "fin-lease-asc842-holdover-term": _r_fin_lease_asc842_holdover_term,
    "fin-lease-asc842-idc-vs-legal-exp": _r_fin_lease_asc842_idc_vs_legal_exp,
    "fin-lease-asc842-mod-remeasure": _r_fin_lease_asc842_mod_remeasure,
    "fin-lease-asc842-nonlease-split": _r_fin_lease_asc842_nonlease_split,
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
