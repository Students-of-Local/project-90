#!/usr/bin/env python3
"""Clean-room independent verifier for fin-rev-asc606-service-warranty."""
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
  "adp_acp_nondiscrim": "fin-tax-401k-adp-acp-nondiscrim",
  "asc606_var_consid_constraint": "fin-rev-asc606-var-consid-constr",
  "fica_tip_credit": "fin-tax-8846-fica-tip-credit",
  "financing_pv": "fin-rev-asc606-sig-financing-pv",
  "fire_1099_validate": "fin-tax-1099-fire-1220-validate",
  "k1099_gl_tie": "fin-tax-1099k-processor-gl-tie",
  "royalty_tiers": "fin-rev-asc606-tiered-royalty-step",
  "saas_bookings_billings_rev": "fin-saas-bookings-billings-rev",
  "saas_defrev_waterfall": "fin-saas-defrev-waterfall-tieout",
  "saas_leapyear_mrr": "fin-saas-leapyear-304375-mrr",
  "setup_fee": "fin-rev-asc606-upfront-setup-fee",
  "shipping_policy": "fin-rev-asc606-shipping-fulfill",
  "sla_credit": "fin-rev-asc606-sla-credit-reduce",
  "ssp_alloc": "fin-rev-asc606-ssp-relative-alloc",
  "tax_1095c_aca_ale_afford": "fin-tax-1095c-aca-ale-afford",
  "telecom_handset": "fin-rev-asc606-telecom-handset",
  "term_convenience": "fin-rev-asc606-term-convenience",
  "upgrade_roadmap": "fin-rev-asc606-upgrade-roadmap",
  "vfcp_late_401k": "fin-tax-5500-late-401k-vfcp",
  "warranty_split": "fin-rev-asc606-service-warranty"
}
REQ_FIELDS = {
  "fin-rev-asc606-service-warranty": [
    "contract_price_cents",
    "equipment_ssp_cents",
    "service_warranty_ssp_cents",
    "assurance_warranty_cost_cents",
    "coverage_months"
  ],
  "fin-rev-asc606-shipping-fulfill": [
    "product_price_cents",
    "shipping_charge_cents",
    "shipping_cost_cents",
    "product_ssp_cents",
    "shipping_ssp_cents",
    "policy"
  ],
  "fin-rev-asc606-sig-financing-pv": [
    "upfront_payment_cents",
    "deferred_payment_cents",
    "annual_rate_bps",
    "term_months"
  ],
  "fin-rev-asc606-sla-credit-reduce": [
    "monthly_fee_cents",
    "month_minutes",
    "downtime_minutes",
    "sla_target_bps",
    "tier2_uptime_bps",
    "tier1_credit_bps",
    "tier2_credit_bps"
  ],
  "fin-rev-asc606-ssp-relative-alloc": [
    "transaction_price_cents",
    "license_ssp_cents",
    "onboarding_ssp_cents",
    "support_ssp_cents"
  ],
  "fin-rev-asc606-telecom-handset": [
    "bundle_cents",
    "handset_ssp_cents",
    "service_ssp_cents",
    "upfront_bill_cents",
    "term_months"
  ],
  "fin-rev-asc606-term-convenience": [
    "stated_term_months",
    "notice_months",
    "monthly_fee_cents",
    "penalty_cents",
    "threshold_cents"
  ],
  "fin-rev-asc606-tiered-royalty-step": [
    "net_sales_cents",
    "band1_limit_cents",
    "band2_limit_cents",
    "band1_rate_bp",
    "band2_rate_bp",
    "band3_rate_bp",
    "retro_flag"
  ],
  "fin-rev-asc606-upfront-setup-fee": [
    "fee_cents",
    "initial_term_months",
    "expected_life_months",
    "distinct_service"
  ],
  "fin-rev-asc606-upgrade-roadmap": [
    "total_contract_cents",
    "software_ssp_cents",
    "other_ssp_cents",
    "upgrade_delivered"
  ],
  "fin-rev-asc606-var-consid-constr": [
    "method",
    "fixed_cents",
    "prob_bps",
    "amounts_cents",
    "constraint_floor_cents"
  ],
  "fin-saas-bookings-billings-rev": [
    "new_acv_cents",
    "renewal_acv_cents",
    "new_term_months",
    "renewal_term_months",
    "invoiced_billings_cents",
    "opening_defrev_cents",
    "closing_defrev_cents"
  ],
  "fin-saas-defrev-waterfall-tieout": [
    "beginning_defrev_cents",
    "gross_billings_cents",
    "credits_cents",
    "gaap_revenue_cents",
    "fx_reval_cents",
    "ending_defrev_cents"
  ],
  "fin-saas-leapyear-304375-mrr": [
    "acv_cents",
    "year",
    "month"
  ],
  "fin-tax-1095c-aca-ale-afford": [
    "monthly_fte",
    "line14_code",
    "line15_cents",
    "line16_code",
    "w2_wages_cents",
    "fpl_annual_cents",
    "rate_of_pay_cents"
  ],
  "fin-tax-1099-fire-1220-validate": [
    "form_type",
    "record_count",
    "payee_count",
    "control_total_cents",
    "detail_total_cents",
    "invalid_tin_count",
    "invalid_state_count",
    "record_width"
  ],
  "fin-tax-1099k-processor-gl-tie": [
    "gross_box1a_cents",
    "sales_tax_cents",
    "tips_cents",
    "refunds_cents",
    "chargebacks_cents",
    "gl_net_revenue_cents"
  ],
  "fin-tax-401k-adp-acp-nondiscrim": [
    "employees"
  ],
  "fin-tax-5500-late-401k-vfcp": [
    "deduction_date",
    "deposit_date",
    "amount_cents",
    "annual_rate_bps",
    "grace_days"
  ],
  "fin-tax-8846-fica-tip-credit": [
    "employees"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-rev-asc606-service-warranty": [
    "assurance_warranty_cost_cents",
    "contract_price_cents",
    "coverage_months",
    "equipment_ssp_cents",
    "service_warranty_ssp_cents"
  ],
  "fin-rev-asc606-shipping-fulfill": [
    "policy",
    "product_price_cents",
    "product_ssp_cents",
    "shipping_charge_cents",
    "shipping_cost_cents",
    "shipping_ssp_cents"
  ],
  "fin-rev-asc606-sig-financing-pv": [
    "annual_rate_bps",
    "deferred_payment_cents",
    "term_months",
    "upfront_payment_cents"
  ],
  "fin-rev-asc606-sla-credit-reduce": [
    "downtime_minutes",
    "month_minutes",
    "monthly_fee_cents",
    "sla_target_bps",
    "tier1_credit_bps",
    "tier2_credit_bps",
    "tier2_uptime_bps"
  ],
  "fin-rev-asc606-ssp-relative-alloc": [
    "license_ssp_cents",
    "onboarding_ssp_cents",
    "support_ssp_cents",
    "transaction_price_cents"
  ],
  "fin-rev-asc606-telecom-handset": [
    "bundle_cents",
    "handset_ssp_cents",
    "service_ssp_cents",
    "term_months",
    "upfront_bill_cents"
  ],
  "fin-rev-asc606-term-convenience": [
    "monthly_fee_cents",
    "notice_months",
    "penalty_cents",
    "stated_term_months",
    "threshold_cents"
  ],
  "fin-rev-asc606-tiered-royalty-step": [
    "band1_limit_cents",
    "band1_rate_bp",
    "band2_limit_cents",
    "band2_rate_bp",
    "band3_rate_bp",
    "net_sales_cents",
    "retro_flag"
  ],
  "fin-rev-asc606-upfront-setup-fee": [
    "distinct_service",
    "expected_life_months",
    "fee_cents",
    "initial_term_months"
  ],
  "fin-rev-asc606-upgrade-roadmap": [
    "other_ssp_cents",
    "software_ssp_cents",
    "total_contract_cents",
    "upgrade_delivered"
  ],
  "fin-rev-asc606-var-consid-constr": [
    "amounts_cents",
    "constraint_floor_cents",
    "fixed_cents",
    "method",
    "prob_bps"
  ],
  "fin-saas-bookings-billings-rev": [
    "closing_defrev_cents",
    "invoiced_billings_cents",
    "new_acv_cents",
    "new_term_months",
    "opening_defrev_cents",
    "renewal_acv_cents",
    "renewal_term_months"
  ],
  "fin-saas-defrev-waterfall-tieout": [
    "beginning_defrev_cents",
    "credits_cents",
    "ending_defrev_cents",
    "fx_reval_cents",
    "gaap_revenue_cents",
    "gross_billings_cents"
  ],
  "fin-saas-leapyear-304375-mrr": [
    "acv_cents",
    "month",
    "year"
  ],
  "fin-tax-1095c-aca-ale-afford": [
    "fpl_annual_cents",
    "line14_code",
    "line15_cents",
    "line16_code",
    "monthly_fte",
    "rate_of_pay_cents",
    "w2_wages_cents"
  ],
  "fin-tax-1099-fire-1220-validate": [
    "control_total_cents",
    "detail_total_cents",
    "form_type",
    "invalid_state_count",
    "invalid_tin_count",
    "payee_count",
    "record_count",
    "record_width"
  ],
  "fin-tax-1099k-processor-gl-tie": [
    "chargebacks_cents",
    "gl_net_revenue_cents",
    "gross_box1a_cents",
    "refunds_cents",
    "sales_tax_cents",
    "tips_cents"
  ],
  "fin-tax-401k-adp-acp-nondiscrim": [
    "employees",
    "employees_csv"
  ],
  "fin-tax-5500-late-401k-vfcp": [
    "amount_cents",
    "annual_rate_bps",
    "deduction_date",
    "deposit_date",
    "grace_days"
  ],
  "fin-tax-8846-fica-tip-credit": [
    "employees"
  ]
}.items()}
CSV_MODES = {
  "fin-tax-401k-adp-acp-nondiscrim": [
    "employees",
    "employees_csv"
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


def _c_fin_rev_asc606_service_warranty(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = (
        "contract_price_cents",
        "equipment_ssp_cents",
        "service_warranty_ssp_cents",
        "assurance_warranty_cost_cents",
        "coverage_months",
    )
    missing = [k for k in req if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    price = u.int_in(d.get("contract_price_cents"), 0, 10**13)
    equip = u.int_in(d.get("equipment_ssp_cents"), 0, 10**13)
    serv = u.int_in(d.get("service_warranty_ssp_cents"), 0, 10**13)
    cost = u.int_in(d.get("assurance_warranty_cost_cents"), 0, 10**13)
    months = u.int_in(d.get("coverage_months"), 1, 120)
    if price is None or equip is None or serv is None or cost is None or months is None:
        return u.inv(tid, "bad_int")
    if equip + serv <= 0:
        return u.inv(tid, "bad_ssp")
    ext = u.div_he(price * serv, equip + serv)
    equipment_rev = price - ext
    monthly = u.div_he(ext, months)
    if equipment_rev < 0 or ext < 0 or monthly < 0:
        return u.inv(tid, "bad_alloc")
    return {
        "task_id": tid,
        "status": "valid",
        "equipment_revenue_cents": equipment_rev,
        "extended_warranty_revenue_cents": ext,
        "assurance_accrual_cents": cost,
        "monthly_warranty_revenue_cents": monthly,
    }

def _c_fin_rev_asc606_shipping_fulfill(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = (
        "product_price_cents",
        "shipping_charge_cents",
        "shipping_cost_cents",
        "product_ssp_cents",
        "shipping_ssp_cents",
        "policy",
    )
    missing = [k for k in req if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    price = u.int_in(d.get("product_price_cents"), 0, 10**13)
    charge = u.int_in(d.get("shipping_charge_cents"), 0, 10**13)
    cost = u.int_in(d.get("shipping_cost_cents"), 0, 10**13)
    prod_ssp = u.int_in(d.get("product_ssp_cents"), 0, 10**13)
    ship_ssp = u.int_in(d.get("shipping_ssp_cents"), 0, 10**13)
    policy = u.str_id(d.get("policy"), 24)
    if price is None or charge is None or cost is None or prod_ssp is None or ship_ssp is None:
        return u.inv(tid, "bad_int")
    if policy not in ("fulfillment", "distinct_po"):
        return u.inv(tid, "bad_policy")
    if prod_ssp + ship_ssp <= 0:
        return u.inv(tid, "bad_ssp")
    total = price + charge
    if policy == "fulfillment":
        product_rev = total
        shipping_rev = 0
        expense = cost
        deferred_cost = 0
    else:
        shipping_rev = u.div_he(total * ship_ssp, prod_ssp + ship_ssp)
        product_rev = total - shipping_rev
        expense = 0
        deferred_cost = cost
    return {
        "task_id": tid,
        "status": "valid",
        "product_revenue_cents": product_rev,
        "shipping_revenue_cents": shipping_rev,
        "fulfillment_expense_cents": expense,
        "deferred_cost_cents": deferred_cost,
    }

def _c_fin_rev_asc606_sig_financing_pv(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = (
        "upfront_payment_cents",
        "deferred_payment_cents",
        "annual_rate_bps",
        "term_months",
    )
    missing = [k for k in req if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    upfront = u.int_in(d.get("upfront_payment_cents"), 0, 10**13)
    deferred = u.int_in(d.get("deferred_payment_cents"), 0, 10**13)
    rate = u.int_in(d.get("annual_rate_bps"), 0, 10000)
    term = u.int_in(d.get("term_months"), 13, 120)
    if upfront is None or deferred is None or rate is None or term is None:
        return u.inv(tid, "bad_int")
    if upfront + deferred <= 0:
        return u.inv(tid, "bad_amount")
    base = 120000
    pv_deferred = u.div_he(deferred * (base ** term), (base + rate) ** term)
    revenue = upfront + pv_deferred
    interest = deferred - pv_deferred
    if interest < 0 or revenue < 0:
        return u.inv(tid, "bad_pv")
    return {
        "task_id": tid,
        "status": "valid",
        "revenue_cents": revenue,
        "imputed_interest_cents": interest,
        "total_cash_cents": upfront + deferred,
    }

def _c_fin_rev_asc606_sla_credit_reduce(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = (
        "monthly_fee_cents",
        "month_minutes",
        "downtime_minutes",
        "sla_target_bps",
        "tier2_uptime_bps",
        "tier1_credit_bps",
        "tier2_credit_bps",
    )
    missing = [k for k in req if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    fee = u.int_in(d.get("monthly_fee_cents"), 0, 10**13)
    month = u.int_in(d.get("month_minutes"), 1, 44640)
    down = u.int_in(d.get("downtime_minutes"), 0, 44640)
    target = u.int_in(d.get("sla_target_bps"), 1, 10000)
    tier2_up = u.int_in(d.get("tier2_uptime_bps"), 0, 10000)
    tier1_cr = u.int_in(d.get("tier1_credit_bps"), 0, 10000)
    tier2_cr = u.int_in(d.get("tier2_credit_bps"), 0, 10000)
    if fee is None or month is None or down is None or target is None or tier2_up is None or tier1_cr is None or tier2_cr is None:
        return u.inv(tid, "bad_int")
    if down > month:
        return u.inv(tid, "bad_range")
    if tier2_up > target:
        return u.inv(tid, "bad_tier")
    up_num = (month - down) * 10000
    if up_num >= target * month:
        credit_bps = 0
    elif up_num < tier2_up * month:
        credit_bps = tier2_cr
    else:
        credit_bps = tier1_cr
    uptime_bps = u.div_he(up_num, month)
    credit_cents = u.div_he(fee * credit_bps, 10000)
    net = fee - credit_cents
    if net < 0 or credit_cents < 0:
        return u.inv(tid, "bad_credit")
    return {
        "task_id": tid,
        "status": "valid",
        "uptime_bps": uptime_bps,
        "credit_bps": credit_bps,
        "credit_cents": credit_cents,
        "net_revenue_cents": net,
    }

def _c_fin_rev_asc606_ssp_relative_alloc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = (
        "transaction_price_cents",
        "license_ssp_cents",
        "onboarding_ssp_cents",
        "support_ssp_cents",
    )
    missing = [k for k in req if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    price = u.int_in(d.get("transaction_price_cents"), 0, 10**13)
    lic = u.int_in(d.get("license_ssp_cents"), 0, 10**13)
    onb = u.int_in(d.get("onboarding_ssp_cents"), 0, 10**13)
    sup = u.int_in(d.get("support_ssp_cents"), 0, 10**13)
    if price is None or lic is None or onb is None or sup is None:
        return u.inv(tid, "bad_int")
    total_ssp = lic + onb + sup
    if total_ssp <= 0:
        return u.inv(tid, "bad_ssp")
    lic_rev = u.div_he(price * lic, total_ssp)
    onb_rev = u.div_he(price * onb, total_ssp)
    sup_rev = price - lic_rev - onb_rev
    if sup_rev < 0:
        lic_rev = u.div_he(price * lic, total_ssp)
        rem = price - lic_rev
        den = onb + sup
        onb_rev = u.div_he(rem * onb, den) if den > 0 else 0
        sup_rev = rem - onb_rev
    if lic_rev < 0 or onb_rev < 0 or sup_rev < 0:
        return u.inv(tid, "bad_alloc")
    allocated_sum = lic_rev + onb_rev + sup_rev
    return {
        "task_id": tid,
        "status": "valid",
        "license_revenue_cents": lic_rev,
        "onboarding_revenue_cents": onb_rev,
        "support_revenue_cents": sup_rev,
        "allocated_sum_cents": allocated_sum,
    }

def _c_fin_rev_asc606_telecom_handset(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("bundle_cents", "handset_ssp_cents", "service_ssp_cents", "upfront_bill_cents", "term_months")
    allowed = set(req)
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_payload")
    if set(d) - allowed:
        return u.inv(tid, "unknown_field")
    missing = [x for x in req if x not in d]
    if missing:
        return u.need(tid, missing)
    vals = [u.int_in(d["bundle_cents"], 0, 10**12), u.int_in(d["handset_ssp_cents"], 1, 10**12),
            u.int_in(d["service_ssp_cents"], 1, 10**12), u.int_in(d["upfront_bill_cents"], 0, 10**12),
            u.int_in(d["term_months"], 1, 1200)]
    if any(v is None for v in vals):
        return u.inv(tid, "bad_int")
    b, h, s, up, t = vals
    handset = u.div_he(b * h, h + s)
    service = b - handset
    asset = handset - up
    out = {"task_id": tid, "status": "valid"}
    out["handset_alloc_cents"] = handset
    out["service_alloc_cents"] = service
    out["contract_asset_cents"] = asset
    out["monthly_service_rev_cents"] = u.div_he(service, t)
    out["monthly_unwind_cents"] = u.div_he(asset, t)
    return out

def _c_fin_rev_asc606_term_convenience(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("stated_term_months", "notice_months", "monthly_fee_cents", "penalty_cents", "threshold_cents")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_payload")
    if not set(d).issubset(set(req)):
        return u.inv(tid, "unknown_field")
    missing = [x for x in req if x not in d]
    if missing:
        return u.need(tid, missing)
    st = u.int_in(d["stated_term_months"], 1, 1200)
    no = u.int_in(d["notice_months"], 0, 1200)
    mf = u.int_in(d["monthly_fee_cents"], 0, 10**12)
    pc = u.int_in(d["penalty_cents"], 0, 10**12)
    th = u.int_in(d["threshold_cents"], 1, 10**12)
    if None in (st, no, mf, pc, th):
        return u.inv(tid, "bad_int")
    substantive = pc >= th
    enforceable = st if substantive else (st if no > st else no)
    return {"task_id": tid, "status": "valid", "substantive_penalty": substantive,
            "enforceable_term_months": enforceable, "truncated_months": st - enforceable,
            "recognized_revenue_cents": enforceable * mf}

def _c_fin_rev_asc606_tiered_royalty_step(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("net_sales_cents", "band1_limit_cents", "band2_limit_cents", "band1_rate_bp", "band2_rate_bp", "band3_rate_bp", "retro_flag")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_payload")
    if set(d) - set(req):
        return u.inv(tid, "unknown_field")
    missing = [x for x in req if x not in d]
    if missing:
        return u.need(tid, missing)
    v = [u.int_in(d["net_sales_cents"], 0, 10**12), u.int_in(d["band1_limit_cents"], 0, 10**12),
         u.int_in(d["band2_limit_cents"], 0, 10**12), u.int_in(d["band1_rate_bp"], 0, 10000),
         u.int_in(d["band2_rate_bp"], 0, 10000), u.int_in(d["band3_rate_bp"], 0, 10000),
         u.int_in(d["retro_flag"], 0, 1)]
    if any(x is None for x in v):
        return u.inv(tid, "bad_int")
    ns, b1, b2, r1, r2, r3, rf = v
    if b2 < b1:
        return u.inv(tid, "bad_int")
    s1 = min(ns, b1)
    s2 = min(max(ns - b1, 0), b2 - b1)
    s3 = max(ns - b2, 0)
    marginal = u.div_he(s1 * r1, 10000) + u.div_he(s2 * r2, 10000) + u.div_he(s3 * r3, 10000)
    if rf == 1:
        rate = (r3, r2, r1)[0 if ns > b2 else (1 if ns > b1 else 2)]
        accrued = u.div_he(ns * rate, 10000)
    else:
        accrued = marginal
    effective = 0 if ns == 0 else u.div_he(accrued * 10000, ns)
    return {"task_id": tid, "status": "valid", "marginal_royalty_cents": marginal,
            "accrued_royalty_cents": accrued, "effective_bp": effective}

def _c_fin_rev_asc606_upfront_setup_fee(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("fee_cents", "initial_term_months", "expected_life_months", "distinct_service")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_payload")
    if set(d) - set(req):
        return u.inv(tid, "unknown_field")
    missing = [x for x in req if x not in d]
    if missing:
        return u.need(tid, missing)
    fee = u.int_in(d["fee_cents"], 0, 10**12)
    it = u.int_in(d["initial_term_months"], 1, 1200)
    el = u.int_in(d["expected_life_months"], 1, 1200)
    ds = u.int_in(d["distinct_service"], 0, 1)
    if None in (fee, it, el, ds):
        return u.inv(tid, "bad_int")
    if ds == 1:
        return {"task_id": tid, "status": "valid", "recognized_day1_cents": fee,
                "monthly_amort_cents": 0, "amort_months": 0, "last_month_amort_cents": 0}
    monthly = u.div_he(fee, el)
    return {"task_id": tid, "status": "valid", "recognized_day1_cents": 0,
            "monthly_amort_cents": monthly, "amort_months": el,
            "last_month_amort_cents": fee - monthly * (el - 1)}

def _c_fin_rev_asc606_upgrade_roadmap(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("total_contract_cents", "software_ssp_cents", "other_ssp_cents", "upgrade_delivered")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_payload")
    if not set(d).issubset(set(req)):
        return u.inv(tid, "unknown_field")
    missing = [x for x in req if x not in d]
    if missing:
        return u.need(tid, missing)
    tot = u.int_in(d["total_contract_cents"], 0, 10**12)
    sw = u.int_in(d["software_ssp_cents"], 1, 10**12)
    ot = u.int_in(d["other_ssp_cents"], 1, 10**12)
    dl = u.int_in(d["upgrade_delivered"], 0, 1)
    if None in (tot, sw, ot, dl):
        return u.inv(tid, "bad_int")
    alloc = u.div_he(tot * sw, sw + ot)
    rest = tot - alloc
    released = alloc if dl == 1 else 0
    return {"task_id": tid, "status": "valid", "upgrade_alloc_cents": alloc,
            "other_alloc_cents": rest, "released_upgrade_cents": released,
            "deferred_upgrade_cents": 0 if dl == 1 else alloc,
            "total_recognized_cents": rest + released}

def _c_fin_rev_asc606_var_consid_constr(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("method", "fixed_cents", "prob_bps", "amounts_cents", "constraint_floor_cents")
    miss = []
    for k in req:
        if k not in d:
            miss.append(k)
    if miss:
        return u.need(tid, miss)
    allowed = set(req)
    for k in d.keys():
        if k not in allowed:
            return u.inv(tid, "unknown_field")
    method = d["method"]
    if not (type(method) is str and method in ("expected_value", "most_likely")):
        return u.inv(tid, "bad_method")
    fixed = u.int_in(d["fixed_cents"], 0, 1000000000000000)
    if fixed is None:
        return u.inv(tid, "bad_int")
    probs = d["prob_bps"]
    amts = d["amounts_cents"]
    if type(probs) is not list or type(amts) is not list:
        return u.inv(tid, "bad_list")
    if not probs or len(probs) != len(amts) or len(probs) > 50:
        return u.inv(tid, "bad_list")
    pairs = []
    total_p = 0
    for i in range(len(probs)):
        p = u.int_in(probs[i], 0, 10000)
        a = u.int_in(amts[i], 0, 1000000000000000)
        if p is None or a is None:
            return u.inv(tid, "bad_int")
        total_p += p
        pairs.append((p, a))
    if total_p != 10000:
        return u.inv(tid, "bad_prob_sum")
    floor = u.int_in(d["constraint_floor_cents"], 0, 1000000000000000)
    if floor is None:
        return u.inv(tid, "bad_int")
    if method == "expected_value":
        weighted = 0
        for p, a in pairs:
            weighted += p * a
        raw = u.div_he(weighted, 10000)
    else:
        raw = pairs[0][1]
        best = pairs[0][0]
        for p, a in pairs[1:]:
            if p > best:
                best = p
                raw = a
    constrained = max(raw, floor)
    return {"task_id": tid, "status": "valid", "method": method, "raw_variable_cents": raw, "constrained_variable_cents": constrained, "transaction_price_cents": fixed + constrained}

def _c_fin_saas_bookings_billings_rev(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("new_acv_cents", "renewal_acv_cents", "new_term_months", "renewal_term_months", "invoiced_billings_cents", "opening_defrev_cents", "closing_defrev_cents")
    miss = []
    for k in req:
        if k not in d:
            miss.append(k)
    if miss:
        return u.need(tid, miss)
    allowed = set(req)
    for k in d.keys():
        if k not in allowed:
            return u.inv(tid, "unknown_field")
    vals = []
    for k, lo, hi in (("new_acv_cents", 0, 1000000000000000), ("renewal_acv_cents", 0, 1000000000000000), ("new_term_months", 1, 120), ("renewal_term_months", 1, 120), ("invoiced_billings_cents", 0, 1000000000000000), ("opening_defrev_cents", 0, 1000000000000000), ("closing_defrev_cents", 0, 1000000000000000)):
        v = u.int_in(d[k], lo, hi)
        if v is None:
            return u.inv(tid, "bad_int")
        vals.append(v)
    na, ra, nt, rt, ib, od, cd = vals
    expected = 0
    for acv, term in ((na, nt), (ra, rt)):
        expected += u.div_he(acv * term, 12)
    diff = ib - expected
    return {"task_id": tid, "status": "valid", "bookings_cents": na + ra, "expected_billings_cents": expected, "billings_diff_cents": diff, "gaap_revenue_cents": ib + od - cd, "reconciled": diff == 0}

def _c_fin_saas_defrev_waterfall_tieout(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("beginning_defrev_cents", "gross_billings_cents", "credits_cents", "gaap_revenue_cents", "fx_reval_cents", "ending_defrev_cents")
    miss = []
    for k in req:
        if k not in d:
            miss.append(k)
    if miss:
        return u.need(tid, miss)
    allowed = set(req)
    for k in d.keys():
        if k not in allowed:
            return u.inv(tid, "unknown_field")
    bd = u.int_in(d["beginning_defrev_cents"], 0, 1000000000000000)
    gb = u.int_in(d["gross_billings_cents"], 0, 1000000000000000)
    cr = u.int_in(d["credits_cents"], 0, 1000000000000000)
    gr = u.int_in(d["gaap_revenue_cents"], 0, 1000000000000000)
    fx = u.int_in(d["fx_reval_cents"], -1000000000000000, 1000000000000000)
    ed = u.int_in(d["ending_defrev_cents"], 0, 1000000000000000)
    if bd is None or gb is None or cr is None or gr is None or fx is None or ed is None:
        return u.inv(tid, "bad_int")
    net = gb - cr
    computed = bd + net - gr + fx
    diff = ed - computed
    return {"task_id": tid, "status": "valid", "net_billings_cents": net, "computed_ending_defrev_cents": computed, "ending_diff_cents": diff, "proof_ok": diff == 0}

def _c_fin_saas_leapyear_304375_mrr(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("acv_cents", "year", "month")
    miss = []
    for k in req:
        if k not in d:
            miss.append(k)
    if miss:
        return u.need(tid, miss)
    allowed = set(req)
    for k in d.keys():
        if k not in allowed:
            return u.inv(tid, "unknown_field")
    acv = u.int_in(d["acv_cents"], 0, 1000000000000000)
    year = u.int_in(d["year"], 1900, 2200)
    month = u.int_in(d["month"], 1, 12)
    if acv is None or year is None or month is None:
        return u.inv(tid, "bad_int")
    leap = (year % 4 == 0 and year % 100 != 0) or year % 400 == 0
    feb = 29 if leap else 28
    dims = (31, feb, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    diy = 0
    for x in dims:
        diy += x
    before = 0
    for i in range(month - 1):
        before += dims[i]
    dim = dims[month - 1]
    start = before + 1
    end = before + dim
    cum_before = u.div_he(acv * (start - 1), diy)
    cum_end = u.div_he(acv * end, diy)
    prev_end = u.div_he(acv * (end - 1), diy)
    full_total = u.div_he(acv * (diy - 0), diy)
    return {"task_id": tid, "status": "valid", "days_in_year": diy, "days_in_month": dim, "mrr_cents": u.div_he(acv, 12), "month_revenue_cents": cum_end - cum_before, "daily_last_day_cents": cum_end - prev_end, "full_year_total_cents": full_total, "full_year_exact": full_total == acv}

def _c_fin_tax_1095c_aca_ale_afford(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    req = ("monthly_fte", "line14_code", "line15_cents", "line16_code", "w2_wages_cents", "fpl_annual_cents", "rate_of_pay_cents")
    miss = []
    for k in req:
        if k not in d:
            miss.append(k)
    if miss:
        return u.need(tid, miss)
    allowed = set(req)
    for k in d.keys():
        if k not in allowed:
            return u.inv(tid, "unknown_field")
    ftes = d["monthly_fte"]
    if type(ftes) is not list or len(ftes) != 12:
        return u.inv(tid, "bad_list")
    total = 0
    for x in ftes:
        v = u.int_in(x, 0, 1000000)
        if v is None:
            return u.inv(tid, "bad_int")
        total += v
    c14 = d["line14_code"]
    if not (type(c14) is str and len(c14) == 2 and c14[0] == "1" and "A" <= c14[1] <= "Z"):
        return u.inv(tid, "bad_code")
    c16 = d["line16_code"]
    if not (type(c16) is str and len(c16) == 2 and c16[0] == "2" and c16[1] in "ABCDEFGH"):
        return u.inv(tid, "bad_code")
    l15 = u.int_in(d["line15_cents"], 0, 1000000000000)
    w2 = u.int_in(d["w2_wages_cents"], 0, 1000000000000000)
    fpl = u.int_in(d["fpl_annual_cents"], 1, 1000000000000000)
    rop = u.int_in(d["rate_of_pay_cents"], 0, 1000000000000000)
    if l15 is None or w2 is None or fpl is None or rop is None:
        return u.inv(tid, "bad_int")
    fpl_m = u.div_he(fpl * 902, 120000)
    w2_m = u.div_he(w2 * 902, 120000)
    rop_m = u.div_he(rop * 130 * 902, 10000)
    return {"task_id": tid, "status": "valid", "line14_code": c14, "line16_code": c16, "ale": total >= 600, "avg_fte_hundredths": u.div_he(total * 100, 12), "fpl_monthly_share_cents": fpl_m, "w2_monthly_share_cents": w2_m, "rop_monthly_share_cents": rop_m, "affordable": (l15 <= fpl_m or l15 <= w2_m or l15 <= rop_m)}

def _c_fin_tax_1099_fire_1220_validate(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    fields = ("form_type", "record_count", "payee_count", "control_total_cents",
              "detail_total_cents", "invalid_tin_count", "invalid_state_count", "record_width")
    miss = [k for k in fields if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    ft = u.str_id(d.get("form_type"))
    if ft not in ("1099-NEC", "1099-MISC", "1099-DIV", "1099-INT"):
        return u.inv(tid, "bad_input")
    vals = [
        u.int_in(d.get("record_count"), 0, 1000000),
        u.int_in(d.get("payee_count"), 0, 1000000),
        u.int_in(d.get("control_total_cents"), 0, 1000000000000),
        u.int_in(d.get("detail_total_cents"), 0, 1000000000000),
        u.int_in(d.get("invalid_tin_count"), 0, 1000000),
        u.int_in(d.get("invalid_state_count"), 0, 1000000),
        u.int_in(d.get("record_width"), 0, 100000),
    ]
    if any(v is None for v in vals):
        return u.inv(tid, "bad_input")
    rc, pc, ct, dt, it, isc, rw = vals
    if rw != 750 or it != 0 or isc != 0 or rc != pc + 2 or ct != dt:
        return u.inv(tid, "bad_input")
    return {"task_id": tid, "status": "valid", "form_type": ft, "payee_count": pc,
            "record_count": rc, "control_total_cents": ct, "file_bytes": rc * 750}

def _c_fin_tax_1099k_processor_gl_tie(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    fields = ("gross_box1a_cents", "sales_tax_cents", "tips_cents", "refunds_cents",
              "chargebacks_cents", "gl_net_revenue_cents")
    miss = [k for k in fields if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    n = []
    for k in fields:
        v = u.int_in(d.get(k), 0, 1000000000000)
        if v is None:
            return u.inv(tid, "bad_input")
        n.append(v)
    g, st, ti, rf, cb, gl = n
    net = g - st - ti - rf - cb
    if net < 0 or net != gl:
        return u.inv(tid, "bad_input")
    return {"task_id": tid, "status": "valid", "gross_box1a_cents": g,
            "net_revenue_cents": net, "deductions_cents": g - net}

def _c_fin_tax_401k_adp_acp_nondiscrim(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    j = "employees" in d and d["employees"] is not None
    c = "employees_csv" in d and d["employees_csv"] is not None
    if not j and not c:
        return u.need(tid, ["employees"])
    rows = []
    if j:
        arr = d.get("employees")
        if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
            return u.inv(tid, "bad_input")
        for item in arr:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            eid = u.str_id(item.get("id"))
            hce = item.get("hce")
            comp = u.int_in(item.get("comp_cents"), 0, 1000000000000)
            dfr = u.int_in(item.get("def_cents"), 0, 1000000000000)
            mtc = u.int_in(item.get("match_cents"), 0, 1000000000000)
            if eid is None or not isinstance(hce, bool) or comp is None or dfr is None or mtc is None:
                return u.inv(tid, "bad_input")
            rows.append((eid, hce, comp, dfr, mtc))
    else:
        raw = d.get("employees_csv")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        parsed = u.parse_csv(raw, ("id", "hce", "comp_cents", "def_cents", "match_cents"), max_rows=50)
        if parsed is None:
            return u.inv(tid, "bad_input")
        if len(parsed) > 0 and isinstance(parsed[0], (list, tuple)) and len(parsed[0]) == 5 and parsed[0][0] == "id":
            parsed = parsed[1:]
        if len(parsed) < 1:
            return u.inv(tid, "bad_input")
        for row in parsed:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_input")
            eid = u.str_id(row[0])
            hce = u.csv_bool(row[1])
            comp = u.csv_int(row[2], 0, 1000000000000)
            dfr = u.csv_int(row[3], 0, 1000000000000)
            mtc = u.csv_int(row[4], 0, 1000000000000)
            if eid is None or hce is None or comp is None or dfr is None or mtc is None:
                return u.inv(tid, "bad_input")
            rows.append((eid, hce, comp, dfr, mtc))
    hc = 0
    nc = 0
    hcomp = 0
    hdef = 0
    hmatch = 0
    ncomp = 0
    ndef = 0
    nmatch = 0
    for eid, hce, comp, dfr, mtc in rows:
        if dfr > comp or mtc > comp:
            return u.inv(tid, "bad_input")
        if hce:
            hc += 1
            hcomp += comp
            hdef += dfr
            hmatch += mtc
        else:
            nc += 1
            ncomp += comp
            ndef += dfr
            nmatch += mtc
    if hc == 0 or nc == 0 or hcomp <= 0 or ncomp <= 0:
        return u.inv(tid, "bad_input")
    h_adp = u.div_he(hdef * 10000, hcomp)
    n_adp = u.div_he(ndef * 10000, ncomp)
    h_acp = u.div_he(hmatch * 10000, hcomp)
    n_acp = u.div_he(nmatch * 10000, ncomp)
    adp_allow = n_adp + 200
    if n_adp * 2 > adp_allow:
        adp_allow = n_adp * 2
    acp_allow = n_acp + 200
    if n_acp * 2 > acp_allow:
        acp_allow = n_acp * 2
    adp_pass = h_adp <= adp_allow
    acp_pass = h_acp <= acp_allow
    ex_def = 0
    if not adp_pass:
        ex_def = hdef - (hcomp * adp_allow) // 10000
        if ex_def < 0:
            ex_def = 0
    ex_match = 0
    if not acp_pass:
        ex_match = hmatch - (hcomp * acp_allow) // 10000
        if ex_match < 0:
            ex_match = 0
    return {"task_id": tid, "status": "valid", "hce_count": hc, "nhce_count": nc,
            "adp_hce_bps": h_adp, "adp_nhce_bps": n_adp,
            "acp_hce_bps": h_acp, "acp_nhce_bps": n_acp,
            "adp_pass": adp_pass, "acp_pass": acp_pass,
            "excess_deferral_cents": ex_def, "excess_match_cents": ex_match}

def _c_fin_tax_5500_late_401k_vfcp(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    fields = ("deduction_date", "deposit_date", "amount_cents", "annual_rate_bps", "grace_days")
    miss = [k for k in fields if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    ded = u.parse_date(d.get("deduction_date"))
    dep = u.parse_date(d.get("deposit_date"))
    amt = u.int_in(d.get("amount_cents"), 0, 1000000000000)
    rate = u.int_in(d.get("annual_rate_bps"), 0, 10000)
    grace = u.int_in(d.get("grace_days"), 0, 60)
    if ded is None or dep is None or amt is None or rate is None or grace is None:
        return u.inv(tid, "bad_input")
    if dep < ded:
        return u.inv(tid, "bad_input")
    days = (dep - ded).days
    late = days - grace
    if late < 0:
        late = 0
    if late > 0:
        interest = u.div_he(amt * rate * late, 3650000)
        tax = u.div_he(amt * 1500, 10000)
    else:
        interest = 0
        tax = 0
    return {"task_id": tid, "status": "valid", "days_between": days, "late_days": late,
            "interest_cents": interest, "excise_tax_cents": tax,
            "total_due_cents": interest + tax}

def _c_fin_tax_8846_fica_tip_credit(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    if "employees" not in d or d["employees"] is None:
        return u.need(tid, ["employees"])
    arr = d.get("employees")
    if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
        return u.inv(tid, "bad_input")
    base = 0
    exc = 0
    cred = 0
    for item in arr:
        if not isinstance(item, dict):
            return u.inv(tid, "bad_input")
        hrs = u.int_in(item.get("hours"), 0, 200)
        wage = u.int_in(item.get("wage_cents"), 0, 1000000000000)
        tips = u.int_in(item.get("tips_cents"), 0, 1000000000000)
        if hrs is None or wage is None or tips is None:
            return u.inv(tid, "bad_input")
        need = 515 * hrs - wage
        if need < 0:
            need = 0
        excess = tips - need
        if excess < 0:
            excess = 0
        base += need
        exc += excess
        cred += u.div_he(excess * 765, 10000)
    return {"task_id": tid, "status": "valid", "employee_count": len(arr),
            "baseline_tips_cents": base, "excess_tips_cents": exc, "credit_cents": cred}

VERIFIERS = {
    "fin-rev-asc606-service-warranty": _c_fin_rev_asc606_service_warranty,
    "fin-rev-asc606-shipping-fulfill": _c_fin_rev_asc606_shipping_fulfill,
    "fin-rev-asc606-sig-financing-pv": _c_fin_rev_asc606_sig_financing_pv,
    "fin-rev-asc606-sla-credit-reduce": _c_fin_rev_asc606_sla_credit_reduce,
    "fin-rev-asc606-ssp-relative-alloc": _c_fin_rev_asc606_ssp_relative_alloc,
    "fin-rev-asc606-telecom-handset": _c_fin_rev_asc606_telecom_handset,
    "fin-rev-asc606-term-convenience": _c_fin_rev_asc606_term_convenience,
    "fin-rev-asc606-tiered-royalty-step": _c_fin_rev_asc606_tiered_royalty_step,
    "fin-rev-asc606-upfront-setup-fee": _c_fin_rev_asc606_upfront_setup_fee,
    "fin-rev-asc606-upgrade-roadmap": _c_fin_rev_asc606_upgrade_roadmap,
    "fin-rev-asc606-var-consid-constr": _c_fin_rev_asc606_var_consid_constr,
    "fin-saas-bookings-billings-rev": _c_fin_saas_bookings_billings_rev,
    "fin-saas-defrev-waterfall-tieout": _c_fin_saas_defrev_waterfall_tieout,
    "fin-saas-leapyear-304375-mrr": _c_fin_saas_leapyear_304375_mrr,
    "fin-tax-1095c-aca-ale-afford": _c_fin_tax_1095c_aca_ale_afford,
    "fin-tax-1099-fire-1220-validate": _c_fin_tax_1099_fire_1220_validate,
    "fin-tax-1099k-processor-gl-tie": _c_fin_tax_1099k_processor_gl_tie,
    "fin-tax-401k-adp-acp-nondiscrim": _c_fin_tax_401k_adp_acp_nondiscrim,
    "fin-tax-5500-late-401k-vfcp": _c_fin_tax_5500_late_401k_vfcp,
    "fin-tax-8846-fica-tip-credit": _c_fin_tax_8846_fica_tip_credit,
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
