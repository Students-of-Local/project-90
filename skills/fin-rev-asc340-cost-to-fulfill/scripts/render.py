#!/usr/bin/env python3
"""Deterministic renderer for fin-rev-asc340-cost-to-fulfill."""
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
  "ad_impression_deliv": "fin-rev-asc606-ad-impression-deliv",
  "bill_and_hold_gate": "fin-rev-asc606-bill-and-hold-gate",
  "cobrand_card_split": "fin-rev-asc606-cobrand-card-split",
  "collect_step1_fail": "fin-rev-asc606-collect-step1-fail",
  "consign_sellthru": "fin-rev-asc606-consign-sellthru",
  "contract_asset_liab": "fin-rev-asc606-contract-asset-liab",
  "cost_to_fulfill": "fin-rev-asc340-cost-to-fulfill",
  "cost_to_obtain": "fin-rev-asc340-cost-to-obtain",
  "crypto_invoice_rev": "fin-rev-asc606-crypto-invoice-rev",
  "daily_vs_month": "fin-rev-asc606-daily-vs-whole-mo",
  "drg_net": "fin-rev-asc606-hospital-drg-net",
  "fob_shipping": "fin-rev-asc606-fob-shipping-cut",
  "franchise_fee": "fin-rev-asc606-franchise-init-fee",
  "fx_defrev": "fin-rev-asc606-fx-nonmonetary-def",
  "gift_escheat": "fin-rev-asc606-gift-escheat-break",
  "ins_comm": "fin-rev-asc606-ins-agency-comm",
  "iot_ssp": "fin-rev-asc606-hardware-saas-pkg",
  "poc_method": "fin-rev-asc606-input-vs-output",
  "price_protect": "fin-rev-asc606-dist-price-protect",
  "slotting_fees": "fin-rev-asc606-coop-slotting-fees"
}
REQ_FIELDS = {
  "fin-rev-asc340-cost-to-fulfill": [
    "setup_hours",
    "hourly_cost_cents",
    "contract_recoverable_cents",
    "deferred_revenue_cents",
    "amort_months"
  ],
  "fin-rev-asc340-cost-to-obtain": [
    "commission_cents",
    "discretionary_bonus_cents",
    "fixed_salary_cents",
    "renewal_delta_cents",
    "initial_months",
    "renewal_months",
    "expected_renewals"
  ],
  "fin-rev-asc606-ad-impression-deliv": [
    "contracted_impressions",
    "delivered_impressions",
    "makegood_impressions",
    "price_cents"
  ],
  "fin-rev-asc606-bill-and-hold-gate": [
    "amount_cents",
    "substantive_reason",
    "segregated",
    "ready_to_ship",
    "redirect_ability"
  ],
  "fin-rev-asc606-cobrand-card-split": [
    "upfront_cents",
    "ongoing_cents",
    "ip_ssp",
    "points_ssp",
    "marketing_ssp"
  ],
  "fin-rev-asc606-collect-step1-fail": [
    "customer_id",
    "cash_collected_cents",
    "contract_price_cents",
    "collectibility_ok",
    "termination_confirmed",
    "nonrefundable"
  ],
  "fin-rev-asc606-consign-sellthru": [
    "consignor_id"
  ],
  "fin-rev-asc606-contract-asset-liab": [
    "contract_id",
    "billed_ar_cents",
    "unbilled_current_cents",
    "unbilled_noncurrent_cents",
    "deferred_current_cents",
    "deferred_noncurrent_cents"
  ],
  "fin-rev-asc606-coop-slotting-fees": [
    "customer_id",
    "payment_cents",
    "fair_value_cents",
    "distinct_service"
  ],
  "fin-rev-asc606-crypto-invoice-rev": [
    "invoice_id",
    "crypto_amount_micros",
    "inception_spot_cents",
    "settlement_spot_cents",
    "settled"
  ],
  "fin-rev-asc606-daily-vs-whole-mo": [
    "start_date",
    "end_date",
    "annual_amount_cents",
    "days_in_year",
    "convention",
    "tolerance_cents"
  ],
  "fin-rev-asc606-dist-price-protect": [
    "on_hand_units",
    "verified_units",
    "old_wholesale_cents",
    "new_wholesale_cents",
    "reserve_balance_cents"
  ],
  "fin-rev-asc606-fob-shipping-cut": [
    "ship_date",
    "pod_date",
    "fob_terms",
    "period_end",
    "invoice_amount_cents",
    "cogs_amount_cents"
  ],
  "fin-rev-asc606-franchise-init-fee": [
    "upfront_fee_cents",
    "site_ssp_cents",
    "training_ssp_cents",
    "ip_ssp_cents",
    "term_months",
    "method"
  ],
  "fin-rev-asc606-fx-nonmonetary-def": [
    "invoice_date",
    "payment_date",
    "period_end",
    "foreign_amount_minor",
    "invoice_spot_micros",
    "payment_spot_micros",
    "closing_spot_micros"
  ],
  "fin-rev-asc606-gift-escheat-break": [
    "escheat_cents",
    "nonescheat_cents",
    "redeemed_cents",
    "breakage_cents"
  ],
  "fin-rev-asc606-hardware-saas-pkg": [
    "price_cents",
    "hardware_ssp_cents",
    "install_ssp_cents",
    "saas_ssp_cents"
  ],
  "fin-rev-asc606-hospital-drg-net": [
    "gross_cents",
    "contractual_cents",
    "concession_cents",
    "charity_cents",
    "bad_debt_cents"
  ],
  "fin-rev-asc606-input-vs-output": [
    "contract_cents",
    "est_cost_cents",
    "labor_cents",
    "installed_cents",
    "uninstalled_cents",
    "waste_cents",
    "milestone_bps"
  ],
  "fin-rev-asc606-ins-agency-comm": [
    "new_comm_cents",
    "renewal_comm_cents",
    "persistency_bps",
    "constraint_bps",
    "discount_bps",
    "renewal_years"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-rev-asc340-cost-to-fulfill": [
    "amort_months",
    "contract_recoverable_cents",
    "deferred_revenue_cents",
    "hourly_cost_cents",
    "setup_hours"
  ],
  "fin-rev-asc340-cost-to-obtain": [
    "commission_cents",
    "discretionary_bonus_cents",
    "expected_renewals",
    "fixed_salary_cents",
    "initial_months",
    "renewal_delta_cents",
    "renewal_months"
  ],
  "fin-rev-asc606-ad-impression-deliv": [
    "contracted_impressions",
    "delivered_impressions",
    "makegood_impressions",
    "price_cents"
  ],
  "fin-rev-asc606-bill-and-hold-gate": [
    "amount_cents",
    "ready_to_ship",
    "redirect_ability",
    "segregated",
    "substantive_reason"
  ],
  "fin-rev-asc606-cobrand-card-split": [
    "ip_ssp",
    "marketing_ssp",
    "ongoing_cents",
    "points_ssp",
    "upfront_cents"
  ],
  "fin-rev-asc606-collect-step1-fail": [
    "cash_collected_cents",
    "collectibility_ok",
    "contract_price_cents",
    "customer_id",
    "nonrefundable",
    "termination_confirmed"
  ],
  "fin-rev-asc606-consign-sellthru": [
    "consignor_id",
    "sellthru_csv",
    "sellthru_rows"
  ],
  "fin-rev-asc606-contract-asset-liab": [
    "billed_ar_cents",
    "contract_id",
    "deferred_current_cents",
    "deferred_noncurrent_cents",
    "unbilled_current_cents",
    "unbilled_noncurrent_cents"
  ],
  "fin-rev-asc606-coop-slotting-fees": [
    "customer_id",
    "distinct_service",
    "fair_value_cents",
    "payment_cents"
  ],
  "fin-rev-asc606-crypto-invoice-rev": [
    "crypto_amount_micros",
    "inception_spot_cents",
    "invoice_id",
    "settled",
    "settlement_spot_cents"
  ],
  "fin-rev-asc606-daily-vs-whole-mo": [
    "annual_amount_cents",
    "convention",
    "days_in_year",
    "end_date",
    "start_date",
    "tolerance_cents"
  ],
  "fin-rev-asc606-dist-price-protect": [
    "new_wholesale_cents",
    "old_wholesale_cents",
    "on_hand_units",
    "reserve_balance_cents",
    "verified_units"
  ],
  "fin-rev-asc606-fob-shipping-cut": [
    "cogs_amount_cents",
    "fob_terms",
    "invoice_amount_cents",
    "period_end",
    "pod_date",
    "ship_date"
  ],
  "fin-rev-asc606-franchise-init-fee": [
    "ip_ssp_cents",
    "method",
    "site_ssp_cents",
    "term_months",
    "training_ssp_cents",
    "upfront_fee_cents"
  ],
  "fin-rev-asc606-fx-nonmonetary-def": [
    "closing_spot_micros",
    "foreign_amount_minor",
    "invoice_date",
    "invoice_spot_micros",
    "payment_date",
    "payment_spot_micros",
    "period_end"
  ],
  "fin-rev-asc606-gift-escheat-break": [
    "breakage_cents",
    "escheat_cents",
    "nonescheat_cents",
    "redeemed_cents"
  ],
  "fin-rev-asc606-hardware-saas-pkg": [
    "hardware_ssp_cents",
    "install_ssp_cents",
    "price_cents",
    "saas_ssp_cents"
  ],
  "fin-rev-asc606-hospital-drg-net": [
    "bad_debt_cents",
    "charity_cents",
    "concession_cents",
    "contractual_cents",
    "gross_cents"
  ],
  "fin-rev-asc606-input-vs-output": [
    "contract_cents",
    "est_cost_cents",
    "installed_cents",
    "labor_cents",
    "milestone_bps",
    "uninstalled_cents",
    "waste_cents"
  ],
  "fin-rev-asc606-ins-agency-comm": [
    "constraint_bps",
    "discount_bps",
    "new_comm_cents",
    "persistency_bps",
    "renewal_comm_cents",
    "renewal_years"
  ]
}.items()}
CSV_MODES = {
  "fin-rev-asc606-consign-sellthru": [
    "sellthru_rows",
    "sellthru_csv"
  ]
}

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


def _r_fin_rev_asc340_cost_to_fulfill(tid, d, u):
    req = (
        "setup_hours",
        "hourly_cost_cents",
        "contract_recoverable_cents",
        "deferred_revenue_cents",
        "amort_months",
    )
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    missing = [f for f in req if f not in d or d.get(f) is None]
    if missing:
        return u.need(tid, missing)
    hours = u.int_in(d.get("setup_hours"), 0, 100000)
    rate = u.int_in(d.get("hourly_cost_cents"), 1, 10000000)
    recover = u.int_in(d.get("contract_recoverable_cents"), 0, 100000000000000)
    deferred = u.int_in(d.get("deferred_revenue_cents"), 1, 100000000000000)
    months = u.int_in(d.get("amort_months"), 1, 120)
    if None in (hours, rate, recover, deferred, months):
        return u.inv(tid, "E002")
    labor = hours * rate
    cap = min(labor, recover, deferred)
    return {
        "task_id": tid,
        "status": "valid",
        "labor_cents": labor,
        "capitalized_cents": cap,
        "monthly_amort_cents": u.div_he(cap, months),
        "monthly_revenue_cents": u.div_he(deferred, months),
        "deferred_cents": deferred,
    }

def _r_fin_rev_asc340_cost_to_obtain(tid, d, u):
    req = (
        "commission_cents",
        "discretionary_bonus_cents",
        "fixed_salary_cents",
        "renewal_delta_cents",
        "initial_months",
        "renewal_months",
        "expected_renewals",
    )
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    missing = [f for f in req if f not in d or d.get(f) is None]
    if missing:
        return u.need(tid, missing)
    comm = u.int_in(d.get("commission_cents"), 0, 1000000000000000)
    bonus = u.int_in(d.get("discretionary_bonus_cents"), 0, 1000000000000000)
    salary = u.int_in(d.get("fixed_salary_cents"), 0, 1000000000000000)
    delta = u.int_in(d.get("renewal_delta_cents"), 0, 1000000000000000)
    init = u.int_in(d.get("initial_months"), 1, 120)
    ren = u.int_in(d.get("renewal_months"), 1, 120)
    count = u.int_in(d.get("expected_renewals"), 0, 20)
    if None in (comm, bonus, salary, delta, init, ren, count):
        return u.inv(tid, "E002")
    capitalized = comm + delta
    life = init + count * ren
    return {
        "task_id": tid,
        "status": "valid",
        "capitalized_cents": capitalized,
        "benefit_life_months": life,
        "monthly_amort_cents": u.div_he(capitalized, life),
        "excluded_cents": bonus + salary,
    }

def _r_fin_rev_asc606_ad_impression_deliv(tid, d, u):
    req = (
        "contracted_impressions",
        "delivered_impressions",
        "makegood_impressions",
        "price_cents",
    )
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    missing = [f for f in req if f not in d or d.get(f) is None]
    if missing:
        return u.need(tid, missing)
    contracted = u.int_in(d.get("contracted_impressions"), 1, 1000000000)
    delivered = u.int_in(d.get("delivered_impressions"), 0, 1000000000)
    makegood = u.int_in(d.get("makegood_impressions"), 0, 1000000000)
    price = u.int_in(d.get("price_cents"), 0, 1000000000000000)
    if None in (contracted, delivered, makegood, price):
        return u.inv(tid, "E002")
    applied = delivered + makegood
    if applied > contracted:
        applied = contracted
    rev = u.div_he(price * applied, contracted)
    return {
        "task_id": tid,
        "status": "valid",
        "applied_impressions": applied,
        "shortfall_impressions": contracted - applied,
        "recognized_cents": rev,
        "deferred_cents": price - rev,
    }

def _r_fin_rev_asc606_bill_and_hold_gate(tid, d, u):
    req = (
        "amount_cents",
        "substantive_reason",
        "segregated",
        "ready_to_ship",
        "redirect_ability",
    )
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    missing = [f for f in req if f not in d or d.get(f) is None]
    if missing:
        return u.need(tid, missing)
    amount = u.int_in(d.get("amount_cents"), 0, 1000000000000000)
    reason = u.csv_bool(d.get("substantive_reason"))
    segregated = u.csv_bool(d.get("segregated"))
    ready = u.csv_bool(d.get("ready_to_ship"))
    redirect = u.csv_bool(d.get("redirect_ability"))
    if None in (amount, reason, segregated, ready, redirect):
        return u.inv(tid, "E002")
    eligible = bool(reason and segregated and ready and not redirect)
    recognized = amount if eligible else 0
    return {
        "task_id": tid,
        "status": "valid",
        "eligible": eligible,
        "recognized_cents": recognized,
        "deferred_cents": amount - recognized,
    }

def _r_fin_rev_asc606_cobrand_card_split(tid, d, u):
    req = (
        "upfront_cents",
        "ongoing_cents",
        "ip_ssp",
        "points_ssp",
        "marketing_ssp",
    )
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    missing = [f for f in req if f not in d or d.get(f) is None]
    if missing:
        return u.need(tid, missing)
    upfront = u.int_in(d.get("upfront_cents"), 0, 1000000000000000)
    ongoing = u.int_in(d.get("ongoing_cents"), 0, 1000000000000000)
    ip_ssp = u.int_in(d.get("ip_ssp"), 1, 1000000)
    pts_ssp = u.int_in(d.get("points_ssp"), 1, 1000000)
    mkt_ssp = u.int_in(d.get("marketing_ssp"), 1, 1000000)
    if None in (upfront, ongoing, ip_ssp, pts_ssp, mkt_ssp):
        return u.inv(tid, "E002")
    total = upfront + ongoing
    ssp_total = ip_ssp + pts_ssp + mkt_ssp
    ip_alloc = u.div_he(total * ip_ssp, ssp_total)
    pts_alloc = u.div_he(total * pts_ssp, ssp_total)
    return {
        "task_id": tid,
        "status": "valid",
        "total_cents": total,
        "ip_alloc_cents": ip_alloc,
        "points_alloc_cents": pts_alloc,
        "marketing_alloc_cents": total - ip_alloc - pts_alloc,
    }

def _r_fin_rev_asc606_collect_step1_fail(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E_BAD_PAYLOAD")
    req = ("customer_id", "cash_collected_cents", "contract_price_cents", "collectibility_ok", "termination_confirmed", "nonrefundable")
    miss = [f for f in req if f not in d]
    if miss:
        return u.need(tid, miss)
    cid = u.str_id(d["customer_id"])
    cash = u.int_in(d["cash_collected_cents"], 0, 10**12)
    price = u.int_in(d["contract_price_cents"], 0, 10**12)
    if cid is None or cash is None or price is None or cash > price:
        return u.inv(tid, "E_BAD_FIELD")

    def b(v):
        return v if type(v) is bool else u.csv_bool(v)

    ok = b(d["collectibility_ok"])
    term = b(d["termination_confirmed"])
    nr = b(d["nonrefundable"])
    if ok is None or term is None or nr is None:
        return u.inv(tid, "E_BAD_FIELD")
    rel = bool(ok or (term and nr))
    rev = cash if rel else 0
    dep = 0 if rel else cash
    return {"task_id": tid, "status": "valid", "recognized_revenue_cents": rev, "deposit_liability_cents": dep, "release_gate_met": rel}

def _r_fin_rev_asc606_consign_sellthru(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E_BAD_PAYLOAD")
    if "consignor_id" not in d:
        return u.need(tid, ["consignor_id"])
    if u.str_id(d["consignor_id"]) is None:
        return u.inv(tid, "E_BAD_FIELD")
    hc = "sellthru_csv" in d and d["sellthru_csv"] is not None
    hr = "sellthru_rows" in d and d["sellthru_rows"] is not None
    if hc and hr:
        return u.inv(tid, "E_BAD_FIELD")
    if not hc and not hr:
        return u.need(tid, ["sellthru_rows"])
    if hc:
        raw = d["sellthru_csv"]
        if type(raw) is not str:
            return u.inv(tid, "E_BAD_CSV")
        rows = u.parse_csv(raw, ("sku", "sell_in_units", "pos_units", "unit_cost_cents"), max_rows=50)
        if rows is None:
            return u.inv(tid, "E_BAD_CSV")
    else:
        raw = d["sellthru_rows"]
        if type(raw) is not list or len(raw) > 50:
            return u.inv(tid, "E_BAD_FIELD")
        rows = raw
    ec = "E_BAD_CSV" if hc else "E_BAD_FIELD"
    mt = rv = iv = n = 0
    for row in rows:
        if type(row) not in (list, tuple) or len(row) != 4:
            return u.inv(tid, ec)
        if type(row[0]) is not str or u.str_id(row[0]) is None:
            return u.inv(tid, ec)
        vs = []
        for cell, lo, hi in ((row[1], 0, 10**9), (row[2], 0, 10**9), (row[3], 0, 10**12)):
            if type(cell) is int:
                v = u.int_in(cell, lo, hi)
            elif type(cell) is str:
                v = u.csv_int(cell, lo, hi)
            else:
                v = None
            if v is None:
                return u.inv(tid, ec)
            vs.append(v)
        a, b, c = vs
        m = b if b < a else a
        mt += m
        rv += m * c
        iv += (a - m) * c
        n += 1
    return {"task_id": tid, "status": "valid", "recognized_revenue_cents": rv, "consignment_inventory_cents": iv, "matched_units": mt, "row_count": n}

def _r_fin_rev_asc606_contract_asset_liab(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E_BAD_PAYLOAD")
    req = ("contract_id", "billed_ar_cents", "unbilled_current_cents", "unbilled_noncurrent_cents", "deferred_current_cents", "deferred_noncurrent_cents")
    miss = [f for f in req if f not in d]
    if miss:
        return u.need(tid, miss)
    if u.str_id(d["contract_id"]) is None:
        return u.inv(tid, "E_BAD_FIELD")
    v = {}
    for f in req[1:]:
        x = u.int_in(d[f], 0, 10**12)
        if x is None:
            return u.inv(tid, "E_BAD_FIELD")
        v[f] = x
    cur = v["billed_ar_cents"] + v["unbilled_current_cents"] - v["deferred_current_cents"]
    nc = v["unbilled_noncurrent_cents"] - v["deferred_noncurrent_cents"]
    ca = cur if cur > 0 else 0
    cl = -cur if cur < 0 else 0
    na = nc if nc > 0 else 0
    nl = -nc if nc < 0 else 0
    net = cur + nc
    return {"task_id": tid, "status": "valid", "current_contract_asset_cents": ca, "current_contract_liability_cents": cl, "noncurrent_contract_asset_cents": na, "noncurrent_contract_liability_cents": nl, "net_contract_position_cents": net, "bs_tieout": (ca - cl + na - nl) == net}

def _r_fin_rev_asc606_coop_slotting_fees(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E_BAD_PAYLOAD")
    req = ("customer_id", "payment_cents", "fair_value_cents", "distinct_service")
    miss = [f for f in req if f not in d]
    if miss:
        return u.need(tid, miss)
    cid = u.str_id(d["customer_id"])
    pay = u.int_in(d["payment_cents"], 0, 10**12)
    fv = u.int_in(d["fair_value_cents"], 0, 10**12)
    dv = d["distinct_service"]
    ds = dv if type(dv) is bool else u.csv_bool(dv)
    if cid is None or pay is None or fv is None or ds is None:
        return u.inv(tid, "E_BAD_FIELD")
    opex = (pay if pay < fv else fv) if ds else 0
    return {"task_id": tid, "status": "valid", "contra_revenue_cents": pay - opex, "opex_cents": opex}

def _r_fin_rev_asc606_crypto_invoice_rev(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E_BAD_PAYLOAD")
    req = ("invoice_id", "crypto_amount_micros", "inception_spot_cents", "settlement_spot_cents", "settled")
    miss = [f for f in req if f not in d]
    if miss:
        return u.need(tid, miss)
    iid = u.str_id(d["invoice_id"])
    amt = u.int_in(d["crypto_amount_micros"], 0, 10**18)
    inp = u.int_in(d["inception_spot_cents"], 0, 10**12)
    spt = u.int_in(d["settlement_spot_cents"], 0, 10**12)
    sv = d["settled"]
    st = sv if type(sv) is bool else u.csv_bool(sv)
    if iid is None or amt is None or inp is None or spt is None or st is None:
        return u.inv(tid, "E_BAD_FIELD")
    rev = u.div_he(amt * inp, 1000000)
    sval = u.div_he(amt * spt, 1000000)
    return {"task_id": tid, "status": "valid", "revenue_cents": rev, "crypto_gain_loss_cents": (sval - rev) if st else 0, "crypto_basis_cents": sval if st else rev}

def _r_fin_rev_asc606_daily_vs_whole_mo(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("start_date", "end_date", "annual_amount_cents", "days_in_year", "convention", "tolerance_cents")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    s = u.parse_date(d.get("start_date"))
    e = u.parse_date(d.get("end_date"))
    if s is None or e is None:
        return u.inv(tid, "bad_date")
    if e < s:
        return u.inv(tid, "bad_range")
    amt = u.int_in(d.get("annual_amount_cents"), 0, 10**12)
    if amt is None:
        return u.inv(tid, "bad_int")
    dy = u.int_in(d.get("days_in_year"), 365, 366)
    if dy is None:
        return u.inv(tid, "bad_int")
    tol = u.int_in(d.get("tolerance_cents"), 0, 10**12)
    if tol is None:
        return u.inv(tid, "bad_int")
    c = u.str_id(d.get("convention"), 20)
    if c not in ("exact_daily", "whole_month"):
        return u.inv(tid, "bad_enum")
    days = (e - s).days + 1
    months = (e.year - s.year) * 12 + (e.month - s.month) + 1
    daily = u.div_he(amt * days, dy)
    monthly = u.div_he(amt * months, 12)
    var = daily - monthly
    if c == "exact_daily":
        rec, alt = daily, monthly
    else:
        rec, alt = monthly, daily
    return {"task_id": tid, "status": "valid", "recognized_cents": rec, "alternative_cents": alt,
            "variance_cents": var, "term_days": days, "months_touched": months,
            "within_policy": abs(var) <= tol, "convention": c}

def _r_fin_rev_asc606_dist_price_protect(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("on_hand_units", "verified_units", "old_wholesale_cents", "new_wholesale_cents", "reserve_balance_cents")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    oh = u.int_in(d.get("on_hand_units"), 0, 10**9)
    if oh is None:
        return u.inv(tid, "bad_int")
    vu = u.int_in(d.get("verified_units"), 0, 10**9)
    if vu is None:
        return u.inv(tid, "bad_int")
    old = u.int_in(d.get("old_wholesale_cents"), 0, 10**12)
    if old is None:
        return u.inv(tid, "bad_int")
    new = u.int_in(d.get("new_wholesale_cents"), 0, 10**12)
    if new is None:
        return u.inv(tid, "bad_int")
    res = u.int_in(d.get("reserve_balance_cents"), 0, 10**12)
    if res is None:
        return u.inv(tid, "bad_int")
    if vu > oh or old < new:
        return u.inv(tid, "bad_range")
    drop = old - new
    credit = vu * drop
    extra = credit - res
    if extra < 0:
        extra = 0
    return {"task_id": tid, "status": "valid", "verified_units": vu, "price_drop_cents": drop,
            "credit_cents": credit, "reserve_balance_cents": res, "additional_reserve_cents": extra}

def _r_fin_rev_asc606_fob_shipping_cut(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("ship_date", "pod_date", "fob_terms", "period_end", "invoice_amount_cents", "cogs_amount_cents")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    ship = u.parse_date(d.get("ship_date"))
    pod = u.parse_date(d.get("pod_date"))
    pe = u.parse_date(d.get("period_end"))
    if ship is None or pod is None or pe is None:
        return u.inv(tid, "bad_date")
    if pod < ship:
        return u.inv(tid, "bad_range")
    terms = u.str_id(d.get("fob_terms"), 20)
    if terms not in ("origin", "destination"):
        return u.inv(tid, "bad_enum")
    inv = u.int_in(d.get("invoice_amount_cents"), 0, 10**12)
    if inv is None:
        return u.inv(tid, "bad_int")
    cogs = u.int_in(d.get("cogs_amount_cents"), 0, 10**12)
    if cogs is None:
        return u.inv(tid, "bad_int")
    control = ship if terms == "origin" else pod
    transit = control > pe
    if transit:
        rec_rev, def_rev, rec_cogs, def_cogs = 0, inv, 0, cogs
    else:
        rec_rev, def_rev, rec_cogs, def_cogs = inv, 0, cogs, 0
    return {"task_id": tid, "status": "valid", "fob_terms": terms, "control_date": control.isoformat(),
            "in_transit": transit, "recognized_revenue_cents": rec_rev, "deferred_revenue_cents": def_rev,
            "recognized_cogs_cents": rec_cogs, "deferred_cogs_cents": def_cogs}

def _r_fin_rev_asc606_franchise_init_fee(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("upfront_fee_cents", "site_ssp_cents", "training_ssp_cents", "ip_ssp_cents", "term_months", "method")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    fee = u.int_in(d.get("upfront_fee_cents"), 0, 10**12)
    if fee is None:
        return u.inv(tid, "bad_int")
    site = u.int_in(d.get("site_ssp_cents"), 0, 10**12)
    if site is None:
        return u.inv(tid, "bad_int")
    train = u.int_in(d.get("training_ssp_cents"), 0, 10**12)
    if train is None:
        return u.inv(tid, "bad_int")
    ip = u.int_in(d.get("ip_ssp_cents"), 0, 10**12)
    if ip is None:
        return u.inv(tid, "bad_int")
    months = u.int_in(d.get("term_months"), 1, 600)
    if months is None:
        return u.inv(tid, "bad_int")
    method = u.str_id(d.get("method"), 30)
    if method not in ("asu2021_02", "ssp_split"):
        return u.inv(tid, "bad_enum")
    if method == "asu2021_02":
        sa, ta, ia, pit, ot = 0, 0, fee, 0, fee
    else:
        total = site + train + ip
        if total <= 0:
            return u.inv(tid, "bad_range")
        sa = u.div_he(fee * site, total)
        if ip == 0:
            ta = fee - sa
            ia = 0
        else:
            ta = u.div_he(fee * train, total)
            ia = fee - sa - ta
        pit = sa + ta
        ot = ia
    monthly = u.div_he(ot, months)
    return {"task_id": tid, "status": "valid", "method": method, "site_alloc_cents": sa,
            "training_alloc_cents": ta, "ip_alloc_cents": ia, "point_in_time_cents": pit,
            "over_time_cents": ot, "monthly_recognition_cents": monthly}

def _r_fin_rev_asc606_fx_nonmonetary_def(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("invoice_date", "payment_date", "period_end", "foreign_amount_minor",
           "invoice_spot_micros", "payment_spot_micros", "closing_spot_micros")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    invd = u.parse_date(d.get("invoice_date"))
    payd = u.parse_date(d.get("payment_date"))
    pe = u.parse_date(d.get("period_end"))
    if invd is None or payd is None or pe is None:
        return u.inv(tid, "bad_date")
    if invd > pe or payd > pe:
        return u.inv(tid, "bad_range")
    fc = u.int_in(d.get("foreign_amount_minor"), 0, 10**15)
    if fc is None:
        return u.inv(tid, "bad_int")
    inv_rate = u.int_in(d.get("invoice_spot_micros"), 1, 10**12)
    if inv_rate is None:
        return u.inv(tid, "bad_int")
    pay_rate = u.int_in(d.get("payment_spot_micros"), 1, 10**12)
    if pay_rate is None:
        return u.inv(tid, "bad_int")
    close_rate = u.int_in(d.get("closing_spot_micros"), 1, 10**12)
    if close_rate is None:
        return u.inv(tid, "bad_int")
    locked_rate = pay_rate if payd <= invd else inv_rate
    locked_usd = u.div_he(fc * locked_rate, 1000000)
    closing_usd = u.div_he(fc * close_rate, 1000000)
    return {"task_id": tid, "status": "valid", "locked_rate_micros": locked_rate,
            "locked_deferred_cents": locked_usd, "closing_rate_micros": close_rate,
            "closing_revalued_cents": closing_usd, "fx_revaluation_gain_cents": closing_usd - locked_usd}

def _r_fin_rev_asc606_gift_escheat_break(tid, d, u):
    r = ("escheat_cents", "nonescheat_cents", "redeemed_cents", "breakage_cents")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    m = [k for k in r if k not in d]
    if m:
        return u.need(tid, m)
    e, n, rd, bk = (u.int_in(d[k], 0, 10 ** 15) for k in r)
    if None in (e, n, rd, bk):
        return u.inv(tid, "bad_int")
    den = rd + bk
    rev = u.div_he(n * bk, den) if den else 0
    nl = n - rev
    return {"task_id": tid, "status": "valid", "escheat_liability_cents": e,
            "nonescheat_breakage_revenue_cents": rev,
            "nonescheat_liability_cents": nl, "total_liability_cents": e + nl}

def _r_fin_rev_asc606_hardware_saas_pkg(tid, d, u):
    r = ("price_cents", "hardware_ssp_cents", "install_ssp_cents", "saas_ssp_cents")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    m = [k for k in r if k not in d]
    if m:
        return u.need(tid, m)
    tp, h, i, s = (u.int_in(d[k], 0, 10 ** 15) for k in r)
    if None in (tp, h, i, s):
        return u.inv(tid, "bad_int")
    tot = h + i + s
    if tot == 0:
        return u.inv(tid, "bad_int")
    ha = u.div_he(tp * h, tot)
    if s == 0:
        ia = tp - ha
        sa = 0
    else:
        ia = u.div_he(tp * i, tot)
        sa = tp - ha - ia
    return {"task_id": tid, "status": "valid", "hardware_revenue_cents": ha,
            "install_revenue_cents": ia, "saas_deferred_cents": sa,
            "day1_revenue_cents": ha + ia, "saas_monthly_cents": u.div_he(sa, 36)}

def _r_fin_rev_asc606_hospital_drg_net(tid, d, u):
    r = ("gross_cents", "contractual_cents", "concession_cents", "charity_cents", "bad_debt_cents")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    m = [k for k in r if k not in d]
    if m:
        return u.need(tid, m)
    g, c, s, ch, bd = (u.int_in(d[k], 0, 10 ** 15) for k in r)
    if None in (g, c, s, ch, bd):
        return u.inv(tid, "bad_int")
    ded = c + s + ch
    netp = g - ded
    if netp < 0:
        return u.inv(tid, "bad_int")
    nc = netp - bd
    if nc < 0:
        return u.inv(tid, "bad_int")
    return {"task_id": tid, "status": "valid", "contractual_adjustments_cents": c,
            "implicit_price_concessions_cents": s, "charity_care_cents": ch,
            "bad_debt_expense_cents": bd, "total_deductions_cents": ded,
            "net_patient_revenue_cents": netp, "net_collectible_cents": nc}

def _r_fin_rev_asc606_input_vs_output(tid, d, u):
    r = ("contract_cents", "est_cost_cents", "labor_cents", "installed_cents", "uninstalled_cents", "waste_cents", "milestone_bps")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    m = [k for k in r if k not in d]
    if m:
        return u.need(tid, m)
    c = u.int_in(d["contract_cents"], 0, 10 ** 15)
    est = u.int_in(d["est_cost_cents"], 1, 10 ** 15)
    lab = u.int_in(d["labor_cents"], 0, 10 ** 15)
    ins = u.int_in(d["installed_cents"], 0, 10 ** 15)
    un = u.int_in(d["uninstalled_cents"], 0, 10 ** 15)
    w = u.int_in(d["waste_cents"], 0, 10 ** 15)
    mb = u.int_in(d["milestone_bps"], 0, 10000)
    if None in (c, est, lab, ins, un, w, mb):
        return u.inv(tid, "bad_int")
    qc = lab + ins
    ip = u.div_he(qc * 10000, est)
    ir = u.div_he(c * qc, est)
    orv = u.div_he(c * mb, 10000)
    return {"task_id": tid, "status": "valid", "qualifying_cost_cents": qc,
            "input_progress_bps": ip, "input_revenue_cents": ir,
            "output_revenue_cents": orv, "revenue_diff_cents": ir - orv}

def _r_fin_rev_asc606_ins_agency_comm(tid, d, u):
    r = ("new_comm_cents", "renewal_comm_cents", "persistency_bps", "constraint_bps", "discount_bps", "renewal_years")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    m = [k for k in r if k not in d]
    if m:
        return u.need(tid, m)
    nc = u.int_in(d["new_comm_cents"], 0, 10 ** 15)
    rc = u.int_in(d["renewal_comm_cents"], 0, 10 ** 15)
    pe = u.int_in(d["persistency_bps"], 0, 10000)
    co = u.int_in(d["constraint_bps"], 0, 10000)
    dr = u.int_in(d["discount_bps"], 0, 10000)
    yr = u.int_in(d["renewal_years"], 1, 20)
    if None in (nc, rc, pe, co, dr, yr):
        return u.inv(tid, "bad_int")
    exp = u.div_he(rc * pe, 10000)
    unc = u.div_he(exp * (10000 - co), 10000)
    num = unc * 10000
    fac = 1
    pv = 0
    for _ in range(yr):
        fac *= 10000 + dr
        pv += u.div_he(num, fac)
        num *= 10000
    return {"task_id": tid, "status": "valid", "expected_annual_renewal_cents": exp,
            "unconstrained_annual_renewal_cents": unc, "renewal_pv_cents": pv,
            "contract_asset_cents": pv, "total_transaction_price_cents": nc + pv}

HANDLERS = {
    "fin-rev-asc340-cost-to-fulfill": _r_fin_rev_asc340_cost_to_fulfill,
    "fin-rev-asc340-cost-to-obtain": _r_fin_rev_asc340_cost_to_obtain,
    "fin-rev-asc606-ad-impression-deliv": _r_fin_rev_asc606_ad_impression_deliv,
    "fin-rev-asc606-bill-and-hold-gate": _r_fin_rev_asc606_bill_and_hold_gate,
    "fin-rev-asc606-cobrand-card-split": _r_fin_rev_asc606_cobrand_card_split,
    "fin-rev-asc606-collect-step1-fail": _r_fin_rev_asc606_collect_step1_fail,
    "fin-rev-asc606-consign-sellthru": _r_fin_rev_asc606_consign_sellthru,
    "fin-rev-asc606-contract-asset-liab": _r_fin_rev_asc606_contract_asset_liab,
    "fin-rev-asc606-coop-slotting-fees": _r_fin_rev_asc606_coop_slotting_fees,
    "fin-rev-asc606-crypto-invoice-rev": _r_fin_rev_asc606_crypto_invoice_rev,
    "fin-rev-asc606-daily-vs-whole-mo": _r_fin_rev_asc606_daily_vs_whole_mo,
    "fin-rev-asc606-dist-price-protect": _r_fin_rev_asc606_dist_price_protect,
    "fin-rev-asc606-fob-shipping-cut": _r_fin_rev_asc606_fob_shipping_cut,
    "fin-rev-asc606-franchise-init-fee": _r_fin_rev_asc606_franchise_init_fee,
    "fin-rev-asc606-fx-nonmonetary-def": _r_fin_rev_asc606_fx_nonmonetary_def,
    "fin-rev-asc606-gift-escheat-break": _r_fin_rev_asc606_gift_escheat_break,
    "fin-rev-asc606-hardware-saas-pkg": _r_fin_rev_asc606_hardware_saas_pkg,
    "fin-rev-asc606-hospital-drg-net": _r_fin_rev_asc606_hospital_drg_net,
    "fin-rev-asc606-input-vs-output": _r_fin_rev_asc606_input_vs_output,
    "fin-rev-asc606-ins-agency-comm": _r_fin_rev_asc606_ins_agency_comm,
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
