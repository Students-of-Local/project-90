#!/usr/bin/env python3
"""Deterministic renderer for fin-gl-asc840-to-842-day1-conv (15 technical GAAP/IFRS GL standards)."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "gl_asc842_day1": "fin-gl-asc840-to-842-day1-conv",
    "gl_ias41_bio": "fin-gl-bio-asset-ias41-fvlcts",
    "gl_branch_hq": "fin-gl-branch-hq-current-tieout",
    "gl_carbon_cap": "fin-gl-carbon-credit-cap-trade",
    "gl_asu2018_15": "fin-gl-cloud-impl-asu2018-15",
    "gl_comm_mtm": "fin-gl-commodity-broker-mtm-inv",
    "gl_debt_oid": "fin-gl-debt-issuance-oid-amort",
    "gl_dim_tags": "fin-gl-dimension-tag-complete",
    "gl_asc410_30_env": "fin-gl-env-remediation-410-30",
    "gl_asc323_eq": "fin-gl-equity-method-asc323",
    "gl_asc450_legal": "fin-gl-legal-loss-asc450-range",
    "gl_asc805_earnout": "fin-gl-ma-earnout-asc805-fv",
    "gl_nci_roll": "fin-gl-nci-consolidation-roll",
    "gl_asc715_pension": "fin-gl-pension-asc715-npbc-oci",
    "gl_asc805_ppa": "fin-gl-ppa-goodwill-opening-bs",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "fin-gl-asc840-to-842-day1-conv": (
        "lease_liability_cents", "prepaid_rent_cents", "initial_direct_costs_cents",
        "deferred_rent_liability_cents", "unamortized_tia_cents", "accrued_rent_cents",
    ),
    "fin-gl-bio-asset-ias41-fvlcts": ("groups",),
    "fin-gl-branch-hq-current-tieout": (
        "hq_investment_in_branch_cents", "branch_home_office_cents",
        "in_transit_to_branch", "in_transit_to_hq", "hq_unrecorded_branch_net_income_cents",
    ),
    "fin-gl-carbon-credit-cap-trade": (
        "granted_allowances_mt", "purchased_allowances", "verified_emissions_mt", "spot_price_per_mt_cents",
    ),
    "fin-gl-cloud-impl-asu2018-15": (
        "items", "hosting_base_term_months", "renewal_months", "renewal_reasonably_certain", "period_months",
    ),
    "fin-gl-commodity-broker-mtm-inv": ("lots",),
    "fin-gl-debt-issuance-oid-amort": (
        "par_value_cents", "oid_discount_cents", "issuance_costs_cents",
        "stated_rate_bp", "effective_rate_bp", "periods_per_year", "num_periods",
    ),
    "fin-gl-dimension-tag-complete": ("chart_rules", "journal_lines"),
    "fin-gl-env-remediation-410-30": ("outflows", "discount_allowed", "risk_free_rate_bp", "prior_accrued_cents"),
    "fin-gl-equity-method-asc323": (
        "ownership_bp", "beginning_carrying_cents", "investee_net_income_cents",
        "investee_dividends_cents", "basis_diff_amort_cents", "interco_unrealized_profit_cents",
    ),
    "fin-gl-legal-loss-asc450-range": ("claims",),
    "fin-gl-ma-earnout-asc805-fv": ("scenarios", "discount_rate_bp", "years_to_settlement", "prior_liability_cents"),
    "fin-gl-nci-consolidation-roll": (
        "nci_ownership_bp", "beginning_nci_cents", "sub_net_income_cents",
        "sub_dividends_cents", "fv_stepup_amort_cents",
    ),
    "fin-gl-pension-asc715-npbc-oci": (
        "begin_pbo_cents", "begin_plan_assets_cents", "service_cost_cents",
        "discount_rate_bp", "eroa_rate_bp", "actual_return_cents",
        "amort_psc_cents", "amort_gain_loss_cents", "employer_contrib_cents",
        "benefits_paid_cents", "actuarial_loss_pbo_cents",
    ),
    "fin-gl-ppa-goodwill-opening-bs": (
        "consideration_transferred_cents", "nci_fv_cents", "previously_held_equity_fv_cents",
        "net_tangible_book_cents", "tangible_fv_stepup_cents",
        "identifiable_intangibles_fv_cents", "tax_rate_bp",
    ),
}

DIM_NAMES = ("dept", "cost_center", "project")


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(tok)


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _tok(v: Any, max_len: int = 48) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= max_len) or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) > 126 for c in v):
        return None
    return v


def _round_even(f: Fraction) -> int:
    if f < 0:
        return -_round_even(-f)
    q, r = divmod(f.numerator, f.denominator)
    two_r = 2 * r
    if two_r < f.denominator:
        return q
    if two_r > f.denominator:
        return q + 1
    return q + (q & 1)


def _rows_shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r.keys()) == keys for r in rows)


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(set(req)):
        return _inv(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return None


# 1. fin-gl-asc840-to-842-day1-conv
def _gl_asc842_day1(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ll = _int_in(d["lease_liability_cents"], 1, 10**12)
    pp = _int_in(d["prepaid_rent_cents"], 0, 10**12)
    idc = _int_in(d["initial_direct_costs_cents"], 0, 10**12)
    df = _int_in(d["deferred_rent_liability_cents"], 0, 10**12)
    tia = _int_in(d["unamortized_tia_cents"], 0, 10**12)
    acc = _int_in(d["accrued_rent_cents"], 0, 10**12)
    if None in (ll, pp, idc, df, tia, acc):
        return _inv(tid, "bad_value")
    assert ll is not None and pp is not None and idc is not None and df is not None and tia is not None and acc is not None
    rou = ll + pp + idc - df - tia - acc
    if rou < 0:
        return _inv(tid, "bad_value")
    je = {
        "dr_rou_asset_cents": rou,
        "dr_deferred_rent_cents": df,
        "dr_unamortized_tia_cents": tia,
        "dr_accrued_rent_cents": acc,
        "cr_lease_liability_cents": ll,
        "cr_prepaid_rent_cents": pp,
        "cr_unamortized_idc_cents": idc,
    }
    bal = (je["dr_rou_asset_cents"] + je["dr_deferred_rent_cents"] + je["dr_unamortized_tia_cents"] + je["dr_accrued_rent_cents"]) == (je["cr_lease_liability_cents"] + je["cr_prepaid_rent_cents"] + je["cr_unamortized_idc_cents"])
    return {
        "task_id": tid, "status": "valid",
        "rou_asset_cents": rou,
        "net_transition_adj_cents": rou - ll,
        "je": je, "je_balanced": bal,
    }


# 2. fin-gl-bio-asset-ias41-fvlcts
def _gl_ias41_bio(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    grps = d["groups"]
    if not _rows_shape_ok(grps, {"group_id", "unit_count", "unit_market_price_cents", "unit_pos_cost_cents", "prior_carrying_cents"}):
        return _inv(tid, "bad_shape")
    if type(grps) is not list or not (1 <= len(grps) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    tot_gross = tot_pos = tot_fv = tot_prior = tot_chg = 0
    for g in grps:
        gid = _tok(g["group_id"])
        cnt = _int_in(g["unit_count"], 1, 10**8)
        mp = _int_in(g["unit_market_price_cents"], 0, 10**9)
        pc = _int_in(g["unit_pos_cost_cents"], 0, 10**9)
        pr = _int_in(g["prior_carrying_cents"], 0, 10**12)
        if gid is None or gid in seen or None in (cnt, mp, pc, pr) or pc > mp:  # type: ignore[operator]
            return _inv(tid, "bad_value")
        assert cnt is not None and mp is not None and pc is not None and pr is not None
        seen.add(gid)
        gross = cnt * mp
        pos = cnt * pc
        fvl = gross - pos
        chg = fvl - pr
        tot_gross += gross; tot_pos += pos; tot_fv += fvl; tot_prior += pr; tot_chg += chg
        rows.append({"group_id": gid, "gross_fv_cents": gross, "pos_costs_cents": pos, "fvlcts_cents": fvl, "fv_change_cents": chg})
    rows.sort(key=lambda x: x["group_id"])
    je = {
        "dr_bio_asset_cents": max(0, tot_chg),
        "dr_fv_loss_pl_cents": max(0, -tot_chg),
        "cr_bio_asset_cents": max(0, -tot_chg),
        "cr_fv_gain_pl_cents": max(0, tot_chg),
    }
    return {
        "task_id": tid, "status": "valid",
        "groups": rows,
        "total_gross_fv_cents": tot_gross, "total_pos_costs_cents": tot_pos,
        "total_fvlcts_cents": tot_fv, "total_prior_carrying_cents": tot_prior,
        "net_fv_change_cents": tot_chg,
        "je": je, "je_balanced": (je["dr_bio_asset_cents"] + je["dr_fv_loss_pl_cents"]) == (je["cr_bio_asset_cents"] + je["cr_fv_gain_pl_cents"]),
    }


# 3. fin-gl-branch-hq-current-tieout
def _gl_branch_hq(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    itb, ith = d["in_transit_to_branch"], d["in_transit_to_hq"]
    if not _rows_shape_ok(itb, {"item_id", "amount_cents"}) or not _rows_shape_ok(ith, {"item_id", "amount_cents"}):
        return _inv(tid, "bad_shape")
    hq = _int_in(d["hq_investment_in_branch_cents"], -10**12, 10**12)
    br = _int_in(d["branch_home_office_cents"], -10**12, 10**12)
    ni = _int_in(d["hq_unrecorded_branch_net_income_cents"], -10**12, 10**12)
    if None in (hq, br, ni) or type(itb) is not list or type(ith) is not list or len(itb) > 64 or len(ith) > 64:
        return _inv(tid, "bad_value")
    assert hq is not None and br is not None and ni is not None
    sb: set[str] = set()
    tb_sum = 0
    for it in itb:
        iid, amt = _tok(it["item_id"]), _int_in(it["amount_cents"], -10**11, 10**11)
        if iid is None or iid in sb or amt is None:
            return _inv(tid, "bad_value")
        sb.add(iid); tb_sum += amt
    sh: set[str] = set()
    th_sum = 0
    for it in ith:
        iid, amt = _tok(it["item_id"]), _int_in(it["amount_cents"], -10**11, 10**11)
        if iid is None or iid in sh or amt is None:
            return _inv(tid, "bad_value")
        sh.add(iid); th_sum += amt
    adj_hq = hq + th_sum + ni
    adj_br = br + tb_sum
    diff = adj_hq - adj_br
    return {
        "task_id": tid, "status": "valid",
        "in_transit_to_branch_cents": tb_sum,
        "in_transit_to_hq_cents": th_sum,
        "adjusted_hq_cents": adj_hq,
        "adjusted_branch_cents": adj_br,
        "unreconciled_diff_cents": diff,
        "reconciled": diff == 0,
    }


# 4. fin-gl-carbon-credit-cap-trade
def _gl_carbon_cap(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lots = d["purchased_allowances"]
    if not _rows_shape_ok(lots, {"lot_id", "mt", "unit_cost_cents"}):
        return _inv(tid, "bad_shape")
    gr = _int_in(d["granted_allowances_mt"], 0, 10**9)
    em = _int_in(d["verified_emissions_mt"], 0, 10**9)
    sp = _int_in(d["spot_price_per_mt_cents"], 0, 10**9)
    if None in (gr, em, sp) or type(lots) is not list or len(lots) > 64:
        return _inv(tid, "bad_value")
    assert gr is not None and em is not None and sp is not None
    seen: set[str] = set()
    parsed: list[tuple[str, int, int]] = []
    pur_mt = pur_cost = 0
    for lt in lots:
        lid = _tok(lt["lot_id"])
        mt = _int_in(lt["mt"], 1, 10**8)
        uc = _int_in(lt["unit_cost_cents"], 0, 10**9)
        if lid is None or lid in seen or mt is None or uc is None:
            return _inv(tid, "bad_value")
        seen.add(lid)
        pur_mt += mt
        pur_cost += mt * uc
        parsed.append((lid, mt, uc))
    tot_all = gr + pur_mt
    short_mt = max(0, em - tot_all)
    surp_mt = max(0, tot_all - em)
    need_pur = max(0, min(em, tot_all) - gr)
    rem_need = need_pur
    cons_cost = 0
    for _, mt, uc in parsed:
        take = min(rem_need, mt)
        cons_cost += take * uc
        rem_need -= take
    short_liab = short_mt * sp
    tot_exp = cons_cost + short_liab
    je = {
        "dr_compliance_expense_cents": tot_exp,
        "cr_allowance_asset_cents": cons_cost,
        "cr_emissions_liability_cents": short_liab,
    }
    return {
        "task_id": tid, "status": "valid",
        "total_allowances_mt": tot_all,
        "purchased_mt_consumed": need_pur,
        "shortfall_mt": short_mt,
        "surplus_mt": surp_mt,
        "purchased_consumed_cents": cons_cost,
        "ending_allowance_asset_cents": pur_cost - cons_cost,
        "shortfall_liability_cents": short_liab,
        "total_compliance_expense_cents": tot_exp,
        "je": je, "je_balanced": je["dr_compliance_expense_cents"] == (je["cr_allowance_asset_cents"] + je["cr_emissions_liability_cents"]),
    }


# 5. fin-gl-cloud-impl-asu2018-15
def _gl_asu2018_15(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    items = d["items"]
    if not _rows_shape_ok(items, {"item_id", "stage", "amount_cents"}):
        return _inv(tid, "bad_shape")
    bm = _int_in(d["hosting_base_term_months"], 1, 600)
    rm = _int_in(d["renewal_months"], 0, 600)
    rc = d["renewal_reasonably_certain"]
    pm = _int_in(d["period_months"], 0, 12)
    if None in (bm, rm, pm) or type(rc) is not bool or type(items) is not list or not (1 <= len(items) <= 64):
        return _inv(tid, "bad_value")
    assert bm is not None and rm is not None and pm is not None
    stages = ("preliminary", "app_dev_config", "training", "data_migration", "post_impl_maint")
    seen: set[str] = set()
    cap = exp = 0
    for it in items:
        iid, st, amt = _tok(it["item_id"]), it["stage"], _int_in(it["amount_cents"], 0, 10**12)
        if iid is None or iid in seen or type(st) is not str or st not in stages or amt is None:
            return _inv(tid, "bad_value")
        seen.add(iid)
        if st == "app_dev_config":
            cap += amt
        else:
            exp += amt
    term = bm + (rm if rc else 0)
    amort = min(cap, _round_even(Fraction(cap * pm, term)))
    je = {
        "dr_cloud_impl_asset_cents": cap,
        "dr_impl_expense_cents": exp,
        "dr_hosting_amort_expense_cents": amort,
        "cr_cash_payables_cents": cap + exp,
        "cr_accum_amort_cloud_cents": amort,
    }
    bal = (je["dr_cloud_impl_asset_cents"] + je["dr_impl_expense_cents"] + je["dr_hosting_amort_expense_cents"]) == (je["cr_cash_payables_cents"] + je["cr_accum_amort_cloud_cents"])
    return {
        "task_id": tid, "status": "valid",
        "capitalized_impl_cents": cap,
        "expensed_impl_cents": exp,
        "amort_term_months": term,
        "period_amort_cents": amort,
        "ending_impl_nbv_cents": cap - amort,
        "je": je, "je_balanced": bal,
    }


# 6. fin-gl-commodity-broker-mtm-inv
def _gl_comm_mtm(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lots = d["lots"]
    if not _rows_shape_ok(lots, {"lot_id", "commodity", "quantity", "unit_cost_cents", "spot_price_cents", "unit_cost_to_sell_cents"}):
        return _inv(tid, "bad_shape")
    if type(lots) is not list or not (1 <= len(lots) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    tot_cost = tot_fvl = tot_mtm = 0
    for lt in lots:
        lid, com = _tok(lt["lot_id"]), _tok(lt["commodity"])
        qty = _int_in(lt["quantity"], 1, 10**8)
        uc = _int_in(lt["unit_cost_cents"], 0, 10**9)
        sp = _int_in(lt["spot_price_cents"], 0, 10**9)
        cts = _int_in(lt["unit_cost_to_sell_cents"], 0, 10**9)
        if lid is None or lid in seen or com is None or None in (qty, uc, sp, cts) or cts > sp:  # type: ignore[operator]
            return _inv(tid, "bad_value")
        assert qty is not None and uc is not None and sp is not None and cts is not None
        seen.add(lid)
        hc = qty * uc
        fvl = qty * (sp - cts)
        mtm = fvl - hc
        tot_cost += hc; tot_fvl += fvl; tot_mtm += mtm
        rows.append({"lot_id": lid, "historical_cost_cents": hc, "fvlcts_cents": fvl, "mtm_adj_cents": mtm})
    rows.sort(key=lambda x: x["lot_id"])
    je = {
        "dr_inventory_mtm_cents": max(0, tot_mtm),
        "dr_mtm_loss_pl_cents": max(0, -tot_mtm),
        "cr_inventory_mtm_cents": max(0, -tot_mtm),
        "cr_mtm_gain_pl_cents": max(0, tot_mtm),
    }
    return {
        "task_id": tid, "status": "valid",
        "lots": rows,
        "total_historical_cost_cents": tot_cost,
        "total_fvlcts_cents": tot_fvl,
        "net_mtm_adj_cents": tot_mtm,
        "je": je, "je_balanced": (je["dr_inventory_mtm_cents"] + je["dr_mtm_loss_pl_cents"]) == (je["cr_inventory_mtm_cents"] + je["cr_mtm_gain_pl_cents"]),
    }


# 7. fin-gl-debt-issuance-oid-amort
def _gl_debt_oid(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    par = _int_in(d["par_value_cents"], 1, 10**12)
    oid = _int_in(d["oid_discount_cents"], 0, 10**12)
    iss = _int_in(d["issuance_costs_cents"], 0, 10**12)
    sr = _int_in(d["stated_rate_bp"], 0, 5000)
    er = _int_in(d["effective_rate_bp"], 0, 5000)
    ppy = d["periods_per_year"]
    nper = _int_in(d["num_periods"], 1, 60)
    if None in (par, oid, iss, sr, er, nper) or type(ppy) is not int or ppy not in (1, 2, 4, 12):
        return _inv(tid, "bad_value")
    assert par is not None and oid is not None and iss is not None and sr is not None and er is not None and nper is not None
    if oid + iss >= par:
        return _inv(tid, "bad_value")
    init_carry = par - oid - iss
    cash_int = _round_even(Fraction(par * sr, 10000 * ppy))
    # Derive exact constant periodic effective yield r >= 0 such that PV(C, ..., C+par; r) == init_carry
    from decimal import Decimal, ROUND_HALF_EVEN, localcontext
    with localcontext() as ctx:
        ctx.prec = 120
        ctx.rounding = ROUND_HALF_EVEN
        d_par = Decimal(par)
        d_c = Decimal(cash_int)
        d_ic = Decimal(init_carry)
        def _pv(rate_d: Decimal, rem: int) -> Decimal:
            one_p = Decimal(1) + rate_d
            if rate_d == 0:
                return d_c * rem + d_par
            pow_n = one_p ** rem
            return d_c * (Decimal(1) - Decimal(1) / pow_n) / rate_d + d_par / pow_n
        if oid + iss == 0:
            r_per = Decimal(cash_int) / d_par
        else:
            lo_r = Decimal(0)
            hi_r = Decimal(1)
            while _pv(hi_r, nper) > d_ic:
                hi_r *= Decimal(2)
            for _ in range(300):
                mid = (lo_r + hi_r) / Decimal(2)
                if _pv(mid, nper) > d_ic:
                    lo_r = mid
                else:
                    hi_r = mid
            r_per = (lo_r + hi_r) / Decimal(2)
        # Exact integer half-bp boundary check for derived_effective_rate_bp (all n >= 1, all ppy)
        b_int = 20000 * ppy
        def _cmp_half_bp(m_bp: int) -> int:
            # Compare true periodic yield r vs (2*m_bp + 1) / b_int; returns +1 if r > mid, -1 if r < mid, 0 if exact tie
            a_int = b_int + 2 * m_bp + 1
            diff_ab = a_int - b_int
            an = a_int ** nper
            bn = b_int ** nper
            lhs = init_carry * an * diff_ab
            rhs = cash_int * b_int * (an - bn) + par * bn * diff_ab
            return 1 if rhs > lhs else (-1 if rhs < lhs else 0)
        m_est = max(0, int(r_per * Decimal(ppy) * Decimal(10000)))
        while m_est > 0 and _cmp_half_bp(m_est - 1) < 0:
            m_est -= 1
        while _cmp_half_bp(m_est) > 0:
            m_est += 1
        if m_est > 0 and _cmp_half_bp(m_est - 1) == 0:
            derived_ann_bp = (m_est - 1) if ((m_est - 1) & 1) == 0 else m_est
        elif _cmp_half_bp(m_est) == 0:
            derived_ann_bp = m_est if (m_est & 1) == 0 else (m_est + 1)
        else:
            derived_ann_bp = m_est
        carry = init_carry
        sched = []
        tot_ie = tot_ci = tot_am = 0
        all_je_ok = True
        for p in range(1, nper + 1):
            rem = nper - p
            end_c = par if rem == 0 else int(_pv(r_per, rem).to_integral_value())
            am = end_c - carry
            ie = cash_int + am
            p_je = {
                "dr_interest_expense_cents": ie,
                "cr_cash_interest_cents": cash_int,
                "cr_discount_amort_cents": am,
            }
            je_ok = p_je["dr_interest_expense_cents"] == (p_je["cr_cash_interest_cents"] + p_je["cr_discount_amort_cents"])
            all_je_ok = all_je_ok and je_ok
            carry = end_c
            tot_ie += ie; tot_ci += cash_int; tot_am += am
            sched.append({
                "period": p, "cash_interest_cents": cash_int,
                "interest_expense_cents": ie, "discount_amort_cents": am,
                "ending_carrying_cents": carry, "je": p_je, "je_balanced": je_ok,
            })
    rate_diff_bp = er - derived_ann_bp
    return {
        "task_id": tid, "status": "valid",
        "initial_carrying_cents": init_carry,
        "total_discount_and_issuance_cents": oid + iss,
        "derived_effective_rate_bp": derived_ann_bp,
        "supplied_rate_diff_bp": rate_diff_bp,
        "supplied_rate_consistent": abs(rate_diff_bp) <= 2,
        "schedule": sched,
        "total_cash_interest_cents": tot_ci,
        "total_interest_expense_cents": tot_ie,
        "total_discount_amort_cents": tot_am,
        "ending_carrying_cents": carry,
        "all_jes_balanced": all_je_ok,
        "reconciles_to_par": (carry == par) and (tot_am == oid + iss),
    }


# 8. fin-gl-dimension-tag-complete
def _gl_dim_tags(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rules, lines = d["chart_rules"], d["journal_lines"]
    if not _rows_shape_ok(rules, {"account_code", "required_dims"}) or not _rows_shape_ok(lines, {"line_id", "account_code", "amount_cents", "dept", "cost_center", "project"}):
        return _inv(tid, "bad_shape")
    if type(rules) is not list or not (1 <= len(rules) <= 64) or type(lines) is not list or not (1 <= len(lines) <= 64):
        return _inv(tid, "bad_value")
    rmap: dict[str, list[str]] = {}
    for r in rules:
        ac = _tok(r["account_code"])
        rdims = r["required_dims"]
        if ac is None or ac in rmap or type(rdims) is not list or len(rdims) > 3:
            return _inv(tid, "bad_value")
        ds: set[str] = set()
        for dm in rdims:
            if type(dm) is not str or dm not in DIM_NAMES or dm in ds:
                return _inv(tid, "bad_value")
            ds.add(dm)
        rmap[ac] = sorted(ds)
    seen: set[str] = set()
    viols = []
    comp = 0
    for ln in lines:
        lid, ac = _tok(ln["line_id"]), _tok(ln["account_code"])
        amt = _int_in(ln["amount_cents"], -10**12, 10**12)
        if lid is None or lid in seen or ac is None or amt is None:
            return _inv(tid, "bad_value")
        for dm in DIM_NAMES:
            dv = ln[dm]
            if dv is not None and type(dv) is not str:
                return _inv(tid, "bad_value")
        seen.add(lid)
        if ac not in rmap:
            viols.append({"line_id": lid, "account_code": ac, "reason": "unknown_account", "missing_dims": []})
            continue
        miss = [dm for dm in rmap[ac] if ln[dm] is None or not ln[dm].strip()]
        if miss:
            viols.append({"line_id": lid, "account_code": ac, "reason": "missing_dims", "missing_dims": miss})
        else:
            comp += 1
    viols.sort(key=lambda x: x["line_id"])
    return {
        "task_id": tid, "status": "valid",
        "total_lines": len(lines),
        "compliant_count": comp,
        "violation_count": len(viols),
        "violations": viols,
        "pass_all": len(viols) == 0,
    }


# 9. fin-gl-env-remediation-410-30
def _gl_asc410_30_env(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    outs = d["outflows"]
    if not _rows_shape_ok(outs, {"year_no", "cash_outflow_cents"}):
        return _inv(tid, "bad_shape")
    da = d["discount_allowed"]
    rf = _int_in(d["risk_free_rate_bp"], 0, 2000)
    pa = _int_in(d["prior_accrued_cents"], 0, 10**12)
    if type(da) is not bool or rf is None or pa is None or type(outs) is not list or not (1 <= len(outs) <= 30):
        return _inv(tid, "bad_value")
    seen: set[int] = set()
    undisc = 0
    pv_f = Fraction(0)
    rate_f = Fraction(10000 + rf, 10000)
    for o in outs:
        yn = _int_in(o["year_no"], 1, 30)
        cf = _int_in(o["cash_outflow_cents"], 0, 10**12)
        if yn is None or yn in seen or cf is None:
            return _inv(tid, "bad_value")
        seen.add(yn)
        undisc += cf
        if da and rf > 0:
            pv_f += Fraction(cf, 1) / (rate_f ** yn)
    liab = _round_even(pv_f) if (da and rf > 0) else undisc
    inc = liab - pa
    je = {
        "dr_remediation_expense_cents": max(0, inc),
        "dr_env_liability_release_cents": max(0, -inc),
        "cr_env_liability_cents": max(0, inc),
        "cr_remediation_credit_cents": max(0, -inc),
    }
    return {
        "task_id": tid, "status": "valid",
        "undiscounted_total_cents": undisc,
        "discounted": da and (rf > 0),
        "liability_cents": liab,
        "incremental_accrual_cents": inc,
        "je": je, "je_balanced": (je["dr_remediation_expense_cents"] + je["dr_env_liability_release_cents"]) == (je["cr_env_liability_cents"] + je["cr_remediation_credit_cents"]),
    }


# 10. fin-gl-equity-method-asc323
def _gl_asc323_eq(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ow = _int_in(d["ownership_bp"], 2000, 5000)
    bc = _int_in(d["beginning_carrying_cents"], 0, 10**12)
    ni = _int_in(d["investee_net_income_cents"], -10**12, 10**12)
    dv = _int_in(d["investee_dividends_cents"], 0, 10**12)
    bd = _int_in(d["basis_diff_amort_cents"], 0, 10**12)
    up = _int_in(d["interco_unrealized_profit_cents"], 0, 10**12)
    if None in (ow, bc, ni, dv, bd, up):
        return _inv(tid, "bad_value")
    assert ow is not None and bc is not None and ni is not None and dv is not None and bd is not None and up is not None
    sh_ni = _round_even(Fraction(ni * ow, 10000))
    sh_dv = _round_even(Fraction(dv * ow, 10000))
    net_eq = sh_ni - bd - up
    # Step 1: Apply equity earnings/losses against carrying amount (floor at 0 -> suspended loss only from losses!)
    after_earn = bc + net_eq
    if after_earn < 0:
        susp = -after_earn
        rec_eq = net_eq + susp
        pre_div_c = 0
    else:
        susp = 0
        rec_eq = net_eq
        pre_div_c = after_earn
    # Step 2: Apply dividends; excess distributions over carrying amount recognized as excess dividend income (ASC 323-10-35-22)
    div_red = min(sh_dv, pre_div_c)
    exc_div = sh_dv - div_red
    end_c = pre_div_c - div_red
    inv_delta = end_c - bc  # equals rec_eq - div_red
    je = {
        "dr_cash_dividends_cents": sh_dv,
        "dr_equity_inv_cents": max(0, inv_delta),
        "dr_equity_loss_cents": max(0, -rec_eq),
        "cr_equity_inv_cents": max(0, -inv_delta),
        "cr_equity_income_cents": max(0, rec_eq),
        "cr_excess_dividend_income_cents": exc_div,
    }
    bal = (je["dr_cash_dividends_cents"] + je["dr_equity_inv_cents"] + je["dr_equity_loss_cents"]) == (je["cr_equity_inv_cents"] + je["cr_equity_income_cents"] + je["cr_excess_dividend_income_cents"])
    return {
        "task_id": tid, "status": "valid",
        "share_of_income_cents": sh_ni,
        "share_of_dividends_cents": sh_dv,
        "unfloored_equity_earnings_cents": net_eq,
        "suspended_loss_cents": susp,
        "recognized_equity_earnings_cents": rec_eq,
        "excess_dividend_income_cents": exc_div,
        "ending_carrying_cents": end_c,
        "je": je, "je_balanced": bal,
    }


# 11. fin-gl-legal-loss-asc450-range
def _gl_asc450_legal(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cls = d["claims"]
    if not _rows_shape_ok(cls, {"claim_id", "likelihood", "min_loss_cents", "max_loss_cents", "best_estimate_cents"}):
        return _inv(tid, "bad_shape")
    if type(cls) is not list or not (1 <= len(cls) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    tot_acc = tot_add_exp = 0
    for c in cls:
        cid, lk = _tok(c["claim_id"]), c["likelihood"]
        mn = _int_in(c["min_loss_cents"], 0, 10**12)
        mx = _int_in(c["max_loss_cents"], 0, 10**12)
        be_raw = c["best_estimate_cents"]
        be = None if be_raw is None else _int_in(be_raw, 0, 10**12)
        if cid is None or cid in seen or type(lk) is not str or lk not in ("probable", "reasonably_possible", "remote") or mn is None or mx is None or mn > mx:
            return _inv(tid, "bad_value")
        if be_raw is not None and (be is None or not (mn <= be <= mx)):
            return _inv(tid, "bad_value")
        seen.add(cid)
        if lk == "probable":
            acc = be if be is not None else mn
            add_exp = mx - acc
            disc = True
        elif lk == "reasonably_possible":
            acc = 0
            add_exp = mx
            disc = True
        else:
            acc = 0
            add_exp = 0
            disc = False
        tot_acc += acc
        tot_add_exp += add_exp
        rows.append({"claim_id": cid, "accrued_cents": acc, "additional_exposure_cents": add_exp, "disclosure_review_required": disc})
    rows.sort(key=lambda x: x["claim_id"])
    je = {"dr_legal_loss_expense_cents": tot_acc, "cr_accrued_legal_liability_cents": tot_acc}
    return {
        "task_id": tid, "status": "valid",
        "claims": rows,
        "total_accrued_cents": tot_acc,
        "total_additional_exposure_cents": tot_add_exp,
        "je": je, "je_balanced": je["dr_legal_loss_expense_cents"] == je["cr_accrued_legal_liability_cents"],
    }


# 12. fin-gl-ma-earnout-asc805-fv
def _gl_asc805_earnout(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    scs = d["scenarios"]
    if not _rows_shape_ok(scs, {"scenario_id", "prob_bp", "payout_cents"}):
        return _inv(tid, "bad_shape")
    dr = _int_in(d["discount_rate_bp"], 0, 5000)
    yrs = _int_in(d["years_to_settlement"], 1, 10)
    pl = _int_in(d["prior_liability_cents"], 0, 10**12)
    if None in (dr, yrs, pl) or type(scs) is not list or not (1 <= len(scs) <= 32):
        return _inv(tid, "bad_value")
    assert dr is not None and yrs is not None and pl is not None
    seen: set[str] = set()
    p_sum = 0
    exp_num = 0
    for s in scs:
        sid = _tok(s["scenario_id"])
        pb = _int_in(s["prob_bp"], 0, 10000)
        py = _int_in(s["payout_cents"], 0, 10**12)
        if sid is None or sid in seen or pb is None or py is None:
            return _inv(tid, "bad_value")
        seen.add(sid)
        p_sum += pb
        exp_num += pb * py
    if p_sum != 10000:
        return _inv(tid, "bad_value")
    exp_f = Fraction(exp_num, 10000)
    exp_c = _round_even(exp_f)
    fv_c = _round_even(exp_f / (Fraction(10000 + dr, 10000) ** yrs))
    delta = fv_c - pl
    je = {
        "dr_earnout_fv_loss_cents": max(0, delta),
        "dr_earnout_liability_cents": max(0, -delta),
        "cr_earnout_liability_cents": max(0, delta),
        "cr_earnout_fv_gain_cents": max(0, -delta),
    }
    return {
        "task_id": tid, "status": "valid",
        "expected_undiscounted_payout_cents": exp_c,
        "fair_value_cents": fv_c,
        "remeasurement_delta_cents": delta,
        "je": je, "je_balanced": (je["dr_earnout_fv_loss_cents"] + je["dr_earnout_liability_cents"]) == (je["cr_earnout_liability_cents"] + je["cr_earnout_fv_gain_cents"]),
    }


# 13. fin-gl-nci-consolidation-roll
def _gl_nci_roll(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bp = _int_in(d["nci_ownership_bp"], 1, 4999)
    bn = _int_in(d["beginning_nci_cents"], -10**12, 10**12)
    ni = _int_in(d["sub_net_income_cents"], -10**12, 10**12)
    dv = _int_in(d["sub_dividends_cents"], 0, 10**12)
    sa = _int_in(d["fv_stepup_amort_cents"], 0, 10**12)
    if None in (bp, bn, ni, dv, sa):
        return _inv(tid, "bad_value")
    assert bp is not None and bn is not None and ni is not None and dv is not None and sa is not None
    adj_ni = ni - sa
    nci_ni = _round_even(Fraction(adj_ni * bp, 10000))
    par_ni = adj_ni - nci_ni
    nci_dv = _round_even(Fraction(dv * bp, 10000))
    end_nci = bn + nci_ni - nci_dv
    return {
        "task_id": tid, "status": "valid",
        "adjusted_sub_income_cents": adj_ni,
        "nci_net_income_share_cents": nci_ni,
        "parent_net_income_share_cents": par_ni,
        "nci_dividends_share_cents": nci_dv,
        "ending_nci_cents": end_nci,
        "income_tieout_ok": (nci_ni + par_ni) == adj_ni,
    }


# 14. fin-gl-pension-asc715-npbc-oci
def _gl_asc715_pension(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bpbo = _int_in(d["begin_pbo_cents"], 0, 10**12)
    bpa = _int_in(d["begin_plan_assets_cents"], 0, 10**12)
    sc = _int_in(d["service_cost_cents"], 0, 10**12)
    dr = _int_in(d["discount_rate_bp"], 0, 2000)
    er = _int_in(d["eroa_rate_bp"], 0, 2000)
    ar = _int_in(d["actual_return_cents"], -10**12, 10**12)
    apsc = _int_in(d["amort_psc_cents"], -10**11, 10**11)
    agl = _int_in(d["amort_gain_loss_cents"], -10**11, 10**11)
    ec = _int_in(d["employer_contrib_cents"], 0, 10**12)
    bp = _int_in(d["benefits_paid_cents"], 0, 10**12)
    al = _int_in(d["actuarial_loss_pbo_cents"], -10**12, 10**12)
    if None in (bpbo, bpa, sc, dr, er, ar, apsc, agl, ec, bp, al):
        return _inv(tid, "bad_value")
    assert bpbo is not None and bpa is not None and sc is not None and dr is not None and er is not None and ar is not None and apsc is not None and agl is not None and ec is not None and bp is not None and al is not None
    ic = _round_even(Fraction(bpbo * dr, 10000))
    exp_r = _round_even(Fraction(bpa * er, 10000))
    npbc = sc + ic - exp_r + apsc + agl
    asset_oci = exp_r - ar
    net_oci = al + asset_oci - apsc - agl
    epbo = bpbo + sc + ic + al - bp
    epa = bpa + ar + ec - bp
    if epbo < 0 or epa < 0:
        return _inv(tid, "bad_value")
    bf = bpa - bpbo
    ef = epa - epbo
    f_chg = ef - bf  # equals ec - npbc - net_oci
    je = {
        "dr_pension_expense_cents": max(0, npbc),
        "dr_oci_pension_loss_cents": max(0, net_oci),
        "dr_funded_status_cents": max(0, f_chg),
        "cr_pension_benefit_cents": max(0, -npbc),
        "cr_oci_pension_gain_cents": max(0, -net_oci),
        "cr_funded_status_cents": max(0, -f_chg),
        "cr_cash_contrib_cents": ec,
    }
    bal = (je["dr_pension_expense_cents"] + je["dr_oci_pension_loss_cents"] + je["dr_funded_status_cents"]) == (je["cr_pension_benefit_cents"] + je["cr_oci_pension_gain_cents"] + je["cr_funded_status_cents"] + je["cr_cash_contrib_cents"])
    return {
        "task_id": tid, "status": "valid",
        "interest_cost_cents": ic,
        "expected_return_cents": exp_r,
        "npbc_cents": npbc,
        "net_oci_change_cents": net_oci,
        "ending_pbo_cents": epbo,
        "ending_plan_assets_cents": epa,
        "begin_funded_status_cents": bf,
        "ending_funded_status_cents": ef,
        "funded_status_tieout_ok": f_chg == (ec - npbc - net_oci),
        "je": je, "je_balanced": bal,
    }


# 15. fin-gl-ppa-goodwill-opening-bs
def _gl_asc805_ppa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ct = _int_in(d["consideration_transferred_cents"], 1, 10**12)
    nci = _int_in(d["nci_fv_cents"], 0, 10**12)
    phe = _int_in(d["previously_held_equity_fv_cents"], 0, 10**12)
    ntb = _int_in(d["net_tangible_book_cents"], -10**12, 10**12)
    tfs = _int_in(d["tangible_fv_stepup_cents"], -10**12, 10**12)
    intg = _int_in(d["identifiable_intangibles_fv_cents"], 0, 10**12)
    tr = _int_in(d["tax_rate_bp"], 0, 5000)
    if None in (ct, nci, phe, ntb, tfs, intg, tr):
        return _inv(tid, "bad_value")
    assert ct is not None and nci is not None and phe is not None and ntb is not None and tfs is not None and intg is not None and tr is not None
    deal_val = ct + nci + phe
    raw_dt = _round_even(Fraction((tfs + intg) * tr, 10000))
    dtl = max(0, raw_dt)
    dta = max(0, -raw_dt)
    net_id = ntb + tfs + intg + dta - dtl
    exc = deal_val - net_id
    gw = max(0, exc)
    bpg = max(0, -exc)
    outcome = "goodwill" if gw > 0 else ("bargain_purchase" if bpg > 0 else "exact_par")
    return {
        "task_id": tid, "status": "valid",
        "total_deal_value_cents": deal_val,
        "deferred_tax_asset_cents": dta,
        "deferred_tax_liability_cents": dtl,
        "net_identifiable_assets_fv_cents": net_id,
        "goodwill_cents": gw,
        "bargain_purchase_gain_cents": bpg,
        "outcome": outcome,
        "opening_bs_tieout_ok": (net_id + gw - bpg) == deal_val,
    }


HANDLERS = {
    "fin-gl-asc840-to-842-day1-conv": _gl_asc842_day1,
    "fin-gl-bio-asset-ias41-fvlcts": _gl_ias41_bio,
    "fin-gl-branch-hq-current-tieout": _gl_branch_hq,
    "fin-gl-carbon-credit-cap-trade": _gl_carbon_cap,
    "fin-gl-cloud-impl-asu2018-15": _gl_asu2018_15,
    "fin-gl-commodity-broker-mtm-inv": _gl_comm_mtm,
    "fin-gl-debt-issuance-oid-amort": _gl_debt_oid,
    "fin-gl-dimension-tag-complete": _gl_dim_tags,
    "fin-gl-env-remediation-410-30": _gl_asc410_30_env,
    "fin-gl-equity-method-asc323": _gl_asc323_eq,
    "fin-gl-legal-loss-asc450-range": _gl_asc450_legal,
    "fin-gl-ma-earnout-asc805-fv": _gl_asc805_earnout,
    "fin-gl-nci-consolidation-roll": _gl_nci_roll,
    "fin-gl-pension-asc715-npbc-oci": _gl_asc715_pension,
    "fin-gl-ppa-goodwill-opening-bs": _gl_asc805_ppa,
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
    miss = _check_missing(handler, payload)
    res = miss if miss is not None else HANDLERS[handler](handler, payload)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for fin-gl-asc840-to-842-day1-conv")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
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
