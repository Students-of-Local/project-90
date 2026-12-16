#!/usr/bin/env python3
"""Deterministic renderer for gov-ins-excess-tower-waterfall (15 insurance actuarial & claims standards)."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "ins_ale_claim": "gov-ins-ale-loss-of-use-receipts",
    "ins_bf_ibnr": "gov-ins-bf-ibnr-reserve-blend",
    "ins_blanket_margin": "gov-ins-blanket-margin-clause",
    "ins_debris_tree": "gov-ins-debris-tree-removal-cap",
    "ins_excess_tower": "gov-ins-excess-tower-waterfall",
    "ins_ilf_relativity": "gov-ins-ilf-deductible-relativity",
    "ins_lcm_schedule": "gov-ins-lcm-schedule-mod-check",
    "ins_ord_law_abc": "gov-ins-ordinance-law-abc-split",
    "ins_other_ins_split": "gov-ins-other-ins-prorata-split",
    "ins_rate_indication": "gov-ins-indicated-rate-change",
    "ins_rcv_acv": "gov-ins-rcv-acv-holdback-math",
    "ins_rental_cap": "gov-ins-rental-reimburse-cap",
    "ins_retro_rating": "gov-ins-retro-rating-minmax-calc",
    "ins_towing_cap": "gov-ins-towing-roadside-sublimit",
    "ins_wind_ded": "gov-ins-wind-pct-deductible",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "gov-ins-ale-loss-of-use-receipts": (
        "hotel_cents", "meals_cents", "pet_boarding_cents", "other_ale_cents",
        "baseline_living_cents", "cov_d_limit_cents",
    ),
    "gov-ins-bf-ibnr-reserve-blend": ("accident_years",),
    "gov-ins-blanket-margin-clause": (
        "locations", "blanket_limit_cents", "margin_clause_bp",
        "loss_loc_id", "gross_loss_cents", "deductible_cents",
    ),
    "gov-ins-debris-tree-removal-cap": (
        "cov_a_limit_cents", "base_dwelling_loss_cents", "debris_invoice_cents", "trees",
    ),
    "gov-ins-excess-tower-waterfall": (
        "indemnity_loss_cents", "alae_defense_cents", "alae_mode", "layers",
    ),
    "gov-ins-ilf-deductible-relativity": (
        "basic_limits_premium_cents", "ilf_table", "deductible_table",
        "selected_attachment_cents", "selected_limit_cents", "selected_deductible_cents",
    ),
    "gov-ins-indicated-rate-change": (
        "current_loss_ratio_bp", "loss_trend_factor_bp", "premium_trend_factor_bp",
        "lae_load_bp", "fixed_expense_bp", "variable_expense_bp", "profit_contingency_bp",
    ),
    "gov-ins-lcm-schedule-mod-check": (
        "iso_loss_cost_cents", "lcm_bp", "emr_bp", "schedule_mod_bp",
    ),
    "gov-ins-ordinance-law-abc-split": (
        "cov_a_undamaged_bid_cents", "cov_b_demolition_bid_cents", "cov_c_increased_cost_bid_cents",
        "cov_a_limit_cents", "cov_b_limit_cents", "cov_c_limit_cents",
    ),
    "gov-ins-other-ins-prorata-split": ("covered_loss_cents", "method", "policies"),
    "gov-ins-rcv-acv-holdback-math": ("deductible_cents", "items"),
    "gov-ins-rental-reimburse-cap": (
        "covered_repair_days", "daily_base_rate_cents", "noncovered_addons_cents",
        "policy_daily_cap_cents", "policy_max_limit_cents",
    ),
    "gov-ins-retro-rating-minmax-calc": (
        "standard_premium_cents", "basic_premium_factor_bp", "lcf_bp", "tax_multiplier_bp",
        "min_retro_factor_bp", "max_retro_factor_bp", "losses_cents",
    ),
    "gov-ins-towing-roadside-sublimit": (
        "covered_disablement", "hookup_cents", "miles_towed", "rate_per_mile_cents",
        "winching_labor_cents", "storage_days", "storage_rate_per_day_cents",
        "storage_covered", "policy_mileage_cap", "policy_sublimit_cents",
    ),
    "gov-ins-wind-pct-deductible": (
        "building_limit_cents", "wind_deductible_bp", "min_flat_deductible_cents", "gross_wind_loss_cents",
    ),
}

OPT_FIELDS: dict[str, frozenset[str]] = {
    "gov-ins-debris-tree-removal-cap": frozenset({"per_tree_cap_cents", "aggregate_tree_cap_cents", "extra_debris_bp"}),
    "gov-ins-excess-tower-waterfall": frozenset({"sir_or_deductible_cents"}),
    "gov-ins-lcm-schedule-mod-check": frozenset({"max_schedule_cap_bp"}),
    "gov-ins-ordinance-law-abc-split": frozenset({"combined_bc_limit_cents"}),
    "gov-ins-retro-rating-minmax-calc": frozenset({"per_occurrence_loss_limit_cents"}),
}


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


def _alloc_lr(total: int, weights: list[tuple[str, int]]) -> dict[str, int]:
    wsum = sum(w for _, w in weights)
    if total == 0 or wsum == 0:
        return {k: 0 for k, _ in weights}
    floors: dict[str, int] = {}
    rems: list[tuple[Fraction, str]] = []
    used = 0
    for k, w in weights:
        ex = Fraction(total * w, wsum)
        fl = ex.numerator // ex.denominator
        floors[k] = fl
        used += fl
        rems.append((ex - fl, k))
    rems.sort(key=lambda x: (-x[0], x[1]))
    for i in range(total - used):
        floors[rems[i][1]] += 1
    return floors


def _rows_shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r.keys()) == keys for r in rows)


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = set(req) | set(OPT_FIELDS.get(tid, ()))
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(allowed):
        return _inv(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return None


# 1. gov-ins-ale-loss-of-use-receipts
def _ins_ale_claim(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ht = _int_in(d["hotel_cents"], 0, 10**11)
    ml = _int_in(d["meals_cents"], 0, 10**11)
    pt = _int_in(d["pet_boarding_cents"], 0, 10**11)
    ot = _int_in(d["other_ale_cents"], 0, 10**11)
    bs = _int_in(d["baseline_living_cents"], 0, 10**11)
    lm = _int_in(d["cov_d_limit_cents"], 0, 10**12)
    if None in (ht, ml, pt, ot, bs, lm):
        return _inv(tid, "bad_value")
    assert ht is not None and ml is not None and pt is not None and ot is not None and bs is not None and lm is not None
    gross = ht + ml + pt + ot
    net = max(0, gross - bs)
    app = min(net, lm)
    return {
        "task_id": tid, "status": "valid",
        "gross_temp_living_cents": gross,
        "baseline_offset_cents": bs,
        "net_extra_ale_cents": net,
        "approved_ale_payout_cents": app,
        "excess_over_limit_cents": net - app,
        "limit_binding": net > lm,
    }


# 2. gov-ins-bf-ibnr-reserve-blend
def _ins_bf_ibnr(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ays = d["accident_years"]
    if not _rows_shape_ok(ays, {"ay", "earned_premium_cents", "elr_bp", "reported_loss_cents", "cdf_bp"}):
        return _inv(tid, "bad_shape")
    if type(ays) is not list or not (1 <= len(ays) <= 32):
        return _inv(tid, "bad_value")
    seen: set[int] = set()
    rows = []
    t_ep = t_rep = t_ibnr = t_ult = 0
    for r in ays:
        ay = _int_in(r["ay"], 1900, 2100)
        ep = _int_in(r["earned_premium_cents"], 0, 10**13)
        elr = _int_in(r["elr_bp"], 0, 50000)
        rep = _int_in(r["reported_loss_cents"], 0, 10**13)
        cdf = _int_in(r["cdf_bp"], 10000, 1000000)
        if ay is None or ay in seen or None in (ep, elr, rep, cdf):
            return _inv(tid, "bad_value")
        assert ep is not None and elr is not None and rep is not None and cdf is not None
        seen.add(ay)
        exp_ult_f = Fraction(ep * elr, 10000)
        unrep_f = Fraction(cdf - 10000, cdf)
        ibnr = _round_even(exp_ult_f * unrep_f)
        bf_ult = rep + ibnr
        cl_ult = _round_even(Fraction(rep * cdf, 10000))
        t_ep += ep; t_rep += rep; t_ibnr += ibnr; t_ult += bf_ult
        rows.append({
            "ay": ay,
            "expected_ultimate_cents": _round_even(exp_ult_f),
            "unreported_pct_bp": _round_even(unrep_f * 10000),
            "bf_ibnr_cents": ibnr,
            "bf_ultimate_cents": bf_ult,
            "chain_ladder_ultimate_cents": cl_ult,
        })
    rows.sort(key=lambda x: x["ay"])
    return {
        "task_id": tid, "status": "valid",
        "accident_years": rows,
        "total_earned_premium_cents": t_ep,
        "total_reported_loss_cents": t_rep,
        "total_bf_ibnr_cents": t_ibnr,
        "total_bf_ultimate_cents": t_ult,
        "tieout_ok": (t_rep + t_ibnr) == t_ult,
    }


# 3. gov-ins-blanket-margin-clause
def _ins_blanket_margin(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    locs = d["locations"]
    if not _rows_shape_ok(locs, {"loc_id", "declared_value_cents"}):
        return _inv(tid, "bad_shape")
    bl = _int_in(d["blanket_limit_cents"], 1, 10**14)
    mb = _int_in(d["margin_clause_bp"], 10000, 50000)
    lid = _tok(d["loss_loc_id"])
    gl = _int_in(d["gross_loss_cents"], 0, 10**14)
    ded = _int_in(d["deductible_cents"], 0, 10**13)
    if None in (bl, mb, lid, gl, ded) or type(locs) is not list or not (1 <= len(locs) <= 64):
        return _inv(tid, "bad_value")
    assert bl is not None and mb is not None and lid is not None and gl is not None and ded is not None
    lmap: dict[str, int] = {}
    for lc in locs:
        k = _tok(lc["loc_id"])
        v = _int_in(lc["declared_value_cents"], 1, 10**14)
        if k is None or k in lmap or v is None:
            return _inv(tid, "bad_value")
        lmap[k] = v
    if lid not in lmap:
        return _inv(tid, "bad_value")
    dv = lmap[lid]
    mcap = _round_even(Fraction(dv * mb, 10000))
    eff_lim = min(bl, mcap)
    net_loss = max(0, gl - ded)
    pay = min(net_loss, eff_lim)
    return {
        "task_id": tid, "status": "valid",
        "loss_loc_id": lid,
        "total_sov_cents": sum(lmap.values()),
        "scheduled_location_value_cents": dv,
        "location_margin_cap_cents": mcap,
        "effective_limit_cents": eff_lim,
        "loss_after_deductible_cents": net_loss,
        "approved_payout_cents": pay,
        "uncovered_excess_cents": net_loss - pay,
        "margin_clause_binding": (mcap < bl) and (net_loss > mcap),
    }


# 4. gov-ins-debris-tree-removal-cap
def _ins_debris_tree(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    trees = d["trees"]
    if not _rows_shape_ok(trees, {"tree_id", "invoice_cents", "covered_structure_or_access_blocked"}):
        return _inv(tid, "bad_shape")
    cova = _int_in(d["cov_a_limit_cents"], 1, 10**13)
    base_l = _int_in(d["base_dwelling_loss_cents"], 0, 10**13)
    deb_i = _int_in(d["debris_invoice_cents"], 0, 10**12)
    pt_cap = _int_in(d.get("per_tree_cap_cents", 50000), 0, 10**10)
    agg_cap = _int_in(d.get("aggregate_tree_cap_cents", 100000), 0, 10**10)
    ex_bp = _int_in(d.get("extra_debris_bp", 500), 0, 5000)
    if None in (cova, base_l, deb_i, pt_cap, agg_cap, ex_bp) or type(trees) is not list or len(trees) > 64:
        return _inv(tid, "bad_value")
    assert cova is not None and base_l is not None and deb_i is not None and pt_cap is not None and agg_cap is not None and ex_bp is not None
    seen: set[str] = set()
    t_elig = 0
    for tr in trees:
        tid_s = _tok(tr["tree_id"])
        inv = _int_in(tr["invoice_cents"], 0, 10**10)
        cov = tr["covered_structure_or_access_blocked"]
        if tid_s is None or tid_s in seen or inv is None or type(cov) is not bool:
            return _inv(tid, "bad_value")
        seen.add(tid_s)
        if cov:
            t_elig += min(inv, pt_cap)
    app_tree = min(t_elig, agg_cap)
    base_pay = min(base_l, cova)
    rem_cova = max(0, cova - base_l)
    deb_base = min(deb_i, rem_cova)
    unpaid_deb = deb_i - deb_base
    max_extra = _round_even(Fraction(cova * ex_bp, 10000))
    extra_act = unpaid_deb > 0
    extra_pay = min(unpaid_deb, max_extra) if extra_act else 0
    tot_deb = deb_base + extra_pay
    return {
        "task_id": tid, "status": "valid",
        "base_dwelling_payout_cents": base_pay,
        "debris_within_cov_a_cents": deb_base,
        "extra_debris_allowance_max_cents": max_extra,
        "extra_debris_activated": extra_act,
        "extra_debris_payout_cents": extra_pay,
        "total_debris_payout_cents": tot_deb,
        "approved_tree_payout_cents": app_tree,
        "total_claim_payout_cents": base_pay + tot_deb + app_tree,
    }


# 5. gov-ins-excess-tower-waterfall
def _ins_excess_tower(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    layers = d["layers"]
    if not _rows_shape_ok(layers, {"layer_id", "attachment_cents", "limit_cents"}):
        return _inv(tid, "bad_shape")
    ind = _int_in(d["indemnity_loss_cents"], 0, 10**14)
    alae = _int_in(d["alae_defense_cents"], 0, 10**14)
    mode = d["alae_mode"]
    sir = _int_in(d.get("sir_or_deductible_cents", 0), 0, 10**13)
    if None in (ind, alae, sir) or type(mode) is not str or mode not in ("eroding", "non_eroding_pro_rata") or type(layers) is not list or not (1 <= len(layers) <= 16):
        return _inv(tid, "bad_value")
    assert ind is not None and alae is not None and sir is not None
    seen: set[str] = set()
    parsed: list[tuple[str, int, int]] = []
    exp_att = sir
    for ly in layers:
        lid = _tok(ly["layer_id"])
        att = _int_in(ly["attachment_cents"], 0, 10**14)
        lim = _int_in(ly["limit_cents"], 1, 10**14)
        if lid is None or lid in seen or att is None or lim is None or att != exp_att:
            return _inv(tid, "bad_value")
        seen.add(lid)
        parsed.append((lid, att, lim))
        exp_att = att + lim
    rows = []
    if mode == "eroding":
        tot_claim = ind + alae
        ret = min(tot_claim, sir)
        rem = tot_claim - ret
        tot_paid = 0
        for lid, att, lim in parsed:
            paid = min(lim, rem)
            rem -= paid
            tot_paid += paid
            rows.append({
                "layer_id": lid, "attachment_cents": att, "limit_cents": lim,
                "indemnity_paid_cents": None, "alae_paid_cents": None,
                "total_layer_paid_cents": paid, "exhausted": paid == lim,
            })
        unins = rem
        tie = (ret + tot_paid + unins) == tot_claim
        return {
            "task_id": tid, "status": "valid", "alae_mode": mode,
            "insured_retained_cents": ret, "total_carrier_paid_cents": tot_paid,
            "uninsured_excess_cents": unins, "layers": rows, "tieout_ok": tie,
        }
    # non_eroding_pro_rata: indemnity cascades above SIR; ALAE splits pro-rata across participating layers by indemnity paid
    ret = min(ind, sir)
    rem_ind = ind - ret
    ind_by_l: dict[str, int] = {}
    for lid, _, lim in parsed:
        p = min(lim, rem_ind)
        rem_ind -= p
        ind_by_l[lid] = p
    tot_ind_paid = sum(ind_by_l.values())
    if tot_ind_paid > 0:
        alae_alloc = _alloc_lr(alae, sorted([(lid, p) for lid, p in ind_by_l.items() if p > 0], key=lambda x: x[0]))
        unins_alae = 0
    else:
        alae_alloc = {}
        unins_alae = alae
    tot_paid = 0
    for lid, att, lim in parsed:
        ip = ind_by_l[lid]
        ap = alae_alloc.get(lid, 0)
        tot_paid += (ip + ap)
        rows.append({
            "layer_id": lid, "attachment_cents": att, "limit_cents": lim,
            "indemnity_paid_cents": ip, "alae_paid_cents": ap,
            "total_layer_paid_cents": ip + ap, "exhausted": ip == lim,
        })
    unins = rem_ind + unins_alae
    return {
        "task_id": tid, "status": "valid", "alae_mode": mode,
        "insured_retained_cents": ret, "total_carrier_paid_cents": tot_paid,
        "uninsured_excess_cents": unins, "layers": rows,
        "tieout_ok": (ret + tot_paid + unins) == (ind + alae),
    }


# 6. gov-ins-ilf-deductible-relativity
def _ins_ilf_relativity(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ilft, dedt = d["ilf_table"], d["deductible_table"]
    if not _rows_shape_ok(ilft, {"limit_cents", "ilf_bp"}) or not _rows_shape_ok(dedt, {"deductible_cents", "credit_bp"}):
        return _inv(tid, "bad_shape")
    bp = _int_in(d["basic_limits_premium_cents"], 1, 10**12)
    s_att = _int_in(d["selected_attachment_cents"], 0, 10**13)
    s_lim = _int_in(d["selected_limit_cents"], 1, 10**13)
    s_ded = _int_in(d["selected_deductible_cents"], 0, 10**13)
    if None in (bp, s_att, s_lim, s_ded) or type(ilft) is not list or not (1 <= len(ilft) <= 32) or type(dedt) is not list or not (1 <= len(dedt) <= 32):
        return _inv(tid, "bad_value")
    assert bp is not None and s_att is not None and s_lim is not None and s_ded is not None
    ilf_map: dict[int, int] = {}
    prev_l, prev_i = -1, -1
    mono_ilf = True
    for r in ilft:
        lm, ib = _int_in(r["limit_cents"], 1, 10**13), _int_in(r["ilf_bp"], 1, 1000000)
        if lm is None or ib is None or lm <= prev_l:
            return _inv(tid, "bad_value")
        if ib < prev_i:
            mono_ilf = False
        ilf_map[lm] = ib
        prev_l, prev_i = lm, ib
    ded_map: dict[int, int] = {}
    prev_d, prev_c = -1, -1
    mono_ded = True
    for r in dedt:
        dm, cb = _int_in(r["deductible_cents"], 0, 10**13), _int_in(r["credit_bp"], 0, 10000)
        if dm is None or cb is None or dm <= prev_d:
            return _inv(tid, "bad_value")
        if cb < prev_c:
            mono_ded = False
        ded_map[dm] = cb
        prev_d, prev_c = dm, cb
    top_lim = s_att + s_lim
    if top_lim not in ilf_map or (s_att > 0 and s_att not in ilf_map) or s_ded not in ded_map:
        return _inv(tid, "bad_value")
    ilf_att = 0 if s_att == 0 else ilf_map[s_att]
    ilf_top = ilf_map[top_lim]
    marg_ilf = ilf_top - ilf_att
    if marg_ilf < 0:
        return _inv(tid, "bad_value")
    ded_cr_bp = ded_map[s_ded]
    gross_p = _round_even(Fraction(bp * marg_ilf, 10000))
    net_p = _round_even(Fraction(bp * marg_ilf * (10000 - ded_cr_bp), 10000 * 10000))
    ded_cr_c = gross_p - net_p
    return {
        "task_id": tid, "status": "valid",
        "ilf_attachment_bp": ilf_att,
        "ilf_top_bp": ilf_top,
        "marginal_ilf_bp": marg_ilf,
        "deductible_credit_bp": ded_cr_bp,
        "gross_layer_premium_cents": gross_p,
        "deductible_credit_cents": ded_cr_c,
        "net_layer_premium_cents": net_p,
        "monotonic_ilf_ok": mono_ilf,
        "monotonic_deductible_ok": mono_ded,
    }


# 7. gov-ins-indicated-rate-change
def _ins_rate_indication(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    clr = _int_in(d["current_loss_ratio_bp"], 0, 50000)
    ltf = _int_in(d["loss_trend_factor_bp"], 1, 50000)
    ptf = _int_in(d["premium_trend_factor_bp"], 1, 50000)
    lae = _int_in(d["lae_load_bp"], 0, 20000)
    fex = _int_in(d["fixed_expense_bp"], 0, 9999)
    vex = _int_in(d["variable_expense_bp"], 0, 9999)
    prf = _int_in(d["profit_contingency_bp"], 0, 9999)
    if None in (clr, ltf, ptf, lae, fex, vex, prf) or (vex + prf) >= 10000:  # type: ignore[operator]
        return _inv(tid, "bad_value")
    assert clr is not None and ltf is not None and ptf is not None and lae is not None and fex is not None and vex is not None and prf is not None
    tlr = Fraction(clr, 10000) * Fraction(ltf, ptf)
    tlr_lae = tlr * Fraction(10000 + lae, 10000)
    plr = Fraction(10000 - vex - prf, 10000)
    ind_fac = (tlr_lae + Fraction(fex, 10000)) / plr
    ind_chg = ind_fac - 1
    return {
        "task_id": tid, "status": "valid",
        "trended_loss_ratio_bp": _round_even(tlr * 10000),
        "trended_loss_and_lae_ratio_bp": _round_even(tlr_lae * 10000),
        "permissible_loss_ratio_bp": 10000 - vex - prf,
        "indicated_rate_factor_bp": _round_even(ind_fac * 10000),
        "indicated_rate_change_bp": _round_even(ind_chg * 10000),
    }


# 8. gov-ins-lcm-schedule-mod-check
def _ins_lcm_schedule(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lc = _int_in(d["iso_loss_cost_cents"], 1, 10**12)
    lcm = _int_in(d["lcm_bp"], 1, 100000)
    emr = _int_in(d["emr_bp"], 1, 100000)
    smod = _int_in(d["schedule_mod_bp"], -9999, 10000)
    cap = _int_in(d.get("max_schedule_cap_bp", 2500), 0, 5000)
    if None in (lc, lcm, emr, smod, cap):
        return _inv(tid, "bad_value")
    assert lc is not None and lcm is not None and emr is not None and smod is not None and cap is not None
    within = abs(smod) <= cap
    eff_mod = max(-cap, min(cap, smod))
    man_p = _round_even(Fraction(lc * lcm, 10000))
    mod_p = _round_even(Fraction(lc * lcm * emr, 10000**2))
    fin_p = _round_even(Fraction(lc * lcm * emr * (10000 + eff_mod), 10000**3))
    return {
        "task_id": tid, "status": "valid",
        "manual_premium_cents": man_p,
        "modified_premium_cents": mod_p,
        "schedule_within_cap": within,
        "effective_schedule_mod_bp": eff_mod,
        "final_premium_cents": fin_p,
    }


# 9. gov-ins-ordinance-law-abc-split
def _ins_ord_law_abc(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ba = _int_in(d["cov_a_undamaged_bid_cents"], 0, 10**12)
    bb = _int_in(d["cov_b_demolition_bid_cents"], 0, 10**12)
    bc = _int_in(d["cov_c_increased_cost_bid_cents"], 0, 10**12)
    la = _int_in(d["cov_a_limit_cents"], 0, 10**13)
    lb = _int_in(d["cov_b_limit_cents"], 0, 10**13)
    lc = _int_in(d["cov_c_limit_cents"], 0, 10**13)
    has_comb = "combined_bc_limit_cents" in d
    comb = _int_in(d["combined_bc_limit_cents"], 0, 10**13) if has_comb else None
    if None in (ba, bb, bc, la, lb, lc) or (has_comb and comb is None):
        return _inv(tid, "bad_value")
    assert ba is not None and bb is not None and bc is not None and la is not None and lb is not None and lc is not None
    pa = min(ba, la)
    if has_comb:
        assert comb is not None
        pb = min(bb, comb)
        pc = min(bc, comb - pb)
    else:
        pb = min(bb, lb)
        pc = min(bc, lc)
    tot_bid = ba + bb + bc
    tot_app = pa + pb + pc
    return {
        "task_id": tid, "status": "valid",
        "cov_a_payout_cents": pa,
        "cov_b_payout_cents": pb,
        "cov_c_payout_cents": pc,
        "combined_bc_mode": has_comb,
        "total_bid_cents": tot_bid,
        "total_approved_cents": tot_app,
        "unfunded_gap_cents": tot_bid - tot_app,
        "tieout_ok": (tot_app + (tot_bid - tot_app)) == tot_bid,
    }


# 10. gov-ins-other-ins-prorata-split
def _ins_other_ins_split(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    pols = d["policies"]
    if not _rows_shape_ok(pols, {"policy_id", "limit_cents"}):
        return _inv(tid, "bad_shape")
    loss = _int_in(d["covered_loss_cents"], 0, 10**14)
    meth = d["method"]
    if loss is None or type(meth) is not str or meth not in ("pro_rata_limits", "equal_shares") or type(pols) is not list or not (1 <= len(pols) <= 16):
        return _inv(tid, "bad_value")
    pmap: dict[str, int] = {}
    for p in pols:
        pid = _tok(p["policy_id"])
        lm = _int_in(p["limit_cents"], 1, 10**14)
        if pid is None or pid in pmap or lm is None:
            return _inv(tid, "bad_value")
        pmap[pid] = lm
    tot_lim = sum(pmap.values())
    payable = min(loss, tot_lim)
    unins = loss - payable
    if meth == "pro_rata_limits":
        alloc = _alloc_lr(payable, sorted(pmap.items(), key=lambda x: x[0]))
    else:
        # Exact integer water-filling for Contribution by Equal Shares
        alloc = {pid: 0 for pid in pmap}
        rem = payable
        active = sorted(pmap.keys())
        while rem > 0 and active:
            min_cap = min(pmap[pid] - alloc[pid] for pid in active)
            k = len(active)
            if rem >= min_cap * k:
                for pid in active:
                    alloc[pid] += min_cap
                rem -= min_cap * k
                active = [pid for pid in active if alloc[pid] < pmap[pid]]
            else:
                q, r = divmod(rem, k)
                for idx, pid in enumerate(active):
                    alloc[pid] += q + (1 if idx < r else 0)
                rem = 0
    rows = [{"policy_id": pid, "limit_cents": pmap[pid], "share_cents": alloc[pid]} for pid in sorted(pmap)]
    tot_sh = sum(r["share_cents"] for r in rows)
    return {
        "task_id": tid, "status": "valid",
        "method": meth,
        "payable_loss_cents": payable,
        "uninsured_excess_cents": unins,
        "policies": rows,
        "total_allocated_cents": tot_sh,
        "tieout_ok": (tot_sh == payable) and ((tot_sh + unins) == loss),
    }


# 11. gov-ins-rcv-acv-holdback-math
def _ins_rcv_acv(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    items = d["items"]
    if not _rows_shape_ok(items, {"item_id", "rcv_cents", "age_years", "useful_life_years", "max_depreciation_bp", "recoverable"}):
        return _inv(tid, "bad_shape")
    ded = _int_in(d["deductible_cents"], 0, 10**12)
    if ded is None or type(items) is not list or not (1 <= len(items) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    t_rcv = t_dep = t_acv = t_hold = 0
    for it in items:
        iid = _tok(it["item_id"])
        rcv = _int_in(it["rcv_cents"], 0, 10**12)
        age = _int_in(it["age_years"], 0, 200)
        ul = _int_in(it["useful_life_years"], 1, 200)
        mdep = _int_in(it["max_depreciation_bp"], 0, 10000)
        rec = it["recoverable"]
        if iid is None or iid in seen or None in (rcv, age, ul, mdep) or type(rec) is not bool:
            return _inv(tid, "bad_value")
        assert rcv is not None and age is not None and ul is not None and mdep is not None
        seen.add(iid)
        dep_f = min(Fraction(age, ul), Fraction(mdep, 10000))
        dep_c = _round_even(rcv * dep_f)
        acv = rcv - dep_c
        hld = dep_c if rec else 0
        t_rcv += rcv; t_dep += dep_c; t_acv += acv; t_hold += hld
        rows.append({
            "item_id": iid, "rcv_cents": rcv, "depreciation_cents": dep_c,
            "acv_cents": acv, "recoverable_holdback_cents": hld,
        })
    rows.sort(key=lambda r: r["item_id"])
    init_pay = max(0, t_acv - ded)
    max_pay = max(0, t_acv + t_hold - ded)
    return {
        "task_id": tid, "status": "valid",
        "items": rows,
        "total_rcv_cents": t_rcv,
        "total_depreciation_cents": t_dep,
        "total_acv_cents": t_acv,
        "total_recoverable_holdback_cents": t_hold,
        "initial_acv_payment_cents": init_pay,
        "max_total_payout_after_replacement_cents": max_pay,
        "acv_tieout_ok": (t_rcv - t_dep) == t_acv and (max(0, t_rcv - t_dep - ded) == init_pay),
    }


# 12. gov-ins-rental-reimburse-cap
def _ins_rental_cap(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    days = _int_in(d["covered_repair_days"], 0, 365)
    rate = _int_in(d["daily_base_rate_cents"], 0, 10**7)
    add = _int_in(d["noncovered_addons_cents"], 0, 10**9)
    dcap = _int_in(d["policy_daily_cap_cents"], 0, 10**7)
    mcap = _int_in(d["policy_max_limit_cents"], 0, 10**10)
    if None in (days, rate, add, dcap, mcap):
        return _inv(tid, "bad_value")
    assert days is not None and rate is not None and add is not None and dcap is not None and mcap is not None
    gross = days * rate + add
    elig_d = min(rate, dcap)
    elig_tot = days * elig_d
    app = min(elig_tot, mcap)
    return {
        "task_id": tid, "status": "valid",
        "gross_invoice_cents": gross,
        "eligible_daily_rate_cents": elig_d,
        "eligible_before_max_cents": elig_tot,
        "approved_payout_cents": app,
        "insured_out_of_pocket_cents": gross - app,
        "tieout_ok": (app + (gross - app)) == gross,
    }


# 13. gov-ins-retro-rating-minmax-calc
def _ins_retro_rating(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sp = _int_in(d["standard_premium_cents"], 1, 10**13)
    bf = _int_in(d["basic_premium_factor_bp"], 0, 20000)
    lcf = _int_in(d["lcf_bp"], 10000, 30000)
    tm = _int_in(d["tax_multiplier_bp"], 10000, 20000)
    mnf = _int_in(d["min_retro_factor_bp"], 0, 50000)
    mxf = _int_in(d["max_retro_factor_bp"], 0, 50000)
    losses = d["losses_cents"]
    has_cap = "per_occurrence_loss_limit_cents" in d
    lcap = _int_in(d["per_occurrence_loss_limit_cents"], 1, 10**13) if has_cap else None
    if None in (sp, bf, lcf, tm, mnf, mxf) or mnf > mxf or (has_cap and lcap is None) or type(losses) is not list or len(losses) > 256:  # type: ignore[operator]
        return _inv(tid, "bad_value")
    assert sp is not None and bf is not None and lcf is not None and tm is not None and mnf is not None and mxf is not None
    rat_l = 0
    for x in losses:
        iv = _int_in(x, 0, 10**13)
        if iv is None:
            return _inv(tid, "bad_value")
        rat_l += min(iv, lcap) if lcap is not None else iv
    basic_f = Fraction(sp * bf, 10000)
    basic_c = _round_even(basic_f)
    min_c = _round_even(Fraction(sp * mnf, 10000))
    max_c = _round_even(Fraction(sp * mxf, 10000))
    uncap_c = _round_even((basic_f + Fraction(rat_l * lcf, 10000)) * Fraction(tm, 10000))
    clamp_c = max(min_c, min(max_c, uncap_c))
    cstate = "min_clamped" if uncap_c < min_c else ("max_clamped" if uncap_c > max_c else "unclamped")
    return {
        "task_id": tid, "status": "valid",
        "basic_premium_cents": basic_c,
        "ratable_losses_cents": rat_l,
        "min_retro_cents": min_c,
        "max_retro_cents": max_c,
        "uncapped_retro_cents": uncap_c,
        "clamped_retro_cents": clamp_c,
        "clamp_state": cstate,
        "retro_adjustment_cents": clamp_c - sp,
    }


# 14. gov-ins-towing-roadside-sublimit
def _ins_towing_cap(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cov_d = d["covered_disablement"]
    hk = _int_in(d["hookup_cents"], 0, 10**8)
    mi = _int_in(d["miles_towed"], 0, 10000)
    rpm = _int_in(d["rate_per_mile_cents"], 0, 10**7)
    wn = _int_in(d["winching_labor_cents"], 0, 10**8)
    sd = _int_in(d["storage_days"], 0, 365)
    sr = _int_in(d["storage_rate_per_day_cents"], 0, 10**7)
    sc = d["storage_covered"]
    mcap = _int_in(d["policy_mileage_cap"], 0, 10000)
    sub = _int_in(d["policy_sublimit_cents"], 0, 10**9)
    if type(cov_d) is not bool or type(sc) is not bool or None in (hk, mi, rpm, wn, sd, sr, mcap, sub):
        return _inv(tid, "bad_value")
    assert hk is not None and mi is not None and rpm is not None and wn is not None and sd is not None and sr is not None and mcap is not None and sub is not None
    tot_b = hk + mi * rpm + wn + sd * sr
    if not cov_d:
        cov_mi = 0
        elig = 0
        app = 0
    else:
        cov_mi = min(mi, mcap)
        elig = hk + cov_mi * rpm + wn + (sd * sr if sc else 0)
        app = min(elig, sub)
    return {
        "task_id": tid, "status": "valid",
        "total_billed_cents": tot_b,
        "covered_miles": cov_mi,
        "eligible_before_sublimit_cents": elig,
        "approved_payout_cents": app,
        "denied_cents": tot_b - app,
        "tieout_ok": (app + (tot_b - app)) == tot_b,
    }


# 15. gov-ins-wind-pct-deductible
def _ins_wind_ded(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bl = _int_in(d["building_limit_cents"], 1, 10**14)
    wb = _int_in(d["wind_deductible_bp"], 1, 10000)
    mf = _int_in(d["min_flat_deductible_cents"], 0, 10**13)
    gl = _int_in(d["gross_wind_loss_cents"], 0, 10**14)
    if None in (bl, wb, mf, gl):
        return _inv(tid, "bad_value")
    assert bl is not None and wb is not None and mf is not None and gl is not None
    pct_d = _round_even(Fraction(bl * wb, 10000))
    app_d = max(pct_d, mf)
    net_l = max(0, gl - app_d)
    pay = min(net_l, bl)
    return {
        "task_id": tid, "status": "valid",
        "pct_deductible_cents": pct_d,
        "applied_deductible_cents": app_d,
        "floor_binding": mf > pct_d,
        "loss_after_deductible_cents": net_l,
        "approved_payout_cents": pay,
        "limit_binding": net_l > bl,
    }


HANDLERS = {
    "gov-ins-ale-loss-of-use-receipts": _ins_ale_claim,
    "gov-ins-bf-ibnr-reserve-blend": _ins_bf_ibnr,
    "gov-ins-blanket-margin-clause": _ins_blanket_margin,
    "gov-ins-debris-tree-removal-cap": _ins_debris_tree,
    "gov-ins-excess-tower-waterfall": _ins_excess_tower,
    "gov-ins-ilf-deductible-relativity": _ins_ilf_relativity,
    "gov-ins-indicated-rate-change": _ins_rate_indication,
    "gov-ins-lcm-schedule-mod-check": _ins_lcm_schedule,
    "gov-ins-ordinance-law-abc-split": _ins_ord_law_abc,
    "gov-ins-other-ins-prorata-split": _ins_other_ins_split,
    "gov-ins-rcv-acv-holdback-math": _ins_rcv_acv,
    "gov-ins-rental-reimburse-cap": _ins_rental_cap,
    "gov-ins-retro-rating-minmax-calc": _ins_retro_rating,
    "gov-ins-towing-roadside-sublimit": _ins_towing_cap,
    "gov-ins-wind-pct-deductible": _ins_wind_ded,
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
    ap = argparse.ArgumentParser(description="Deterministic renderer for gov-ins-excess-tower-waterfall")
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
