#!/usr/bin/env python3
"""Deterministic renderer for fin-rev-asc606-loss-contract-605."""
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
  "fin-rev-asc606-loss-contract-605": "fin-rev-asc606-loss-contract-605",
  "fin-rev-asc606-material-right-opt": "fin-rev-asc606-material-right-opt",
  "fin-rev-asc606-mod-cum-catchup": "fin-rev-asc606-mod-cum-catchup",
  "fin-rev-asc606-mod-prospective": "fin-rev-asc606-mod-prospective",
  "fin-rev-asc606-mod-separate-k": "fin-rev-asc606-mod-separate-k",
  "fin-rev-asc606-multi-entity-split": "fin-rev-asc606-multi-entity-split",
  "fin-rev-asc606-noncash-warrants": "fin-rev-asc606-noncash-warrants",
  "fin-rev-asc606-nonprofit-958-exch": "fin-rev-asc606-nonprofit-958-exch",
  "fin-rev-asc606-onprem-term-lic": "fin-rev-asc606-onprem-term-lic",
  "fin-rev-asc606-onprem-to-saas-mig": "fin-rev-asc606-onprem-to-saas-mig",
  "fin-rev-asc606-prepaid-token-pool": "fin-rev-asc606-prepaid-token-pool",
  "fin-rev-asc606-principal-agent": "fin-rev-asc606-principal-agent",
  "fin-rev-asc606-promo-credit-alloc": "fin-rev-asc606-promo-credit-alloc",
  "fin-rev-asc606-refund-deposit-sep": "fin-rev-asc606-refund-deposit-sep",
  "fin-rev-asc606-residual-ssp-alloc": "fin-rev-asc606-residual-ssp-alloc",
  "fin-rev-asc606-retro-rebate-res": "fin-rev-asc606-retro-rebate-res",
  "fin-rev-asc606-right-of-return": "fin-rev-asc606-right-of-return",
  "fin-rev-asc606-rpo-backlog-roll": "fin-rev-asc606-rpo-backlog-roll",
  "fin-rev-asc606-sales-royalty-exc": "fin-rev-asc606-sales-royalty-exc",
  "fin-rev-asc606-series-tier-usage": "fin-rev-asc606-series-tier-usage"
}
REQ_FIELDS = {
  "fin-rev-asc606-loss-contract-605": [
    "contract_price",
    "total_est_cost",
    "prior_loss_accrued"
  ],
  "fin-rev-asc606-material-right-opt": [
    "contract_price",
    "ssp_initial",
    "option_price",
    "ssp_option",
    "exercise_pct"
  ],
  "fin-rev-asc606-mod-cum-catchup": [
    "revised_contract_price",
    "revised_total_cost",
    "cost_to_date",
    "prior_revenue_recognized"
  ],
  "fin-rev-asc606-mod-prospective": [
    "remaining_deferred_revenue",
    "modification_consideration",
    "remaining_ssp_a",
    "remaining_ssp_b"
  ],
  "fin-rev-asc606-mod-separate-k": [
    "added_price",
    "addon_ssp",
    "term_months",
    "tolerance_bps"
  ],
  "fin-rev-asc606-multi-entity-split": [
    "total_cents",
    "a_ssp_cents",
    "b_ssp_cents",
    "c_ssp_cents"
  ],
  "fin-rev-asc606-noncash-warrants": [
    "warrant_units",
    "grant_fv_cents",
    "nonmarket_units",
    "vested_nonmarket_units"
  ],
  "fin-rev-asc606-nonprofit-958-exch": [
    "total_cents",
    "benefit_fmv_cents"
  ],
  "fin-rev-asc606-onprem-term-lic": [
    "total_cents",
    "license_ssp_cents",
    "pcs_ssp_cents",
    "term_months"
  ],
  "fin-rev-asc606-onprem-to-saas-mig": [
    "pcs_deferred_cents",
    "allowance_cents",
    "new_saas_cents"
  ],
  "fin-rev-asc606-prepaid-token-pool": [
    "contract_id",
    "credits_purchased",
    "cash_cents",
    "credits_burned",
    "credits_expired",
    "clawback_status"
  ],
  "fin-rev-asc606-principal-agent": [
    "contract_id",
    "gmv_cents",
    "take_rate_bps",
    "inventory_risk",
    "pricing_discretion",
    "primary_fulfillment"
  ],
  "fin-rev-asc606-promo-credit-alloc": [
    "contract_id",
    "cash_cents",
    "paid_months",
    "free_months"
  ],
  "fin-rev-asc606-refund-deposit-sep": [
    "contract_id",
    "cash_received_cents",
    "refundable_deposit_cents",
    "recognized_revenue_cents"
  ],
  "fin-rev-asc606-residual-ssp-alloc": [
    "contract_id",
    "total_contract_cents",
    "observed_services_ssp_cents",
    "software_ssp_observable",
    "ssp_low_cents",
    "ssp_high_cents"
  ],
  "fin-rev-asc606-retro-rebate-res": [
    "customer_id",
    "annual_forecast_cents",
    "ytd_sales_cents",
    "month_sales_cents",
    "rebate_rate_bps",
    "prior_liability_cents"
  ],
  "fin-rev-asc606-right-of-return": [
    "order_id",
    "shipped_revenue_cents",
    "return_rate_bps",
    "shipped_cogs_cents",
    "salvage_value_cents",
    "restock_cost_cents"
  ],
  "fin-rev-asc606-rpo-backlog-roll": [
    "contract_id",
    "opening_lt12_cents",
    "opening_gt12_cents",
    "new_bookings_cents",
    "new_lt12_bps",
    "recognized_revenue_cents",
    "modifications_cents",
    "mod_lt12_bps"
  ],
  "fin-rev-asc606-sales-royalty-exc": [
    "license_id",
    "period_end",
    "sale_date",
    "po_satisfied_date",
    "reported_sales_cents",
    "royalty_rate_bps",
    "minimum_guarantee_cents",
    "prior_recognized_cents"
  ],
  "fin-rev-asc606-series-tier-usage": [
    "subscription_id",
    "period_start",
    "period_end",
    "usage_units",
    "included_units",
    "base_fee_cents",
    "overage_rate_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-rev-asc606-loss-contract-605": [
    "contract_price",
    "prior_loss_accrued",
    "total_est_cost"
  ],
  "fin-rev-asc606-material-right-opt": [
    "contract_price",
    "exercise_pct",
    "option_price",
    "ssp_initial",
    "ssp_option"
  ],
  "fin-rev-asc606-mod-cum-catchup": [
    "cost_to_date",
    "prior_revenue_recognized",
    "revised_contract_price",
    "revised_total_cost"
  ],
  "fin-rev-asc606-mod-prospective": [
    "modification_consideration",
    "remaining_deferred_revenue",
    "remaining_ssp_a",
    "remaining_ssp_b"
  ],
  "fin-rev-asc606-mod-separate-k": [
    "added_price",
    "addon_ssp",
    "term_months",
    "tolerance_bps"
  ],
  "fin-rev-asc606-multi-entity-split": [
    "a_ssp_cents",
    "b_ssp_cents",
    "c_ssp_cents",
    "total_cents"
  ],
  "fin-rev-asc606-noncash-warrants": [
    "grant_fv_cents",
    "nonmarket_units",
    "vested_nonmarket_units",
    "warrant_units"
  ],
  "fin-rev-asc606-nonprofit-958-exch": [
    "benefit_fmv_cents",
    "total_cents"
  ],
  "fin-rev-asc606-onprem-term-lic": [
    "license_ssp_cents",
    "pcs_ssp_cents",
    "term_months",
    "total_cents"
  ],
  "fin-rev-asc606-onprem-to-saas-mig": [
    "allowance_cents",
    "new_saas_cents",
    "pcs_deferred_cents"
  ],
  "fin-rev-asc606-prepaid-token-pool": [
    "cash_cents",
    "clawback_status",
    "contract_id",
    "credits_burned",
    "credits_expired",
    "credits_purchased"
  ],
  "fin-rev-asc606-principal-agent": [
    "contract_id",
    "gmv_cents",
    "inventory_risk",
    "pricing_discretion",
    "primary_fulfillment",
    "take_rate_bps"
  ],
  "fin-rev-asc606-promo-credit-alloc": [
    "cash_cents",
    "contract_id",
    "free_months",
    "paid_months"
  ],
  "fin-rev-asc606-refund-deposit-sep": [
    "cash_received_cents",
    "contract_id",
    "recognized_revenue_cents",
    "refundable_deposit_cents"
  ],
  "fin-rev-asc606-residual-ssp-alloc": [
    "contract_id",
    "observed_services_ssp_cents",
    "software_ssp_observable",
    "ssp_high_cents",
    "ssp_low_cents",
    "total_contract_cents"
  ],
  "fin-rev-asc606-retro-rebate-res": [
    "annual_forecast_cents",
    "customer_id",
    "month_sales_cents",
    "prior_liability_cents",
    "rebate_rate_bps",
    "ytd_sales_cents"
  ],
  "fin-rev-asc606-right-of-return": [
    "order_id",
    "restock_cost_cents",
    "return_rate_bps",
    "salvage_value_cents",
    "shipped_cogs_cents",
    "shipped_revenue_cents"
  ],
  "fin-rev-asc606-rpo-backlog-roll": [
    "contract_id",
    "mod_lt12_bps",
    "modifications_cents",
    "new_bookings_cents",
    "new_lt12_bps",
    "opening_gt12_cents",
    "opening_lt12_cents",
    "recognized_revenue_cents"
  ],
  "fin-rev-asc606-sales-royalty-exc": [
    "license_id",
    "minimum_guarantee_cents",
    "period_end",
    "po_satisfied_date",
    "prior_recognized_cents",
    "reported_sales_cents",
    "royalty_rate_bps",
    "sale_date"
  ],
  "fin-rev-asc606-series-tier-usage": [
    "base_fee_cents",
    "included_units",
    "overage_rate_cents",
    "period_end",
    "period_start",
    "subscription_id",
    "usage_units"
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


def _r_fin_rev_asc606_loss_contract_605(tid, d, u):
    F = ("contract_price", "total_est_cost", "prior_loss_accrued")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    m = [k for k in F if k not in d]
    if m:
        return u.need(tid, m)
    for k in d:
        if k not in F:
            return u.inv(tid, "bad_input")
    v = []
    for k in F:
        x = d[k]
        if type(x) is not int:
            return u.inv(tid, "bad_input")
        x = u.int_in(x, 0, 10**15)
        if x is None:
            return u.inv(tid, "bad_input")
        v.append(x)
    cp, tc, pr = v
    al = tc - cp
    if al < 0:
        al = 0
    rl = al - pr
    if rl < 0:
        rl = 0
    return {
        "task_id": tid,
        "status": "valid",
        "anticipated_loss": al,
        "remaining_loss_accrual": rl,
        "onerous": al > 0,
        "je_debit_loss": rl,
        "je_credit_contract_loss_liability": rl,
    }

def _r_fin_rev_asc606_material_right_opt(tid, d, u):
    F = ("contract_price", "ssp_initial", "option_price", "ssp_option", "exercise_pct")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    m = [k for k in F if k not in d]
    if m:
        return u.need(tid, m)
    for k in d:
        if k not in F:
            return u.inv(tid, "bad_input")
    lo = (0, 1, 0, 0, 0)
    hi = (10**15, 10**15, 10**15, 10**15, 100)
    v = []
    for i, k in enumerate(F):
        x = d[k]
        if type(x) is not int:
            return u.inv(tid, "bad_input")
        x = u.int_in(x, lo[i], hi[i])
        if x is None:
            return u.inv(tid, "bad_input")
        v.append(x)
    cp, si, op, so, pct = v
    disc = so - op
    if disc < 0:
        disc = 0
    exp = u.div_he(disc * pct, 100)
    tot_ssp = si + exp
    alloc_i = u.div_he(cp * si, tot_ssp)
    def_opt = cp - alloc_i
    return {
        "task_id": tid,
        "status": "valid",
        "incremental_discount": disc,
        "expected_discount": exp,
        "total_ssp": tot_ssp,
        "alloc_initial": alloc_i,
        "deferred_option_revenue": def_opt,
    }

def _r_fin_rev_asc606_mod_cum_catchup(tid, d, u):
    F = ("revised_contract_price", "revised_total_cost", "cost_to_date", "prior_revenue_recognized")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    m = [k for k in F if k not in d]
    if m:
        return u.need(tid, m)
    for k in d:
        if k not in F:
            return u.inv(tid, "bad_input")
    lo = (0, 1, 0, 0)
    hi = (10**15, 10**15, 10**15, 10**15)
    v = []
    for i, k in enumerate(F):
        x = d[k]
        if type(x) is not int:
            return u.inv(tid, "bad_input")
        x = u.int_in(x, lo[i], hi[i])
        if x is None:
            return u.inv(tid, "bad_input")
        v.append(x)
    rp, rc, ct, prev = v
    bps = u.div_he(ct * 10000, rc)
    cum = u.div_he(rp * ct, rc)
    adj = cum - prev
    debit = -adj if adj < 0 else 0
    credit = adj if adj > 0 else 0
    return {
        "task_id": tid,
        "status": "valid",
        "pct_complete_bps": bps,
        "cumulative_revenue": cum,
        "catch_up_revenue_adjustment": adj,
        "je_revenue_debit": debit,
        "je_revenue_credit": credit,
    }

def _r_fin_rev_asc606_mod_prospective(tid, d, u):
    F = ("remaining_deferred_revenue", "modification_consideration", "remaining_ssp_a", "remaining_ssp_b")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    m = [k for k in F if k not in d]
    if m:
        return u.need(tid, m)
    for k in d:
        if k not in F:
            return u.inv(tid, "bad_input")
    v = []
    for k in F:
        x = d[k]
        if type(x) is not int:
            return u.inv(tid, "bad_input")
        x = u.int_in(x, 0, 10**15)
        if x is None:
            return u.inv(tid, "bad_input")
        v.append(x)
    dr, mc, sa, sb = v
    st = sa + sb
    if st == 0:
        return u.inv(tid, "bad_input")
    tot = dr + mc
    aa = u.div_he(tot * sa, st)
    return {
        "task_id": tid,
        "status": "valid",
        "total_consideration": tot,
        "alloc_a": aa,
        "alloc_b": tot - aa,
        "remaining_ssp_total": st,
    }

def _r_fin_rev_asc606_mod_separate_k(tid, d, u):
    F = ("added_price", "addon_ssp", "term_months", "tolerance_bps")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    m = [k for k in F if k not in d]
    if m:
        return u.need(tid, m)
    for k in d:
        if k not in F:
            return u.inv(tid, "bad_input")
    lo = (0, 1, 1, 0)
    hi = (10**15, 10**15, 1200, 10000)
    v = []
    for i, k in enumerate(F):
        x = d[k]
        if type(x) is not int:
            return u.inv(tid, "bad_input")
        x = u.int_in(x, lo[i], hi[i])
        if x is None:
            return u.inv(tid, "bad_input")
        v.append(x)
    ap, asp, tm, tol = v
    diff = ap - asp
    if diff < 0:
        diff = -diff
    within = diff * 10000 <= asp * tol
    if within:
        monthly = u.div_he(ap, tm)
        final = ap - monthly * (tm - 1)
        sched = ap
    else:
        monthly = 0
        final = 0
        sched = 0
    return {
        "task_id": tid,
        "status": "valid",
        "within_tolerance": within,
        "monthly_revenue": monthly,
        "final_period_revenue": final,
        "original_contract_adjustment": 0,
        "schedule_total": sched,
    }

def _r_fin_rev_asc606_multi_entity_split(tid, d, u):
    req = ("total_cents", "a_ssp_cents", "b_ssp_cents", "c_ssp_cents")
    allowed = {"total_cents", "a_ssp_cents", "b_ssp_cents", "c_ssp_cents"}
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    missing = sorted(k for k in req if k not in d or d[k] is None)
    if missing:
        return u.need(tid, missing)
    if set(d.keys()) - allowed:
        return u.inv(tid, "unexpected_field")
    total = u.int_in(d["total_cents"], 1, 10**15)
    a_s = u.int_in(d["a_ssp_cents"], 0, 10**12)
    b_s = u.int_in(d["b_ssp_cents"], 0, 10**12)
    c_s = u.int_in(d["c_ssp_cents"], 0, 10**12)
    if total is None or a_s is None or b_s is None or c_s is None:
        return u.inv(tid, "bad_number")
    s = a_s + b_s + c_s
    if s <= 0:
        return u.inv(tid, "zero_ssp")
    a = u.div_he(total * a_s, s)
    rem = total - a
    rest = b_s + c_s
    if rest == 0:
        b = 0
        c = 0
    else:
        b = u.div_he(rem * b_s, rest)
        c = rem - b
    if a + b + c != total:
        return u.inv(tid, "conservation_fail")
    return {
        "task_id": tid,
        "status": "valid",
        "a_alloc_cents": a,
        "b_alloc_cents": b,
        "c_alloc_cents": c,
        "total_alloc_cents": a + b + c,
        "conserved": True,
    }

def _r_fin_rev_asc606_noncash_warrants(tid, d, u):
    req = ("warrant_units", "grant_fv_cents", "nonmarket_units", "vested_nonmarket_units")
    allowed = set(req)
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    missing = sorted(k for k in req if k not in d or d[k] is None)
    if missing:
        return u.need(tid, missing)
    if set(d.keys()) - allowed:
        return u.inv(tid, "unexpected_field")
    units = u.int_in(d["warrant_units"], 1, 10**9)
    fv = u.int_in(d["grant_fv_cents"], 0, 10**12)
    nm = u.int_in(d["nonmarket_units"], 0, 10**9)
    vest = u.int_in(d["vested_nonmarket_units"], 0, 10**9)
    if units is None or fv is None or nm is None or vest is None:
        return u.inv(tid, "bad_number")
    if nm > units:
        return u.inv(tid, "nonmarket_exceeds_units")
    if vest > nm:
        return u.inv(tid, "vested_exceeds_nonmarket")
    total_fv = units * fv
    recognized = (units - nm + vest) * fv
    adjustment = (nm - vest) * fv
    if recognized + adjustment != total_fv:
        return u.inv(tid, "conservation_fail")
    return {
        "task_id": tid,
        "status": "valid",
        "grant_date_fv_cents": total_fv,
        "recognized_tp_cents": recognized,
        "nonmarket_adjustment_cents": adjustment,
        "conserved": True,
    }

def _r_fin_rev_asc606_nonprofit_958_exch(tid, d, u):
    req = ("total_cents", "benefit_fmv_cents")
    allowed = set(req)
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    missing = sorted(k for k in req if k not in d or d[k] is None)
    if missing:
        return u.need(tid, missing)
    if set(d.keys()) - allowed:
        return u.inv(tid, "unexpected_field")
    total = u.int_in(d["total_cents"], 0, 10**15)
    benefit = u.int_in(d["benefit_fmv_cents"], 0, 10**15)
    if total is None or benefit is None:
        return u.inv(tid, "bad_number")
    if benefit > total:
        return u.inv(tid, "benefit_exceeds_receipts")
    exchange = benefit
    contribution = total - benefit
    if exchange + contribution != total:
        return u.inv(tid, "conservation_fail")
    return {
        "task_id": tid,
        "status": "valid",
        "exchange_606_cents": exchange,
        "contribution_958_cents": contribution,
        "conserved": True,
    }

def _r_fin_rev_asc606_onprem_term_lic(tid, d, u):
    req = ("total_cents", "license_ssp_cents", "pcs_ssp_cents", "term_months")
    allowed = set(req)
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    missing = sorted(k for k in req if k not in d or d[k] is None)
    if missing:
        return u.need(tid, missing)
    if set(d.keys()) - allowed:
        return u.inv(tid, "unexpected_field")
    total = u.int_in(d["total_cents"], 0, 10**15)
    lic_s = u.int_in(d["license_ssp_cents"], 0, 10**12)
    pcs_s = u.int_in(d["pcs_ssp_cents"], 0, 10**12)
    months = u.int_in(d["term_months"], 1, 600)
    if total is None or lic_s is None or pcs_s is None or months is None:
        return u.inv(tid, "bad_number")
    s = lic_s + pcs_s
    if s <= 0:
        return u.inv(tid, "zero_ssp")
    day1 = u.div_he(total * lic_s, s)
    pcs_total = total - day1
    monthly = u.div_he(pcs_total, months)
    final_month = pcs_total - monthly * (months - 1)
    if day1 + monthly * (months - 1) + final_month != total:
        return u.inv(tid, "conservation_fail")
    return {
        "task_id": tid,
        "status": "valid",
        "day1_license_cents": day1,
        "pcs_total_cents": pcs_total,
        "pcs_monthly_cents": monthly,
        "pcs_final_month_cents": final_month,
        "conserved": True,
    }

def _r_fin_rev_asc606_onprem_to_saas_mig(tid, d, u):
    req = ("pcs_deferred_cents", "allowance_cents", "new_saas_cents")
    allowed = set(req)
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    missing = sorted(k for k in req if k not in d or d[k] is None)
    if missing:
        return u.need(tid, missing)
    if set(d.keys()) - allowed:
        return u.inv(tid, "unexpected_field")
    pcs = u.int_in(d["pcs_deferred_cents"], 0, 10**15)
    allow = u.int_in(d["allowance_cents"], 0, 10**15)
    new_saas = u.int_in(d["new_saas_cents"], 0, 10**15)
    if pcs is None or allow is None or new_saas is None:
        return u.inv(tid, "bad_number")
    if allow > new_saas:
        return u.inv(tid, "allowance_exceeds_saas")
    modified = new_saas - allow
    if modified + allow != new_saas:
        return u.inv(tid, "conservation_fail")
    return {
        "task_id": tid,
        "status": "valid",
        "pcs_terminated_cents": pcs,
        "allowance_credit_cents": allow,
        "modified_saas_tp_cents": modified,
        "conserved": True,
    }

def _r_fin_rev_asc606_prepaid_token_pool(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    miss = [k for k in ("contract_id", "credits_purchased", "cash_cents", "credits_burned", "credits_expired", "clawback_status") if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    cid = u.str_id(d.get("contract_id"))
    bought = u.int_in(d.get("credits_purchased"), 1, 1000000000)
    cash = u.int_in(d.get("cash_cents"), 0, 1000000000000)
    used = u.int_in(d.get("credits_burned"), 0, 1000000000)
    gone = u.int_in(d.get("credits_expired"), 0, 1000000000)
    mode = u.str_id(d.get("clawback_status"), 16)
    if cid is None or bought is None or cash is None or used is None or gone is None or mode not in ("remote", "not_remote"):
        return u.inv(tid, "invalid_input")
    if used > bought or used + gone > bought:
        return u.inv(tid, "invalid_input")
    brk_credits = gone if mode == "remote" else 0
    rev = u.div_he(cash * (used + brk_credits), bought)
    brk = u.div_he(cash * brk_credits, bought)
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "recognized_revenue_cents": rev, "breakage_revenue_cents": brk,
        "deferred_revenue_cents": cash - rev, "unearned_credits": bought - used - gone,
    }

def _r_fin_rev_asc606_principal_agent(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    miss = [k for k in ("contract_id", "gmv_cents", "take_rate_bps", "inventory_risk", "pricing_discretion", "primary_fulfillment") if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    cid = u.str_id(d.get("contract_id"))
    gmv = u.int_in(d.get("gmv_cents"), 0, 1000000000000)
    bps = u.int_in(d.get("take_rate_bps"), 0, 10000)
    inv = u.str_id(d.get("inventory_risk"), 5)
    pri = u.str_id(d.get("pricing_discretion"), 5)
    ful = u.str_id(d.get("primary_fulfillment"), 5)
    flags = (inv, pri, ful)
    if cid is None or gmv is None or bps is None or any(f not in ("true", "false") for f in flags):
        return u.inv(tid, "invalid_input")
    score = sum(1 for f in flags if f == "true")
    fee = u.div_he(gmv * bps, 10000)
    if score >= 2:
        return {
            "task_id": tid, "status": "valid", "contract_id": cid,
            "revenue_presentation": "gross", "recognized_revenue_cents": gmv,
            "agent_fee_cents": fee, "control_score": score,
        }
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "revenue_presentation": "net", "recognized_revenue_cents": fee,
        "agent_fee_cents": fee, "control_score": score,
    }

def _r_fin_rev_asc606_promo_credit_alloc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    miss = [k for k in ("contract_id", "cash_cents", "paid_months", "free_months") if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    cid = u.str_id(d.get("contract_id"))
    cash = u.int_in(d.get("cash_cents"), 0, 1000000000000)
    paid = u.int_in(d.get("paid_months"), 1, 600)
    free = u.int_in(d.get("free_months"), 0, 600)
    if cid is None or cash is None or paid is None or free is None:
        return u.inv(tid, "invalid_input")
    months = paid + free
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "recognition_months": months,
        "monthly_revenue_cents": u.div_he(cash, months),
        "daily_revenue_cents": u.div_he(cash, months * 30),
        "free_months": free, "cash_cents": cash,
    }

def _r_fin_rev_asc606_refund_deposit_sep(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    miss = [k for k in ("contract_id", "cash_received_cents", "refundable_deposit_cents", "recognized_revenue_cents") if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    cid = u.str_id(d.get("contract_id"))
    cash = u.int_in(d.get("cash_received_cents"), 0, 1000000000000)
    dep = u.int_in(d.get("refundable_deposit_cents"), 0, 1000000000000)
    rec = u.int_in(d.get("recognized_revenue_cents"), 0, 1000000000000)
    if cid is None or cash is None or dep is None or rec is None:
        return u.inv(tid, "invalid_input")
    if dep > cash or dep + rec > cash:
        return u.inv(tid, "invalid_input")
    pool = cash - dep
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "deposit_liability_cents": dep, "revenue_pool_cents": pool,
        "deferred_revenue_cents": pool - rec, "cash_received_cents": cash,
    }

def _r_fin_rev_asc606_residual_ssp_alloc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    miss = [k for k in ("contract_id", "total_contract_cents", "observed_services_ssp_cents", "software_ssp_observable", "ssp_low_cents", "ssp_high_cents") if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    cid = u.str_id(d.get("contract_id"))
    total = u.int_in(d.get("total_contract_cents"), 0, 1000000000000)
    obs = u.int_in(d.get("observed_services_ssp_cents"), 0, 1000000000000)
    swobs = u.str_id(d.get("software_ssp_observable"), 5)
    low = u.int_in(d.get("ssp_low_cents"), 1, 1000000000000)
    high = u.int_in(d.get("ssp_high_cents"), 1, 1000000000000)
    if cid is None or total is None or obs is None or low is None or high is None or swobs not in ("true", "false"):
        return u.inv(tid, "invalid_input")
    if swobs != "false" or high < low or obs > total:
        return u.inv(tid, "invalid_input")
    disp = u.div_he((high - low) * 10000, high)
    if disp > 1500:
        return u.inv(tid, "invalid_input")
    residual = total - obs
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "allocation_method": "residual", "residual_revenue_cents": residual,
        "observable_revenue_cents": obs, "total_allocated_cents": residual + obs,
        "dispersion_bps": disp,
    }

def _r_fin_rev_asc606_retro_rebate_res(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    req = ("customer_id", "annual_forecast_cents", "ytd_sales_cents",
           "month_sales_cents", "rebate_rate_bps", "prior_liability_cents")
    missing = [f for f in req if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    cid = u.str_id(d["customer_id"], 80)
    ann = u.int_in(d["annual_forecast_cents"], 0, 10**15)
    ytd = u.int_in(d["ytd_sales_cents"], 0, 10**15)
    mon = u.int_in(d["month_sales_cents"], 0, 10**15)
    rate = u.int_in(d["rebate_rate_bps"], 0, 10000)
    prior = u.int_in(d["prior_liability_cents"], 0, 10**15)
    if None in (cid, ann, ytd, mon, rate, prior):
        return u.inv(tid, "invalid_input")
    total = ytd + mon
    projected = ann if ann >= total else total
    if projected == 0:
        pro = 0
    else:
        target = u.div_he(projected * rate, 10000)
        pro = u.div_he(target * total, projected)
    accrual = pro - prior
    if accrual < 0:
        accrual = 0
    ending = prior + accrual
    return {"task_id": tid, "status": "valid", "customer_id": cid,
            "projected_annual_sales_cents": projected,
            "pro_rata_rebate_cents": pro,
            "constrained_accrual_cents": accrual,
            "ending_rebate_liability_cents": ending}

def _r_fin_rev_asc606_right_of_return(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    req = ("order_id", "shipped_revenue_cents", "return_rate_bps",
           "shipped_cogs_cents", "salvage_value_cents", "restock_cost_cents")
    missing = [f for f in req if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    oid = u.str_id(d["order_id"], 80)
    rev = u.int_in(d["shipped_revenue_cents"], 0, 10**15)
    rate = u.int_in(d["return_rate_bps"], 0, 10000)
    cogs = u.int_in(d["shipped_cogs_cents"], 0, 10**15)
    salv = u.int_in(d["salvage_value_cents"], 0, 10**15)
    rest = u.int_in(d["restock_cost_cents"], 0, 10**15)
    if None in (oid, rev, rate, cogs, salv, rest):
        return u.inv(tid, "invalid_input")
    refund = u.div_he(rev * rate, 10000)
    exp_cogs = u.div_he(cogs * rate, 10000)
    capped = salv if salv <= exp_cogs else exp_cogs
    recovery = capped - rest
    if recovery < 0:
        recovery = 0
    return {"task_id": tid, "status": "valid", "order_id": oid,
            "refund_liability_cents": refund,
            "net_revenue_cents": rev - refund,
            "expected_return_cogs_cents": exp_cogs,
            "recovery_asset_cents": recovery,
            "cogs_offset_cents": recovery,
            "net_cogs_cents": cogs - recovery}

def _r_fin_rev_asc606_rpo_backlog_roll(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    req = ("contract_id", "opening_lt12_cents", "opening_gt12_cents",
           "new_bookings_cents", "new_lt12_bps", "recognized_revenue_cents",
           "modifications_cents", "mod_lt12_bps")
    missing = [f for f in req if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    cid = u.str_id(d["contract_id"], 80)
    o12 = u.int_in(d["opening_lt12_cents"], 0, 10**15)
    ogt = u.int_in(d["opening_gt12_cents"], 0, 10**15)
    nb = u.int_in(d["new_bookings_cents"], 0, 10**15)
    nbps = u.int_in(d["new_lt12_bps"], 0, 10000)
    rec = u.int_in(d["recognized_revenue_cents"], 0, 10**15)
    mod = u.int_in(d["modifications_cents"], -10**15, 10**15)
    mbps = u.int_in(d["mod_lt12_bps"], 0, 10000)
    if None in (cid, o12, ogt, nb, nbps, rec, mod, mbps):
        return u.inv(tid, "invalid_input")
    nalloc = u.div_he(nb * nbps, 10000)
    sign = -1 if mod < 0 else 1
    mabs = -mod if mod < 0 else mod
    malloc = sign * u.div_he(mabs * mbps, 10000)
    e12 = o12 + nalloc + malloc - rec
    egt = ogt + (nb - nalloc) + (mod - malloc)
    return {"task_id": tid, "status": "valid", "contract_id": cid,
            "new_bookings_lt12_cents": nalloc,
            "modifications_lt12_cents": malloc,
            "ending_lt12_cents": e12,
            "ending_gt12_cents": egt,
            "ending_total_cents": e12 + egt}

def _r_fin_rev_asc606_sales_royalty_exc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    req = ("license_id", "period_end", "sale_date", "po_satisfied_date",
           "reported_sales_cents", "royalty_rate_bps",
           "minimum_guarantee_cents", "prior_recognized_cents")
    missing = [f for f in req if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    lid = u.str_id(d["license_id"], 80)
    pe = u.parse_date(d["period_end"])
    sd = u.parse_date(d["sale_date"])
    pd = u.parse_date(d["po_satisfied_date"])
    sales = u.int_in(d["reported_sales_cents"], 0, 10**15)
    rate = u.int_in(d["royalty_rate_bps"], 0, 10000)
    guar = u.int_in(d["minimum_guarantee_cents"], 0, 10**15)
    prior = u.int_in(d["prior_recognized_cents"], 0, 10**15)
    if None in (lid, pe, sd, pd, sales, rate, guar, prior):
        return u.inv(tid, "invalid_input")
    later = sd if sd >= pd else pd
    eligible = later <= pe
    roy = u.div_he(sales * rate, 10000)
    potential = roy if roy >= guar else guar
    cumulative = potential if eligible else 0
    accrual = cumulative - prior
    if accrual < 0:
        accrual = 0
    deferred = potential - prior - accrual
    if deferred < 0:
        deferred = 0
    return {"task_id": tid, "status": "valid", "license_id": lid,
            "royalty_earned_cents": roy,
            "eligible": eligible,
            "cumulative_revenue_cents": cumulative,
            "accrual_cents": accrual,
            "ending_deferred_cents": deferred}

def _r_fin_rev_asc606_series_tier_usage(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    req = ("subscription_id", "period_start", "period_end", "usage_units",
           "included_units", "base_fee_cents", "overage_rate_cents")
    missing = [f for f in req if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    sid = u.str_id(d["subscription_id"], 80)
    ps = u.parse_date(d["period_start"])
    pe = u.parse_date(d["period_end"])
    usage = u.int_in(d["usage_units"], 0, 10**12)
    inc = u.int_in(d["included_units"], 0, 10**12)
    base = u.int_in(d["base_fee_cents"], 0, 10**15)
    orate = u.int_in(d["overage_rate_cents"], 0, 10**12)
    if None in (sid, ps, pe, usage, inc, base, orate):
        return u.inv(tid, "invalid_input")
    if pe < ps:
        return u.inv(tid, "invalid_input")
    over = usage - inc
    if over < 0:
        over = 0
    orevenue = over * orate
    days = (pe - ps).days
    return {"task_id": tid, "status": "valid", "subscription_id": sid,
            "period_days": days, "overage_units": over,
            "overage_revenue_cents": orevenue,
            "period_revenue_cents": base + orevenue}

HANDLERS = {
    "fin-rev-asc606-loss-contract-605": _r_fin_rev_asc606_loss_contract_605,
    "fin-rev-asc606-material-right-opt": _r_fin_rev_asc606_material_right_opt,
    "fin-rev-asc606-mod-cum-catchup": _r_fin_rev_asc606_mod_cum_catchup,
    "fin-rev-asc606-mod-prospective": _r_fin_rev_asc606_mod_prospective,
    "fin-rev-asc606-mod-separate-k": _r_fin_rev_asc606_mod_separate_k,
    "fin-rev-asc606-multi-entity-split": _r_fin_rev_asc606_multi_entity_split,
    "fin-rev-asc606-noncash-warrants": _r_fin_rev_asc606_noncash_warrants,
    "fin-rev-asc606-nonprofit-958-exch": _r_fin_rev_asc606_nonprofit_958_exch,
    "fin-rev-asc606-onprem-term-lic": _r_fin_rev_asc606_onprem_term_lic,
    "fin-rev-asc606-onprem-to-saas-mig": _r_fin_rev_asc606_onprem_to_saas_mig,
    "fin-rev-asc606-prepaid-token-pool": _r_fin_rev_asc606_prepaid_token_pool,
    "fin-rev-asc606-principal-agent": _r_fin_rev_asc606_principal_agent,
    "fin-rev-asc606-promo-credit-alloc": _r_fin_rev_asc606_promo_credit_alloc,
    "fin-rev-asc606-refund-deposit-sep": _r_fin_rev_asc606_refund_deposit_sep,
    "fin-rev-asc606-residual-ssp-alloc": _r_fin_rev_asc606_residual_ssp_alloc,
    "fin-rev-asc606-retro-rebate-res": _r_fin_rev_asc606_retro_rebate_res,
    "fin-rev-asc606-right-of-return": _r_fin_rev_asc606_right_of_return,
    "fin-rev-asc606-rpo-backlog-roll": _r_fin_rev_asc606_rpo_backlog_roll,
    "fin-rev-asc606-sales-royalty-exc": _r_fin_rev_asc606_sales_royalty_exc,
    "fin-rev-asc606-series-tier-usage": _r_fin_rev_asc606_series_tier_usage,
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
