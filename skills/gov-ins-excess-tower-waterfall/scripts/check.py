#!/usr/bin/env python3
"""Independent clean-room verifier for gov-ins-excess-tower-waterfall (15 insurance actuarial & claims standards)."""
from __future__ import annotations

import argparse
import json
import math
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

REQ_BY_TASK: dict[str, tuple[str, ...]] = {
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

OPT_BY_TASK: dict[str, frozenset[str]] = {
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


def _int_even(num: int, den: int) -> int:
    if den < 0:
        num, den = -num, -den
    neg = num < 0
    a = -num if neg else num
    q, r = divmod(a, den)
    two_r = 2 * r
    if two_r > den or (two_r == den and (q & 1)):
        q += 1
    return -q if neg else q


def _lr_int(total: int, weights: list[tuple[str, int]]) -> dict[str, int]:
    wsum = sum(w for _, w in weights)
    if total == 0 or wsum == 0:
        return {k: 0 for k, _ in weights}
    out: dict[str, int] = {}
    rems: list[tuple[int, str]] = []
    used = 0
    for k, w in weights:
        q, r = divmod(total * w, wsum)
        out[k] = q; used += q; rems.append((r, k))
    rems.sort(key=lambda x: (-x[0], x[1]))
    for i in range(total - used):
        out[rems[i][1]] += 1
    return out


def _shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r.keys()) == keys for r in rows)


def _v_ale(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ht, ml, pt, ot, bs, lm = _ib(d["hotel_cents"], 0, 10**11), _ib(d["meals_cents"], 0, 10**11), _ib(d["pet_boarding_cents"], 0, 10**11), _ib(d["other_ale_cents"], 0, 10**11), _ib(d["baseline_living_cents"], 0, 10**11), _ib(d["cov_d_limit_cents"], 0, 10**12)
    if None in (ht, ml, pt, ot, bs, lm):
        return _bad(tid, "bad_value")
    assert ht is not None and ml is not None and pt is not None and ot is not None and bs is not None and lm is not None
    gr = ht + ml + pt + ot; nt = max(0, gr - bs); ap = min(nt, lm)
    return {"task_id": tid, "status": "valid", "gross_temp_living_cents": gr, "baseline_offset_cents": bs, "net_extra_ale_cents": nt, "approved_ale_payout_cents": ap, "excess_over_limit_cents": nt - ap, "limit_binding": nt > lm}


def _v_bf(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ays = d["accident_years"]
    if not _shape_ok(ays, {"ay", "earned_premium_cents", "elr_bp", "reported_loss_cents", "cdf_bp"}):
        return _bad(tid, "bad_shape")
    if type(ays) is not list or not (1 <= len(ays) <= 32):
        return _bad(tid, "bad_value")
    seen, rows, tep, trep, tib, tult = set(), [], 0, 0, 0, 0
    for r in ays:
        ay, ep, elr, rep, cdf = _ib(r["ay"], 1900, 2100), _ib(r["earned_premium_cents"], 0, 10**13), _ib(r["elr_bp"], 0, 50000), _ib(r["reported_loss_cents"], 0, 10**13), _ib(r["cdf_bp"], 10000, 1000000)
        if ay is None or ay in seen or None in (ep, elr, rep, cdf):
            return _bad(tid, "bad_value")
        assert ep is not None and elr is not None and rep is not None and cdf is not None
        seen.add(ay)
        eu = _int_even(ep * elr, 10000)
        un_bp = _int_even((cdf - 10000) * 10000, cdf)
        ibnr = _int_even(ep * elr * (cdf - 10000), 10000 * cdf)
        bfu = rep + ibnr
        clu = _int_even(rep * cdf, 10000)
        tep += ep; trep += rep; tib += ibnr; tult += bfu
        rows.append({"ay": ay, "expected_ultimate_cents": eu, "unreported_pct_bp": un_bp, "bf_ibnr_cents": ibnr, "bf_ultimate_cents": bfu, "chain_ladder_ultimate_cents": clu})
    rows.sort(key=lambda x: x["ay"])
    return {"task_id": tid, "status": "valid", "accident_years": rows, "total_earned_premium_cents": tep, "total_reported_loss_cents": trep, "total_bf_ibnr_cents": tib, "total_bf_ultimate_cents": tult, "tieout_ok": (trep + tib) == tult}


def _v_blanket(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    locs = d["locations"]
    if not _shape_ok(locs, {"loc_id", "declared_value_cents"}):
        return _bad(tid, "bad_shape")
    bl, mb, li, gl, dd = _ib(d["blanket_limit_cents"], 1, 10**14), _ib(d["margin_clause_bp"], 10000, 50000), _tok(d["loss_loc_id"]), _ib(d["gross_loss_cents"], 0, 10**14), _ib(d["deductible_cents"], 0, 10**13)
    if None in (bl, mb, li, gl, dd) or type(locs) is not list or not (1 <= len(locs) <= 64):
        return _bad(tid, "bad_value")
    assert bl is not None and mb is not None and li is not None and gl is not None and dd is not None
    lm = {}
    for lc in locs:
        k, v = _tok(lc["loc_id"]), _ib(lc["declared_value_cents"], 1, 10**14)
        if k is None or k in lm or v is None:
            return _bad(tid, "bad_value")
        lm[k] = v
    if li not in lm:
        return _bad(tid, "bad_value")
    dv = lm[li]; mc = _int_even(dv * mb, 10000); el = min(bl, mc); nl = max(0, gl - dd); py = min(nl, el)
    return {"task_id": tid, "status": "valid", "loss_loc_id": li, "total_sov_cents": sum(lm.values()), "scheduled_location_value_cents": dv, "location_margin_cap_cents": mc, "effective_limit_cents": el, "loss_after_deductible_cents": nl, "approved_payout_cents": py, "uncovered_excess_cents": nl - py, "margin_clause_binding": (mc < bl) and (nl > mc)}


def _v_debris(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    trs = d["trees"]
    if not _shape_ok(trs, {"tree_id", "invoice_cents", "covered_structure_or_access_blocked"}):
        return _bad(tid, "bad_shape")
    ca, bl, di = _ib(d["cov_a_limit_cents"], 1, 10**13), _ib(d["base_dwelling_loss_cents"], 0, 10**13), _ib(d["debris_invoice_cents"], 0, 10**12)
    pt, ag, ex = _ib(d.get("per_tree_cap_cents", 50000), 0, 10**10), _ib(d.get("aggregate_tree_cap_cents", 100000), 0, 10**10), _ib(d.get("extra_debris_bp", 500), 0, 5000)
    if None in (ca, bl, di, pt, ag, ex) or type(trs) is not list or len(trs) > 64:
        return _bad(tid, "bad_value")
    assert ca is not None and bl is not None and di is not None and pt is not None and ag is not None and ex is not None
    seen, tel = set(), 0
    for tr in trs:
        k, iv, cv = _tok(tr["tree_id"]), _ib(tr["invoice_cents"], 0, 10**10), tr["covered_structure_or_access_blocked"]
        if k is None or k in seen or iv is None or type(cv) is not bool:
            return _bad(tid, "bad_value")
        seen.add(k)
        if cv:
            tel += min(iv, pt)
    at = min(tel, ag); bp = min(bl, ca); rca = max(0, ca - bl); db = min(di, rca); ud = di - db
    me = _int_even(ca * ex, 10000); ea = ud > 0; ep = min(ud, me) if ea else 0; td = db + ep
    return {"task_id": tid, "status": "valid", "base_dwelling_payout_cents": bp, "debris_within_cov_a_cents": db, "extra_debris_allowance_max_cents": me, "extra_debris_activated": ea, "extra_debris_payout_cents": ep, "total_debris_payout_cents": td, "approved_tree_payout_cents": at, "total_claim_payout_cents": bp + td + at}


def _v_tower(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lys = d["layers"]
    if not _shape_ok(lys, {"layer_id", "attachment_cents", "limit_cents"}):
        return _bad(tid, "bad_shape")
    ind, al, md, sr = _ib(d["indemnity_loss_cents"], 0, 10**14), _ib(d["alae_defense_cents"], 0, 10**14), d["alae_mode"], _ib(d.get("sir_or_deductible_cents", 0), 0, 10**13)
    if None in (ind, al, sr) or type(md) is not str or md not in ("eroding", "non_eroding_pro_rata") or type(lys) is not list or not (1 <= len(lys) <= 16):
        return _bad(tid, "bad_value")
    assert ind is not None and al is not None and sr is not None
    seen, prs, ea = set(), [], sr
    for ly in lys:
        li, at, lm = _tok(ly["layer_id"]), _ib(ly["attachment_cents"], 0, 10**14), _ib(ly["limit_cents"], 1, 10**14)
        if li is None or li in seen or at is None or lm is None or at != ea:
            return _bad(tid, "bad_value")
        seen.add(li); prs.append((li, at, lm)); ea = at + lm
    rows = []
    if md == "eroding":
        tc = ind + al; rt = min(tc, sr); rm = tc - rt; tp = 0
        for li, at, lm in prs:
            p = min(lm, rm); rm -= p; tp += p
            rows.append({"layer_id": li, "attachment_cents": at, "limit_cents": lm, "indemnity_paid_cents": None, "alae_paid_cents": None, "total_layer_paid_cents": p, "exhausted": p == lm})
        return {"task_id": tid, "status": "valid", "alae_mode": md, "insured_retained_cents": rt, "total_carrier_paid_cents": tp, "uninsured_excess_cents": rm, "layers": rows, "tieout_ok": (rt + tp + rm) == tc}
    rt = min(ind, sr); ri = ind - rt; ibl = {}
    for li, _, lm in prs:
        p = min(lm, ri); ri -= p; ibl[li] = p
    tip = sum(ibl.values())
    if tip > 0:
        aa = _lr_int(al, sorted([(li, p) for li, p in ibl.items() if p > 0], key=lambda x: x[0]))
        ua = 0
    else:
        aa, ua = {}, al
    tp = 0
    for li, at, lm in prs:
        ip, ap = ibl[li], aa.get(li, 0); tp += ip + ap
        rows.append({"layer_id": li, "attachment_cents": at, "limit_cents": lm, "indemnity_paid_cents": ip, "alae_paid_cents": ap, "total_layer_paid_cents": ip + ap, "exhausted": ip == lm})
    un = ri + ua
    return {"task_id": tid, "status": "valid", "alae_mode": md, "insured_retained_cents": rt, "total_carrier_paid_cents": tp, "uninsured_excess_cents": un, "layers": rows, "tieout_ok": (rt + tp + un) == (ind + al)}


def _v_ilf(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    it, dt = d["ilf_table"], d["deductible_table"]
    if not _shape_ok(it, {"limit_cents", "ilf_bp"}) or not _shape_ok(dt, {"deductible_cents", "credit_bp"}):
        return _bad(tid, "bad_shape")
    bp, sa, sl, sd = _ib(d["basic_limits_premium_cents"], 1, 10**12), _ib(d["selected_attachment_cents"], 0, 10**13), _ib(d["selected_limit_cents"], 1, 10**13), _ib(d["selected_deductible_cents"], 0, 10**13)
    if None in (bp, sa, sl, sd) or type(it) is not list or not (1 <= len(it) <= 32) or type(dt) is not list or not (1 <= len(dt) <= 32):
        return _bad(tid, "bad_value")
    assert bp is not None and sa is not None and sl is not None and sd is not None
    im, pl, pi, mi = {}, -1, -1, True
    for r in it:
        lm, ib = _ib(r["limit_cents"], 1, 10**13), _ib(r["ilf_bp"], 1, 1000000)
        if lm is None or ib is None or lm <= pl:
            return _bad(tid, "bad_value")
        if ib < pi:
            mi = False
        im[lm] = ib; pl, pi = lm, ib
    dm, pd, pc, md = {}, -1, -1, True
    for r in dt:
        dv, cb = _ib(r["deductible_cents"], 0, 10**13), _ib(r["credit_bp"], 0, 10000)
        if dv is None or cb is None or dv <= pd:
            return _bad(tid, "bad_value")
        if cb < pc:
            md = False
        dm[dv] = cb; pd, pc = dv, cb
    top = sa + sl
    if top not in im or (sa > 0 and sa not in im) or sd not in dm:
        return _bad(tid, "bad_value")
    ia, itop = (0 if sa == 0 else im[sa]), im[top]
    mg = itop - ia
    if mg < 0:
        return _bad(tid, "bad_value")
    dc = dm[sd]
    gp = _int_even(bp * mg, 10000)
    np = _int_even(bp * mg * (10000 - dc), 10**8)
    return {"task_id": tid, "status": "valid", "ilf_attachment_bp": ia, "ilf_top_bp": itop, "marginal_ilf_bp": mg, "deductible_credit_bp": dc, "gross_layer_premium_cents": gp, "deductible_credit_cents": gp - np, "net_layer_premium_cents": np, "monotonic_ilf_ok": mi, "monotonic_deductible_ok": md}


def _v_rate(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    clr, ltf, ptf, lae, fex, vex, prf = _ib(d["current_loss_ratio_bp"], 0, 50000), _ib(d["loss_trend_factor_bp"], 1, 50000), _ib(d["premium_trend_factor_bp"], 1, 50000), _ib(d["lae_load_bp"], 0, 20000), _ib(d["fixed_expense_bp"], 0, 9999), _ib(d["variable_expense_bp"], 0, 9999), _ib(d["profit_contingency_bp"], 0, 9999)
    if None in (clr, ltf, ptf, lae, fex, vex, prf) or (vex + prf) >= 10000:  # type: ignore[operator]
        return _bad(tid, "bad_value")
    assert clr is not None and ltf is not None and ptf is not None and lae is not None and fex is not None and vex is not None and prf is not None
    plr_bp = 10000 - vex - prf
    # tlr_bp = clr * ltf / ptf; tlr_lae_bp = clr * ltf * (10000 + lae) / (10000 * ptf)
    # ind_fac = (clr * ltf * (10000 + lae) + fex * 10000 * ptf) / (plr_bp * 10000 * ptf)
    fac_num = clr * ltf * (10000 + lae) + fex * 10000 * ptf
    fac_den = plr_bp * 10000 * ptf
    return {
        "task_id": tid, "status": "valid",
        "trended_loss_ratio_bp": _int_even(clr * ltf, ptf),
        "trended_loss_and_lae_ratio_bp": _int_even(clr * ltf * (10000 + lae), 10000 * ptf),
        "permissible_loss_ratio_bp": plr_bp,
        "indicated_rate_factor_bp": _int_even(fac_num * 10000, fac_den),
        "indicated_rate_change_bp": _int_even((fac_num - fac_den) * 10000, fac_den),
    }


def _v_lcm(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lc, lcm, emr, sm, cp = _ib(d["iso_loss_cost_cents"], 1, 10**12), _ib(d["lcm_bp"], 1, 100000), _ib(d["emr_bp"], 1, 100000), _ib(d["schedule_mod_bp"], -9999, 10000), _ib(d.get("max_schedule_cap_bp", 2500), 0, 5000)
    if None in (lc, lcm, emr, sm, cp):
        return _bad(tid, "bad_value")
    assert lc is not None and lcm is not None and emr is not None and sm is not None and cp is not None
    ef = max(-cp, min(cp, sm))
    return {"task_id": tid, "status": "valid", "manual_premium_cents": _int_even(lc * lcm, 10000), "modified_premium_cents": _int_even(lc * lcm * emr, 10**8), "schedule_within_cap": abs(sm) <= cp, "effective_schedule_mod_bp": ef, "final_premium_cents": _int_even(lc * lcm * emr * (10000 + ef), 10**12)}


def _v_ord_law(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ba, bb, bc, la, lb, lc = _ib(d["cov_a_undamaged_bid_cents"], 0, 10**12), _ib(d["cov_b_demolition_bid_cents"], 0, 10**12), _ib(d["cov_c_increased_cost_bid_cents"], 0, 10**12), _ib(d["cov_a_limit_cents"], 0, 10**13), _ib(d["cov_b_limit_cents"], 0, 10**13), _ib(d["cov_c_limit_cents"], 0, 10**13)
    hc = "combined_bc_limit_cents" in d
    cb = _ib(d["combined_bc_limit_cents"], 0, 10**13) if hc else None
    if None in (ba, bb, bc, la, lb, lc) or (hc and cb is None):
        return _bad(tid, "bad_value")
    assert ba is not None and bb is not None and bc is not None and la is not None and lb is not None and lc is not None
    pa = min(ba, la)
    if hc:
        assert cb is not None
        pb = min(bb, cb); pc = min(bc, cb - pb)
    else:
        pb = min(bb, lb); pc = min(bc, lc)
    tb, ta = ba + bb + bc, pa + pb + pc
    return {"task_id": tid, "status": "valid", "cov_a_payout_cents": pa, "cov_b_payout_cents": pb, "cov_c_payout_cents": pc, "combined_bc_mode": hc, "total_bid_cents": tb, "total_approved_cents": ta, "unfunded_gap_cents": tb - ta, "tieout_ok": (ta + (tb - ta)) == tb}


def _v_other_ins(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ps = d["policies"]
    if not _shape_ok(ps, {"policy_id", "limit_cents"}):
        return _bad(tid, "bad_shape")
    ls, mt = _ib(d["covered_loss_cents"], 0, 10**14), d["method"]
    if ls is None or type(mt) is not str or mt not in ("pro_rata_limits", "equal_shares") or type(ps) is not list or not (1 <= len(ps) <= 16):
        return _bad(tid, "bad_value")
    pm = {}
    for p in ps:
        k, v = _tok(p["policy_id"]), _ib(p["limit_cents"], 1, 10**14)
        if k is None or k in pm or v is None:
            return _bad(tid, "bad_value")
        pm[k] = v
    py = min(ls, sum(pm.values())); un = ls - py
    if mt == "pro_rata_limits":
        al = _lr_int(py, sorted(pm.items(), key=lambda x: x[0]))
    else:
        al = {k: 0 for k in pm}; rm = py; act = sorted(pm)
        while rm > 0 and act:
            mc = min(pm[k] - al[k] for k in act); n = len(act)
            if rm >= mc * n:
                for k in act:
                    al[k] += mc
                rm -= mc * n
                act = [k for k in act if al[k] < pm[k]]
            else:
                q, r = divmod(rm, n)
                for idx, k in enumerate(act):
                    al[k] += q + (1 if idx < r else 0)
                rm = 0
    rows = [{"policy_id": k, "limit_cents": pm[k], "share_cents": al[k]} for k in sorted(pm)]
    ts = sum(r["share_cents"] for r in rows)
    return {"task_id": tid, "status": "valid", "method": mt, "payable_loss_cents": py, "uninsured_excess_cents": un, "policies": rows, "total_allocated_cents": ts, "tieout_ok": (ts == py) and ((ts + un) == ls)}


def _v_rcv(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    its = d["items"]
    if not _shape_ok(its, {"item_id", "rcv_cents", "age_years", "useful_life_years", "max_depreciation_bp", "recoverable"}):
        return _bad(tid, "bad_shape")
    dd = _ib(d["deductible_cents"], 0, 10**12)
    if dd is None or type(its) is not list or not (1 <= len(its) <= 64):
        return _bad(tid, "bad_value")
    seen, rows, tr, td, ta, th = set(), [], 0, 0, 0, 0
    for it in its:
        k, rv, ag, ul, md, rc = _tok(it["item_id"]), _ib(it["rcv_cents"], 0, 10**12), _ib(it["age_years"], 0, 200), _ib(it["useful_life_years"], 1, 200), _ib(it["max_depreciation_bp"], 0, 10000), it["recoverable"]
        if k is None or k in seen or None in (rv, ag, ul, md) or type(rc) is not bool:
            return _bad(tid, "bad_value")
        assert rv is not None and ag is not None and ul is not None and md is not None
        seen.add(k)
        # Compare age/ul vs md/10000 via exact integer cross-mult
        dp = _int_even(rv * ag, ul) if (ag * 10000 <= md * ul) else _int_even(rv * md, 10000)
        acv = rv - dp; hl = dp if rc else 0
        tr += rv; td += dp; ta += acv; th += hl
        rows.append({"item_id": k, "rcv_cents": rv, "depreciation_cents": dp, "acv_cents": acv, "recoverable_holdback_cents": hl})
    rows.sort(key=lambda r: r["item_id"])
    ip = max(0, ta - dd); mp = max(0, ta + th - dd)
    return {"task_id": tid, "status": "valid", "items": rows, "total_rcv_cents": tr, "total_depreciation_cents": td, "total_acv_cents": ta, "total_recoverable_holdback_cents": th, "initial_acv_payment_cents": ip, "max_total_payout_after_replacement_cents": mp, "acv_tieout_ok": (tr - td) == ta and max(0, tr - td - dd) == ip}


def _v_rental(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    dy, rt, ad, dc, mc = _ib(d["covered_repair_days"], 0, 365), _ib(d["daily_base_rate_cents"], 0, 10**7), _ib(d["noncovered_addons_cents"], 0, 10**9), _ib(d["policy_daily_cap_cents"], 0, 10**7), _ib(d["policy_max_limit_cents"], 0, 10**10)
    if None in (dy, rt, ad, dc, mc):
        return _bad(tid, "bad_value")
    assert dy is not None and rt is not None and ad is not None and dc is not None and mc is not None
    gr = dy * rt + ad; ed = min(rt, dc); et = dy * ed; ap = min(et, mc)
    return {"task_id": tid, "status": "valid", "gross_invoice_cents": gr, "eligible_daily_rate_cents": ed, "eligible_before_max_cents": et, "approved_payout_cents": ap, "insured_out_of_pocket_cents": gr - ap, "tieout_ok": (ap + (gr - ap)) == gr}


def _v_retro(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sp, bf, lcf, tm, mn, mx = _ib(d["standard_premium_cents"], 1, 10**13), _ib(d["basic_premium_factor_bp"], 0, 20000), _ib(d["lcf_bp"], 10000, 30000), _ib(d["tax_multiplier_bp"], 10000, 20000), _ib(d["min_retro_factor_bp"], 0, 50000), _ib(d["max_retro_factor_bp"], 0, 50000)
    ls = d["losses_cents"]
    hc = "per_occurrence_loss_limit_cents" in d
    lc = _ib(d["per_occurrence_loss_limit_cents"], 1, 10**13) if hc else None
    if None in (sp, bf, lcf, tm, mn, mx) or mn > mx or (hc and lc is None) or type(ls) is not list or len(ls) > 256:  # type: ignore[operator]
        return _bad(tid, "bad_value")
    assert sp is not None and bf is not None and lcf is not None and tm is not None and mn is not None and mx is not None
    rl = 0
    for x in ls:
        iv = _ib(x, 0, 10**13)
        if iv is None:
            return _bad(tid, "bad_value")
        rl += min(iv, lc) if lc is not None else iv
    bc = _int_even(sp * bf, 10000); mnc = _int_even(sp * mn, 10000); mxc = _int_even(sp * mx, 10000)
    uc = _int_even((sp * bf + rl * lcf) * tm, 10**8)
    cl = max(mnc, min(mxc, uc))
    cs = "min_clamped" if uc < mnc else ("max_clamped" if uc > mxc else "unclamped")
    return {"task_id": tid, "status": "valid", "basic_premium_cents": bc, "ratable_losses_cents": rl, "min_retro_cents": mnc, "max_retro_cents": mxc, "uncapped_retro_cents": uc, "clamped_retro_cents": cl, "clamp_state": cs, "retro_adjustment_cents": cl - sp}


def _v_towing(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cd, sc = d["covered_disablement"], d["storage_covered"]
    hk, mi, rm, wn, sd, sr, mc, sb = _ib(d["hookup_cents"], 0, 10**8), _ib(d["miles_towed"], 0, 10000), _ib(d["rate_per_mile_cents"], 0, 10**7), _ib(d["winching_labor_cents"], 0, 10**8), _ib(d["storage_days"], 0, 365), _ib(d["storage_rate_per_day_cents"], 0, 10**7), _ib(d["policy_mileage_cap"], 0, 10000), _ib(d["policy_sublimit_cents"], 0, 10**9)
    if type(cd) is not bool or type(sc) is not bool or None in (hk, mi, rm, wn, sd, sr, mc, sb):
        return _bad(tid, "bad_value")
    assert hk is not None and mi is not None and rm is not None and wn is not None and sd is not None and sr is not None and mc is not None and sb is not None
    tb = hk + mi * rm + wn + sd * sr
    if not cd:
        cm, el, ap = 0, 0, 0
    else:
        cm = min(mi, mc); el = hk + cm * rm + wn + (sd * sr if sc else 0); ap = min(el, sb)
    return {"task_id": tid, "status": "valid", "total_billed_cents": tb, "covered_miles": cm, "eligible_before_sublimit_cents": el, "approved_payout_cents": ap, "denied_cents": tb - ap, "tieout_ok": (ap + (tb - ap)) == tb}


def _v_wind(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bl, wb, mf, gl = _ib(d["building_limit_cents"], 1, 10**14), _ib(d["wind_deductible_bp"], 1, 10000), _ib(d["min_flat_deductible_cents"], 0, 10**13), _ib(d["gross_wind_loss_cents"], 0, 10**14)
    if None in (bl, wb, mf, gl):
        return _bad(tid, "bad_value")
    assert bl is not None and wb is not None and mf is not None and gl is not None
    pd = _int_even(bl * wb, 10000); ad = max(pd, mf); nl = max(0, gl - ad); py = min(nl, bl)
    return {"task_id": tid, "status": "valid", "pct_deductible_cents": pd, "applied_deductible_cents": ad, "floor_binding": mf > pd, "loss_after_deductible_cents": nl, "approved_payout_cents": py, "limit_binding": nl > bl}


VERIFIERS = {
    "gov-ins-ale-loss-of-use-receipts": _v_ale,
    "gov-ins-bf-ibnr-reserve-blend": _v_bf,
    "gov-ins-blanket-margin-clause": _v_blanket,
    "gov-ins-debris-tree-removal-cap": _v_debris,
    "gov-ins-excess-tower-waterfall": _v_tower,
    "gov-ins-ilf-deductible-relativity": _v_ilf,
    "gov-ins-indicated-rate-change": _v_rate,
    "gov-ins-lcm-schedule-mod-check": _v_lcm,
    "gov-ins-ordinance-law-abc-split": _v_ord_law,
    "gov-ins-other-ins-prorata-split": _v_other_ins,
    "gov-ins-rcv-acv-holdback-math": _v_rcv,
    "gov-ins-rental-reimburse-cap": _v_rental,
    "gov-ins-retro-rating-minmax-calc": _v_retro,
    "gov-ins-towing-roadside-sublimit": _v_towing,
    "gov-ins-wind-pct-deductible": _v_wind,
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
    allowed = set(req) | set(OPT_BY_TASK.get(tid, ()))
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(allowed):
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
    ap = argparse.ArgumentParser(description="Verify gov-ins-excess-tower-waterfall output")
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
