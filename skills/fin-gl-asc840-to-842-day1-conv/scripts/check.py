#!/usr/bin/env python3
"""Independent clean-room verifier for fin-gl-asc840-to-842-day1-conv (15 technical GAAP/IFRS GL standards)."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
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

REQ_BY_TASK: dict[str, tuple[str, ...]] = {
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

DIMS = ("dept", "cost_center", "project")


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate key")
        d[k] = v
    return d


def _no_const(tok: str) -> Any:
    raise ValueError(tok)


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_const, parse_int=_parse_int)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _ib(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _tok(v: Any, mx: int = 48) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= mx) or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) > 126 for c in v):
        return None
    return v


def _dec_even(num: int, den: int) -> int:
    with localcontext() as ctx:
        ctx.prec = 500
        ctx.rounding = ROUND_HALF_EVEN
        return int((Decimal(num) / Decimal(den)).to_integral_value())


def _shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r.keys()) == keys for r in rows)


def _v_asc842(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ll, pp, idc, df, tia, acc = _ib(d["lease_liability_cents"], 1, 10**12), _ib(d["prepaid_rent_cents"], 0, 10**12), _ib(d["initial_direct_costs_cents"], 0, 10**12), _ib(d["deferred_rent_liability_cents"], 0, 10**12), _ib(d["unamortized_tia_cents"], 0, 10**12), _ib(d["accrued_rent_cents"], 0, 10**12)
    if None in (ll, pp, idc, df, tia, acc):
        return _bad(tid, "bad_value")
    assert ll is not None and pp is not None and idc is not None and df is not None and tia is not None and acc is not None
    rou = ll + pp + idc - df - tia - acc
    if rou < 0:
        return _bad(tid, "bad_value")
    je = {"dr_rou_asset_cents": rou, "dr_deferred_rent_cents": df, "dr_unamortized_tia_cents": tia, "dr_accrued_rent_cents": acc, "cr_lease_liability_cents": ll, "cr_prepaid_rent_cents": pp, "cr_unamortized_idc_cents": idc}
    return {"task_id": tid, "status": "valid", "rou_asset_cents": rou, "net_transition_adj_cents": rou - ll, "je": je, "je_balanced": (rou + df + tia + acc) == (ll + pp + idc)}


def _v_ias41(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    gs = d["groups"]
    if not _shape_ok(gs, {"group_id", "unit_count", "unit_market_price_cents", "unit_pos_cost_cents", "prior_carrying_cents"}):
        return _bad(tid, "bad_shape")
    if type(gs) is not list or not (1 <= len(gs) <= 64):
        return _bad(tid, "bad_value")
    seen, rows, tg, tp, tf, tpr, tc = set(), [], 0, 0, 0, 0, 0
    for g in gs:
        gi, cnt, mp, pc, pr = _tok(g["group_id"]), _ib(g["unit_count"], 1, 10**8), _ib(g["unit_market_price_cents"], 0, 10**9), _ib(g["unit_pos_cost_cents"], 0, 10**9), _ib(g["prior_carrying_cents"], 0, 10**12)
        if gi is None or gi in seen or None in (cnt, mp, pc, pr) or pc > mp:  # type: ignore[operator]
            return _bad(tid, "bad_value")
        assert cnt is not None and mp is not None and pc is not None and pr is not None
        seen.add(gi); gr = cnt * mp; po = cnt * pc; fv = gr - po; ch = fv - pr
        tg += gr; tp += po; tf += fv; tpr += pr; tc += ch
        rows.append({"group_id": gi, "gross_fv_cents": gr, "pos_costs_cents": po, "fvlcts_cents": fv, "fv_change_cents": ch})
    rows.sort(key=lambda r: r["group_id"])
    je = {"dr_bio_asset_cents": tc if tc > 0 else 0, "dr_fv_loss_pl_cents": -tc if tc < 0 else 0, "cr_bio_asset_cents": -tc if tc < 0 else 0, "cr_fv_gain_pl_cents": tc if tc > 0 else 0}
    return {"task_id": tid, "status": "valid", "groups": rows, "total_gross_fv_cents": tg, "total_pos_costs_cents": tp, "total_fvlcts_cents": tf, "total_prior_carrying_cents": tpr, "net_fv_change_cents": tc, "je": je, "je_balanced": (je["dr_bio_asset_cents"] + je["dr_fv_loss_pl_cents"]) == (je["cr_bio_asset_cents"] + je["cr_fv_gain_pl_cents"])}


def _v_branch_hq(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    itb, ith = d["in_transit_to_branch"], d["in_transit_to_hq"]
    if not _shape_ok(itb, {"item_id", "amount_cents"}) or not _shape_ok(ith, {"item_id", "amount_cents"}):
        return _bad(tid, "bad_shape")
    hq, br, ni = _ib(d["hq_investment_in_branch_cents"], -10**12, 10**12), _ib(d["branch_home_office_cents"], -10**12, 10**12), _ib(d["hq_unrecorded_branch_net_income_cents"], -10**12, 10**12)
    if None in (hq, br, ni) or type(itb) is not list or type(ith) is not list or len(itb) > 64 or len(ith) > 64:
        return _bad(tid, "bad_value")
    assert hq is not None and br is not None and ni is not None
    sb, tbs = set(), 0
    for it in itb:
        ii, am = _tok(it["item_id"]), _ib(it["amount_cents"], -10**11, 10**11)
        if ii is None or ii in sb or am is None:
            return _bad(tid, "bad_value")
        sb.add(ii); tbs += am
    sh, ths = set(), 0
    for it in ith:
        ii, am = _tok(it["item_id"]), _ib(it["amount_cents"], -10**11, 10**11)
        if ii is None or ii in sh or am is None:
            return _bad(tid, "bad_value")
        sh.add(ii); ths += am
    ahq, abr = hq + ths + ni, br + tbs
    return {"task_id": tid, "status": "valid", "in_transit_to_branch_cents": tbs, "in_transit_to_hq_cents": ths, "adjusted_hq_cents": ahq, "adjusted_branch_cents": abr, "unreconciled_diff_cents": ahq - abr, "reconciled": ahq == abr}


def _v_carbon(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lots = d["purchased_allowances"]
    if not _shape_ok(lots, {"lot_id", "mt", "unit_cost_cents"}):
        return _bad(tid, "bad_shape")
    gr, em, sp = _ib(d["granted_allowances_mt"], 0, 10**9), _ib(d["verified_emissions_mt"], 0, 10**9), _ib(d["spot_price_per_mt_cents"], 0, 10**9)
    if None in (gr, em, sp) or type(lots) is not list or len(lots) > 64:
        return _bad(tid, "bad_value")
    assert gr is not None and em is not None and sp is not None
    seen, prs, pmt, pco = set(), [], 0, 0
    for lt in lots:
        li, mt, uc = _tok(lt["lot_id"]), _ib(lt["mt"], 1, 10**8), _ib(lt["unit_cost_cents"], 0, 10**9)
        if li is None or li in seen or mt is None or uc is None:
            return _bad(tid, "bad_value")
        seen.add(li); pmt += mt; pco += mt * uc; prs.append((mt, uc))
    ta = gr + pmt
    sh = max(0, em - ta); su = max(0, ta - em)
    np_ = max(0, min(em, ta) - gr)
    rem, cc = np_, 0
    for mt, uc in prs:
        tk = min(rem, mt); cc += tk * uc; rem -= tk
    sl = sh * sp; te = cc + sl
    je = {"dr_compliance_expense_cents": te, "cr_allowance_asset_cents": cc, "cr_emissions_liability_cents": sl}
    return {"task_id": tid, "status": "valid", "total_allowances_mt": ta, "purchased_mt_consumed": np_, "shortfall_mt": sh, "surplus_mt": su, "purchased_consumed_cents": cc, "ending_allowance_asset_cents": pco - cc, "shortfall_liability_cents": sl, "total_compliance_expense_cents": te, "je": je, "je_balanced": je["dr_compliance_expense_cents"] == (je["cr_allowance_asset_cents"] + je["cr_emissions_liability_cents"])}


def _v_cloud(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    its = d["items"]
    if not _shape_ok(its, {"item_id", "stage", "amount_cents"}):
        return _bad(tid, "bad_shape")
    bm, rm, rc, pm = _ib(d["hosting_base_term_months"], 1, 600), _ib(d["renewal_months"], 0, 600), d["renewal_reasonably_certain"], _ib(d["period_months"], 0, 12)
    if None in (bm, rm, pm) or type(rc) is not bool or type(its) is not list or not (1 <= len(its) <= 64):
        return _bad(tid, "bad_value")
    assert bm is not None and rm is not None and pm is not None
    sts = ("preliminary", "app_dev_config", "training", "data_migration", "post_impl_maint")
    seen, cap, exp = set(), 0, 0
    for it in its:
        ii, st, am = _tok(it["item_id"]), it["stage"], _ib(it["amount_cents"], 0, 10**12)
        if ii is None or ii in seen or type(st) is not str or st not in sts or am is None:
            return _bad(tid, "bad_value")
        seen.add(ii)
        if st == "app_dev_config":
            cap += am
        else:
            exp += am
    tm = bm + (rm if rc else 0)
    am = min(cap, _dec_even(cap * pm, tm))
    je = {"dr_cloud_impl_asset_cents": cap, "dr_impl_expense_cents": exp, "dr_hosting_amort_expense_cents": am, "cr_cash_payables_cents": cap + exp, "cr_accum_amort_cloud_cents": am}
    return {"task_id": tid, "status": "valid", "capitalized_impl_cents": cap, "expensed_impl_cents": exp, "amort_term_months": tm, "period_amort_cents": am, "ending_impl_nbv_cents": cap - am, "je": je, "je_balanced": (cap + exp + am) == (je["cr_cash_payables_cents"] + je["cr_accum_amort_cloud_cents"])}


def _v_comm_mtm(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lots = d["lots"]
    if not _shape_ok(lots, {"lot_id", "commodity", "quantity", "unit_cost_cents", "spot_price_cents", "unit_cost_to_sell_cents"}):
        return _bad(tid, "bad_shape")
    if type(lots) is not list or not (1 <= len(lots) <= 64):
        return _bad(tid, "bad_value")
    seen, rows, th, tf, tm = set(), [], 0, 0, 0
    for lt in lots:
        li, co, q, uc, sp, cts = _tok(lt["lot_id"]), _tok(lt["commodity"]), _ib(lt["quantity"], 1, 10**8), _ib(lt["unit_cost_cents"], 0, 10**9), _ib(lt["spot_price_cents"], 0, 10**9), _ib(lt["unit_cost_to_sell_cents"], 0, 10**9)
        if li is None or li in seen or co is None or None in (q, uc, sp, cts) or cts > sp:  # type: ignore[operator]
            return _bad(tid, "bad_value")
        assert q is not None and uc is not None and sp is not None and cts is not None
        seen.add(li); hc = q * uc; fv = q * (sp - cts); m = fv - hc
        th += hc; tf += fv; tm += m
        rows.append({"lot_id": li, "historical_cost_cents": hc, "fvlcts_cents": fv, "mtm_adj_cents": m})
    rows.sort(key=lambda r: r["lot_id"])
    je = {"dr_inventory_mtm_cents": tm if tm > 0 else 0, "dr_mtm_loss_pl_cents": -tm if tm < 0 else 0, "cr_inventory_mtm_cents": -tm if tm < 0 else 0, "cr_mtm_gain_pl_cents": tm if tm > 0 else 0}
    return {"task_id": tid, "status": "valid", "lots": rows, "total_historical_cost_cents": th, "total_fvlcts_cents": tf, "net_mtm_adj_cents": tm, "je": je, "je_balanced": (je["dr_inventory_mtm_cents"] + je["dr_mtm_loss_pl_cents"]) == (je["cr_inventory_mtm_cents"] + je["cr_mtm_gain_pl_cents"])}


def _v_debt_oid(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    par, oid, iss, sr, er, ppy, np_ = _ib(d["par_value_cents"], 1, 10**12), _ib(d["oid_discount_cents"], 0, 10**12), _ib(d["issuance_costs_cents"], 0, 10**12), _ib(d["stated_rate_bp"], 0, 5000), _ib(d["effective_rate_bp"], 0, 5000), d["periods_per_year"], _ib(d["num_periods"], 1, 60)
    if None in (par, oid, iss, sr, er, np_) or type(ppy) is not int or ppy not in (1, 2, 4, 12) or (oid + iss >= par):  # type: ignore[operator]
        return _bad(tid, "bad_value")
    assert par is not None and oid is not None and iss is not None and sr is not None and er is not None and np_ is not None
    ic = par - oid - iss
    ci = _dec_even(par * sr, 10000 * ppy)
    # Independent Newton-Raphson + bracketed solver in prec=200 Decimal for periodic IRR r
    with localcontext() as ctx:
        ctx.prec = 200
        ctx.rounding = ROUND_HALF_EVEN
        dp, dc, dic = Decimal(par), Decimal(ci), Decimal(ic)
        def _pv_and_d(r: Decimal, rem: int) -> tuple[Decimal, Decimal]:
            if r == 0:
                pv = dc * rem + dp
                dpv = -(dc * Decimal(rem * (rem + 1) // 2) + dp * Decimal(rem))
                return pv, dpv
            # Direct summation for complete independence from closed-form annuity!
            pv = Decimal(0)
            dpv = Decimal(0)
            disc = Decimal(1)
            inv1 = Decimal(1) / (Decimal(1) + r)
            for k in range(1, rem + 1):
                disc *= inv1
                cf = dc + (dp if k == rem else Decimal(0))
                pv += cf * disc
                dpv -= Decimal(k) * cf * disc * inv1
            return pv, dpv
        if oid + iss == 0:
            r = dc / dp
        else:
            lo, hi = Decimal(0), Decimal(1)
            while _pv_and_d(hi, np_)[0] > dic:
                hi *= Decimal(2)
            r = (lo + hi) / Decimal(2)
            for _ in range(120):
                val, dval = _pv_and_d(r, np_)
                diff = val - dic
                if abs(diff) < Decimal("1e-80"):
                    break
                if diff > 0:
                    lo = r
                else:
                    hi = r
                nxt = r - diff / dval if dval != 0 else (lo + hi) / Decimal(2)
                r = nxt if (lo < nxt < hi) else (lo + hi) / Decimal(2)
        # Exact integer half-bp boundary check for derived_effective_rate_bp
        bb = 20000 * ppy
        def _cmp_hb(k: int) -> int:
            aa = bb + 2 * k + 1
            an, bn = pow(aa, np_), pow(bb, np_)
            lhs = ic * an * (aa - bb)
            rhs = ci * bb * (an - bn) + par * bn * (aa - bb)
            return 1 if rhs > lhs else (-1 if rhs < lhs else 0)
        ke = max(0, int(r * Decimal(ppy) * Decimal(10000)))
        while ke > 0 and _cmp_hb(ke - 1) < 0:
            ke -= 1
        while _cmp_hb(ke) > 0:
            ke += 1
        if ke > 0 and _cmp_hb(ke - 1) == 0:
            drv_bp = (ke - 1) if ((ke - 1) % 2 == 0) else ke
        elif _cmp_hb(ke) == 0:
            drv_bp = ke if (ke % 2 == 0) else (ke + 1)
        else:
            drv_bp = ke
        car, sch, tie, tci, tam, ok_je = ic, [], 0, 0, 0, True
        for p in range(1, np_ + 1):
            rem = np_ - p
            ec = par if rem == 0 else int(_pv_and_d(r, rem)[0].to_integral_value())
            am = ec - car; ie = ci + am
            pje = {"dr_interest_expense_cents": ie, "cr_cash_interest_cents": ci, "cr_discount_amort_cents": am}
            jb = pje["dr_interest_expense_cents"] == (pje["cr_cash_interest_cents"] + pje["cr_discount_amort_cents"])
            ok_je = ok_je and jb
            car = ec; tie += ie; tci += ci; tam += am
            sch.append({"period": p, "cash_interest_cents": ci, "interest_expense_cents": ie, "discount_amort_cents": am, "ending_carrying_cents": car, "je": pje, "je_balanced": jb})
    rdiff = er - drv_bp
    return {"task_id": tid, "status": "valid", "initial_carrying_cents": ic, "total_discount_and_issuance_cents": oid + iss, "derived_effective_rate_bp": drv_bp, "supplied_rate_diff_bp": rdiff, "supplied_rate_consistent": abs(rdiff) <= 2, "schedule": sch, "total_cash_interest_cents": tci, "total_interest_expense_cents": tie, "total_discount_amort_cents": tam, "ending_carrying_cents": car, "all_jes_balanced": ok_je, "reconciles_to_par": car == par and tam == oid + iss}


def _v_dim_tags(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rs, lns = d["chart_rules"], d["journal_lines"]
    if not _shape_ok(rs, {"account_code", "required_dims"}) or not _shape_ok(lns, {"line_id", "account_code", "amount_cents", "dept", "cost_center", "project"}):
        return _bad(tid, "bad_shape")
    if type(rs) is not list or not (1 <= len(rs) <= 64) or type(lns) is not list or not (1 <= len(lns) <= 64):
        return _bad(tid, "bad_value")
    rm: dict[str, list[str]] = {}
    for r in rs:
        ac, rd = _tok(r["account_code"]), r["required_dims"]
        if ac is None or ac in rm or type(rd) is not list or len(rd) > 3:
            return _bad(tid, "bad_value")
        ds = set()
        for dm in rd:
            if type(dm) is not str or dm not in DIMS or dm in ds:
                return _bad(tid, "bad_value")
            ds.add(dm)
        rm[ac] = sorted(ds)
    seen, vs, ok = set(), [], 0
    for ln in lns:
        li, ac, am = _tok(ln["line_id"]), _tok(ln["account_code"]), _ib(ln["amount_cents"], -10**12, 10**12)
        if li is None or li in seen or ac is None or am is None:
            return _bad(tid, "bad_value")
        if any(ln[dm] is not None and type(ln[dm]) is not str for dm in DIMS):
            return _bad(tid, "bad_value")
        seen.add(li)
        if ac not in rm:
            vs.append({"line_id": li, "account_code": ac, "reason": "unknown_account", "missing_dims": []})
        else:
            ms = [dm for dm in rm[ac] if ln[dm] is None or not ln[dm].strip()]
            if ms:
                vs.append({"line_id": li, "account_code": ac, "reason": "missing_dims", "missing_dims": ms})
            else:
                ok += 1
    vs.sort(key=lambda r: r["line_id"])
    return {"task_id": tid, "status": "valid", "total_lines": len(lns), "compliant_count": ok, "violation_count": len(vs), "violations": vs, "pass_all": not vs}


def _v_env(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    outs = d["outflows"]
    if not _shape_ok(outs, {"year_no", "cash_outflow_cents"}):
        return _bad(tid, "bad_shape")
    da, rf, pa = d["discount_allowed"], _ib(d["risk_free_rate_bp"], 0, 2000), _ib(d["prior_accrued_cents"], 0, 10**12)
    if type(da) is not bool or rf is None or pa is None or type(outs) is not list or not (1 <= len(outs) <= 30):
        return _bad(tid, "bad_value")
    seen, und, pairs = set(), 0, []
    for o in outs:
        yn, cf = _ib(o["year_no"], 1, 30), _ib(o["cash_outflow_cents"], 0, 10**12)
        if yn is None or yn in seen or cf is None:
            return _bad(tid, "bad_value")
        seen.add(yn); und += cf; pairs.append((yn, cf))
    if da and rf > 0:
        max_y = max(y for y, _ in pairs)
        base_r = 10000 + rf
        den = base_r ** max_y
        num = sum(cf * (10000 ** y) * (base_r ** (max_y - y)) for y, cf in pairs)
        lb = _dec_even(num, den)
    else:
        lb = und
    inc = lb - pa
    je = {"dr_remediation_expense_cents": inc if inc > 0 else 0, "dr_env_liability_release_cents": -inc if inc < 0 else 0, "cr_env_liability_cents": inc if inc > 0 else 0, "cr_remediation_credit_cents": -inc if inc < 0 else 0}
    return {"task_id": tid, "status": "valid", "undiscounted_total_cents": und, "discounted": da and rf > 0, "liability_cents": lb, "incremental_accrual_cents": inc, "je": je, "je_balanced": (je["dr_remediation_expense_cents"] + je["dr_env_liability_release_cents"]) == (je["cr_env_liability_cents"] + je["cr_remediation_credit_cents"])}


def _v_asc323(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ow, bc, ni, dv, bd, up = _ib(d["ownership_bp"], 2000, 5000), _ib(d["beginning_carrying_cents"], 0, 10**12), _ib(d["investee_net_income_cents"], -10**12, 10**12), _ib(d["investee_dividends_cents"], 0, 10**12), _ib(d["basis_diff_amort_cents"], 0, 10**12), _ib(d["interco_unrealized_profit_cents"], 0, 10**12)
    if None in (ow, bc, ni, dv, bd, up):
        return _bad(tid, "bad_value")
    assert ow is not None and bc is not None and ni is not None and dv is not None and bd is not None and up is not None
    sni = _dec_even(ni * ow, 10000)
    sdv = _dec_even(dv * ow, 10000)
    neq = sni - bd - up
    ae = bc + neq
    susp = -ae if ae < 0 else 0
    req = neq + susp
    pdc = 0 if ae < 0 else ae
    dred = min(sdv, pdc)
    ediv = sdv - dred
    ec = pdc - dred
    dl = ec - bc
    je = {"dr_cash_dividends_cents": sdv, "dr_equity_inv_cents": dl if dl > 0 else 0, "dr_equity_loss_cents": -req if req < 0 else 0, "cr_equity_inv_cents": -dl if dl < 0 else 0, "cr_equity_income_cents": req if req > 0 else 0, "cr_excess_dividend_income_cents": ediv}
    return {"task_id": tid, "status": "valid", "share_of_income_cents": sni, "share_of_dividends_cents": sdv, "unfloored_equity_earnings_cents": neq, "suspended_loss_cents": susp, "recognized_equity_earnings_cents": req, "excess_dividend_income_cents": ediv, "ending_carrying_cents": ec, "je": je, "je_balanced": (je["dr_cash_dividends_cents"] + je["dr_equity_inv_cents"] + je["dr_equity_loss_cents"]) == (je["cr_equity_inv_cents"] + je["cr_equity_income_cents"] + je["cr_excess_dividend_income_cents"])}


def _v_asc450(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cs = d["claims"]
    if not _shape_ok(cs, {"claim_id", "likelihood", "min_loss_cents", "max_loss_cents", "best_estimate_cents"}):
        return _bad(tid, "bad_shape")
    if type(cs) is not list or not (1 <= len(cs) <= 64):
        return _bad(tid, "bad_value")
    seen, rows, ta, tae = set(), [], 0, 0
    for c in cs:
        ci, lk, mn, mx, ber = _tok(c["claim_id"]), c["likelihood"], _ib(c["min_loss_cents"], 0, 10**12), _ib(c["max_loss_cents"], 0, 10**12), c["best_estimate_cents"]
        be = None if ber is None else _ib(ber, 0, 10**12)
        if ci is None or ci in seen or type(lk) is not str or lk not in ("probable", "reasonably_possible", "remote") or mn is None or mx is None or mn > mx:
            return _bad(tid, "bad_value")
        if ber is not None and (be is None or not (mn <= be <= mx)):
            return _bad(tid, "bad_value")
        seen.add(ci)
        if lk == "probable":
            ac = be if be is not None else mn; ae = mx - ac; ds = True
        elif lk == "reasonably_possible":
            ac = 0; ae = mx; ds = True
        else:
            ac = 0; ae = 0; ds = False
        ta += ac; tae += ae
        rows.append({"claim_id": ci, "accrued_cents": ac, "additional_exposure_cents": ae, "disclosure_review_required": ds})
    rows.sort(key=lambda r: r["claim_id"])
    je = {"dr_legal_loss_expense_cents": ta, "cr_accrued_legal_liability_cents": ta}
    return {"task_id": tid, "status": "valid", "claims": rows, "total_accrued_cents": ta, "total_additional_exposure_cents": tae, "je": je, "je_balanced": je["dr_legal_loss_expense_cents"] == je["cr_accrued_legal_liability_cents"]}


def _v_earnout(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    scs = d["scenarios"]
    if not _shape_ok(scs, {"scenario_id", "prob_bp", "payout_cents"}):
        return _bad(tid, "bad_shape")
    dr, yrs, pl = _ib(d["discount_rate_bp"], 0, 5000), _ib(d["years_to_settlement"], 1, 10), _ib(d["prior_liability_cents"], 0, 10**12)
    if None in (dr, yrs, pl) or type(scs) is not list or not (1 <= len(scs) <= 32):
        return _bad(tid, "bad_value")
    assert dr is not None and yrs is not None and pl is not None
    seen, ps, en = set(), 0, 0
    for s in scs:
        si, pb, py = _tok(s["scenario_id"]), _ib(s["prob_bp"], 0, 10000), _ib(s["payout_cents"], 0, 10**12)
        if si is None or si in seen or pb is None or py is None:
            return _bad(tid, "bad_value")
        seen.add(si); ps += pb; en += pb * py
    if ps != 10000:
        return _bad(tid, "bad_value")
    ec = _dec_even(en, 10000)
    fvc = _dec_even(en * (10000 ** (yrs - 1)), (10000 + dr) ** yrs)
    dl = fvc - pl
    je = {"dr_earnout_fv_loss_cents": dl if dl > 0 else 0, "dr_earnout_liability_cents": -dl if dl < 0 else 0, "cr_earnout_liability_cents": dl if dl > 0 else 0, "cr_earnout_fv_gain_cents": -dl if dl < 0 else 0}
    return {"task_id": tid, "status": "valid", "expected_undiscounted_payout_cents": ec, "fair_value_cents": fvc, "remeasurement_delta_cents": dl, "je": je, "je_balanced": (je["dr_earnout_fv_loss_cents"] + je["dr_earnout_liability_cents"]) == (je["cr_earnout_liability_cents"] + je["cr_earnout_fv_gain_cents"])}


def _v_nci(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bp, bn, ni, dv, sa = _ib(d["nci_ownership_bp"], 1, 4999), _ib(d["beginning_nci_cents"], -10**12, 10**12), _ib(d["sub_net_income_cents"], -10**12, 10**12), _ib(d["sub_dividends_cents"], 0, 10**12), _ib(d["fv_stepup_amort_cents"], 0, 10**12)
    if None in (bp, bn, ni, dv, sa):
        return _bad(tid, "bad_value")
    assert bp is not None and bn is not None and ni is not None and dv is not None and sa is not None
    ani = ni - sa
    nni = _dec_even(ani * bp, 10000)
    pni = ani - nni
    ndv = _dec_even(dv * bp, 10000)
    return {"task_id": tid, "status": "valid", "adjusted_sub_income_cents": ani, "nci_net_income_share_cents": nni, "parent_net_income_share_cents": pni, "nci_dividends_share_cents": ndv, "ending_nci_cents": bn + nni - ndv, "income_tieout_ok": (nni + pni) == ani}


def _v_pension(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bpbo, bpa, sc, dr, er, ar, apsc, agl, ec, bp, al = _ib(d["begin_pbo_cents"], 0, 10**12), _ib(d["begin_plan_assets_cents"], 0, 10**12), _ib(d["service_cost_cents"], 0, 10**12), _ib(d["discount_rate_bp"], 0, 2000), _ib(d["eroa_rate_bp"], 0, 2000), _ib(d["actual_return_cents"], -10**12, 10**12), _ib(d["amort_psc_cents"], -10**11, 10**11), _ib(d["amort_gain_loss_cents"], -10**11, 10**11), _ib(d["employer_contrib_cents"], 0, 10**12), _ib(d["benefits_paid_cents"], 0, 10**12), _ib(d["actuarial_loss_pbo_cents"], -10**12, 10**12)
    if None in (bpbo, bpa, sc, dr, er, ar, apsc, agl, ec, bp, al):
        return _bad(tid, "bad_value")
    assert bpbo is not None and bpa is not None and sc is not None and dr is not None and er is not None and ar is not None and apsc is not None and agl is not None and ec is not None and bp is not None and al is not None
    ic = _dec_even(bpbo * dr, 10000)
    exr = _dec_even(bpa * er, 10000)
    npbc = sc + ic - exr + apsc + agl
    noci = al + (exr - ar) - apsc - agl
    epbo = bpbo + sc + ic + al - bp
    epa = bpa + ar + ec - bp
    if epbo < 0 or epa < 0:
        return _bad(tid, "bad_value")
    bf, ef = bpa - bpbo, epa - epbo
    fc = ef - bf
    je = {"dr_pension_expense_cents": npbc if npbc > 0 else 0, "dr_oci_pension_loss_cents": noci if noci > 0 else 0, "dr_funded_status_cents": fc if fc > 0 else 0, "cr_pension_benefit_cents": -npbc if npbc < 0 else 0, "cr_oci_pension_gain_cents": -noci if noci < 0 else 0, "cr_funded_status_cents": -fc if fc < 0 else 0, "cr_cash_contrib_cents": ec}
    return {"task_id": tid, "status": "valid", "interest_cost_cents": ic, "expected_return_cents": exr, "npbc_cents": npbc, "net_oci_change_cents": noci, "ending_pbo_cents": epbo, "ending_plan_assets_cents": epa, "begin_funded_status_cents": bf, "ending_funded_status_cents": ef, "funded_status_tieout_ok": fc == (ec - npbc - noci), "je": je, "je_balanced": (je["dr_pension_expense_cents"] + je["dr_oci_pension_loss_cents"] + je["dr_funded_status_cents"]) == (je["cr_pension_benefit_cents"] + je["cr_oci_pension_gain_cents"] + je["cr_funded_status_cents"] + je["cr_cash_contrib_cents"])}


def _v_ppa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ct, nci, phe, ntb, tfs, intg, tr = _ib(d["consideration_transferred_cents"], 1, 10**12), _ib(d["nci_fv_cents"], 0, 10**12), _ib(d["previously_held_equity_fv_cents"], 0, 10**12), _ib(d["net_tangible_book_cents"], -10**12, 10**12), _ib(d["tangible_fv_stepup_cents"], -10**12, 10**12), _ib(d["identifiable_intangibles_fv_cents"], 0, 10**12), _ib(d["tax_rate_bp"], 0, 5000)
    if None in (ct, nci, phe, ntb, tfs, intg, tr):
        return _bad(tid, "bad_value")
    assert ct is not None and nci is not None and phe is not None and ntb is not None and tfs is not None and intg is not None and tr is not None
    dv = ct + nci + phe
    rdt = _dec_even((tfs + intg) * tr, 10000)
    dtl, dta = (rdt if rdt > 0 else 0), (-rdt if rdt < 0 else 0)
    nid = ntb + tfs + intg + dta - dtl
    ex = dv - nid
    gw, bpg = (ex if ex > 0 else 0), (-ex if ex < 0 else 0)
    oc = "goodwill" if gw > 0 else ("bargain_purchase" if bpg > 0 else "exact_par")
    return {"task_id": tid, "status": "valid", "total_deal_value_cents": dv, "deferred_tax_asset_cents": dta, "deferred_tax_liability_cents": dtl, "net_identifiable_assets_fv_cents": nid, "goodwill_cents": gw, "bargain_purchase_gain_cents": bpg, "outcome": oc, "opening_bs_tieout_ok": (nid + gw - bpg) == dv}


VERIFIERS = {
    "fin-gl-asc840-to-842-day1-conv": _v_asc842,
    "fin-gl-bio-asset-ias41-fvlcts": _v_ias41,
    "fin-gl-branch-hq-current-tieout": _v_branch_hq,
    "fin-gl-carbon-credit-cap-trade": _v_carbon,
    "fin-gl-cloud-impl-asu2018-15": _v_cloud,
    "fin-gl-commodity-broker-mtm-inv": _v_comm_mtm,
    "fin-gl-debt-issuance-oid-amort": _v_debt_oid,
    "fin-gl-dimension-tag-complete": _v_dim_tags,
    "fin-gl-env-remediation-410-30": _v_env,
    "fin-gl-equity-method-asc323": _v_asc323,
    "fin-gl-legal-loss-asc450-range": _v_asc450,
    "fin-gl-ma-earnout-asc805-fv": _v_earnout,
    "fin-gl-nci-consolidation-roll": _v_nci,
    "fin-gl-pension-asc715-npbc-oci": _v_pension,
    "fin-gl-ppa-goodwill-opening-bs": _v_ppa,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input)
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    key = next(iter(doc))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        return None, None
    payload = doc[key]
    req = REQ_BY_TASK[tid]
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(set(req)):
        return tid, _bad(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return tid, VERIFIERS[tid](tid, payload)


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
        return ["FIX: task_id is missing or not in the 15 supported standards."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match the input route tag; check the routing table."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification; copy the entire input verbatim."]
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
    ap = argparse.ArgumentParser(description="Verify fin-gl-asc840-to-842-day1-conv output")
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
