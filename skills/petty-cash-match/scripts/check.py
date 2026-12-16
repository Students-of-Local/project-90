#!/usr/bin/env python3
"""Independent verifier for petty-cash-match (15 accounting & bookkeeping standards)."""
from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
import json
import math
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "petty_cash": "petty-cash-match",
    "retainage_sched": "fin-ap-retainage-holdback-sched",
    "lien_waiver_gate": "fin-ap-lien-waiver-draw-gate",
    "po_tolerance": "fin-ap-po-tolerance-band-eval",
    "four_way_qc": "fin-ap-four-way-qc-inspection",
    "vendor_stmt_tie": "fin-ap-vendor-statement-tieout",
    "shortship_debit": "fin-ap-shortship-debit-memo",
    "stale_check_escheat": "fin-ap-stale-check-void-escheat",
    "split_po_audit": "fin-ap-split-po-structuring",
    "grni_accrual": "fin-ap-grni-accrual-aging",
    "consign_settle": "fin-ap-consignment-pull-settle",
    "aia_g702": "fin-ar-aia-g702-progress-bill",
    "milestone_unbilled": "fin-ar-milestone-unbilled-sched",
    "metered_graduated": "fin-ar-metered-graduated-bill",
    "midcycle_prorate": "fin-ar-midcycle-upgrade-prorate",
}

REQ_BY_TASK: dict[str, frozenset[str]] = {
    "petty-cash-match": frozenset({"opening_float_cents", "physical_cash_cents", "vouchers"}),
    "fin-ap-retainage-holdback-sched": frozenset({"contract_value_cents", "initial_bp", "reduced_bp", "step_pct", "periods"}),
    "fin-ap-lien-waiver-draw-gate": frozenset({"pay_apps", "waivers"}),
    "fin-ap-po-tolerance-band-eval": frozenset({"price_tol_bp", "price_cap_cents", "qty_tol_bp", "qty_cap_units", "lines"}),
    "fin-ap-four-way-qc-inspection": frozenset({"lines"}),
    "fin-ap-vendor-statement-tieout": frozenset({"statement_items", "ap_ledger_items", "in_transit_payments"}),
    "fin-ap-shortship-debit-memo": frozenset({"total_po_units", "total_freight_cents", "claims"}),
    "fin-ap-stale-check-void-escheat": frozenset({"as_of_date", "void_after_days", "escheat_after_days", "checks"}),
    "fin-ap-split-po-structuring": frozenset({"approval_threshold_cents", "window_hours", "pos"}),
    "fin-ap-grni-accrual-aging": frozenset({"as_of_date", "stale_after_days", "receipts"}),
    "fin-ap-consignment-pull-settle": frozenset({"tiers", "events"}),
    "fin-ar-aia-g702-progress-bill": frozenset({"retainage_bp", "prior_certificates_cents", "items"}),
    "fin-ar-milestone-unbilled-sched": frozenset({"sow_total_cents", "milestones"}),
    "fin-ar-metered-graduated-bill": frozenset({"total_units", "included_units", "brackets"}),
    "fin-ar-midcycle-upgrade-prorate": frozenset({"cycle_start", "cycle_end_exclusive", "change_date", "old_plan_cents", "new_plan_cents"}),
}

OPT_BY_TASK: dict[str, frozenset[str]] = {
    "fin-ap-po-tolerance-band-eval": frozenset({"qty_cap_cents"}),
    "fin-ap-grni-accrual-aging": frozenset({"accrued_purchases_gl_cents"}),
}


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_nan(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _safe_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_nan, parse_int=_safe_int)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return math.isfinite(a) and math.isfinite(b) and a == b
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _ib(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _tok(v: Any, lim: int = 64) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= lim):
        return None
    return v if all(33 <= ord(c) <= 126 for c in v) else None


def _dt(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    if not (v[:4].isascii() and v[:4].isdigit() and v[5:7].isascii() and v[5:7].isdigit() and v[8:10].isascii() and v[8:10].isdigit()):
        return None
    try:
        return date(int(v[:4]), int(v[5:7]), int(v[8:10]))
    except ValueError:
        return None


def _dec_even_int(num: int, den: int) -> int:
    with localcontext() as ctx:
        ctx.prec = 100
        return int((Decimal(num) / Decimal(den)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def _shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r) == keys for r in rows)


def _v_petty(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    vs = d["vouchers"]
    if not _shape_ok(vs, {"voucher_id", "amount_cents"}):
        return _bad(tid, "bad_shape")
    fl, ph = _ib(d["opening_float_cents"], 1, 10**9), _ib(d["physical_cash_cents"], 0, 10**9)
    if fl is None or ph is None or type(vs) is not list or len(vs) > 64:
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    vtot = 0
    for x in vs:
        vid, amt = _tok(x["voucher_id"]), _ib(x["amount_cents"], 1, 10**9)
        if vid is None or vid in seen or amt is None:
            return _bad(tid, "bad_value")
        seen.add(vid)
        vtot += amt
    exp = fl - vtot
    var = ph - exp
    return {
        "task_id": tid, "status": "valid",
        "voucher_total_cents": vtot, "expected_cash_cents": exp,
        "variance_cents": var, "variance_type": "balanced" if var == 0 else ("over" if var > 0 else "short"),
        "replenishment_cents": fl - ph if fl > ph else 0,
        "overage_deposit_cents": ph - fl if ph > fl else 0,
        "tieout_ok": (vtot + ph - var) == fl,
    }


def _v_ret(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ps = d["periods"]
    if not _shape_ok(ps, {"period_id", "billed_cents"}):
        return _bad(tid, "bad_shape")
    cv, ib, rb, sp = _ib(d["contract_value_cents"], 1, 10**12), _ib(d["initial_bp"], 0, 5000), _ib(d["reduced_bp"], 0, 5000), _ib(d["step_pct"], 1, 100)
    if None in (cv, ib, rb, sp) or type(ps) is not list or not (1 <= len(ps) <= 32):
        return _bad(tid, "bad_value")
    assert cv is not None and ib is not None and rb is not None and sp is not None
    if rb > ib:
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    for p in ps:
        pid, amt = _tok(p["period_id"]), _ib(p["billed_cents"], 0, 10**12)
        if pid is None or pid in seen or amt is None:
            return _bad(tid, "bad_value")
        seen.add(pid)
        rows.append((pid, amt))
    if sum(a for _, a in rows) > cv:
        return _bad(tid, "bad_value")
    # Compute cumulative retainage using exact integer numerator over 1_000_000:
    # base_part * ib / 10000 + over_part * rb / 10000
    # Multiply everything by 100 so threshold = cv * sp (integer)
    thr100 = cv * sp
    cum = prev = 0
    out = []
    for pid, amt in rows:
        cum += amt
        c100 = cum * 100
        b100 = c100 if c100 <= thr100 else thr100
        o100 = c100 - b100
        cret = _dec_even_int(b100 * ib + o100 * rb, 1_000_000)
        pret = cret - prev
        prev = cret
        out.append({"period_id": pid, "billed_cents": amt, "cumulative_billed_cents": cum, "period_retainage_cents": pret, "cumulative_retainage_cents": cret, "net_payable_cents": amt - pret})
    tnet = sum(r["net_payable_cents"] for r in out)
    return {"task_id": tid, "status": "valid", "schedule": out, "total_billed_cents": cum, "total_retainage_cents": prev, "total_net_payable_cents": tnet, "tieout_ok": tnet + prev == cum}


def _v_lien(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    aps, ws = d["pay_apps"], d["waivers"]
    if not _shape_ok(aps, {"vendor_id", "prior_paid_cents", "current_draw_cents"}) or not _shape_ok(ws, {"waiver_id", "vendor_id", "kind", "amount_cents"}):
        return _bad(tid, "bad_shape")
    if type(aps) is not list or type(ws) is not list or not (1 <= len(aps) <= 32) or len(ws) > 64:
        return _bad(tid, "bad_value")
    vm: dict[str, tuple[int, int]] = {}
    for a in aps:
        v, pp, cd = _tok(a["vendor_id"]), _ib(a["prior_paid_cents"], 0, 10**12), _ib(a["current_draw_cents"], 1, 10**12)
        if v is None or v in vm or pp is None or cd is None:
            return _bad(tid, "bad_value")
        vm[v] = (pp, cd)
    sw: set[str] = set()
    cu = {v: 0 for v in vm}
    cc = {v: 0 for v in vm}
    for w in ws:
        wi, v, kd, am = _tok(w["waiver_id"]), _tok(w["vendor_id"]), w["kind"], _ib(w["amount_cents"], 1, 10**12)
        if wi is None or wi in sw or v is None or v not in vm or type(kd) is not str or kd not in ("unconditional_prior", "conditional_current") or am is None:
            return _bad(tid, "bad_value")
        sw.add(wi)
        (cu if kd == "unconditional_prior" else cc)[v] += am
    rows, clr, hld = [], [], []
    ct = ht = 0
    for v in sorted(vm):
        pp, cd = vm[v]
        us, cs = max(0, pp - cu[v]), max(0, cd - cc[v])
        ok = us == 0 and cs == 0
        if ok:
            clr.append(v); ct += cd
        else:
            hld.append(v); ht += cd
        rows.append({"vendor_id": v, "prior_uncond_shortfall_cents": us, "current_cond_shortfall_cents": cs, "cleared": ok})
    return {"task_id": tid, "status": "valid", "vendors": rows, "cleared_vendors": clr, "held_vendors": hld, "cleared_total_cents": ct, "held_total_cents": ht, "pass_all": not hld}


def _v_tol(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ls = d["lines"]
    if not _shape_ok(ls, {"line_id", "po_qty", "inv_qty", "po_unit_cents", "inv_unit_cents"}):
        return _bad(tid, "bad_shape")
    ptb, pcc, qtb, qcu = _ib(d["price_tol_bp"], 0, 5000), _ib(d["price_cap_cents"], 0, 10**9), _ib(d["qty_tol_bp"], 0, 5000), _ib(d["qty_cap_units"], 0, 10**6)
    qcc = _ib(d["qty_cap_cents"], 0, 10**12) if "qty_cap_cents" in d else None
    if ("qty_cap_cents" in d and qcc is None) or None in (ptb, pcc, qtb, qcu) or type(ls) is not list or not (1 <= len(ls) <= 32):
        return _bad(tid, "bad_value")
    assert ptb is not None and pcc is not None and qtb is not None and qcu is not None
    seen: set[str] = set()
    out, ap, hl = [], [], []
    tv = 0
    for x in ls:
        lid = _tok(x["line_id"])
        pq, iq, pu, iu = _ib(x["po_qty"], 1, 10**7), _ib(x["inv_qty"], 0, 10**7), _ib(x["po_unit_cents"], 1, 10**9), _ib(x["inv_unit_cents"], 0, 10**9)
        if lid is None or lid in seen or None in (pq, iq, pu, iu):
            return _bad(tid, "bad_value")
        assert pq is not None and iq is not None and pu is not None and iu is not None
        seen.add(lid)
        dp, dq = abs(iu - pu), abs(iq - pq)
        pok = dp <= pcc and dp * 10000 <= pu * ptb
        qok = dq <= qcu and dq * 10000 <= pq * qtb and (qcc is None or dq * pu <= qcc)
        ok = pok and qok
        v = iq * iu - pq * pu
        tv += v
        (ap if ok else hl).append(lid)
        out.append({"line_id": lid, "price_ok": pok, "qty_ok": qok, "variance_cents": v, "decision": "APPROVE" if ok else "HOLD"})
    out.sort(key=lambda r: r["line_id"])
    return {"task_id": tid, "status": "valid", "lines": out, "approved_lines": sorted(ap), "held_lines": sorted(hl), "total_variance_cents": tv, "pass_all": not hl}


def _v_qc(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ls = d["lines"]
    if not _shape_ok(ls, {"line_id", "po_qty", "po_unit_cents", "received_qty", "qc_rejected_qty", "qc_quarantined_qty", "invoiced_qty", "invoiced_unit_cents"}):
        return _bad(tid, "bad_shape")
    if type(ls) is not list or not (1 <= len(ls) <= 32):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    out = []
    ti = tp = td = 0
    for x in ls:
        lid = _tok(x["line_id"])
        pq, pu = _ib(x["po_qty"], 1, 10**7), _ib(x["po_unit_cents"], 1, 10**9)
        rq, rj, qq = _ib(x["received_qty"], 0, 10**7), _ib(x["qc_rejected_qty"], 0, 10**7), _ib(x["qc_quarantined_qty"], 0, 10**7)
        iq, iu = _ib(x["invoiced_qty"], 0, 10**7), _ib(x["invoiced_unit_cents"], 0, 10**9)
        if lid is None or lid in seen or None in (pq, pu, rq, rj, qq, iq, iu):
            return _bad(tid, "bad_value")
        assert pq is not None and pu is not None and rq is not None and rj is not None and qq is not None and iq is not None and iu is not None
        if rj + qq > rq:
            return _bad(tid, "bad_value")
        seen.add(lid)
        aq = rq - rj - qq
        pyq = min(pq, aq, iq)
        pyu = min(pu, iu)
        ic, pc = iq * iu, pyq * pyu
        dm = ic - pc
        ti += ic; tp += pc; td += dm
        out.append({"line_id": lid, "qc_accepted_qty": aq, "payable_qty": pyq, "payable_unit_cents": pyu, "invoiced_cents": ic, "net_payable_cents": pc, "debit_memo_cents": dm})
    out.sort(key=lambda r: r["line_id"])
    return {"task_id": tid, "status": "valid", "lines": out, "total_invoiced_cents": ti, "total_payable_cents": tp, "total_debit_memo_cents": td, "tieout_ok": tp + td == ti}


def _v_vstmt(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sr, ar, tr = d["statement_items"], d["ap_ledger_items"], d["in_transit_payments"]
    ks = {"doc_id", "amount_cents"}
    if not _shape_ok(sr, ks) or not _shape_ok(ar, ks) or not _shape_ok(tr, ks):
        return _bad(tid, "bad_shape")
    if type(sr) is not list or type(ar) is not list or type(tr) is not list or len(sr) > 64 or len(ar) > 64 or len(tr) > 64 or (not sr and not ar):
        return _bad(tid, "bad_value")

    def _m(xs):
        out = {}
        for x in xs:
            k, v = _tok(x["doc_id"]), _ib(x["amount_cents"], 1, 10**12)
            if k is None or k in out or v is None:
                return None
            out[k] = v
        return out

    st, ap, tx = _m(sr), _m(ar), _m(tr)
    if st is None or ap is None or tx is None:
        return _bad(tid, "bad_value")
    if any(k not in st or v > st[k] for k, v in tx.items()):
        return _bad(tid, "bad_value")
    map_l, mst_l, adf = [], [], []
    for k in sorted(st.keys() - ap.keys()):
        rem = st[k] - tx.get(k, 0)
        if rem > 0:
            map_l.append({"doc_id": k, "amount_cents": rem})
    for k in sorted(ap.keys() - st.keys()):
        mst_l.append({"doc_id": k, "amount_cents": ap[k]})
    for k in sorted(st.keys() & ap.keys()):
        snet = st[k] - tx.get(k, 0)
        if snet != ap[k]:
            adf.append({"doc_id": k, "statement_cents": st[k], "ap_cents": ap[k], "delta_cents": snet - ap[k]})
    stt, apt, txt = sum(st.values()), sum(ap.values()), sum(tx.values())
    b_ok = (stt - txt - sum(x["amount_cents"] for x in map_l) - sum(x["delta_cents"] for x in adf) + sum(x["amount_cents"] for x in mst_l)) == apt
    rec = not (map_l or mst_l or adf)
    return {"task_id": tid, "status": "valid", "statement_total_cents": stt, "ap_ledger_total_cents": apt, "in_transit_total_cents": txt, "missing_in_ap": map_l, "missing_on_statement": mst_l, "amount_diffs": adf, "bridge_tieout_ok": b_ok, "reconciled": rec, "clean_match": rec and not tx}


def _v_short(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cls = d["claims"]
    if not _shape_ok(cls, {"line_id", "short_qty", "damaged_qty", "po_unit_cents"}):
        return _bad(tid, "bad_shape")
    tpu, tfc = _ib(d["total_po_units"], 1, 10**7), _ib(d["total_freight_cents"], 0, 10**10)
    if tpu is None or tfc is None or type(cls) is not list or not (1 <= len(cls) <= 32):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    tu = tg = 0
    for c in cls:
        lid, sq, dq, pu = _tok(c["line_id"]), _ib(c["short_qty"], 0, 10**7), _ib(c["damaged_qty"], 0, 10**7), _ib(c["po_unit_cents"], 1, 10**9)
        if lid is None or lid in seen or sq is None or dq is None or pu is None or sq + dq == 0:
            return _bad(tid, "bad_value")
        seen.add(lid)
        cq = sq + dq
        gc = cq * pu
        tu += cq; tg += gc
        rows.append({"line_id": lid, "claim_qty": cq, "goods_debit_cents": gc})
    if tu > tpu:
        return _bad(tid, "bad_value")
    fr = _dec_even_int(tfc * tu, tpu)
    tdm = tg + fr
    rows.sort(key=lambda r: r["line_id"])
    return {"task_id": tid, "status": "valid", "lines": rows, "total_claim_units": tu, "goods_debit_cents": tg, "freight_recovery_cents": fr, "total_debit_memo_cents": tdm, "journal_entry": {"debit_ap_vendor_cents": tdm, "credit_purchase_returns_cents": tg, "credit_freight_in_cents": fr, "balanced": tdm == tg + fr}}


def _v_stale(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    chs = d["checks"]
    if not _shape_ok(chs, {"check_no", "issue_date", "amount_cents"}):
        return _bad(tid, "bad_shape")
    aod, vd, ed = _dt(d["as_of_date"]), _ib(d["void_after_days"], 30, 365), _ib(d["escheat_after_days"], 90, 3650)
    if aod is None or vd is None or ed is None or ed <= vd or type(chs) is not list or not (1 <= len(chs) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    ac, vq, eq = [], [], []
    at = vt = et = 0
    for c in chs:
        cn, idt, am = _tok(c["check_no"]), _dt(c["issue_date"]), _ib(c["amount_cents"], 1, 10**12)
        if cn is None or cn in seen or idt is None or idt > aod or am is None:
            return _bad(tid, "bad_value")
        seen.add(cn)
        age = (aod - idt).days
        if age > ed:
            eq.append(cn); et += am
        elif age > vd:
            vq.append(cn); vt += am
        else:
            ac.append(cn); at += am
    rc = vt + et
    return {"task_id": tid, "status": "valid", "active_checks": sorted(ac), "void_reissue_checks": sorted(vq), "escheat_checks": sorted(eq), "active_total_cents": at, "void_reissue_total_cents": vt, "escheat_total_cents": et, "journal_entry": {"debit_cash_cents": rc, "credit_void_reissue_liability_cents": vt, "credit_unclaimed_property_cents": et, "balanced": rc == vt + et}}


def _v_split(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ps = d["pos"]
    if not _shape_ok(ps, {"po_id", "vendor_id", "requester_id", "hour_offset", "amount_cents"}):
        return _bad(tid, "bad_shape")
    th, wn = _ib(d["approval_threshold_cents"], 1, 10**12), _ib(d["window_hours"], 1, 168)
    if th is None or wn is None or type(ps) is not list or not (1 <= len(ps) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    grp: dict[tuple[str, str], list[tuple[int, str, int]]] = {}
    for p in ps:
        pi, vi, ri = _tok(p["po_id"]), _tok(p["vendor_id"]), _tok(p["requester_id"])
        hr, am = _ib(p["hour_offset"], 0, 10**6), _ib(p["amount_cents"], 1, 10**12)
        if pi is None or pi in seen or vi is None or ri is None or hr is None or am is None:
            return _bad(tid, "bad_value")
        seen.add(pi)
        if am < th:
            grp.setdefault((vi, ri), []).append((hr, pi, am))
    cl, fp = [], set()
    for (vi, ri) in sorted(grp):
        arr = sorted(grp[(vi, ri)])
        r_idx = 0
        prev_r = -1
        cur_sum = 0
        for l_idx in range(len(arr)):
            while r_idx < len(arr) and arr[r_idx][0] - arr[l_idx][0] <= wn:
                cur_sum += arr[r_idx][2]
                r_idx += 1
            if r_idx - l_idx >= 2 and cur_sum >= th and r_idx > prev_r:
                prev_r = r_idx
                wids = sorted(arr[k][1] for k in range(l_idx, r_idx))
                fp.update(wids)
                cl.append({"vendor_id": vi, "requester_id": ri, "po_ids": wids, "max_window_cents": cur_sum})
            cur_sum -= arr[l_idx][2]
    return {"task_id": tid, "status": "valid", "flagged_clusters": cl, "flagged_po_ids": sorted(fp), "pass_all": not cl}


def _v_grni(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rs = d["receipts"]
    if not _shape_ok(rs, {"receipt_id", "receipt_date", "open_qty", "po_unit_cents"}):
        return _bad(tid, "bad_shape")
    aod, sd = _dt(d["as_of_date"]), _ib(d["stale_after_days"], 1, 3650)
    glb = _ib(d["accrued_purchases_gl_cents"], 0, 10**12) if "accrued_purchases_gl_cents" in d else None
    if ("accrued_purchases_gl_cents" in d and glb is None) or aod is None or sd is None or type(rs) is not list or not (1 <= len(rs) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    st_ids = []
    cc = sc = 0
    for r in rs:
        ri, rd, oq, pu = _tok(r["receipt_id"]), _dt(r["receipt_date"]), _ib(r["open_qty"], 1, 10**7), _ib(r["po_unit_cents"], 1, 10**9)
        if ri is None or ri in seen or rd is None or rd > aod or oq is None or pu is None:
            return _bad(tid, "bad_value")
        seen.add(ri)
        v = oq * pu
        if (aod - rd).days > sd:
            st_ids.append(ri); sc += v
        else:
            cc += v
    tot = cc + sc
    out: dict[str, Any] = {"task_id": tid, "status": "valid", "current_total_cents": cc, "stale_total_cents": sc, "total_accrual_cents": tot, "stale_receipt_ids": sorted(st_ids), "journal_entry": {"debit_inventory_grni_cents": tot, "credit_accrued_purchases_cents": tot, "balanced": True}, "tieout_ok": cc + sc == tot}
    if glb is not None:
        out["gl_balance_cents"] = glb
        out["gl_variance_cents"] = tot - glb
        out["gl_reconciled"] = tot == glb
    return out


def _v_consign(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    tr, er = d["tiers"], d["events"]
    if not _shape_ok(tr, {"sku", "min_qty", "unit_cents"}) or not _shape_ok(er, {"event_id", "sku", "kind", "qty"}):
        return _bad(tid, "bad_shape")
    if type(tr) is not list or type(er) is not list or not (1 <= len(tr) <= 64) or not (1 <= len(er) <= 64):
        return _bad(tid, "bad_value")
    tm: dict[str, list[tuple[int, int]]] = {}
    tseen: set[tuple[str, int]] = set()
    for t in tr:
        sk, mq, uc = _tok(t["sku"]), _ib(t["min_qty"], 1, 10**7), _ib(t["unit_cents"], 1, 10**9)
        if sk is None or mq is None or uc is None or (sk, mq) in tseen:
            return _bad(tid, "bad_value")
        tseen.add((sk, mq))
        tm.setdefault(sk, []).append((mq, uc))
    if any(all(mq != 1 for mq, _ in xs) for xs in tm.values()):
        return _bad(tid, "bad_value")
    es: set[str] = set()
    nq: dict[str, int] = {}
    for e in er:
        ei, sk, kd, q = _tok(e["event_id"]), _tok(e["sku"]), e["kind"], _ib(e["qty"], 1, 10**7)
        if ei is None or ei in es or sk is None or sk not in tm or type(kd) is not str or kd not in ("pull", "return") or q is None:
            return _bad(tid, "bad_value")
        es.add(ei)
        nq[sk] = nq.get(sk, 0) + (q if kd == "pull" else -q)
    if any(v < 0 for v in nq.values()):
        return _bad(tid, "bad_value")
    ls = []
    tot = 0
    for sk in sorted(nq):
        q = nq[sk]
        if q == 0:
            uc = sub = 0
        else:
            uc = max((mq, u) for mq, u in tm[sk] if mq <= q)[1]
            sub = q * uc
        tot += sub
        ls.append({"sku": sk, "net_qty": q, "unit_cents": uc, "subtotal_cents": sub})
    return {"task_id": tid, "status": "valid", "lines": ls, "total_settlement_cents": tot, "journal_entry": {"debit_cogs_cents": tot, "credit_ap_consignment_cents": tot, "balanced": True}}


def _v_aia(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    its = d["items"]
    if not _shape_ok(its, {"item_no", "scheduled_value_cents", "prev_completed_cents", "this_period_cents", "stored_materials_cents"}):
        return _bad(tid, "bad_shape")
    rb, pc = _ib(d["retainage_bp"], 0, 5000), _ib(d["prior_certificates_cents"], 0, 10**12)
    if rb is None or pc is None or type(its) is not list or not (1 <= len(its) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    os_ = cs_ = rs_ = 0
    for x in its:
        ino = _tok(x["item_no"])
        sv, pv, tp, sm = _ib(x["scheduled_value_cents"], 1, 10**12), _ib(x["prev_completed_cents"], 0, 10**12), _ib(x["this_period_cents"], 0, 10**12), _ib(x["stored_materials_cents"], 0, 10**12)
        if ino is None or ino in seen or None in (sv, pv, tp, sm):
            return _bad(tid, "bad_value")
        assert sv is not None and pv is not None and tp is not None and sm is not None
        cs = pv + tp + sm
        if cs > sv:
            return _bad(tid, "bad_value")
        seen.add(ino)
        lr = _dec_even_int(cs * rb, 10000)
        os_ += sv; cs_ += cs; rs_ += lr
        rows.append({"item_no": ino, "completed_and_stored_cents": cs, "balance_to_finish_cents": sv - cs, "retainage_cents": lr})
    rows.sort(key=lambda r: r["item_no"])
    elr = cs_ - rs_
    return {"task_id": tid, "status": "valid", "g703_lines": rows, "original_contract_sum_cents": os_, "total_completed_and_stored_cents": cs_, "total_retainage_cents": rs_, "total_earned_less_retainage_cents": elr, "current_payment_due_cents": elr - pc, "balance_to_finish_including_retainage_cents": os_ - elr, "tieout_ok": elr + (os_ - elr) == os_}


def _v_ms(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ms = d["milestones"]
    if not _shape_ok(ms, {"milestone_id", "amount_cents", "earned", "signed_off", "billed_cents"}):
        return _bad(tid, "bad_shape")
    sow = _ib(d["sow_total_cents"], 1, 10**12)
    if sow is None or type(ms) is not list or not (1 <= len(ms) <= 32):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    bt = bn = eu = bl = sm = 0
    bi, ui, li = [], [], []
    for m in ms:
        mi, am, er, so, bc = _tok(m["milestone_id"]), _ib(m["amount_cents"], 1, 10**12), m["earned"], m["signed_off"], _ib(m["billed_cents"], 0, 10**12)
        if mi is None or mi in seen or am is None or type(er) is not bool or type(so) is not bool or bc is None or bc > am or (so and not er) or (bc > 0 and not so):
            return _bad(tid, "bad_value")
        seen.add(mi)
        sm += am; bt += bc
        if so:
            if am > bc:
                bn += am - bc; bi.append(mi)
        elif er:
            eu += am; ui.append(mi)
        else:
            bl += am; li.append(mi)
    if sm != sow:
        return _bad(tid, "bad_value")
    return {"task_id": tid, "status": "valid", "billed_total_cents": bt, "billable_now_cents": bn, "earned_unbilled_cents": eu, "remaining_backlog_cents": bl, "billable_milestone_ids": sorted(bi), "earned_unbilled_ids": sorted(ui), "backlog_ids": sorted(li), "tieout_ok": bt + bn + eu + bl == sow}


def _v_meter(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bs = d["brackets"]
    if not _shape_ok(bs, {"up_to_units", "unit_cents"}):
        return _bad(tid, "bad_shape")
    tu, iu = _ib(d["total_units"], 0, 10**9), _ib(d["included_units"], 0, 10**9)
    if tu is None or iu is None or type(bs) is not list or not (1 <= len(bs) <= 16):
        return _bad(tid, "bad_value")
    parsed = []
    pv = 0
    for idx, b in enumerate(bs):
        uc = _ib(b["unit_cents"], 0, 10**7)
        if uc is None:
            return _bad(tid, "bad_value")
        if idx == len(bs) - 1:
            if b["up_to_units"] is not None:
                return _bad(tid, "bad_value")
            parsed.append((None, uc))
        else:
            cp = _ib(b["up_to_units"], 1, 10**9)
            if cp is None or cp <= pv:
                return _bad(tid, "bad_value")
            pv = cp
            parsed.append((cp, uc))
    bill = tu - iu if tu > iu else 0
    rem, lo, ts, tc = bill, 0, [], 0
    for idx, (cp, uc) in enumerate(parsed):
        u = rem if cp is None else min(rem, cp - lo)
        if cp is not None:
            lo = cp
        rem -= u
        sub = u * uc
        tc += sub
        ts.append({"tier_index": idx, "units": u, "unit_cents": uc, "subtotal_cents": sub})
    return {"task_id": tid, "status": "valid", "billable_units": bill, "tiers": ts, "total_cents": tc, "tieout_ok": sum(t["units"] for t in ts) == bill and sum(t["subtotal_cents"] for t in ts) == tc}


def _v_pro(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cs, ce, cd = _dt(d["cycle_start"]), _dt(d["cycle_end_exclusive"]), _dt(d["change_date"])
    op, np = _ib(d["old_plan_cents"], 0, 10**10), _ib(d["new_plan_cents"], 0, 10**10)
    if None in (cs, ce, cd, op, np):
        return _bad(tid, "bad_value")
    assert cs is not None and ce is not None and cd is not None and op is not None and np is not None
    if not (cs < ce and cs <= cd <= ce):
        return _bad(tid, "bad_value")
    td, ud = (ce - cs).days, (cd - cs).days
    rd = td - ud
    cr, ch = _dec_even_int(op * rd, td), _dec_even_int(np * rd, td)
    return {"task_id": tid, "status": "valid", "total_days": td, "used_days": ud, "remaining_days": rd, "unused_credit_cents": cr, "new_charge_cents": ch, "net_delta_cents": ch - cr}


VERIFIERS = {
    "petty-cash-match": _v_petty,
    "fin-ap-retainage-holdback-sched": _v_ret,
    "fin-ap-lien-waiver-draw-gate": _v_lien,
    "fin-ap-po-tolerance-band-eval": _v_tol,
    "fin-ap-four-way-qc-inspection": _v_qc,
    "fin-ap-vendor-statement-tieout": _v_vstmt,
    "fin-ap-shortship-debit-memo": _v_short,
    "fin-ap-stale-check-void-escheat": _v_stale,
    "fin-ap-split-po-structuring": _v_split,
    "fin-ap-grni-accrual-aging": _v_grni,
    "fin-ap-consignment-pull-settle": _v_consign,
    "fin-ar-aia-g702-progress-bill": _v_aia,
    "fin-ar-milestone-unbilled-sched": _v_ms,
    "fin-ar-metered-graduated-bill": _v_meter,
    "fin-ar-midcycle-upgrade-prorate": _v_pro,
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
    allowed = req | OPT_BY_TASK.get(tid, frozenset())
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
    ap = argparse.ArgumentParser(description="Verify petty-cash-match output")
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
