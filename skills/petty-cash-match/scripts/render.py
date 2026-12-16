#!/usr/bin/env python3
"""Deterministic renderer for petty-cash-match (15 accounting & bookkeeping standards)."""
from __future__ import annotations

import argparse
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import re
import sys
from typing import Any

ROUTE_MAP: dict[str, str] = {
    "petty-cash-match": "petty_cash",
    "fin-ap-retainage-holdback-sched": "retainage_sched",
    "fin-ap-lien-waiver-draw-gate": "lien_waiver_gate",
    "fin-ap-po-tolerance-band-eval": "po_tolerance",
    "fin-ap-four-way-qc-inspection": "four_way_qc",
    "fin-ap-vendor-statement-tieout": "vendor_stmt_tie",
    "fin-ap-shortship-debit-memo": "shortship_debit",
    "fin-ap-stale-check-void-escheat": "stale_check_escheat",
    "fin-ap-split-po-structuring": "split_po_audit",
    "fin-ap-grni-accrual-aging": "grni_accrual",
    "fin-ap-consignment-pull-settle": "consign_settle",
    "fin-ar-aia-g702-progress-bill": "aia_g702",
    "fin-ar-milestone-unbilled-sched": "milestone_unbilled",
    "fin-ar-metered-graduated-bill": "metered_graduated",
    "fin-ar-midcycle-upgrade-prorate": "midcycle_prorate",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "petty-cash-match": ("opening_float_cents", "physical_cash_cents", "vouchers"),
    "fin-ap-retainage-holdback-sched": ("contract_value_cents", "initial_bp", "reduced_bp", "step_pct", "periods"),
    "fin-ap-lien-waiver-draw-gate": ("pay_apps", "waivers"),
    "fin-ap-po-tolerance-band-eval": ("price_tol_bp", "price_cap_cents", "qty_tol_bp", "qty_cap_units", "lines"),
    "fin-ap-four-way-qc-inspection": ("lines",),
    "fin-ap-vendor-statement-tieout": ("statement_items", "ap_ledger_items", "in_transit_payments"),
    "fin-ap-shortship-debit-memo": ("total_po_units", "total_freight_cents", "claims"),
    "fin-ap-stale-check-void-escheat": ("as_of_date", "void_after_days", "escheat_after_days", "checks"),
    "fin-ap-split-po-structuring": ("approval_threshold_cents", "window_hours", "pos"),
    "fin-ap-grni-accrual-aging": ("as_of_date", "stale_after_days", "receipts"),
    "fin-ap-consignment-pull-settle": ("tiers", "events"),
    "fin-ar-aia-g702-progress-bill": ("retainage_bp", "prior_certificates_cents", "items"),
    "fin-ar-milestone-unbilled-sched": ("sow_total_cents", "milestones"),
    "fin-ar-metered-graduated-bill": ("total_units", "included_units", "brackets"),
    "fin-ar-midcycle-upgrade-prorate": ("cycle_start", "cycle_end_exclusive", "change_date", "old_plan_cents", "new_plan_cents"),
}

OPT_FIELDS: dict[str, tuple[str, ...]] = {
    "fin-ap-po-tolerance-band-eval": ("qty_cap_cents",),
    "fin-ap-grni-accrual-aging": ("accrued_purchases_gl_cents",),
}

_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$", re.ASCII)


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _tok(v: Any, max_len: int = 64) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= max_len):
        return None
    if not all(0x21 <= ord(c) <= 0x7E for c in v):
        return None
    return v


def _iso_date(v: Any) -> date | None:
    if type(v) is not str:
        return None
    m = _DATE_RE.fullmatch(v)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _round_half_even_int(f: Fraction) -> int:
    neg = f < 0
    af = -f if neg else f
    q, rem = divmod(af.numerator, af.denominator)
    twice = rem * 2
    if twice > af.denominator or (twice == af.denominator and q % 2 == 1):
        q += 1
    return -q if neg else q


def _rows_shape_ok(rows: Any, keys: set[str]) -> bool:
    if type(rows) is not list:
        return True
    return all(type(r) is dict and set(r) == keys for r in rows)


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


# 1. petty-cash-match
def _petty_cash(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    vouchers = d["vouchers"]
    if not _rows_shape_ok(vouchers, {"voucher_id", "amount_cents"}):
        return _inv(tid, "bad_shape")
    fl = _int_in(d["opening_float_cents"], 1, 10**9)
    phys = _int_in(d["physical_cash_cents"], 0, 10**9)
    if fl is None or phys is None or type(vouchers) is not list or len(vouchers) > 64:
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    vtot = 0
    for v in vouchers:
        vid = _tok(v["voucher_id"])
        amt = _int_in(v["amount_cents"], 1, 10**9)
        if vid is None or vid in seen or amt is None:
            return _inv(tid, "bad_value")
        seen.add(vid)
        vtot += amt
    exp_cash = fl - vtot
    var = phys - exp_cash
    repl = max(0, fl - phys)
    over_dep = max(0, phys - fl)
    kind = "balanced" if var == 0 else ("over" if var > 0 else "short")
    return {
        "task_id": tid, "status": "valid",
        "voucher_total_cents": vtot, "expected_cash_cents": exp_cash,
        "variance_cents": var, "variance_type": kind,
        "replenishment_cents": repl, "overage_deposit_cents": over_dep,
        "tieout_ok": (vtot + phys - var) == fl,
    }


# 2. fin-ap-retainage-holdback-sched
def _retainage_sched(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    periods = d["periods"]
    if not _rows_shape_ok(periods, {"period_id", "billed_cents"}):
        return _inv(tid, "bad_shape")
    cv = _int_in(d["contract_value_cents"], 1, 10**12)
    ibp = _int_in(d["initial_bp"], 0, 5000)
    rbp = _int_in(d["reduced_bp"], 0, 5000)
    spct = _int_in(d["step_pct"], 1, 100)
    if None in (cv, ibp, rbp, spct) or type(periods) is not list or not (1 <= len(periods) <= 32):
        return _inv(tid, "bad_value")
    assert cv is not None and ibp is not None and rbp is not None and spct is not None
    if rbp > ibp:
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    parsed: list[tuple[str, int]] = []
    for p in periods:
        pid = _tok(p["period_id"])
        amt = _int_in(p["billed_cents"], 0, 10**12)
        if pid is None or pid in seen or amt is None:
            return _inv(tid, "bad_value")
        seen.add(pid)
        parsed.append((pid, amt))
    if sum(a for _, a in parsed) > cv:
        return _inv(tid, "bad_value")
    thr = Fraction(cv * spct, 100)
    cum_billed = 0
    prev_ret = 0
    sched: list[dict[str, Any]] = []
    for pid, amt in parsed:
        cum_billed += amt
        base_part = min(Fraction(cum_billed), thr)
        over_part = max(Fraction(0), Fraction(cum_billed) - thr)
        cum_ret = _round_half_even_int(base_part * ibp / 10000 + over_part * rbp / 10000)
        per_ret = cum_ret - prev_ret
        net_pay = amt - per_ret
        prev_ret = cum_ret
        sched.append({
            "period_id": pid, "billed_cents": amt, "cumulative_billed_cents": cum_billed,
            "period_retainage_cents": per_ret, "cumulative_retainage_cents": cum_ret,
            "net_payable_cents": net_pay,
        })
    tot_net = sum(r["net_payable_cents"] for r in sched)
    return {
        "task_id": tid, "status": "valid",
        "schedule": sched, "total_billed_cents": cum_billed,
        "total_retainage_cents": prev_ret, "total_net_payable_cents": tot_net,
        "tieout_ok": (tot_net + prev_ret) == cum_billed,
    }


# 3. fin-ap-lien-waiver-draw-gate
def _lien_waiver_gate(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    apps, waivers = d["pay_apps"], d["waivers"]
    if not _rows_shape_ok(apps, {"vendor_id", "prior_paid_cents", "current_draw_cents"}) or not _rows_shape_ok(waivers, {"waiver_id", "vendor_id", "kind", "amount_cents"}):
        return _inv(tid, "bad_shape")
    if type(apps) is not list or type(waivers) is not list or not (1 <= len(apps) <= 32) or len(waivers) > 64:
        return _inv(tid, "bad_value")
    vmap: dict[str, tuple[int, int]] = {}
    for a in apps:
        vid = _tok(a["vendor_id"])
        pp = _int_in(a["prior_paid_cents"], 0, 10**12)
        cd = _int_in(a["current_draw_cents"], 1, 10**12)
        if vid is None or vid in vmap or pp is None or cd is None:
            return _inv(tid, "bad_value")
        vmap[vid] = (pp, cd)
    seen_w: set[str] = set()
    cov_u: dict[str, int] = {v: 0 for v in vmap}
    cov_c: dict[str, int] = {v: 0 for v in vmap}
    for w in waivers:
        wid = _tok(w["waiver_id"])
        vid = _tok(w["vendor_id"])
        kd = w["kind"]
        amt = _int_in(w["amount_cents"], 1, 10**12)
        if wid is None or wid in seen_w or vid is None or vid not in vmap or type(kd) is not str or kd not in ("unconditional_prior", "conditional_current") or amt is None:
            return _inv(tid, "bad_value")
        seen_w.add(wid)
        if kd == "unconditional_prior":
            cov_u[vid] += amt
        else:
            cov_c[vid] += amt
    rows: list[dict[str, Any]] = []
    cleared: list[str] = []
    held: list[str] = []
    c_tot = h_tot = 0
    for vid in sorted(vmap):
        pp, cd = vmap[vid]
        u_short = max(0, pp - cov_u[vid])
        c_short = max(0, cd - cov_c[vid])
        ok = (u_short == 0 and c_short == 0)
        if ok:
            cleared.append(vid)
            c_tot += cd
        else:
            held.append(vid)
            h_tot += cd
        rows.append({
            "vendor_id": vid, "prior_uncond_shortfall_cents": u_short,
            "current_cond_shortfall_cents": c_short, "cleared": ok,
        })
    return {
        "task_id": tid, "status": "valid",
        "vendors": rows, "cleared_vendors": cleared, "held_vendors": held,
        "cleared_total_cents": c_tot, "held_total_cents": h_tot,
        "pass_all": not held,
    }


# 4. fin-ap-po-tolerance-band-eval
def _po_tolerance(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lines = d["lines"]
    if not _rows_shape_ok(lines, {"line_id", "po_qty", "inv_qty", "po_unit_cents", "inv_unit_cents"}):
        return _inv(tid, "bad_shape")
    ptb = _int_in(d["price_tol_bp"], 0, 5000)
    pcc = _int_in(d["price_cap_cents"], 0, 10**9)
    qtb = _int_in(d["qty_tol_bp"], 0, 5000)
    qcu = _int_in(d["qty_cap_units"], 0, 10**6)
    qcc: int | None = None
    if "qty_cap_cents" in d:
        qcc = _int_in(d["qty_cap_cents"], 0, 10**12)
        if qcc is None:
            return _inv(tid, "bad_value")
    if None in (ptb, pcc, qtb, qcu) or type(lines) is not list or not (1 <= len(lines) <= 32):
        return _inv(tid, "bad_value")
    assert ptb is not None and pcc is not None and qtb is not None and qcu is not None
    seen: set[str] = set()
    res: list[dict[str, Any]] = []
    approved: list[str] = []
    held: list[str] = []
    tot_var = 0
    for ln in lines:
        lid = _tok(ln["line_id"])
        pq = _int_in(ln["po_qty"], 1, 10**7)
        iq = _int_in(ln["inv_qty"], 0, 10**7)
        pu = _int_in(ln["po_unit_cents"], 1, 10**9)
        iu = _int_in(ln["inv_unit_cents"], 0, 10**9)
        if lid is None or lid in seen or None in (pq, iq, pu, iu):
            return _inv(tid, "bad_value")
        assert pq is not None and iq is not None and pu is not None and iu is not None
        seen.add(lid)
        dp = abs(iu - pu)
        dq = abs(iq - pq)
        p_ok = dp <= pcc and dp * 10000 <= pu * ptb
        q_ok = dq <= qcu and dq * 10000 <= pq * qtb and (qcc is None or dq * pu <= qcc)
        ok = p_ok and q_ok
        var = iq * iu - pq * pu
        tot_var += var
        (approved if ok else held).append(lid)
        res.append({
            "line_id": lid, "price_ok": p_ok, "qty_ok": q_ok,
            "variance_cents": var, "decision": "APPROVE" if ok else "HOLD",
        })
    res.sort(key=lambda x: x["line_id"])
    return {
        "task_id": tid, "status": "valid",
        "lines": res, "approved_lines": sorted(approved), "held_lines": sorted(held),
        "total_variance_cents": tot_var, "pass_all": not held,
    }


# 5. fin-ap-four-way-qc-inspection
def _four_way_qc(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lines = d["lines"]
    if not _rows_shape_ok(lines, {"line_id", "po_qty", "po_unit_cents", "received_qty", "qc_rejected_qty", "qc_quarantined_qty", "invoiced_qty", "invoiced_unit_cents"}):
        return _inv(tid, "bad_shape")
    if type(lines) is not list or not (1 <= len(lines) <= 32):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tot_inv = tot_pay = tot_dm = 0
    for ln in lines:
        lid = _tok(ln["line_id"])
        pq = _int_in(ln["po_qty"], 1, 10**7)
        pu = _int_in(ln["po_unit_cents"], 1, 10**9)
        rq = _int_in(ln["received_qty"], 0, 10**7)
        rj = _int_in(ln["qc_rejected_qty"], 0, 10**7)
        qq = _int_in(ln["qc_quarantined_qty"], 0, 10**7)
        iq = _int_in(ln["invoiced_qty"], 0, 10**7)
        iu = _int_in(ln["invoiced_unit_cents"], 0, 10**9)
        if lid is None or lid in seen or None in (pq, pu, rq, rj, qq, iq, iu):
            return _inv(tid, "bad_value")
        assert pq is not None and pu is not None and rq is not None and rj is not None and qq is not None and iq is not None and iu is not None
        if rj + qq > rq:
            return _inv(tid, "bad_value")
        seen.add(lid)
        acc_q = rq - rj - qq
        pay_q = min(pq, acc_q, iq)
        pay_u = min(pu, iu)
        inv_c = iq * iu
        pay_c = pay_q * pay_u
        dm_c = inv_c - pay_c
        tot_inv += inv_c
        tot_pay += pay_c
        tot_dm += dm_c
        rows.append({
            "line_id": lid, "qc_accepted_qty": acc_q, "payable_qty": pay_q,
            "payable_unit_cents": pay_u, "invoiced_cents": inv_c,
            "net_payable_cents": pay_c, "debit_memo_cents": dm_c,
        })
    rows.sort(key=lambda x: x["line_id"])
    return {
        "task_id": tid, "status": "valid",
        "lines": rows, "total_invoiced_cents": tot_inv,
        "total_payable_cents": tot_pay, "total_debit_memo_cents": tot_dm,
        "tieout_ok": (tot_pay + tot_dm) == tot_inv,
    }


# 6. fin-ap-vendor-statement-tieout
def _vendor_stmt_tie(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st_r, ap_r, tr_r = d["statement_items"], d["ap_ledger_items"], d["in_transit_payments"]
    if not _rows_shape_ok(st_r, {"doc_id", "amount_cents"}) or not _rows_shape_ok(ap_r, {"doc_id", "amount_cents"}) or not _rows_shape_ok(tr_r, {"doc_id", "amount_cents"}):
        return _inv(tid, "bad_shape")
    if type(st_r) is not list or type(ap_r) is not list or type(tr_r) is not list or len(st_r) > 64 or len(ap_r) > 64 or len(tr_r) > 64:
        return _inv(tid, "bad_value")
    if not st_r and not ap_r:
        return _inv(tid, "bad_value")

    def _load(arr: list[dict[str, Any]]) -> dict[str, int] | None:
        m: dict[str, int] = {}
        for x in arr:
            did = _tok(x["doc_id"])
            amt = _int_in(x["amount_cents"], 1, 10**12)
            if did is None or did in m or amt is None:
                return None
            m[did] = amt
        return m

    st, ap, tr = _load(st_r), _load(ap_r), _load(tr_r)
    if st is None or ap is None or tr is None:
        return _inv(tid, "bad_value")
    for did, tamt in tr.items():
        if did not in st or tamt > st[did]:
            return _inv(tid, "bad_value")
    missing_ap: list[dict[str, Any]] = []
    missing_st: list[dict[str, Any]] = []
    amt_diffs: list[dict[str, Any]] = []
    m_ap_c = m_st_c = diff_c = 0
    for did in sorted(set(st) | set(ap)):
        s_net = st.get(did, 0) - tr.get(did, 0)
        if did in st and did not in ap:
            if s_net > 0:
                missing_ap.append({"doc_id": did, "amount_cents": s_net})
                m_ap_c += s_net
        elif did in ap and did not in st:
            missing_st.append({"doc_id": did, "amount_cents": ap[did]})
            m_st_c += ap[did]
        elif s_net != ap[did]:
            delta = s_net - ap[did]
            amt_diffs.append({"doc_id": did, "statement_cents": st[did], "ap_cents": ap[did], "delta_cents": delta})
            diff_c += delta
    st_tot = sum(st.values())
    ap_tot = sum(ap.values())
    tr_tot = sum(tr.values())
    bridged = st_tot - tr_tot - m_ap_c - diff_c + m_st_c
    matched = not (missing_ap or missing_st or amt_diffs)
    return {
        "task_id": tid, "status": "valid",
        "statement_total_cents": st_tot, "ap_ledger_total_cents": ap_tot,
        "in_transit_total_cents": tr_tot, "missing_in_ap": missing_ap,
        "missing_on_statement": missing_st, "amount_diffs": amt_diffs,
        "bridge_tieout_ok": bridged == ap_tot,
        "reconciled": matched,
        "clean_match": matched and not tr,
    }


# 7. fin-ap-shortship-debit-memo
def _shortship_debit(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    claims = d["claims"]
    if not _rows_shape_ok(claims, {"line_id", "short_qty", "damaged_qty", "po_unit_cents"}):
        return _inv(tid, "bad_shape")
    tpu = _int_in(d["total_po_units"], 1, 10**7)
    tfc = _int_in(d["total_freight_cents"], 0, 10**10)
    if tpu is None or tfc is None or type(claims) is not list or not (1 <= len(claims) <= 32):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tot_units = tot_goods = 0
    for cl in claims:
        lid = _tok(cl["line_id"])
        sq = _int_in(cl["short_qty"], 0, 10**7)
        dq = _int_in(cl["damaged_qty"], 0, 10**7)
        pu = _int_in(cl["po_unit_cents"], 1, 10**9)
        if lid is None or lid in seen or sq is None or dq is None or pu is None or (sq + dq) == 0:
            return _inv(tid, "bad_value")
        seen.add(lid)
        cq = sq + dq
        gc = cq * pu
        tot_units += cq
        tot_goods += gc
        rows.append({"line_id": lid, "claim_qty": cq, "goods_debit_cents": gc})
    if tot_units > tpu:
        return _inv(tid, "bad_value")
    freight_rec = _round_half_even_int(Fraction(tfc * tot_units, tpu))
    tot_dm = tot_goods + freight_rec
    rows.sort(key=lambda x: x["line_id"])
    return {
        "task_id": tid, "status": "valid",
        "lines": rows, "total_claim_units": tot_units,
        "goods_debit_cents": tot_goods, "freight_recovery_cents": freight_rec,
        "total_debit_memo_cents": tot_dm,
        "journal_entry": {
            "debit_ap_vendor_cents": tot_dm,
            "credit_purchase_returns_cents": tot_goods,
            "credit_freight_in_cents": freight_rec,
            "balanced": tot_dm == (tot_goods + freight_rec),
        },
    }


# 8. fin-ap-stale-check-void-escheat
def _stale_check_escheat(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    checks = d["checks"]
    if not _rows_shape_ok(checks, {"check_no", "issue_date", "amount_cents"}):
        return _inv(tid, "bad_shape")
    as_of = _iso_date(d["as_of_date"])
    vd = _int_in(d["void_after_days"], 30, 365)
    ed = _int_in(d["escheat_after_days"], 90, 3650)
    if as_of is None or vd is None or ed is None or ed <= vd or type(checks) is not list or not (1 <= len(checks) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    active, void_q, esch_q = [], [], []
    a_tot = v_tot = e_tot = 0
    for ch in checks:
        cno = _tok(ch["check_no"])
        idt = _iso_date(ch["issue_date"])
        amt = _int_in(ch["amount_cents"], 1, 10**12)
        if cno is None or cno in seen or idt is None or idt > as_of or amt is None:
            return _inv(tid, "bad_value")
        seen.add(cno)
        age = (as_of - idt).days
        if age > ed:
            esch_q.append(cno)
            e_tot += amt
        elif age > vd:
            void_q.append(cno)
            v_tot += amt
        else:
            active.append(cno)
            a_tot += amt
    reclass = v_tot + e_tot
    return {
        "task_id": tid, "status": "valid",
        "active_checks": sorted(active), "void_reissue_checks": sorted(void_q),
        "escheat_checks": sorted(esch_q), "active_total_cents": a_tot,
        "void_reissue_total_cents": v_tot, "escheat_total_cents": e_tot,
        "journal_entry": {
            "debit_cash_cents": reclass,
            "credit_void_reissue_liability_cents": v_tot,
            "credit_unclaimed_property_cents": e_tot,
            "balanced": reclass == (v_tot + e_tot),
        },
    }


# 9. fin-ap-split-po-structuring
def _split_po_audit(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    pos = d["pos"]
    if not _rows_shape_ok(pos, {"po_id", "vendor_id", "requester_id", "hour_offset", "amount_cents"}):
        return _inv(tid, "bad_shape")
    thr = _int_in(d["approval_threshold_cents"], 1, 10**12)
    win = _int_in(d["window_hours"], 1, 168)
    if thr is None or win is None or type(pos) is not list or not (1 <= len(pos) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    by_pair: dict[tuple[str, str], list[tuple[int, str, int]]] = {}
    for p in pos:
        pid = _tok(p["po_id"])
        vid = _tok(p["vendor_id"])
        rid = _tok(p["requester_id"])
        hr = _int_in(p["hour_offset"], 0, 10**6)
        amt = _int_in(p["amount_cents"], 1, 10**12)
        if pid is None or pid in seen or vid is None or rid is None or hr is None or amt is None:
            return _inv(tid, "bad_value")
        seen.add(pid)
        if amt < thr:
            by_pair.setdefault((vid, rid), []).append((hr, pid, amt))
    clusters: list[dict[str, Any]] = []
    flagged_pos: set[str] = set()
    for (vid, rid) in sorted(by_pair):
        items = sorted(by_pair[(vid, rid)])
        n = len(items)
        prev_j = -1
        for i in range(n):
            j = i
            wsum = 0
            wids: list[str] = []
            while j < n and items[j][0] - items[i][0] <= win:
                wsum += items[j][2]
                wids.append(items[j][1])
                j += 1
            if len(wids) >= 2 and wsum >= thr and j > prev_j:
                prev_j = j
                flagged_pos.update(wids)
                clusters.append({
                    "vendor_id": vid, "requester_id": rid,
                    "po_ids": sorted(wids), "max_window_cents": wsum,
                })
    return {
        "task_id": tid, "status": "valid",
        "flagged_clusters": clusters, "flagged_po_ids": sorted(flagged_pos),
        "pass_all": not clusters,
    }


# 10. fin-ap-grni-accrual-aging
def _grni_accrual(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    recs = d["receipts"]
    if not _rows_shape_ok(recs, {"receipt_id", "receipt_date", "open_qty", "po_unit_cents"}):
        return _inv(tid, "bad_shape")
    as_of = _iso_date(d["as_of_date"])
    sd = _int_in(d["stale_after_days"], 1, 3650)
    gl_bal: int | None = None
    if "accrued_purchases_gl_cents" in d:
        gl_bal = _int_in(d["accrued_purchases_gl_cents"], 0, 10**12)
        if gl_bal is None:
            return _inv(tid, "bad_value")
    if as_of is None or sd is None or type(recs) is not list or not (1 <= len(recs) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    stale_ids: list[str] = []
    cur_c = stale_c = 0
    for r in recs:
        rid = _tok(r["receipt_id"])
        rdt = _iso_date(r["receipt_date"])
        oq = _int_in(r["open_qty"], 1, 10**7)
        pu = _int_in(r["po_unit_cents"], 1, 10**9)
        if rid is None or rid in seen or rdt is None or rdt > as_of or oq is None or pu is None:
            return _inv(tid, "bad_value")
        seen.add(rid)
        val = oq * pu
        if (as_of - rdt).days > sd:
            stale_ids.append(rid)
            stale_c += val
        else:
            cur_c += val
    tot = cur_c + stale_c
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "current_total_cents": cur_c, "stale_total_cents": stale_c,
        "total_accrual_cents": tot, "stale_receipt_ids": sorted(stale_ids),
        "journal_entry": {
            "debit_inventory_grni_cents": tot,
            "credit_accrued_purchases_cents": tot,
            "balanced": True,
        },
        "tieout_ok": (cur_c + stale_c) == tot,
    }
    if gl_bal is not None:
        out["gl_balance_cents"] = gl_bal
        out["gl_variance_cents"] = tot - gl_bal
        out["gl_reconciled"] = (tot == gl_bal)
    return out


# 11. fin-ap-consignment-pull-settle
def _consign_settle(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    tiers_r, evs_r = d["tiers"], d["events"]
    if not _rows_shape_ok(tiers_r, {"sku", "min_qty", "unit_cents"}) or not _rows_shape_ok(evs_r, {"event_id", "sku", "kind", "qty"}):
        return _inv(tid, "bad_shape")
    if type(tiers_r) is not list or type(evs_r) is not list or not (1 <= len(tiers_r) <= 64) or not (1 <= len(evs_r) <= 64):
        return _inv(tid, "bad_value")
    sku_tiers: dict[str, dict[int, int]] = {}
    for t in tiers_r:
        sk = _tok(t["sku"])
        mq = _int_in(t["min_qty"], 1, 10**7)
        uc = _int_in(t["unit_cents"], 1, 10**9)
        if sk is None or mq is None or uc is None:
            return _inv(tid, "bad_value")
        tm = sku_tiers.setdefault(sk, {})
        if mq in tm:
            return _inv(tid, "bad_value")
        tm[mq] = uc
    if any(1 not in tm for tm in sku_tiers.values()):
        return _inv(tid, "bad_value")
    seen_e: set[str] = set()
    net_qty: dict[str, int] = {}
    for ev in evs_r:
        eid = _tok(ev["event_id"])
        sk = _tok(ev["sku"])
        kd = ev["kind"]
        q = _int_in(ev["qty"], 1, 10**7)
        if eid is None or eid in seen_e or sk is None or sk not in sku_tiers or type(kd) is not str or kd not in ("pull", "return") or q is None:
            return _inv(tid, "bad_value")
        seen_e.add(eid)
        net_qty[sk] = net_qty.get(sk, 0) + (q if kd == "pull" else -q)
    if any(q < 0 for q in net_qty.values()):
        return _inv(tid, "bad_value")
    lines: list[dict[str, Any]] = []
    tot = 0
    for sk in sorted(net_qty):
        q = net_qty[sk]
        if q == 0:
            uc, sub = 0, 0
        else:
            tm = sku_tiers[sk]
            best_min = max(mq for mq in tm if mq <= q)
            uc = tm[best_min]
            sub = q * uc
        tot += sub
        lines.append({"sku": sk, "net_qty": q, "unit_cents": uc, "subtotal_cents": sub})
    return {
        "task_id": tid, "status": "valid",
        "lines": lines, "total_settlement_cents": tot,
        "journal_entry": {
            "debit_cogs_cents": tot,
            "credit_ap_consignment_cents": tot,
            "balanced": True,
        },
    }


# 12. fin-ar-aia-g702-progress-bill
def _aia_g702(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    items = d["items"]
    if not _rows_shape_ok(items, {"item_no", "scheduled_value_cents", "prev_completed_cents", "this_period_cents", "stored_materials_cents"}):
        return _inv(tid, "bad_shape")
    rbp = _int_in(d["retainage_bp"], 0, 5000)
    prior_cert = _int_in(d["prior_certificates_cents"], 0, 10**12)
    if rbp is None or prior_cert is None or type(items) is not list or not (1 <= len(items) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    orig_sum = comp_sum = ret_sum = 0
    for it in items:
        ino = _tok(it["item_no"])
        sv = _int_in(it["scheduled_value_cents"], 1, 10**12)
        pv = _int_in(it["prev_completed_cents"], 0, 10**12)
        tp = _int_in(it["this_period_cents"], 0, 10**12)
        sm = _int_in(it["stored_materials_cents"], 0, 10**12)
        if ino is None or ino in seen or None in (sv, pv, tp, sm):
            return _inv(tid, "bad_value")
        assert sv is not None and pv is not None and tp is not None and sm is not None
        cs = pv + tp + sm
        if cs > sv:
            return _inv(tid, "bad_value")
        seen.add(ino)
        lret = _round_half_even_int(Fraction(cs * rbp, 10000))
        orig_sum += sv
        comp_sum += cs
        ret_sum += lret
        rows.append({
            "item_no": ino, "completed_and_stored_cents": cs,
            "balance_to_finish_cents": sv - cs, "retainage_cents": lret,
        })
    rows.sort(key=lambda x: x["item_no"])
    earned_less_ret = comp_sum - ret_sum
    cur_due = earned_less_ret - prior_cert
    bal_inc_ret = orig_sum - earned_less_ret
    return {
        "task_id": tid, "status": "valid",
        "g703_lines": rows, "original_contract_sum_cents": orig_sum,
        "total_completed_and_stored_cents": comp_sum, "total_retainage_cents": ret_sum,
        "total_earned_less_retainage_cents": earned_less_ret,
        "current_payment_due_cents": cur_due,
        "balance_to_finish_including_retainage_cents": bal_inc_ret,
        "tieout_ok": (earned_less_ret + bal_inc_ret) == orig_sum,
    }


# 13. fin-ar-milestone-unbilled-sched
def _milestone_unbilled(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ms = d["milestones"]
    if not _rows_shape_ok(ms, {"milestone_id", "amount_cents", "earned", "signed_off", "billed_cents"}):
        return _inv(tid, "bad_shape")
    sow = _int_in(d["sow_total_cents"], 1, 10**12)
    if sow is None or type(ms) is not list or not (1 <= len(ms) <= 32):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    billed_tot = billable_now = earned_unb = backlog = amt_sum = 0
    billable_ids, unbilled_ids, backlog_ids = [], [], []
    for m in ms:
        mid = _tok(m["milestone_id"])
        amt = _int_in(m["amount_cents"], 1, 10**12)
        er, so = m["earned"], m["signed_off"]
        bc = _int_in(m["billed_cents"], 0, 10**12)
        if mid is None or mid in seen or amt is None or type(er) is not bool or type(so) is not bool or bc is None:
            return _inv(tid, "bad_value")
        if bc > amt or (so and not er) or (bc > 0 and not so):
            return _inv(tid, "bad_value")
        seen.add(mid)
        amt_sum += amt
        billed_tot += bc
        if so:
            rem = amt - bc
            if rem > 0:
                billable_now += rem
                billable_ids.append(mid)
        elif er:
            earned_unb += amt
            unbilled_ids.append(mid)
        else:
            backlog += amt
            backlog_ids.append(mid)
    if amt_sum != sow:
        return _inv(tid, "bad_value")
    return {
        "task_id": tid, "status": "valid",
        "billed_total_cents": billed_tot, "billable_now_cents": billable_now,
        "earned_unbilled_cents": earned_unb, "remaining_backlog_cents": backlog,
        "billable_milestone_ids": sorted(billable_ids),
        "earned_unbilled_ids": sorted(unbilled_ids),
        "backlog_ids": sorted(backlog_ids),
        "tieout_ok": (billed_tot + billable_now + earned_unb + backlog) == sow,
    }


# 14. fin-ar-metered-graduated-bill
def _metered_graduated(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    brs = d["brackets"]
    if not _rows_shape_ok(brs, {"up_to_units", "unit_cents"}):
        return _inv(tid, "bad_shape")
    tu = _int_in(d["total_units"], 0, 10**9)
    iu = _int_in(d["included_units"], 0, 10**9)
    if tu is None or iu is None or type(brs) is not list or not (1 <= len(brs) <= 16):
        return _inv(tid, "bad_value")
    parsed: list[tuple[int | None, int]] = []
    prev_cap = 0
    for idx, b in enumerate(brs):
        cap = b["up_to_units"]
        uc = _int_in(b["unit_cents"], 0, 10**7)
        if uc is None:
            return _inv(tid, "bad_value")
        is_last = idx == len(brs) - 1
        if is_last:
            if cap is not None:
                return _inv(tid, "bad_value")
            parsed.append((None, uc))
        else:
            c_int = _int_in(cap, 1, 10**9)
            if c_int is None or c_int <= prev_cap:
                return _inv(tid, "bad_value")
            prev_cap = c_int
            parsed.append((c_int, uc))
    billable = max(0, tu - iu)
    rem = billable
    lo = 0
    tiers: list[dict[str, Any]] = []
    tot_c = 0
    for idx, (cap, uc) in enumerate(parsed):
        if cap is None:
            used = rem
        else:
            used = min(rem, cap - lo)
            lo = cap
        rem -= used
        sub = used * uc
        tot_c += sub
        tiers.append({"tier_index": idx, "units": used, "unit_cents": uc, "subtotal_cents": sub})
    return {
        "task_id": tid, "status": "valid",
        "billable_units": billable, "tiers": tiers, "total_cents": tot_c,
        "tieout_ok": sum(t["units"] for t in tiers) == billable and sum(t["subtotal_cents"] for t in tiers) == tot_c,
    }


# 15. fin-ar-midcycle-upgrade-prorate
def _midcycle_prorate(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cs = _iso_date(d["cycle_start"])
    ce = _iso_date(d["cycle_end_exclusive"])
    cd = _iso_date(d["change_date"])
    op = _int_in(d["old_plan_cents"], 0, 10**10)
    np = _int_in(d["new_plan_cents"], 0, 10**10)
    if cs is None or ce is None or cd is None or op is None or np is None:
        return _inv(tid, "bad_value")
    if not (cs < ce and cs <= cd <= ce):
        return _inv(tid, "bad_value")
    tot_d = (ce - cs).days
    used_d = (cd - cs).days
    rem_d = tot_d - used_d
    credit = _round_half_even_int(Fraction(op * rem_d, tot_d))
    charge = _round_half_even_int(Fraction(np * rem_d, tot_d))
    delta = charge - credit
    return {
        "task_id": tid, "status": "valid",
        "total_days": tot_d, "used_days": used_d, "remaining_days": rem_d,
        "unused_credit_cents": credit, "new_charge_cents": charge,
        "net_delta_cents": delta,
    }


HANDLERS = {
    "petty-cash-match": _petty_cash,
    "fin-ap-retainage-holdback-sched": _retainage_sched,
    "fin-ap-lien-waiver-draw-gate": _lien_waiver_gate,
    "fin-ap-po-tolerance-band-eval": _po_tolerance,
    "fin-ap-four-way-qc-inspection": _four_way_qc,
    "fin-ap-vendor-statement-tieout": _vendor_stmt_tie,
    "fin-ap-shortship-debit-memo": _shortship_debit,
    "fin-ap-stale-check-void-escheat": _stale_check_escheat,
    "fin-ap-split-po-structuring": _split_po_audit,
    "fin-ap-grni-accrual-aging": _grni_accrual,
    "fin-ap-consignment-pull-settle": _consign_settle,
    "fin-ar-aia-g702-progress-bill": _aia_g702,
    "fin-ar-milestone-unbilled-sched": _milestone_unbilled,
    "fin-ar-metered-graduated-bill": _metered_graduated,
    "fin-ar-midcycle-upgrade-prorate": _midcycle_prorate,
}


def parse_envelope(text: str) -> tuple[str, dict[str, Any]]:
    raw = _loads(text.strip())
    if not isinstance(raw, dict) or set(raw.keys()) != {"handler", "input"}:
        raise ValueError("INVALID_ENVELOPE")
    tid = raw["handler"]
    if not isinstance(tid, str) or tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    doc = raw["input"]
    if not isinstance(doc, dict) or len(doc) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    key = ROUTE_MAP[tid]
    if key not in doc:
        raise ValueError("ROUTE_MISMATCH")
    return tid, doc


def render(text: str) -> str:
    tid, doc = parse_envelope(text)
    payload = doc[ROUTE_MAP[tid]]
    pre = _check_missing(tid, payload)
    if pre is not None:
        return json.dumps(pre, sort_keys=True, separators=(",", ":"))
    res = HANDLERS[tid](tid, payload)
    return json.dumps(res, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for petty-cash-match")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        sys.stdout.write(f"FIX: RENDER_ERROR: {exc}\n")
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
