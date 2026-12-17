#!/usr/bin/env python3
"""Clean-room independent verifier for fin-rev-asc606-loss-contract-605."""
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


def _c_fin_rev_asc606_loss_contract_605(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    miss = []
    if "contract_price" not in d:
        miss.append("contract_price")
    if "total_est_cost" not in d:
        miss.append("total_est_cost")
    if "prior_loss_accrued" not in d:
        miss.append("prior_loss_accrued")
    if miss:
        return u.need(tid, miss)
    allowed = ("contract_price", "total_est_cost", "prior_loss_accrued")
    for key in d:
        if key not in allowed:
            return u.inv(tid, "bad_input")
    c = d["contract_price"]
    t = d["total_est_cost"]
    p = d["prior_loss_accrued"]
    for x in (c, t, p):
        if type(x) is not int:
            return u.inv(tid, "bad_input")
    c = u.int_in(c, 0, 10**15)
    t = u.int_in(t, 0, 10**15)
    p = u.int_in(p, 0, 10**15)
    if c is None or t is None or p is None:
        return u.inv(tid, "bad_input")
    loss = t - c
    if loss < 0:
        loss = 0
    rem = loss - p
    if rem < 0:
        rem = 0
    return {
        "task_id": tid,
        "status": "valid",
        "anticipated_loss": loss,
        "remaining_loss_accrual": rem,
        "onerous": loss > 0,
        "je_debit_loss": rem,
        "je_credit_contract_loss_liability": rem,
    }

def _c_fin_rev_asc606_material_right_opt(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    miss = [k for k in ("contract_price", "ssp_initial", "option_price", "ssp_option", "exercise_pct") if k not in d]
    if miss:
        return u.need(tid, miss)
    allowed = ("contract_price", "ssp_initial", "option_price", "ssp_option", "exercise_pct")
    for key in d:
        if key not in allowed:
            return u.inv(tid, "bad_input")
    cp = d["contract_price"]
    si = d["ssp_initial"]
    op = d["option_price"]
    so = d["ssp_option"]
    pct = d["exercise_pct"]
    for x in (cp, si, op, so, pct):
        if type(x) is not int:
            return u.inv(tid, "bad_input")
    cp = u.int_in(cp, 0, 10**15)
    si = u.int_in(si, 1, 10**15)
    op = u.int_in(op, 0, 10**15)
    so = u.int_in(so, 0, 10**15)
    pct = u.int_in(pct, 0, 100)
    if cp is None or si is None or op is None or so is None or pct is None:
        return u.inv(tid, "bad_input")
    disc = so - op if so > op else 0
    exp = u.div_he(disc * pct, 100)
    tot = si + exp
    a_i = u.div_he(cp * si, tot)
    return {
        "task_id": tid,
        "status": "valid",
        "incremental_discount": disc,
        "expected_discount": exp,
        "total_ssp": tot,
        "alloc_initial": a_i,
        "deferred_option_revenue": cp - a_i,
    }

def _c_fin_rev_asc606_mod_cum_catchup(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    miss = [k for k in ("revised_contract_price", "revised_total_cost", "cost_to_date", "prior_revenue_recognized") if k not in d]
    if miss:
        return u.need(tid, miss)
    allowed = ("revised_contract_price", "revised_total_cost", "cost_to_date", "prior_revenue_recognized")
    for key in d:
        if key not in allowed:
            return u.inv(tid, "bad_input")
    rp = d["revised_contract_price"]
    rc = d["revised_total_cost"]
    ct = d["cost_to_date"]
    prev = d["prior_revenue_recognized"]
    for x in (rp, rc, ct, prev):
        if type(x) is not int:
            return u.inv(tid, "bad_input")
    rp = u.int_in(rp, 0, 10**15)
    rc = u.int_in(rc, 1, 10**15)
    ct = u.int_in(ct, 0, 10**15)
    prev = u.int_in(prev, 0, 10**15)
    if rp is None or rc is None or ct is None or prev is None:
        return u.inv(tid, "bad_input")
    bps = u.div_he(ct * 10000, rc)
    cum = u.div_he(rp * ct, rc)
    adj = cum - prev
    return {
        "task_id": tid,
        "status": "valid",
        "pct_complete_bps": bps,
        "cumulative_revenue": cum,
        "catch_up_revenue_adjustment": adj,
        "je_revenue_debit": 0 - adj if adj < 0 else 0,
        "je_revenue_credit": adj if adj > 0 else 0,
    }

def _c_fin_rev_asc606_mod_prospective(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    miss = [k for k in ("remaining_deferred_revenue", "modification_consideration", "remaining_ssp_a", "remaining_ssp_b") if k not in d]
    if miss:
        return u.need(tid, miss)
    allowed = ("remaining_deferred_revenue", "modification_consideration", "remaining_ssp_a", "remaining_ssp_b")
    for key in d:
        if key not in allowed:
            return u.inv(tid, "bad_input")
    dr = d["remaining_deferred_revenue"]
    mc = d["modification_consideration"]
    sa = d["remaining_ssp_a"]
    sb = d["remaining_ssp_b"]
    for x in (dr, mc, sa, sb):
        if type(x) is not int:
            return u.inv(tid, "bad_input")
    dr = u.int_in(dr, 0, 10**15)
    mc = u.int_in(mc, 0, 10**15)
    sa = u.int_in(sa, 0, 10**15)
    sb = u.int_in(sb, 0, 10**15)
    if dr is None or mc is None or sa is None or sb is None:
        return u.inv(tid, "bad_input")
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

def _c_fin_rev_asc606_mod_separate_k(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    miss = [k for k in ("added_price", "addon_ssp", "term_months", "tolerance_bps") if k not in d]
    if miss:
        return u.need(tid, miss)
    allowed = ("added_price", "addon_ssp", "term_months", "tolerance_bps")
    for key in d:
        if key not in allowed:
            return u.inv(tid, "bad_input")
    ap = d["added_price"]
    asp = d["addon_ssp"]
    tm = d["term_months"]
    tol = d["tolerance_bps"]
    for x in (ap, asp, tm, tol):
        if type(x) is not int:
            return u.inv(tid, "bad_input")
    ap = u.int_in(ap, 0, 10**15)
    asp = u.int_in(asp, 1, 10**15)
    tm = u.int_in(tm, 1, 1200)
    tol = u.int_in(tol, 0, 10000)
    if ap is None or asp is None or tm is None or tol is None:
        return u.inv(tid, "bad_input")
    diff = ap - asp
    if diff < 0:
        diff = -diff
    within = diff * 10000 <= asp * tol
    if within:
        mo = u.div_he(ap, tm)
        fin = ap - mo * (tm - 1)
        sched = ap
    else:
        mo = 0
        fin = 0
        sched = 0
    return {
        "task_id": tid,
        "status": "valid",
        "within_tolerance": within,
        "monthly_revenue": mo,
        "final_period_revenue": fin,
        "original_contract_adjustment": 0,
        "schedule_total": sched,
    }

def _c_fin_rev_asc606_multi_entity_split(tid, d, u):
    keys = ("total_cents", "a_ssp_cents", "b_ssp_cents", "c_ssp_cents")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = sorted(k for k in keys if k not in d or d[k] is None)
    if miss:
        return u.need(tid, miss)
    if any(k not in keys for k in d.keys()):
        return u.inv(tid, "unexpected_field")
    vals = {}
    for k in keys:
        v = u.int_in(d[k], 1 if k == "total_cents" else 0, 10**15 if k == "total_cents" else 10**12)
        if v is None:
            return u.inv(tid, "bad_number")
        vals[k] = v
    total = vals["total_cents"]
    a_s, b_s, c_s = vals["a_ssp_cents"], vals["b_ssp_cents"], vals["c_ssp_cents"]
    denom = a_s + b_s + c_s
    if denom <= 0:
        return u.inv(tid, "zero_ssp")
    a = u.div_he(total * a_s, denom)
    rem = total - a
    if b_s + c_s == 0:
        b = 0
    else:
        b = u.div_he(rem * b_s, b_s + c_s)
    c = rem - b
    return {
        "task_id": tid,
        "status": "valid",
        "a_alloc_cents": a,
        "b_alloc_cents": b,
        "c_alloc_cents": c,
        "total_alloc_cents": a + b + c,
        "conserved": a + b + c == total,
    }

def _c_fin_rev_asc606_noncash_warrants(tid, d, u):
    keys = ("warrant_units", "grant_fv_cents", "nonmarket_units", "vested_nonmarket_units")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = sorted(k for k in keys if k not in d or d[k] is None)
    if miss:
        return u.need(tid, miss)
    if any(k not in keys for k in d.keys()):
        return u.inv(tid, "unexpected_field")
    units = u.int_in(d["warrant_units"], 1, 10**9)
    fv = u.int_in(d["grant_fv_cents"], 0, 10**12)
    nm = u.int_in(d["nonmarket_units"], 0, 10**9)
    vest = u.int_in(d["vested_nonmarket_units"], 0, 10**9)
    if None in (units, fv, nm, vest):
        return u.inv(tid, "bad_number")
    if nm > units:
        return u.inv(tid, "nonmarket_exceeds_units")
    if vest > nm:
        return u.inv(tid, "vested_exceeds_nonmarket")
    total_fv = units * fv
    adj = (nm - vest) * fv
    rec = total_fv - adj
    return {
        "task_id": tid,
        "status": "valid",
        "grant_date_fv_cents": total_fv,
        "recognized_tp_cents": rec,
        "nonmarket_adjustment_cents": adj,
        "conserved": rec + adj == total_fv,
    }

def _c_fin_rev_asc606_nonprofit_958_exch(tid, d, u):
    keys = ("total_cents", "benefit_fmv_cents")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = sorted(k for k in keys if k not in d or d[k] is None)
    if miss:
        return u.need(tid, miss)
    if any(k not in keys for k in d.keys()):
        return u.inv(tid, "unexpected_field")
    total = u.int_in(d["total_cents"], 0, 10**15)
    benefit = u.int_in(d["benefit_fmv_cents"], 0, 10**15)
    if total is None or benefit is None:
        return u.inv(tid, "bad_number")
    if benefit > total:
        return u.inv(tid, "benefit_exceeds_receipts")
    return {
        "task_id": tid,
        "status": "valid",
        "exchange_606_cents": benefit,
        "contribution_958_cents": total - benefit,
        "conserved": (total - benefit) + benefit == total,
    }

def _c_fin_rev_asc606_onprem_term_lic(tid, d, u):
    keys = ("total_cents", "license_ssp_cents", "pcs_ssp_cents", "term_months")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = sorted(k for k in keys if k not in d or d[k] is None)
    if miss:
        return u.need(tid, miss)
    if any(k not in keys for k in d.keys()):
        return u.inv(tid, "unexpected_field")
    total = u.int_in(d["total_cents"], 0, 10**15)
    lic_s = u.int_in(d["license_ssp_cents"], 0, 10**12)
    pcs_s = u.int_in(d["pcs_ssp_cents"], 0, 10**12)
    months = u.int_in(d["term_months"], 1, 600)
    if None in (total, lic_s, pcs_s, months):
        return u.inv(tid, "bad_number")
    s = lic_s + pcs_s
    if s <= 0:
        return u.inv(tid, "zero_ssp")
    day1 = u.div_he(total * lic_s, s)
    pcs_total = total - day1
    monthly = u.div_he(pcs_total, months)
    final_month = pcs_total - monthly * (months - 1)
    return {
        "task_id": tid,
        "status": "valid",
        "day1_license_cents": day1,
        "pcs_total_cents": pcs_total,
        "pcs_monthly_cents": monthly,
        "pcs_final_month_cents": final_month,
        "conserved": day1 + monthly * (months - 1) + final_month == total,
    }

def _c_fin_rev_asc606_onprem_to_saas_mig(tid, d, u):
    keys = ("pcs_deferred_cents", "allowance_cents", "new_saas_cents")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = sorted(k for k in keys if k not in d or d[k] is None)
    if miss:
        return u.need(tid, miss)
    if any(k not in keys for k in d.keys()):
        return u.inv(tid, "unexpected_field")
    pcs = u.int_in(d["pcs_deferred_cents"], 0, 10**15)
    allow = u.int_in(d["allowance_cents"], 0, 10**15)
    new_saas = u.int_in(d["new_saas_cents"], 0, 10**15)
    if None in (pcs, allow, new_saas):
        return u.inv(tid, "bad_number")
    if allow > new_saas:
        return u.inv(tid, "allowance_exceeds_saas")
    modified = new_saas - allow
    return {
        "task_id": tid,
        "status": "valid",
        "pcs_terminated_cents": pcs,
        "allowance_credit_cents": allow,
        "modified_saas_tp_cents": modified,
        "conserved": modified + allow == new_saas,
    }

def _c_fin_rev_asc606_prepaid_token_pool(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    absent = [f for f in ("contract_id", "credits_purchased", "cash_cents", "credits_burned", "credits_expired", "clawback_status") if f not in d or d.get(f) is None]
    if absent:
        return u.need(tid, absent)
    cid = u.str_id(d.get("contract_id"))
    bought = u.int_in(d.get("credits_purchased"), 1, 1000000000)
    cash = u.int_in(d.get("cash_cents"), 0, 1000000000000)
    used = u.int_in(d.get("credits_burned"), 0, 1000000000)
    gone = u.int_in(d.get("credits_expired"), 0, 1000000000)
    mode = u.str_id(d.get("clawback_status"), 16)
    if None in (cid, bought, cash, used, gone) or mode not in ("remote", "not_remote"):
        return u.inv(tid, "invalid_input")
    if used + gone > bought:
        return u.inv(tid, "invalid_input")
    brk_credits = gone if mode == "remote" else 0
    recognized = u.div_he(cash * (used + brk_credits), bought)
    breakage = u.div_he(cash * brk_credits, bought)
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "recognized_revenue_cents": recognized, "breakage_revenue_cents": breakage,
        "deferred_revenue_cents": cash - recognized, "unearned_credits": bought - used - gone,
    }

def _c_fin_rev_asc606_principal_agent(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    absent = [f for f in ("contract_id", "gmv_cents", "take_rate_bps", "inventory_risk", "pricing_discretion", "primary_fulfillment") if f not in d or d.get(f) is None]
    if absent:
        return u.need(tid, absent)
    cid = u.str_id(d.get("contract_id"))
    gmv = u.int_in(d.get("gmv_cents"), 0, 1000000000000)
    bps = u.int_in(d.get("take_rate_bps"), 0, 10000)
    inv = u.str_id(d.get("inventory_risk"), 5)
    pri = u.str_id(d.get("pricing_discretion"), 5)
    ful = u.str_id(d.get("primary_fulfillment"), 5)
    if None in (cid, gmv, bps) or inv not in ("true", "false") or pri not in ("true", "false") or ful not in ("true", "false"):
        return u.inv(tid, "invalid_input")
    score = (int(inv == "true") + int(pri == "true") + int(ful == "true"))
    fee = u.div_he(gmv * bps, 10000)
    principal = score >= 2
    presentation = "gross" if principal else "net"
    recognized = gmv if principal else fee
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "revenue_presentation": presentation, "recognized_revenue_cents": recognized,
        "agent_fee_cents": fee, "control_score": score,
    }

def _c_fin_rev_asc606_promo_credit_alloc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    absent = [f for f in ("contract_id", "cash_cents", "paid_months", "free_months") if f not in d or d.get(f) is None]
    if absent:
        return u.need(tid, absent)
    cid = u.str_id(d.get("contract_id"))
    cash = u.int_in(d.get("cash_cents"), 0, 1000000000000)
    paid = u.int_in(d.get("paid_months"), 1, 600)
    free = u.int_in(d.get("free_months"), 0, 600)
    if None in (cid, cash, paid, free):
        return u.inv(tid, "invalid_input")
    months = paid + free
    mrev = u.div_he(cash, months)
    drev = u.div_he(cash, months * 30)
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "recognition_months": months, "monthly_revenue_cents": mrev,
        "daily_revenue_cents": drev, "free_months": free, "cash_cents": cash,
    }

def _c_fin_rev_asc606_refund_deposit_sep(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    absent = [f for f in ("contract_id", "cash_received_cents", "refundable_deposit_cents", "recognized_revenue_cents") if f not in d or d.get(f) is None]
    if absent:
        return u.need(tid, absent)
    cid = u.str_id(d.get("contract_id"))
    cash = u.int_in(d.get("cash_received_cents"), 0, 1000000000000)
    dep = u.int_in(d.get("refundable_deposit_cents"), 0, 1000000000000)
    rec = u.int_in(d.get("recognized_revenue_cents"), 0, 1000000000000)
    if None in (cid, cash, dep, rec):
        return u.inv(tid, "invalid_input")
    if dep > cash or dep + rec > cash:
        return u.inv(tid, "invalid_input")
    pool = cash - dep
    deferred = pool - rec
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "deposit_liability_cents": dep, "revenue_pool_cents": pool,
        "deferred_revenue_cents": deferred, "cash_received_cents": cash,
    }

def _c_fin_rev_asc606_residual_ssp_alloc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    absent = [f for f in ("contract_id", "total_contract_cents", "observed_services_ssp_cents", "software_ssp_observable", "ssp_low_cents", "ssp_high_cents") if f not in d or d.get(f) is None]
    if absent:
        return u.need(tid, absent)
    cid = u.str_id(d.get("contract_id"))
    total = u.int_in(d.get("total_contract_cents"), 0, 1000000000000)
    obs = u.int_in(d.get("observed_services_ssp_cents"), 0, 1000000000000)
    swobs = u.str_id(d.get("software_ssp_observable"), 5)
    low = u.int_in(d.get("ssp_low_cents"), 1, 1000000000000)
    high = u.int_in(d.get("ssp_high_cents"), 1, 1000000000000)
    if None in (cid, total, obs, low, high) or swobs not in ("true", "false"):
        return u.inv(tid, "invalid_input")
    if swobs == "true" or high < low or obs > total:
        return u.inv(tid, "invalid_input")
    dispersion = u.div_he((high - low) * 10000, high)
    if dispersion > 1500:
        return u.inv(tid, "invalid_input")
    residual = total - obs
    return {
        "task_id": tid, "status": "valid", "contract_id": cid,
        "allocation_method": "residual", "residual_revenue_cents": residual,
        "observable_revenue_cents": obs, "total_allocated_cents": residual + obs,
        "dispersion_bps": dispersion,
    }

def _c_fin_rev_asc606_retro_rebate_res(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    fields = ("customer_id", "annual_forecast_cents", "ytd_sales_cents",
              "month_sales_cents", "rebate_rate_bps", "prior_liability_cents")
    miss = [x for x in fields if x not in d or d[x] is None]
    if miss:
        return u.need(tid, miss)
    c = u.str_id(d["customer_id"], 80)
    a = u.int_in(d["annual_forecast_cents"], 0, 10**15)
    y = u.int_in(d["ytd_sales_cents"], 0, 10**15)
    m = u.int_in(d["month_sales_cents"], 0, 10**15)
    r = u.int_in(d["rebate_rate_bps"], 0, 10000)
    p = u.int_in(d["prior_liability_cents"], 0, 10**15)
    if c is None or a is None or y is None or m is None or r is None or p is None:
        return u.inv(tid, "invalid_input")
    t = y + m
    proj = max(a, t)
    if proj == 0:
        pr = 0
    else:
        tat = u.div_he(proj * r, 10000)
        pr = u.div_he(tat * t, proj)
    acc = max(0, pr - p)
    return {"task_id": tid, "status": "valid", "customer_id": c,
            "projected_annual_sales_cents": proj,
            "pro_rata_rebate_cents": pr,
            "constrained_accrual_cents": acc,
            "ending_rebate_liability_cents": p + acc}

def _c_fin_rev_asc606_right_of_return(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    keys = ("order_id", "shipped_revenue_cents", "return_rate_bps",
            "shipped_cogs_cents", "salvage_value_cents", "restock_cost_cents")
    miss = [k for k in keys if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    o = u.str_id(d["order_id"], 80)
    rv = u.int_in(d["shipped_revenue_cents"], 0, 10**15)
    rt = u.int_in(d["return_rate_bps"], 0, 10000)
    cg = u.int_in(d["shipped_cogs_cents"], 0, 10**15)
    sv = u.int_in(d["salvage_value_cents"], 0, 10**15)
    rc = u.int_in(d["restock_cost_cents"], 0, 10**15)
    if o is None or rv is None or rt is None or cg is None or sv is None or rc is None:
        return u.inv(tid, "invalid_input")
    rf = u.div_he(rv * rt, 10000)
    ec = u.div_he(cg * rt, 10000)
    rec = min(sv, ec) - rc
    if rec < 0:
        rec = 0
    return {"task_id": tid, "status": "valid", "order_id": o,
            "refund_liability_cents": rf,
            "net_revenue_cents": rv - rf,
            "expected_return_cogs_cents": ec,
            "recovery_asset_cents": rec,
            "cogs_offset_cents": rec,
            "net_cogs_cents": cg - rec}

def _c_fin_rev_asc606_rpo_backlog_roll(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    keys = ("contract_id", "opening_lt12_cents", "opening_gt12_cents",
            "new_bookings_cents", "new_lt12_bps", "recognized_revenue_cents",
            "modifications_cents", "mod_lt12_bps")
    miss = [k for k in keys if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    c = u.str_id(d["contract_id"], 80)
    a = u.int_in(d["opening_lt12_cents"], 0, 10**15)
    b = u.int_in(d["opening_gt12_cents"], 0, 10**15)
    n = u.int_in(d["new_bookings_cents"], 0, 10**15)
    nr = u.int_in(d["new_lt12_bps"], 0, 10000)
    r = u.int_in(d["recognized_revenue_cents"], 0, 10**15)
    m = u.int_in(d["modifications_cents"], -10**15, 10**15)
    mr = u.int_in(d["mod_lt12_bps"], 0, 10000)
    if None in (c, a, b, n, nr, r, m, mr):
        return u.inv(tid, "invalid_input")
    na = u.div_he(n * nr, 10000)
    if m < 0:
        ma = -u.div_he((-m) * mr, 10000)
    else:
        ma = u.div_he(m * mr, 10000)
    e12 = a + na + ma - r
    egt = b + (n - na) + (m - ma)
    return {"task_id": tid, "status": "valid", "contract_id": c,
            "new_bookings_lt12_cents": na,
            "modifications_lt12_cents": ma,
            "ending_lt12_cents": e12,
            "ending_gt12_cents": egt,
            "ending_total_cents": e12 + egt}

def _c_fin_rev_asc606_sales_royalty_exc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    keys = ("license_id", "period_end", "sale_date", "po_satisfied_date",
            "reported_sales_cents", "royalty_rate_bps",
            "minimum_guarantee_cents", "prior_recognized_cents")
    miss = [k for k in keys if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    li = u.str_id(d["license_id"], 80)
    pe = u.parse_date(d["period_end"])
    sa = u.parse_date(d["sale_date"])
    po = u.parse_date(d["po_satisfied_date"])
    rs = u.int_in(d["reported_sales_cents"], 0, 10**15)
    rr = u.int_in(d["royalty_rate_bps"], 0, 10000)
    mg = u.int_in(d["minimum_guarantee_cents"], 0, 10**15)
    pr = u.int_in(d["prior_recognized_cents"], 0, 10**15)
    if None in (li, pe, sa, po, rs, rr, mg, pr):
        return u.inv(tid, "invalid_input")
    later = max(sa, po)
    ok = later <= pe
    earned = u.div_he(rs * rr, 10000)
    pot = max(earned, mg)
    cum = pot if ok else 0
    acc = max(0, cum - pr)
    dfr = pot - pr - acc
    if dfr < 0:
        dfr = 0
    return {"task_id": tid, "status": "valid", "license_id": li,
            "royalty_earned_cents": earned,
            "eligible": ok,
            "cumulative_revenue_cents": cum,
            "accrual_cents": acc,
            "ending_deferred_cents": dfr}

def _c_fin_rev_asc606_series_tier_usage(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "invalid_input")
    keys = ("subscription_id", "period_start", "period_end", "usage_units",
            "included_units", "base_fee_cents", "overage_rate_cents")
    miss = [k for k in keys if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    su = u.str_id(d["subscription_id"], 80)
    st = u.parse_date(d["period_start"])
    en = u.parse_date(d["period_end"])
    us = u.int_in(d["usage_units"], 0, 10**12)
    ic = u.int_in(d["included_units"], 0, 10**12)
    bf = u.int_in(d["base_fee_cents"], 0, 10**15)
    ovr = u.int_in(d["overage_rate_cents"], 0, 10**12)
    if None in (su, st, en, us, ic, bf, ovr):
        return u.inv(tid, "invalid_input")
    if en < st:
        return u.inv(tid, "invalid_input")
    ou = max(0, us - ic)
    ov = ou * ovr
    return {"task_id": tid, "status": "valid", "subscription_id": su,
            "period_days": (en - st).days, "overage_units": ou,
            "overage_revenue_cents": ov,
            "period_revenue_cents": bf + ov}

VERIFIERS = {
    "fin-rev-asc606-loss-contract-605": _c_fin_rev_asc606_loss_contract_605,
    "fin-rev-asc606-material-right-opt": _c_fin_rev_asc606_material_right_opt,
    "fin-rev-asc606-mod-cum-catchup": _c_fin_rev_asc606_mod_cum_catchup,
    "fin-rev-asc606-mod-prospective": _c_fin_rev_asc606_mod_prospective,
    "fin-rev-asc606-mod-separate-k": _c_fin_rev_asc606_mod_separate_k,
    "fin-rev-asc606-multi-entity-split": _c_fin_rev_asc606_multi_entity_split,
    "fin-rev-asc606-noncash-warrants": _c_fin_rev_asc606_noncash_warrants,
    "fin-rev-asc606-nonprofit-958-exch": _c_fin_rev_asc606_nonprofit_958_exch,
    "fin-rev-asc606-onprem-term-lic": _c_fin_rev_asc606_onprem_term_lic,
    "fin-rev-asc606-onprem-to-saas-mig": _c_fin_rev_asc606_onprem_to_saas_mig,
    "fin-rev-asc606-prepaid-token-pool": _c_fin_rev_asc606_prepaid_token_pool,
    "fin-rev-asc606-principal-agent": _c_fin_rev_asc606_principal_agent,
    "fin-rev-asc606-promo-credit-alloc": _c_fin_rev_asc606_promo_credit_alloc,
    "fin-rev-asc606-refund-deposit-sep": _c_fin_rev_asc606_refund_deposit_sep,
    "fin-rev-asc606-residual-ssp-alloc": _c_fin_rev_asc606_residual_ssp_alloc,
    "fin-rev-asc606-retro-rebate-res": _c_fin_rev_asc606_retro_rebate_res,
    "fin-rev-asc606-right-of-return": _c_fin_rev_asc606_right_of_return,
    "fin-rev-asc606-rpo-backlog-roll": _c_fin_rev_asc606_rpo_backlog_roll,
    "fin-rev-asc606-sales-royalty-exc": _c_fin_rev_asc606_sales_royalty_exc,
    "fin-rev-asc606-series-tier-usage": _c_fin_rev_asc606_series_tier_usage,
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
