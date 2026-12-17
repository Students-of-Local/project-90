#!/usr/bin/env python3
"""Clean-room independent verifier for fin-rev-asc340-cost-to-fulfill."""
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


def _c_fin_rev_asc340_cost_to_fulfill(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    fields = (
        "setup_hours",
        "hourly_cost_cents",
        "contract_recoverable_cents",
        "deferred_revenue_cents",
        "amort_months",
    )
    miss = []
    for f in fields:
        if f not in d or d[f] is None:
            miss.append(f)
    if miss:
        return u.need(tid, miss)
    h = u.int_in(d["setup_hours"], 0, 100000)
    r = u.int_in(d["hourly_cost_cents"], 1, 10000000)
    rec = u.int_in(d["contract_recoverable_cents"], 0, 100000000000000)
    dr = u.int_in(d["deferred_revenue_cents"], 1, 100000000000000)
    mo = u.int_in(d["amort_months"], 1, 120)
    if h is None or r is None or rec is None or dr is None or mo is None:
        return u.inv(tid, "E002")
    labor = h * r
    capitalized = labor
    if rec < capitalized:
        capitalized = rec
    if dr < capitalized:
        capitalized = dr
    return {
        "task_id": tid,
        "status": "valid",
        "labor_cents": labor,
        "capitalized_cents": capitalized,
        "monthly_amort_cents": u.div_he(capitalized, mo),
        "monthly_revenue_cents": u.div_he(dr, mo),
        "deferred_cents": dr,
    }

def _c_fin_rev_asc340_cost_to_obtain(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    fields = (
        "commission_cents",
        "discretionary_bonus_cents",
        "fixed_salary_cents",
        "renewal_delta_cents",
        "initial_months",
        "renewal_months",
        "expected_renewals",
    )
    miss = []
    for f in fields:
        if f not in d or d[f] is None:
            miss.append(f)
    if miss:
        return u.need(tid, miss)
    c = u.int_in(d["commission_cents"], 0, 1000000000000000)
    b = u.int_in(d["discretionary_bonus_cents"], 0, 1000000000000000)
    s = u.int_in(d["fixed_salary_cents"], 0, 1000000000000000)
    x = u.int_in(d["renewal_delta_cents"], 0, 1000000000000000)
    i = u.int_in(d["initial_months"], 1, 120)
    r = u.int_in(d["renewal_months"], 1, 120)
    n = u.int_in(d["expected_renewals"], 0, 20)
    if None in (c, b, s, x, i, r, n):
        return u.inv(tid, "E002")
    capitalized = c + x
    life = i + n * r
    return {
        "task_id": tid,
        "status": "valid",
        "capitalized_cents": capitalized,
        "benefit_life_months": life,
        "monthly_amort_cents": u.div_he(capitalized, life),
        "excluded_cents": b + s,
    }

def _c_fin_rev_asc606_ad_impression_deliv(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    fields = (
        "contracted_impressions",
        "delivered_impressions",
        "makegood_impressions",
        "price_cents",
    )
    miss = []
    for f in fields:
        if f not in d or d[f] is None:
            miss.append(f)
    if miss:
        return u.need(tid, miss)
    c = u.int_in(d["contracted_impressions"], 1, 1000000000)
    dl = u.int_in(d["delivered_impressions"], 0, 1000000000)
    mg = u.int_in(d["makegood_impressions"], 0, 1000000000)
    pr = u.int_in(d["price_cents"], 0, 1000000000000000)
    if c is None or dl is None or mg is None or pr is None:
        return u.inv(tid, "E002")
    applied = dl + mg
    if applied > c:
        applied = c
    rev = u.div_he(pr * applied, c)
    return {
        "task_id": tid,
        "status": "valid",
        "applied_impressions": applied,
        "shortfall_impressions": c - applied,
        "recognized_cents": rev,
        "deferred_cents": pr - rev,
    }

def _c_fin_rev_asc606_bill_and_hold_gate(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    fields = (
        "amount_cents",
        "substantive_reason",
        "segregated",
        "ready_to_ship",
        "redirect_ability",
    )
    miss = []
    for f in fields:
        if f not in d or d[f] is None:
            miss.append(f)
    if miss:
        return u.need(tid, miss)
    amt = u.int_in(d["amount_cents"], 0, 1000000000000000)
    rsn = u.csv_bool(d["substantive_reason"])
    seg = u.csv_bool(d["segregated"])
    rdy = u.csv_bool(d["ready_to_ship"])
    red = u.csv_bool(d["redirect_ability"])
    if None in (amt, rsn, seg, rdy, red):
        return u.inv(tid, "E002")
    ok = bool(rsn and seg and rdy and (not red))
    rec = amt if ok else 0
    return {
        "task_id": tid,
        "status": "valid",
        "eligible": ok,
        "recognized_cents": rec,
        "deferred_cents": amt - rec,
    }

def _c_fin_rev_asc606_cobrand_card_split(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "E001")
    fields = (
        "upfront_cents",
        "ongoing_cents",
        "ip_ssp",
        "points_ssp",
        "marketing_ssp",
    )
    miss = []
    for f in fields:
        if f not in d or d[f] is None:
            miss.append(f)
    if miss:
        return u.need(tid, miss)
    up = u.int_in(d["upfront_cents"], 0, 1000000000000000)
    og = u.int_in(d["ongoing_cents"], 0, 1000000000000000)
    a = u.int_in(d["ip_ssp"], 1, 1000000)
    b = u.int_in(d["points_ssp"], 1, 1000000)
    c = u.int_in(d["marketing_ssp"], 1, 1000000)
    if None in (up, og, a, b, c):
        return u.inv(tid, "E002")
    total = up + og
    denom = a + b + c
    ipa = u.div_he(total * a, denom)
    pta = u.div_he(total * b, denom)
    return {
        "task_id": tid,
        "status": "valid",
        "total_cents": total,
        "ip_alloc_cents": ipa,
        "points_alloc_cents": pta,
        "marketing_alloc_cents": total - ipa - pta,
    }

def _c_fin_rev_asc606_collect_step1_fail(tid, d, u):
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

def _c_fin_rev_asc606_consign_sellthru(tid, d, u):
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

def _c_fin_rev_asc606_contract_asset_liab(tid, d, u):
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

def _c_fin_rev_asc606_coop_slotting_fees(tid, d, u):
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

def _c_fin_rev_asc606_crypto_invoice_rev(tid, d, u):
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

def _c_fin_rev_asc606_daily_vs_whole_mo(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = []
    for k in ("start_date", "end_date", "annual_amount_cents", "days_in_year", "convention", "tolerance_cents"):
        if k not in d or d.get(k) is None:
            miss.append(k)
    if miss:
        return u.need(tid, miss)
    a = u.parse_date(d.get("start_date"))
    b = u.parse_date(d.get("end_date"))
    if a is None or b is None:
        return u.inv(tid, "bad_date")
    if a > b:
        return u.inv(tid, "bad_range")
    money = u.int_in(d.get("annual_amount_cents"), 0, 10**12)
    if money is None:
        return u.inv(tid, "bad_int")
    basis = u.int_in(d.get("days_in_year"), 365, 366)
    if basis is None:
        return u.inv(tid, "bad_int")
    cap = u.int_in(d.get("tolerance_cents"), 0, 10**12)
    if cap is None:
        return u.inv(tid, "bad_int")
    mode = u.str_id(d.get("convention"), 20)
    if mode != "exact_daily" and mode != "whole_month":
        return u.inv(tid, "bad_enum")
    n_days = (b - a).days + 1
    n_months = (b.year - a.year) * 12 + (b.month - a.month) + 1
    exact = u.div_he(money * n_days, basis)
    whole = u.div_he(money * n_months, 12)
    diff = exact - whole
    rec, alt = (exact, whole) if mode == "exact_daily" else (whole, exact)
    return {"task_id": tid, "status": "valid", "recognized_cents": rec, "alternative_cents": alt,
            "variance_cents": diff, "term_days": n_days, "months_touched": n_months,
            "within_policy": abs(diff) <= cap, "convention": mode}

def _c_fin_rev_asc606_dist_price_protect(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = [k for k in ("on_hand_units", "verified_units", "old_wholesale_cents", "new_wholesale_cents", "reserve_balance_cents")
            if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    held = u.int_in(d.get("on_hand_units"), 0, 10**9)
    if held is None:
        return u.inv(tid, "bad_int")
    checked = u.int_in(d.get("verified_units"), 0, 10**9)
    if checked is None:
        return u.inv(tid, "bad_int")
    before = u.int_in(d.get("old_wholesale_cents"), 0, 10**12)
    if before is None:
        return u.inv(tid, "bad_int")
    after = u.int_in(d.get("new_wholesale_cents"), 0, 10**12)
    if after is None:
        return u.inv(tid, "bad_int")
    reserve = u.int_in(d.get("reserve_balance_cents"), 0, 10**12)
    if reserve is None:
        return u.inv(tid, "bad_int")
    if checked > held or before < after:
        return u.inv(tid, "bad_range")
    delta = before - after
    memo = checked * delta
    top_up = memo - reserve
    if top_up < 0:
        top_up = 0
    return {"task_id": tid, "status": "valid", "verified_units": checked, "price_drop_cents": delta,
            "credit_cents": memo, "reserve_balance_cents": reserve, "additional_reserve_cents": top_up}

def _c_fin_rev_asc606_fob_shipping_cut(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = [k for k in ("ship_date", "pod_date", "fob_terms", "period_end", "invoice_amount_cents", "cogs_amount_cents")
            if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    sd = u.parse_date(d.get("ship_date"))
    pd = u.parse_date(d.get("pod_date"))
    end = u.parse_date(d.get("period_end"))
    if sd is None or pd is None or end is None:
        return u.inv(tid, "bad_date")
    if pd < sd:
        return u.inv(tid, "bad_range")
    incoterm = u.str_id(d.get("fob_terms"), 20)
    if incoterm != "origin" and incoterm != "destination":
        return u.inv(tid, "bad_enum")
    revenue = u.int_in(d.get("invoice_amount_cents"), 0, 10**12)
    if revenue is None:
        return u.inv(tid, "bad_int")
    cost = u.int_in(d.get("cogs_amount_cents"), 0, 10**12)
    if cost is None:
        return u.inv(tid, "bad_int")
    transfer = sd if incoterm == "origin" else pd
    deferred = transfer > end
    if deferred:
        rr, dr, rc, dc = 0, revenue, 0, cost
    else:
        rr, dr, rc, dc = revenue, 0, cost, 0
    return {"task_id": tid, "status": "valid", "fob_terms": incoterm, "control_date": transfer.isoformat(),
            "in_transit": deferred, "recognized_revenue_cents": rr, "deferred_revenue_cents": dr,
            "recognized_cogs_cents": rc, "deferred_cogs_cents": dc}

def _c_fin_rev_asc606_franchise_init_fee(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = [k for k in ("upfront_fee_cents", "site_ssp_cents", "training_ssp_cents", "ip_ssp_cents", "term_months", "method")
            if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    total_fee = u.int_in(d.get("upfront_fee_cents"), 0, 10**12)
    if total_fee is None:
        return u.inv(tid, "bad_int")
    ssp_site = u.int_in(d.get("site_ssp_cents"), 0, 10**12)
    if ssp_site is None:
        return u.inv(tid, "bad_int")
    ssp_train = u.int_in(d.get("training_ssp_cents"), 0, 10**12)
    if ssp_train is None:
        return u.inv(tid, "bad_int")
    ssp_ip = u.int_in(d.get("ip_ssp_cents"), 0, 10**12)
    if ssp_ip is None:
        return u.inv(tid, "bad_int")
    n_term = u.int_in(d.get("term_months"), 1, 600)
    if n_term is None:
        return u.inv(tid, "bad_int")
    rule = u.str_id(d.get("method"), 30)
    if rule != "asu2021_02" and rule != "ssp_split":
        return u.inv(tid, "bad_enum")
    if rule == "asu2021_02":
        a_site, a_train, a_ip, at_point, overtime = 0, 0, total_fee, 0, total_fee
    else:
        pool = ssp_site + ssp_train + ssp_ip
        if pool <= 0:
            return u.inv(tid, "bad_range")
        a_site = u.div_he(total_fee * ssp_site, pool)
        if ssp_ip == 0:
            a_train = total_fee - a_site
            a_ip = 0
        else:
            a_train = u.div_he(total_fee * ssp_train, pool)
            a_ip = total_fee - a_site - a_train
        at_point = a_site + a_train
        overtime = a_ip
    per_month = u.div_he(overtime, n_term)
    return {"task_id": tid, "status": "valid", "method": rule, "site_alloc_cents": a_site,
            "training_alloc_cents": a_train, "ip_alloc_cents": a_ip, "point_in_time_cents": at_point,
            "over_time_cents": overtime, "monthly_recognition_cents": per_month}

def _c_fin_rev_asc606_fx_nonmonetary_def(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = [k for k in ("invoice_date", "payment_date", "period_end", "foreign_amount_minor",
                        "invoice_spot_micros", "payment_spot_micros", "closing_spot_micros")
            if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    idate = u.parse_date(d.get("invoice_date"))
    pdate = u.parse_date(d.get("payment_date"))
    period = u.parse_date(d.get("period_end"))
    if idate is None or pdate is None or period is None:
        return u.inv(tid, "bad_date")
    if idate > period or pdate > period:
        return u.inv(tid, "bad_range")
    foreign = u.int_in(d.get("foreign_amount_minor"), 0, 10**15)
    if foreign is None:
        return u.inv(tid, "bad_int")
    inv_spot = u.int_in(d.get("invoice_spot_micros"), 1, 10**12)
    if inv_spot is None:
        return u.inv(tid, "bad_int")
    pay_spot = u.int_in(d.get("payment_spot_micros"), 1, 10**12)
    if pay_spot is None:
        return u.inv(tid, "bad_int")
    close_spot = u.int_in(d.get("closing_spot_micros"), 1, 10**12)
    if close_spot is None:
        return u.inv(tid, "bad_int")
    historic = pay_spot if pdate <= idate else inv_spot
    fixed = u.div_he(foreign * historic, 1000000)
    marked = u.div_he(foreign * close_spot, 1000000)
    return {"task_id": tid, "status": "valid", "locked_rate_micros": historic,
            "locked_deferred_cents": fixed, "closing_rate_micros": close_spot,
            "closing_revalued_cents": marked, "fx_revaluation_gain_cents": marked - fixed}

def _c_fin_rev_asc606_gift_escheat_break(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    ks = ["escheat_cents", "nonescheat_cents", "redeemed_cents", "breakage_cents"]
    miss = [k for k in ks if k not in d]
    if miss:
        return u.need(tid, miss)
    vals = {}
    for k in ks:
        x = u.int_in(d[k], 0, 10 ** 15)
        if x is None:
            return u.inv(tid, "bad_int")
        vals[k] = x
    e, n = vals["escheat_cents"], vals["nonescheat_cents"]
    den = vals["redeemed_cents"] + vals["breakage_cents"]
    rev = 0 if den == 0 else u.div_he(n * vals["breakage_cents"], den)
    return {"task_id": tid, "status": "valid", "escheat_liability_cents": e,
            "nonescheat_breakage_revenue_cents": rev,
            "nonescheat_liability_cents": n - rev, "total_liability_cents": e + n - rev}

def _c_fin_rev_asc606_hardware_saas_pkg(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    ks = ["price_cents", "hardware_ssp_cents", "install_ssp_cents", "saas_ssp_cents"]
    miss = [k for k in ks if k not in d]
    if miss:
        return u.need(tid, miss)
    v = {}
    for k in ks:
        x = u.int_in(d[k], 0, 10 ** 15)
        if x is None:
            return u.inv(tid, "bad_int")
        v[k] = x
    tp = v["price_cents"]
    h = v["hardware_ssp_cents"]
    i = v["install_ssp_cents"]
    s = v["saas_ssp_cents"]
    total = h + i + s
    if total == 0:
        return u.inv(tid, "bad_int")
    ha = u.div_he(tp * h, total)
    if s == 0:
        ia = tp - ha
        sa = 0
    else:
        ia = u.div_he(tp * i, total)
        sa = tp - ha - ia
    return {"task_id": tid, "status": "valid", "hardware_revenue_cents": ha,
            "install_revenue_cents": ia, "saas_deferred_cents": sa,
            "day1_revenue_cents": ha + ia, "saas_monthly_cents": u.div_he(sa, 36)}

def _c_fin_rev_asc606_hospital_drg_net(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    ks = ["gross_cents", "contractual_cents", "concession_cents", "charity_cents", "bad_debt_cents"]
    miss = [k for k in ks if k not in d]
    if miss:
        return u.need(tid, miss)
    v = []
    for k in ks:
        x = u.int_in(d[k], 0, 10 ** 15)
        if x is None:
            return u.inv(tid, "bad_int")
        v.append(x)
    g, c, s, ch, bd = v
    ded = c + s + ch
    netp = g - ded
    if netp < 0 or bd > netp:
        return u.inv(tid, "bad_int")
    return {"task_id": tid, "status": "valid", "contractual_adjustments_cents": c,
            "implicit_price_concessions_cents": s, "charity_care_cents": ch,
            "bad_debt_expense_cents": bd, "total_deductions_cents": ded,
            "net_patient_revenue_cents": netp, "net_collectible_cents": netp - bd}

def _c_fin_rev_asc606_input_vs_output(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    ks = ["contract_cents", "est_cost_cents", "labor_cents", "installed_cents",
          "uninstalled_cents", "waste_cents", "milestone_bps"]
    miss = [k for k in ks if k not in d]
    if miss:
        return u.need(tid, miss)
    v = {}
    for k in ks:
        hi = 10000 if k == "milestone_bps" else 10 ** 15
        lo = 1 if k == "est_cost_cents" else 0
        x = u.int_in(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "bad_int")
        v[k] = x
    qc = v["labor_cents"] + v["installed_cents"]
    c = v["contract_cents"]
    est = v["est_cost_cents"]
    ir = u.div_he(c * qc, est)
    orv = u.div_he(c * v["milestone_bps"], 10000)
    return {"task_id": tid, "status": "valid", "qualifying_cost_cents": qc,
            "input_progress_bps": u.div_he(qc * 10000, est),
            "input_revenue_cents": ir, "output_revenue_cents": orv,
            "revenue_diff_cents": ir - orv}

def _c_fin_rev_asc606_ins_agency_comm(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    ks = ["new_comm_cents", "renewal_comm_cents", "persistency_bps",
          "constraint_bps", "discount_bps", "renewal_years"]
    miss = [k for k in ks if k not in d]
    if miss:
        return u.need(tid, miss)
    v = {}
    for k in ks:
        if k == "renewal_years":
            x = u.int_in(d[k], 1, 20)
        elif k == "new_comm_cents" or k == "renewal_comm_cents":
            x = u.int_in(d[k], 0, 10 ** 15)
        else:
            x = u.int_in(d[k], 0, 10000)
        if x is None:
            return u.inv(tid, "bad_int")
        v[k] = x
    exp = u.div_he(v["renewal_comm_cents"] * v["persistency_bps"], 10000)
    unc = u.div_he(exp * (10000 - v["constraint_bps"]), 10000)
    n = unc * 10000
    f = 1
    pv = 0
    for _ in range(v["renewal_years"]):
        f *= 10000 + v["discount_bps"]
        pv += u.div_he(n, f)
        n *= 10000
    return {"task_id": tid, "status": "valid", "expected_annual_renewal_cents": exp,
            "unconstrained_annual_renewal_cents": unc, "renewal_pv_cents": pv,
            "contract_asset_cents": pv,
            "total_transaction_price_cents": v["new_comm_cents"] + pv}

VERIFIERS = {
    "fin-rev-asc340-cost-to-fulfill": _c_fin_rev_asc340_cost_to_fulfill,
    "fin-rev-asc340-cost-to-obtain": _c_fin_rev_asc340_cost_to_obtain,
    "fin-rev-asc606-ad-impression-deliv": _c_fin_rev_asc606_ad_impression_deliv,
    "fin-rev-asc606-bill-and-hold-gate": _c_fin_rev_asc606_bill_and_hold_gate,
    "fin-rev-asc606-cobrand-card-split": _c_fin_rev_asc606_cobrand_card_split,
    "fin-rev-asc606-collect-step1-fail": _c_fin_rev_asc606_collect_step1_fail,
    "fin-rev-asc606-consign-sellthru": _c_fin_rev_asc606_consign_sellthru,
    "fin-rev-asc606-contract-asset-liab": _c_fin_rev_asc606_contract_asset_liab,
    "fin-rev-asc606-coop-slotting-fees": _c_fin_rev_asc606_coop_slotting_fees,
    "fin-rev-asc606-crypto-invoice-rev": _c_fin_rev_asc606_crypto_invoice_rev,
    "fin-rev-asc606-daily-vs-whole-mo": _c_fin_rev_asc606_daily_vs_whole_mo,
    "fin-rev-asc606-dist-price-protect": _c_fin_rev_asc606_dist_price_protect,
    "fin-rev-asc606-fob-shipping-cut": _c_fin_rev_asc606_fob_shipping_cut,
    "fin-rev-asc606-franchise-init-fee": _c_fin_rev_asc606_franchise_init_fee,
    "fin-rev-asc606-fx-nonmonetary-def": _c_fin_rev_asc606_fx_nonmonetary_def,
    "fin-rev-asc606-gift-escheat-break": _c_fin_rev_asc606_gift_escheat_break,
    "fin-rev-asc606-hardware-saas-pkg": _c_fin_rev_asc606_hardware_saas_pkg,
    "fin-rev-asc606-hospital-drg-net": _c_fin_rev_asc606_hospital_drg_net,
    "fin-rev-asc606-input-vs-output": _c_fin_rev_asc606_input_vs_output,
    "fin-rev-asc606-ins-agency-comm": _c_fin_rev_asc606_ins_agency_comm,
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
