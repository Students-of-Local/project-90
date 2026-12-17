#!/usr/bin/env python3
"""Clean-room independent verifier for fin-gl-toast-pos-delivery-3p."""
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


def _c_fin_gl_toast_pos_delivery_3p(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    keys = (
        "cash_cents", "card_cents", "dd_gross", "dd_comm", "dd_promo",
        "ue_gross", "ue_comm", "ue_promo", "tax_cents", "tips_cents",
    )
    if any(k not in d or d[k] is None for k in keys):
        return u.need(tid, [k for k in keys if k not in d or d[k] is None])
    vals = []
    for k in keys:
        z = u.int_in(d[k], 0, 10**12)
        if z is None:
            return u.inv(tid, "BAD_INPUT")
        vals.append(z)
    cash, card, ddg, ddc, ddp, ueg, uec, uep, tax, tips = vals
    dd_net = ddg - ddc - ddp
    ue_net = ueg - uec - uep
    if dd_net < 0 or ue_net < 0:
        return u.inv(tid, "BAD_INPUT")
    dine = cash + card
    clearing = dine + dd_net + ue_net
    return {
        "task_id": tid, "status": "valid",
        "dine_in_total_cents": dine,
        "doordash_net_cents": dd_net,
        "ubereats_net_cents": ue_net,
        "marketplace_net_cents": dd_net + ue_net,
        "total_sales_cents": dine + ddg + ueg,
        "total_fees_cents": ddc + ddp + uec + uep,
        "sales_tax_cents": tax,
        "clearing_deposit_cents": clearing,
        "tip_je_cents": tips,
        "total_collected_cents": clearing + tax,
    }

def _c_fin_gl_undeposited_funds_age(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    keys = ("batch_id", "sale_date", "as_of_date", "clearing_cents", "bank_cents")
    missing = []
    for k in keys:
        if k not in d or d[k] is None:
            missing.append(k)
    if missing:
        return u.need(tid, missing)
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
    raw = d.get("deposit_date")
    if raw is not None and raw != "":
        dep = u.parse_date(raw)
        if dep is None or dep < sale or dep > asof:
            return u.inv(tid, "BAD_INPUT")

    import datetime as _dt

    def bd(a, b):
        s = a.toordinal()
        e = b.toordinal()
        if e <= s:
            return 0
        total = e - s
        whole, extra = divmod(total, 7)
        cnt = whole * 5
        wd = a.weekday()
        for j in range(1, extra + 1):
            if _dt.date.fromordinal(s + whole * 7 + j).weekday() < 5:
                cnt += 1
        return cnt

    open_amt = clearing - bank
    if dep is None:
        age = bd(sale, asof)
        aged = open_amt > 0 and age > 3
    elif open_amt > 0:
        age = bd(sale, asof)
        aged = age > 3
    else:
        age = bd(sale, dep)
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

def _c_fin_gl_utp_asc740_10_reserve(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    keys = ("outcomes", "as_of_date", "statute_end", "interest_bps", "penalty_bps")
    missing = [k for k in keys if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    asof = u.parse_date(d["as_of_date"])
    end = u.parse_date(d["statute_end"])
    ir = u.int_in(d["interest_bps"], 0, 10000)
    pr = u.int_in(d["penalty_bps"], 0, 10000)
    if asof is None or end is None or ir is None or pr is None:
        return u.inv(tid, "BAD_INPUT")
    raw = d["outcomes"]
    if not isinstance(raw, list) or len(raw) == 0:
        return u.inv(tid, "BAD_INPUT")
    pairs = []
    total_prob = 0
    for entry in raw:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            return u.inv(tid, "BAD_INPUT")
        amount = u.int_in(entry[0], 0, 10**12)
        prob = u.int_in(entry[1], 0, 10000)
        if amount is None or prob is None:
            return u.inv(tid, "BAD_INPUT")
        pairs.append((amount, prob))
        total_prob += prob
    if total_prob != 10000:
        return u.inv(tid, "BAD_INPUT")
    pairs = sorted(pairs, key=lambda q: -q[0])
    running = 0
    chosen = 0
    ok = False
    for amount, prob in pairs:
        running += prob
        chosen = amount
        if running > 5000:
            ok = True
            break
    days = (end - asof).days
    if days <= 0:
        return {
            "task_id": tid, "status": "valid", "recognized": ok,
            "measured_benefit_cents": chosen, "days_to_lapse": 0,
            "lapsed": True, "interest_cents": 0, "penalty_cents": 0,
            "total_reserve_cents": 0,
        }
    interest = u.div_he(chosen * ir * days, 10000 * 365)
    penalty = u.div_he(chosen * pr, 10000)
    return {
        "task_id": tid, "status": "valid", "recognized": ok,
        "measured_benefit_cents": chosen, "days_to_lapse": days,
        "lapsed": False, "interest_cents": interest,
        "penalty_cents": penalty,
        "total_reserve_cents": chosen + interest + penalty,
    }

def _c_fin_gl_warranty_reserve_asc460(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    keys = (
        "begin_reserve", "warranty_sales", "accrual_bps", "parts_cents",
        "labor_cents", "est_change",
    )
    missing = [k for k in keys if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    beg = u.int_in(d["begin_reserve"], 0, 10**12)
    sales = u.int_in(d["warranty_sales"], 0, 10**12)
    bps = u.int_in(d["accrual_bps"], 0, 10000)
    parts = u.int_in(d["parts_cents"], 0, 10**12)
    labor = u.int_in(d["labor_cents"], 0, 10**12)
    est = u.int_in(d["est_change"], -10**12, 10**12)
    if beg is None or sales is None or bps is None or parts is None or labor is None or est is None:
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

def _c_fin_gl_wip_job_cost_rollforward(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_INPUT")
    keys = ("job_id", "begin_wip", "material", "labor", "overhead", "completed")
    missing = [k for k in keys if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    jid = u.str_id(d["job_id"])
    beg = u.int_in(d["begin_wip"], 0, 10**12)
    mat = u.int_in(d["material"], 0, 10**12)
    lab = u.int_in(d["labor"], 0, 10**12)
    oh = u.int_in(d["overhead"], 0, 10**12)
    comp = d["completed"]
    if jid is None or beg is None or mat is None or lab is None or oh is None:
        return u.inv(tid, "BAD_INPUT")
    if not isinstance(comp, bool):
        return u.inv(tid, "BAD_INPUT")
    added = mat + lab + oh
    total = beg + added
    if comp:
        wip = 0
        fg = total
    else:
        wip = total
        fg = 0
    return {
        "task_id": tid, "status": "valid",
        "completed": comp,
        "costs_added_cents": added,
        "total_job_cost_cents": total,
        "ending_wip_cents": wip,
        "fg_cogs_cents": fg,
        "tied_out": beg + added == wip + fg,
    }

def _c_fin_gl_yearend_closing_re_je(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("revenue_cents", "cogs_cents", "opex_cents", "tax_cents", "dividends_cents")
    missing = [k for k in keys if k not in d or d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    r = u.int_in(d["revenue_cents"], 0, 1000000000000000)
    c = u.int_in(d["cogs_cents"], 0, 1000000000000000)
    o = u.int_in(d["opex_cents"], 0, 1000000000000000)
    t = u.int_in(d["tax_cents"], 0, 1000000000000000)
    v = u.int_in(d["dividends_cents"], 0, 1000000000000000)
    if r is None or c is None or o is None or t is None or v is None:
        return u.inv(tid, "bad_int")
    exp = c + o + t
    net = r - exp
    debit = r + exp + (net if net >= 0 else -net) + v
    return {
        "task_id": tid,
        "status": "valid",
        "net_income_cents": net,
        "income_summary_balance_cents": 0,
        "re_carryforward_cents": net - v,
        "post_close_pl_cents": 0,
        "je_debit_total_cents": debit,
        "je_credit_total_cents": debit,
        "balanced": True,
    }

def _c_fin_lease_asc842_5_criteria_test(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("title_transfer", "bargain_purchase_option", "lease_term_months", "economic_life_months", "pv_payments_cents", "fair_value_cents", "specialized_asset")
    missing = [k for k in keys if k not in d or d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    for k in ("title_transfer", "bargain_purchase_option", "specialized_asset"):
        if type(d[k]) is not bool:
            return u.inv(tid, "bad_type")
    lt = d["lease_term_months"]
    el = d["economic_life_months"]
    pv = d["pv_payments_cents"]
    fv = d["fair_value_cents"]
    if not isinstance(lt, int) or isinstance(lt, bool) or lt < 1 or lt > 12000:
        return u.inv(tid, "bad_int")
    if not isinstance(el, int) or isinstance(el, bool) or el < 1 or el > 12000:
        return u.inv(tid, "bad_int")
    if not isinstance(pv, int) or isinstance(pv, bool) or pv < 0 or pv > 1000000000000000:
        return u.inv(tid, "bad_int")
    if not isinstance(fv, int) or isinstance(fv, bool) or fv < 1 or fv > 1000000000000000:
        return u.inv(tid, "bad_int")
    t1 = d["title_transfer"]
    t2 = d["bargain_purchase_option"]
    t5 = d["specialized_asset"]
    t3 = (lt * 4) >= (el * 3)
    t4 = (pv * 10) >= (fv * 9)
    fin = t1 or t2 or t3 or t4 or t5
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

def _c_fin_lease_asc842_5yr_maturity(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("year1_cents", "year2_cents", "year3_cents", "year4_cents", "year5_cents", "thereafter_cents", "imputed_interest_cents", "bs_liability_cents")
    missing = [k for k in keys if k not in d or d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    parsed = {}
    for k in keys:
        x = u.int_in(d[k], 0, 1000000000000000)
        if x is None:
            return u.inv(tid, "bad_int")
        parsed[k] = x
    total = parsed["year1_cents"] + parsed["year2_cents"] + parsed["year3_cents"] + parsed["year4_cents"] + parsed["year5_cents"] + parsed["thereafter_cents"]
    if parsed["bs_liability_cents"] != total - parsed["imputed_interest_cents"]:
        return u.inv(tid, "unbalanced")
    return {
        "task_id": tid,
        "status": "valid",
        "year1_cents": parsed["year1_cents"],
        "year2_cents": parsed["year2_cents"],
        "year3_cents": parsed["year3_cents"],
        "year4_cents": parsed["year4_cents"],
        "year5_cents": parsed["year5_cents"],
        "thereafter_cents": parsed["thereafter_cents"],
        "undiscounted_total_cents": total,
        "imputed_interest_cents": parsed["imputed_interest_cents"],
        "bs_liability_cents": parsed["bs_liability_cents"],
        "proven": True,
    }

def _c_fin_lease_asc842_build_to_suit(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("lessee_controls_construction", "lessee_bears_cost_overruns", "lessee_legal_title", "lessor_funding_cents", "construction_cost_cents")
    missing = [k for k in keys if k not in d or d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    for k in ("lessee_controls_construction", "lessee_bears_cost_overruns", "lessee_legal_title"):
        if type(d[k]) is not bool:
            return u.inv(tid, "bad_type")
    fund = u.int_in(d["lessor_funding_cents"], 0, 1000000000000000)
    if fund is None:
        return u.inv(tid, "bad_int")
    cost = u.int_in(d["construction_cost_cents"], 1, 1000000000000000)
    if cost is None:
        return u.inv(tid, "bad_int")
    if fund > cost:
        return u.inv(tid, "bad_funding")
    flags = [d["lessee_controls_construction"], d["lessee_bears_cost_overruns"], d["lessee_legal_title"]]
    count = 0
    for f in flags:
        if f:
            count += 1
    controls = count >= 1
    model = "build_to_suit_lessee_asset" if controls else "standard_lease"
    return {
        "task_id": tid,
        "status": "valid",
        "accounting_model": model,
        "lessee_accounting_owner": controls,
        "control_flag_count": count,
        "asset_under_construction_cents": cost if controls else 0,
        "financing_obligation_cents": fund if controls else 0,
        "standard_commencement_lease": not controls,
    }

def _c_fin_lease_asc842_curr_noncurr(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    if "leases" not in d or d.get("leases") is None:
        return u.need(tid, ["leases"])
    leases = d["leases"]
    if type(leases) is not list or len(leases) == 0:
        return u.inv(tid, "bad_type")
    cur = 0
    noncur = 0
    total = 0
    tint = 0
    tpay = 0
    for item in leases:
        if type(item) is not dict:
            return u.inv(tid, "bad_type")
        if "balance_cents" not in item or "payment_cents" not in item or "rate_bps" not in item:
            return u.inv(tid, "bad_elem")
        if item["balance_cents"] is None or item["payment_cents"] is None or item["rate_bps"] is None:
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
        cur = cur + principal
        noncur = noncur + (bal - principal)
        total = total + bal
        tint = tint + interest
        tpay = tpay + pay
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

def _c_fin_lease_asc842_early_term_exit(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    need = []
    for key in ("rou_asset_cents", "lease_liability_cents", "termination_penalty_cents", "effective_date"):
        if key not in d or d[key] is None or d[key] == "":
            need.append(key)
    if need:
        return u.need(tid, need)
    rou = u.int_in(d["rou_asset_cents"], 0, 10**15)
    lib = u.int_in(d["lease_liability_cents"], 0, 10**15)
    pen = u.int_in(d["termination_penalty_cents"], 0, 10**15)
    eff = u.parse_date(d["effective_date"]) if type(d["effective_date"]) is str else None
    if rou is None or lib is None or pen is None or eff is None:
        return u.inv(tid, "bad_amount")
    gain = lib - rou - pen
    return {"task_id": tid, "status": "valid", "effective_date_ordinal": eff.toordinal(), "pnl_amount_cents": gain, "rou_derecognized_cents": rou, "liability_derecognized_cents": lib, "termination_penalty_cents": pen, "journal_balanced": True}

def _c_fin_lease_asc842_embedded_check(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    need = []
    for key in ("identified_asset", "substitution_right", "economic_control", "total_contract_cents", "nonlease_service_cents", "discount_rate_bps"):
        if key not in d or d[key] is None or d[key] == "":
            need.append(key)
    if need:
        return u.need(tid, need)
    ident = d["identified_asset"]
    sub = d["substitution_right"]
    econ = d["economic_control"]
    total = u.int_in(d["total_contract_cents"], 0, 10**15)
    nonlease = u.int_in(d["nonlease_service_cents"], 0, 10**15)
    bps = u.int_in(d["discount_rate_bps"], 0, 10000)
    if type(ident) is not bool or type(sub) is not bool or type(econ) is not bool or total is None or nonlease is None or bps is None or nonlease > total:
        return u.inv(tid, "bad_flag")
    lease = total - nonlease
    is_lease = bool(ident and not sub and econ)
    pv = u.div_he(lease * 10000, 10000 + bps) if is_lease else 0
    return {"task_id": tid, "status": "valid", "is_embedded_lease": is_lease, "lease_payment_cents": lease if is_lease else 0, "service_cost_cents": nonlease if is_lease else total, "pv_lease_cents": pv, "discount_rate_bps": bps}

def _c_fin_lease_asc842_evergreen_notice(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    need = []
    for key in ("start_date", "as_of_date", "term_months", "renewal_months", "notice_days", "monthly_payment_cents"):
        if key not in d or d[key] is None or d[key] == "":
            need.append(key)
    if need:
        return u.need(tid, need)
    start = u.parse_date(d["start_date"]) if type(d["start_date"]) is str else None
    asof = u.parse_date(d["as_of_date"]) if type(d["as_of_date"]) is str else None
    term = u.int_in(d["term_months"], 1, 600)
    renew = u.int_in(d["renewal_months"], 1, 600)
    notice = u.int_in(d["notice_days"], 0, 366)
    pay = u.int_in(d["monthly_payment_cents"], 0, 10**15)
    if start is None or asof is None or term is None or renew is None or notice is None or pay is None:
        return u.inv(tid, "bad_date")
    import datetime
    import calendar
    def shift(dt0, months):
        idx = dt0.month - 1 + months
        yr = dt0.year + idx // 12
        mo = idx % 12 + 1
        dy = min(dt0.day, calendar.monthrange(yr, mo)[1])
        return dt0.replace(year=yr, month=mo, day=dy)
    end = shift(start, term)
    count = 0
    while asof > end - datetime.timedelta(days=notice):
        count += 1
        if count > 600:
            return u.inv(tid, "bad_date")
        end = shift(end, renew)
    months = term + count * renew
    return {"task_id": tid, "status": "valid", "termination_date_ordinal": end.toordinal(), "renewal_periods": count, "enforceable_months": months, "enforceable_payment_cents": months * pay}

def _c_fin_lease_asc842_finance_sched(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    need = []
    for key in ("lease_liability_cents", "rou_asset_cents", "annual_rate_bps", "term_months", "useful_life_months", "monthly_payment_cents", "bpo_or_title_transfer"):
        if key not in d or d[key] is None or d[key] == "":
            need.append(key)
    if need:
        return u.need(tid, need)
    bpo = d["bpo_or_title_transfer"]
    liab = u.int_in(d["lease_liability_cents"], 0, 10**15)
    rou = u.int_in(d["rou_asset_cents"], 0, 10**15)
    bps = u.int_in(d["annual_rate_bps"], 0, 10000)
    term = u.int_in(d["term_months"], 1, 600)
    life = u.int_in(d["useful_life_months"], 1, 600)
    pay = u.int_in(d["monthly_payment_cents"], 0, 10**15)
    if type(bpo) is not bool or liab is None or rou is None or bps is None or term is None or life is None or pay is None:
        return u.inv(tid, "bad_input")
    period = life if bpo else term
    amort = u.div_he(rou, period)
    interest = u.div_he(liab * bps, 120000)
    return {"task_id": tid, "status": "valid", "amortization_months": period, "rou_amort_month_cents": amort, "interest_month1_cents": interest, "principal_reduction_month1_cents": pay - interest, "liability_after_month1_cents": liab + interest - pay, "monthly_payment_cents": pay, "bpo_or_title_transfer": bpo}

def _c_fin_lease_asc842_fleet_pool_adj(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    need = []
    for key in ("portfolio_liability_cents", "individual_liability_pv_cents", "portfolio_rou_cents", "individual_rou_pv_cents"):
        if key not in d or d[key] is None or d[key] == "":
            need.append(key)
    if need:
        return u.need(tid, need)
    pl = u.int_in(d["portfolio_liability_cents"], 0, 10**15)
    il = u.int_in(d["individual_liability_pv_cents"], 0, 10**15)
    pr = u.int_in(d["portfolio_rou_cents"], 0, 10**15)
    ir = u.int_in(d["individual_rou_pv_cents"], 0, 10**15)
    if pl is None or il is None or pr is None or ir is None:
        return u.inv(tid, "bad_amount")
    ld = pl - il
    rd = pr - ir
    l_ok = (pl == 0) if il == 0 else (abs(ld) * 100 < il)
    r_ok = (pr == 0) if ir == 0 else (abs(rd) * 100 < ir)
    lbps = (0 if ld == 0 else 10000) if il == 0 else u.div_he(abs(ld) * 10000, il)
    rbps = (0 if rd == 0 else 10000) if ir == 0 else u.div_he(abs(rd) * 10000, ir)
    return {"task_id": tid, "status": "valid", "within_tolerance": l_ok and r_ok, "liability_diff_cents": ld, "rou_diff_cents": rd, "max_diff_bps": max(lbps, rbps)}

def _c_fin_lease_asc842_fx_foreign_rou(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    if u.str_id(d.get("currency"), 12) is None:
        return u.inv(tid, "bad_currency")
    lfc = u.int_in(d.get("liability_fc_cents"), 0, 1000000000000)
    if lfc is None:
        return u.inv(tid, "bad_liability_fc_cents")
    rfc = u.int_in(d.get("rou_asset_fc_cents"), 0, 1000000000000)
    if rfc is None:
        return u.inv(tid, "bad_rou_asset_fc_cents")
    chf = u.int_in(d.get("commence_fx_micro"), 1, 100000000)
    if chf is None:
        return u.inv(tid, "bad_commence_fx_micro")
    sfx = u.int_in(d.get("closing_fx_micro"), 1, 100000000)
    if sfx is None:
        return u.inv(tid, "bad_closing_fx_micro")
    lh = u.div_he(lfc * chf, 1000000)
    ls = u.div_he(lfc * sfx, 1000000)
    rh = u.div_he(rfc * chf, 1000000)
    return {
        "task_id": tid,
        "status": "valid",
        "fx_gain_loss_cents": lh - ls,
        "liability_hist_cents": lh,
        "liability_spot_cents": ls,
        "rou_asset_hist_cents": rh,
    }

def _c_fin_lease_asc842_holdover_term(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    rent = u.int_in(d.get("monthly_rent_cents"), 1, 1000000000000)
    if rent is None:
        return u.inv(tid, "bad_monthly_rent_cents")
    lhi = u.int_in(d.get("unamortized_lhi_cents"), 0, 1000000000000)
    if lhi is None:
        return u.inv(tid, "bad_unamortized_lhi_cents")
    lm = u.int_in(d.get("lhi_remaining_months"), 1, 600)
    if lm is None:
        return u.inv(tid, "bad_lhi_remaining_months")
    notice = u.int_in(d.get("notice_months"), 1, 120)
    if notice is None:
        return u.inv(tid, "bad_notice_months")
    material = lhi > rent * 3
    term = notice if notice >= lm else lm
    if not material:
        term = notice
    return {
        "task_id": tid,
        "status": "valid",
        "penalty_material": material,
        "enforceable_term_months": term,
        "abandonment_penalty_cents": lhi,
        "lhi_amort_months": lm,
    }

def _c_fin_lease_asc842_idc_vs_legal_exp(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    broker = u.int_in(d.get("broker_commission_cents"), 0, 1000000000000)
    if broker is None:
        return u.inv(tid, "bad_broker_commission_cents")
    signing = u.int_in(d.get("signing_commission_cents"), 0, 1000000000000)
    if signing is None:
        return u.inv(tid, "bad_signing_commission_cents")
    legal = u.int_in(d.get("internal_legal_cents"), 0, 1000000000000)
    if legal is None:
        return u.inv(tid, "bad_internal_legal_cents")
    idc = signing + broker
    tot = legal + idc
    ratio = 0 if tot == 0 else u.div_he(idc * 10000, tot)
    return {
        "task_id": tid,
        "status": "valid",
        "idc_capitalized_cents": idc,
        "expense_day1_cents": legal,
        "total_origination_cents": tot,
        "idc_ratio_bps": ratio,
    }

def _c_fin_lease_asc842_mod_remeasure(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    old_l = u.int_in(d.get("old_liability_cents"), 0, 1000000000000)
    if old_l is None:
        return u.inv(tid, "bad_old_liability_cents")
    old_r = u.int_in(d.get("old_rou_cents"), 0, 1000000000000)
    if old_r is None:
        return u.inv(tid, "bad_old_rou_cents")
    new_l = u.int_in(d.get("new_liability_cents"), 0, 1000000000000)
    if new_l is None:
        return u.inv(tid, "bad_new_liability_cents")
    bps = u.int_in(d.get("retained_bps"), 0, 10000)
    if bps is None:
        return u.inv(tid, "bad_retained_bps")
    liab_keep = u.div_he(old_l * bps, 10000)
    rou_keep = u.div_he(old_r * bps, 10000)
    rou_cut = old_r - rou_keep
    liab_derec = old_l - liab_keep
    gain = liab_derec - rou_cut
    rou_new = old_r - rou_cut + new_l - liab_keep
    return {
        "task_id": tid,
        "status": "valid",
        "liability_new_cents": new_l,
        "rou_new_cents": rou_new,
        "rou_reduction_cents": rou_cut,
        "liability_derecognized_cents": liab_derec,
        "gain_loss_cents": gain,
    }

def _c_fin_lease_asc842_nonlease_split(tid, d, u):
    if type(d) is not dict:
        return u.inv(tid, "bad_shape")
    total = u.int_in(d.get("total_consideration_cents"), 0, 1000000000000)
    if total is None:
        return u.inv(tid, "bad_total_consideration_cents")
    lssp = u.int_in(d.get("lease_ssp_cents"), 1, 1000000000000)
    if lssp is None:
        return u.inv(tid, "bad_lease_ssp_cents")
    mssp = u.int_in(d.get("maintenance_ssp_cents"), 1, 1000000000000)
    if mssp is None:
        return u.inv(tid, "bad_maintenance_ssp_cents")
    lease_alloc = u.div_he(total * lssp, lssp + mssp)
    diff = total - lease_alloc
    return {
        "task_id": tid,
        "status": "valid",
        "lease_component_cents": lease_alloc,
        "nonlease_component_cents": diff,
        "expedient_lease_cents": total,
        "capitalization_difference_cents": diff,
    }

VERIFIERS = {
    "fin-gl-toast-pos-delivery-3p": _c_fin_gl_toast_pos_delivery_3p,
    "fin-gl-undeposited-funds-age": _c_fin_gl_undeposited_funds_age,
    "fin-gl-utp-asc740-10-reserve": _c_fin_gl_utp_asc740_10_reserve,
    "fin-gl-warranty-reserve-asc460": _c_fin_gl_warranty_reserve_asc460,
    "fin-gl-wip-job-cost-rollforward": _c_fin_gl_wip_job_cost_rollforward,
    "fin-gl-yearend-closing-re-je": _c_fin_gl_yearend_closing_re_je,
    "fin-lease-asc842-5-criteria-test": _c_fin_lease_asc842_5_criteria_test,
    "fin-lease-asc842-5yr-maturity": _c_fin_lease_asc842_5yr_maturity,
    "fin-lease-asc842-build-to-suit": _c_fin_lease_asc842_build_to_suit,
    "fin-lease-asc842-curr-noncurr": _c_fin_lease_asc842_curr_noncurr,
    "fin-lease-asc842-early-term-exit": _c_fin_lease_asc842_early_term_exit,
    "fin-lease-asc842-embedded-check": _c_fin_lease_asc842_embedded_check,
    "fin-lease-asc842-evergreen-notice": _c_fin_lease_asc842_evergreen_notice,
    "fin-lease-asc842-finance-sched": _c_fin_lease_asc842_finance_sched,
    "fin-lease-asc842-fleet-pool-adj": _c_fin_lease_asc842_fleet_pool_adj,
    "fin-lease-asc842-fx-foreign-rou": _c_fin_lease_asc842_fx_foreign_rou,
    "fin-lease-asc842-holdover-term": _c_fin_lease_asc842_holdover_term,
    "fin-lease-asc842-idc-vs-legal-exp": _c_fin_lease_asc842_idc_vs_legal_exp,
    "fin-lease-asc842-mod-remeasure": _c_fin_lease_asc842_mod_remeasure,
    "fin-lease-asc842-nonlease-split": _c_fin_lease_asc842_nonlease_split,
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
