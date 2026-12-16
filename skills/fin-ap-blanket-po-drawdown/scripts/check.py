#!/usr/bin/env python3
"""Independent verifier for fin-ap-blanket-po-drawdown (15 accounting & rollforward standards)."""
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
    "blanket_po": "fin-ap-blanket-po-drawdown",
    "vendor_deposit": "fin-ap-vendor-deposit-apply",
    "backup_withhold": "fin-ap-24pct-backup-withholding",
    "pcard_audit": "fin-ap-pcard-receipt-mcc-audit",
    "gsa_per_diem": "fin-ap-gsa-per-diem-cap-split",
    "utility_accrual": "fin-ap-utility-meter-accrual",
    "customs_7501": "fin-ap-customs-7501-broker-tie",
    "retail_chargeback": "fin-ap-retailer-chargeback-log",
    "parent_ar_rollup": "fin-ar-parent-child-stmt-rollup",
    "card_dispute": "fin-ar-chargeback-dispute-tie",
    "comm_clawback": "fin-ar-commission-clawback-calc",
    "unbilled_ar": "fin-ar-unbilled-ar-rollforward",
    "cust_deposit": "fin-ar-customer-deposit-roll",
    "gift_breakage": "fin-ar-gift-card-breakage-calc",
    "nsf_reinstate": "fin-ar-nsf-check-reinstatement",
}

REQ_BY_TASK: dict[str, frozenset[str]] = {
    "fin-ap-blanket-po-drawdown": frozenset({"cap_cents", "expiry_date", "invoiced_cents", "releases"}),
    "fin-ap-vendor-deposit-apply": frozenset({"opening_deposit_cents", "mode", "apply_bp", "invoices"}),
    "fin-ap-24pct-backup-withholding": frozenset({"invoices"}),
    "fin-ap-pcard-receipt-mcc-audit": frozenset({"receipt_threshold_cents", "banned_mccs", "charges", "receipts"}),
    "fin-ap-gsa-per-diem-cap-split": frozenset({"mie_cap_cents", "lodging_cap_cents", "days"}),
    "fin-ap-utility-meter-accrual": frozenset({"prior_bill_cents", "prior_days", "unbilled_days"}),
    "fin-ap-customs-7501-broker-tie": frozenset({"entered_value_cents", "duty_bp", "mpf_bp", "mpf_min_cents", "mpf_max_cents", "hmf_bp", "broker_fee_cents", "broker_invoice_cents"}),
    "fin-ap-retailer-chargeback-log": frozenset({"chargebacks"}),
    "fin-ar-parent-child-stmt-rollup": frozenset({"as_of_date", "hierarchy", "invoices"}),
    "fin-ar-chargeback-dispute-tie": frozenset({"opening_reserve_cents", "dispute_fee_cents", "disputes"}),
    "fin-ar-commission-clawback-calc": frozenset({"window_days", "mode", "deals"}),
    "fin-ar-unbilled-ar-rollforward": frozenset({"contracts"}),
    "fin-ar-customer-deposit-roll": frozenset({"accounts"}),
    "fin-ar-gift-card-breakage-calc": frozenset({"breakage_bp", "cohorts"}),
    "fin-ar-nsf-check-reinstatement": frozenset({"nsf_fee_cents", "receipts", "returned_ids"}),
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


def _is_mcc(v: Any) -> bool:
    return type(v) is str and len(v) == 4 and v.isascii() and v.isdigit()


def _dec_even(num: int, den: int) -> int:
    with localcontext() as ctx:
        ctx.prec = 100
        return int((Decimal(num) / Decimal(den)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def _shape_ok(rows: Any, keys: set[str], opt: set[str] | None = None) -> bool:
    if type(rows) is not list:
        return True
    allowed = keys if opt is None else (keys | opt)
    return all(type(r) is dict and keys <= set(r) <= allowed for r in rows)


def _dec_bp100(v: Any, hi_bp: int) -> int | None:
    if type(v) is int:
        return v * 100 if 0 <= v <= hi_bp else None
    if type(v) is float and math.isfinite(v):
        with localcontext() as ctx:
            ctx.prec = 100
            dv = Decimal(str(v)) * Decimal(100)
        iv = int(dv)
        if dv == iv and 0 <= iv <= hi_bp * 100:
            return iv
    return None


def _v_bpo(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rs = d["releases"]
    if not _shape_ok(rs, {"release_id", "release_date", "amount_cents"}):
        return _bad(tid, "bad_shape")
    cap, exp, inv = _ib(d["cap_cents"], 1, 10**12), _dt(d["expiry_date"]), _ib(d["invoiced_cents"], 0, 10**12)
    if cap is None or exp is None or inv is None or inv > cap or type(rs) is not list or not (1 <= len(rs) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    app, blk, cum = [], [], 0
    for r in rs:
        ri, rd, am = _tok(r["release_id"]), _dt(r["release_date"]), _ib(r["amount_cents"], 1, 10**12)
        if ri is None or ri in seen or rd is None or am is None:
            return _bad(tid, "bad_value")
        seen.add(ri)
        if rd > exp:
            blk.append({"release_id": ri, "reason": "expired"})
        elif cum + am > cap:
            blk.append({"release_id": ri, "reason": "exceeds_cap"})
        else:
            cum += am
            app.append(ri)
    eff = cum if cum >= inv else inv
    rem = cap - eff
    open_u = cum - inv if cum > inv else 0
    over_b = inv - cum if inv > cum else 0
    return {"task_id": tid, "status": "valid", "approved_releases": app, "blocked_releases": blk, "cumulative_released_cents": cum, "remaining_authority_cents": rem, "open_unbilled_commitment_cents": open_u, "overbilled_cents": over_b, "tieout_ok": (eff + rem == cap) and (inv + open_u - over_b == cum)}


def _v_vdep(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    invs = d["invoices"]
    if not _shape_ok(invs, {"invoice_id", "amount_cents"}):
        return _bad(tid, "bad_shape")
    op, md, bp = _ib(d["opening_deposit_cents"], 0, 10**12), d["mode"], _ib(d["apply_bp"], 1, 10000)
    if op is None or type(md) is not str or md not in ("full", "proportional") or bp is None or type(invs) is not list or not (1 <= len(invs) <= 32):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    rem, rows = op, []
    ti = ta = tc = 0
    for x in invs:
        ii, am = _tok(x["invoice_id"]), _ib(x["amount_cents"], 1, 10**12)
        if ii is None or ii in seen or am is None:
            return _bad(tid, "bad_value")
        seen.add(ii)
        tgt = am if md == "full" else _dec_even(am * bp, 10000)
        ap = min(rem, am, tgt)
        cd = am - ap
        rem -= ap
        ti += am; ta += ap; tc += cd
        rows.append({"invoice_id": ii, "invoice_cents": am, "deposit_applied_cents": ap, "cash_due_cents": cd, "remaining_deposit_cents": rem})
    return {"task_id": tid, "status": "valid", "schedule": rows, "total_invoiced_cents": ti, "total_applied_cents": ta, "total_cash_due_cents": tc, "ending_deposit_cents": rem, "tieout_ok": ta + tc == ti and op - ta == rem and rem >= 0}


def _v_bwh(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    invs = d["invoices"]
    if not _shape_ok(invs, {"invoice_id", "gross_cents"}):
        return _bad(tid, "bad_shape")
    if type(invs) is not list or not (1 <= len(invs) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    tg = tw = tn = 0
    for x in invs:
        ii, g = _tok(x["invoice_id"]), _ib(x["gross_cents"], 1, 10**12)
        if ii is None or ii in seen or g is None:
            return _bad(tid, "bad_value")
        seen.add(ii)
        wh = _dec_even(g * 24, 100)
        nt = g - wh
        tg += g; tw += wh; tn += nt
        rows.append({"invoice_id": ii, "gross_cents": g, "withholding_cents": wh, "net_vendor_cents": nt})
    rows.sort(key=lambda r: r["invoice_id"])
    return {"task_id": tid, "status": "valid", "lines": rows, "total_gross_cents": tg, "form_945_withholding_cents": tw, "total_net_vendor_cents": tn, "tieout_ok": tw + tn == tg}


def _v_pcard(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    chs, rcs = d["charges"], d["receipts"]
    if not _shape_ok(chs, {"tx_id", "merchant", "date", "amount_cents", "mcc"}) or not _shape_ok(rcs, {"receipt_id", "merchant", "date", "amount_cents"}, {"itemized"}):
        return _bad(tid, "bad_shape")
    th, bm = _ib(d["receipt_threshold_cents"], 0, 10**9), d["banned_mccs"]
    if th is None or type(bm) is not list or len(bm) > 64 or type(chs) is not list or type(rcs) is not list or not (1 <= len(chs) <= 64) or len(rcs) > 64:
        return _bad(tid, "bad_value")
    if any(not _is_mcc(m) for m in bm):
        return _bad(tid, "bad_value")
    bset = set(bm)
    sr: set[str] = set()
    rmap: dict[tuple[str, str, int], int] = {}
    for r in rcs:
        ri, mr, rd, am = _tok(r["receipt_id"]), _tok(r["merchant"]), _dt(r["date"]), _ib(r["amount_cents"], 1, 10**9)
        itm = r.get("itemized", True)
        if ri is None or ri in sr or mr is None or rd is None or am is None or type(itm) is not bool:
            return _bad(tid, "bad_value")
        sr.add(ri)
        if itm:
            k = (mr, r["date"], am)
            rmap[k] = rmap.get(k, 0) + 1
    sc: set[str] = set()
    crows = []
    for c in chs:
        tx, mr, cd, am, mc = _tok(c["tx_id"]), _tok(c["merchant"]), _dt(c["date"]), _ib(c["amount_cents"], 1, 10**9), c["mcc"]
        if tx is None or tx in sc or mr is None or cd is None or am is None or not _is_mcc(mc):
            return _bad(tid, "bad_value")
        sc.add(tx)
        crows.append((tx, mr, c["date"], am, mc))
    crows.sort(key=lambda t: t[0])
    miss, btx, tot = [], [], 0
    for tx, mr, cds, am, mc in crows:
        tot += am
        if mc in bset:
            btx.append(tx)
        k = (mr, cds, am)
        if rmap.get(k, 0) > 0:
            rmap[k] -= 1
        elif am >= th:
            miss.append(tx)
    return {"task_id": tid, "status": "valid", "total_charges_cents": tot, "missing_receipt_tx_ids": miss, "banned_mcc_tx_ids": btx, "pass_all": not miss and not btx}


def _v_gsa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ds = d["days"]
    if not _shape_ok(ds, {"day_no", "claimed_mie_cents", "claimed_lodging_cents"}, {"mie_cap_cents", "lodging_cap_cents"}):
        return _bad(tid, "bad_shape")
    mc, lc = _ib(d["mie_cap_cents"], 1, 10**6), _ib(d["lodging_cap_cents"], 0, 10**7)
    if mc is None or lc is None or type(ds) is not list or not (1 <= len(ds) <= 60):
        return _bad(tid, "bad_value")
    seen: set[int] = set()
    rows = []
    for x in ds:
        dn, cm, cl = _ib(x["day_no"], 1, 60), _ib(x["claimed_mie_cents"], 0, 10**7), _ib(x["claimed_lodging_cents"], 0, 10**7)
        dmc = _ib(x["mie_cap_cents"], 1, 10**6) if "mie_cap_cents" in x else mc
        dlc = _ib(x["lodging_cap_cents"], 0, 10**7) if "lodging_cap_cents" in x else lc
        if dn is None or dn in seen or cm is None or cl is None or dmc is None or dlc is None:
            return _bad(tid, "bad_value")
        seen.add(dn)
        rows.append((dn, cm, cl, dmc, dlc))
    if seen != set(range(1, len(rows) + 1)):
        return _bad(tid, "bad_value")
    rows.sort()
    out = []
    tcl = tacc = texc = 0
    for idx, (dn, cm, cl, dmc, dlc) in enumerate(rows):
        cap = _dec_even(dmc * 3, 4) if (idx == 0 or idx == len(rows) - 1) else dmc
        am, al = min(cm, cap), min(cl, dlc)
        em, el = cm - am, cl - al
        tcl += cm + cl; tacc += am + al; texc += em + el
        out.append({"day_no": dn, "mie_cap_applied_cents": cap, "accountable_cents": am + al, "excess_taxable_cents": em + el})
    return {"task_id": tid, "status": "valid", "days": out, "total_claimed_cents": tcl, "total_accountable_cents": tacc, "total_excess_taxable_cents": texc, "tieout_ok": tacc + texc == tcl}


def _v_util(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    multi = "prior_bills" in d
    if multi and not _shape_ok(d["prior_bills"], {"bill_cents", "days"}):
        return _bad(tid, "bad_shape")
    ud = _ib(d["unbilled_days"], 0, 366)
    inc = d.get("include_daily_rate", False)
    if ud is None or ("include_daily_rate" in d and type(inc) is not bool):
        return _bad(tid, "bad_value")
    if multi:
        pbs = d["prior_bills"]
        if type(pbs) is not list or not (1 <= len(pbs) <= 24):
            return _bad(tid, "bad_value")
        tb = td = 0
        for row in pbs:
            bc, dy = _ib(row["bill_cents"], 1, 10**11), _ib(row["days"], 1, 366)
            if bc is None or dy is None:
                return _bad(tid, "bad_value")
            tb += bc; td += dy
    else:
        pb, pd = _ib(d["prior_bill_cents"], 1, 10**11), _ib(d["prior_days"], 1, 366)
        if pb is None or pd is None:
            return _bad(tid, "bad_value")
        tb, td = pb, pd
    ac = _dec_even(tb * ud, td)
    g = math.gcd(tb, td)
    rate_s = f"{tb // g}/{td // g}"
    out: dict[str, Any] = {"task_id": tid, "status": "valid", "accrual_cents": ac, "period_end_je": {"debit_utility_expense_cents": ac, "credit_accrued_utilities_cents": ac, "balanced": True}, "reversal_je": {"debit_accrued_utilities_cents": ac, "credit_utility_expense_cents": ac, "balanced": True}}
    if multi:
        out["trailing_bill_cents"] = tb
        out["trailing_days"] = td
        out["daily_rate_cents_exact"] = rate_s
    elif inc:
        out["daily_rate_cents_exact"] = rate_s
    return out


def _v_c7501(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ev, db, mb, mn, mx, hb, bf, bi = (
        _ib(d["entered_value_cents"], 1, 10**12), _dec_bp100(d["duty_bp"], 10000),
        _dec_bp100(d["mpf_bp"], 1000), _ib(d["mpf_min_cents"], 0, 10**8),
        _ib(d["mpf_max_cents"], 0, 10**8), _dec_bp100(d["hmf_bp"], 1000),
        _ib(d["broker_fee_cents"], 0, 10**9), _ib(d["broker_invoice_cents"], 0, 10**12),
    )
    if None in (ev, db, mb, mn, mx, hb, bf, bi):
        return _bad(tid, "bad_value")
    assert ev is not None and db is not None and mb is not None and mn is not None and mx is not None and hb is not None and bf is not None and bi is not None
    if mn > mx:
        return _bad(tid, "bad_value")
    du = _dec_even(ev * db, 1000000)
    mp = 0 if mb == 0 else min(mx, max(mn, _dec_even(ev * mb, 1000000)))
    hm = _dec_even(ev * hb, 1000000)
    cp = du + mp + hm + bf
    return {"task_id": tid, "status": "valid", "duty_cents": du, "mpf_cents": mp, "hmf_cents": hm, "broker_fee_cents": bf, "computed_total_cents": cp, "variance_cents": bi - cp, "tieout_ok": bi == cp}


def _v_rcb(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cbs = d["chargebacks"]
    if not _shape_ok(cbs, {"cb_id", "claim_type", "amount_cents", "po_due_day", "pod_day", "asn_sent_before_delivery"}):
        return _bad(tid, "bad_shape")
    if type(cbs) is not list or not (1 <= len(cbs) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    vi, di = [], []
    vc = dc = 0
    for c in cbs:
        ci, ct, am, du, pd, an = _tok(c["cb_id"]), c["claim_type"], _ib(c["amount_cents"], 1, 10**10), _ib(c["po_due_day"], 0, 10**6), _ib(c["pod_day"], 0, 10**6), c["asn_sent_before_delivery"]
        if ci is None or ci in seen or type(ct) is not str or ct not in ("late_otif", "missing_asn") or None in (am, du, pd) or type(an) is not bool:
            return _bad(tid, "bad_value")
        assert am is not None and du is not None and pd is not None
        seen.add(ci)
        if (pd > du) if ct == "late_otif" else (not an):
            vi.append(ci); vc += am
        else:
            di.append(ci); dc += am
    return {"task_id": tid, "status": "valid", "valid_allowance_ids": sorted(vi), "disputable_ids": sorted(di), "valid_allowance_cents": vc, "disputable_cents": dc, "total_deductions_cents": vc + dc}


def _v_par(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    hr, invs = d["hierarchy"], d["invoices"]
    if not _shape_ok(hr, {"child_id", "parent_id"}) or not _shape_ok(invs, {"invoice_id", "child_id", "due_date", "open_cents"}):
        return _bad(tid, "bad_shape")
    aod = _dt(d["as_of_date"])
    if aod is None or type(hr) is not list or type(invs) is not list or not (1 <= len(hr) <= 64) or not (1 <= len(invs) <= 64):
        return _bad(tid, "bad_value")
    c2p: dict[str, str] = {}
    for x in hr:
        ch, pr = _tok(x["child_id"]), _tok(x["parent_id"])
        if ch is None or ch in c2p or pr is None:
            return _bad(tid, "bad_value")
        c2p[ch] = pr
    root_of: dict[str, str] = {}
    for node in c2p:
        path: list[str] = []
        seen_n: set[str] = set()
        cur = node
        while cur in c2p and c2p[cur] != cur:
            if cur in seen_n:
                return _bad(tid, "bad_value")
            seen_n.add(cur)
            path.append(cur)
            cur = c2p[cur]
        root_of[node] = cur
    si: set[str] = set()
    bp: dict[str, dict[str, Any]] = {}
    tot = 0
    for x in invs:
        ii, ch, dd, am = _tok(x["invoice_id"]), _tok(x["child_id"]), _dt(x["due_date"]), _ib(x["open_cents"], 1, 10**12)
        if ii is None or ii in si or ch is None or ch not in root_of or dd is None or am is None:
            return _bad(tid, "bad_value")
        si.add(ii)
        pr = root_of[ch]
        rec = bp.setdefault(pr, {"parent_id": pr, "total_cents": 0, "b_0_30": 0, "b_31_60": 0, "b_61_90": 0, "b_over_90": 0, "invoice_ids": []})
        age = max(0, (aod - dd).days)
        rec["total_cents"] += am
        rec["b_0_30" if age <= 30 else ("b_31_60" if age <= 60 else ("b_61_90" if age <= 90 else "b_over_90"))] += am
        rec["invoice_ids"].append(ii)
        tot += am
    stmts = []
    for pr in sorted(bp):
        bp[pr]["invoice_ids"].sort()
        stmts.append(bp[pr])
    return {"task_id": tid, "status": "valid", "statements": stmts, "grand_total_cents": tot, "invoice_count": len(si), "bijection_ok": sum(len(s["invoice_ids"]) for s in stmts) == len(si)}


def _v_cd(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    dps = d["disputes"]
    if not _shape_ok(dps, {"dispute_id", "amount_cents", "outcome"}, {"in_opening_reserve"}):
        return _bad(tid, "bad_shape")
    op, fe = _ib(d["opening_reserve_cents"], 0, 10**12), _ib(d["dispute_fee_cents"], 0, 10**6)
    if op is None or fe is None or type(dps) is not list or not (1 <= len(dps) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    oc_sum = {"opened": 0, "represented": 0, "won": 0, "lost": 0}
    op_clm = add_r = rel_r = new_c = 0
    for x in dps:
        di, am, oc = _tok(x["dispute_id"]), _ib(x["amount_cents"], 1, 10**10), x["outcome"]
        iop = x.get("in_opening_reserve", False)
        if di is None or di in seen or am is None or type(oc) is not str or oc not in oc_sum or type(iop) is not bool:
            return _bad(tid, "bad_value")
        seen.add(di)
        oc_sum[oc] += am
        if iop:
            op_clm += am
            if oc in ("won", "lost"):
                rel_r += am
        else:
            new_c += 1
            if oc in ("opened", "represented"):
                add_r += am
    if op_clm > op:
        return _bad(tid, "bad_value")
    ft = fe * new_c
    pd = oc_sum["lost"] + ft
    return {"task_id": tid, "status": "valid", "opened_cents": oc_sum["opened"], "represented_cents": oc_sum["represented"], "won_cents": oc_sum["won"], "lost_cents": oc_sum["lost"], "dispute_fees_cents": ft, "ending_reserve_cents": op + add_r - rel_r, "processor_deduction_cents": pd, "journal_entry": {"debit_chargeback_loss_cents": oc_sum["lost"], "debit_dispute_fee_expense_cents": ft, "credit_processor_clearing_cents": pd, "balanced": oc_sum["lost"] + ft == pd}}


def _v_cb(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    dls = d["deals"]
    if not _shape_ok(dls, {"deal_id", "rep_id", "commission_cents", "days_active"}):
        return _bad(tid, "bad_shape")
    wn, md = _ib(d["window_days"], 1, 730), d["mode"]
    if wn is None or type(md) is not str or md not in ("full", "prorated") or type(dls) is not list or not (1 <= len(dls) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    by_r: dict[str, int] = {}
    rows, tot = [], 0
    for x in dls:
        di, ri, cc, da = _tok(x["deal_id"]), _tok(x["rep_id"]), _ib(x["commission_cents"], 1, 10**10), _ib(x["days_active"], 0, 3650)
        if di is None or di in seen or ri is None or cc is None or da is None:
            return _bad(tid, "bad_value")
        seen.add(di)
        cb = 0 if da >= wn else (cc if md == "full" else _dec_even(cc * (wn - da), wn))
        tot += cb
        by_r[ri] = by_r.get(ri, 0) + cb
        rows.append({"deal_id": di, "rep_id": ri, "clawback_cents": cb, "triggered": da < wn})
    rows.sort(key=lambda r: r["deal_id"])
    return {"task_id": tid, "status": "valid", "deals": rows, "clawback_by_rep": dict(sorted(by_r.items())), "total_clawback_cents": tot}


def _v_uar(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cs = d["contracts"]
    if not _shape_ok(cs, {"contract_id", "opening_cents", "earned_cents", "billed_cents"}):
        return _bad(tid, "bad_shape")
    if type(cs) is not list or not (1 <= len(cs) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    to = te = tb = tend = 0
    for c in cs:
        ci, op, er, bl = _tok(c["contract_id"]), _ib(c["opening_cents"], 0, 10**12), _ib(c["earned_cents"], 0, 10**12), _ib(c["billed_cents"], 0, 10**12)
        if ci is None or ci in seen or None in (op, er, bl):
            return _bad(tid, "bad_value")
        assert op is not None and er is not None and bl is not None
        end = op + er - bl
        if end < 0:
            return _bad(tid, "bad_value")
        seen.add(ci)
        to += op; te += er; tb += bl; tend += end
        rows.append({"contract_id": ci, "ending_cents": end})
    rows.sort(key=lambda r: r["contract_id"])
    return {"task_id": tid, "status": "valid", "contracts": rows, "total_opening_cents": to, "total_earned_cents": te, "total_billed_cents": tb, "total_ending_cents": tend, "tieout_ok": to + te - tb == tend}


def _v_cdep(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ac = d["accounts"]
    if not _shape_ok(ac, {"account_id", "opening_cents", "new_deposits_cents", "applied_cents", "refunded_cents"}):
        return _bad(tid, "bad_shape")
    if type(ac) is not list or not (1 <= len(ac) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    to = tn = ta = tr = tend = 0
    for a in ac:
        ai, op, nw, ap, rf = _tok(a["account_id"]), _ib(a["opening_cents"], 0, 10**12), _ib(a["new_deposits_cents"], 0, 10**12), _ib(a["applied_cents"], 0, 10**12), _ib(a["refunded_cents"], 0, 10**12)
        if ai is None or ai in seen or None in (op, nw, ap, rf):
            return _bad(tid, "bad_value")
        assert op is not None and nw is not None and ap is not None and rf is not None
        end = op + nw - ap - rf
        if end < 0:
            return _bad(tid, "bad_value")
        seen.add(ai)
        to += op; tn += nw; ta += ap; tr += rf; tend += end
        rows.append({"account_id": ai, "ending_liability_cents": end})
    rows.sort(key=lambda r: r["account_id"])
    return {"task_id": tid, "status": "valid", "accounts": rows, "total_opening_cents": to, "total_new_deposits_cents": tn, "total_applied_cents": ta, "total_refunded_cents": tr, "total_ending_liability_cents": tend, "tieout_ok": to + tn - ta - tr == tend}


def _v_gb(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cs = d["cohorts"]
    if not _shape_ok(cs, {"cohort_id", "issued_cents", "prior_redeemed_cents", "current_redeemed_cents", "prior_breakage_cents"}):
        return _bad(tid, "bad_shape")
    bp = _ib(d["breakage_bp"], 0, 5000)
    if bp is None or type(cs) is not list or not (1 <= len(cs) <= 32):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    rows = []
    tcb = tel = 0
    for c in cs:
        ci, iss, pr, cr, pb = _tok(c["cohort_id"]), _ib(c["issued_cents"], 1, 10**12), _ib(c["prior_redeemed_cents"], 0, 10**12), _ib(c["current_redeemed_cents"], 0, 10**12), _ib(c["prior_breakage_cents"], 0, 10**12)
        if ci is None or ci in seen or None in (iss, pr, cr, pb):
            return _bad(tid, "bad_value")
        assert iss is not None and pr is not None and cr is not None and pb is not None
        cred = pr + cr
        if cred > iss or pr + pb > iss or cred + pb > iss:
            return _bad(tid, "bad_value")
        seen.add(ci)
        ctgt = _dec_even(cred * bp, 10000 - bp)
        cbr = min(iss - cred, max(pb, ctgt))
        curb = cbr - pb
        el = iss - cred - cbr
        tcb += curb; tel += el
        rows.append({"cohort_id": ci, "current_breakage_cents": curb, "cumulative_breakage_cents": cbr, "ending_liability_cents": el})
    rows.sort(key=lambda r: r["cohort_id"])
    return {"task_id": tid, "status": "valid", "cohorts": rows, "total_current_breakage_cents": tcb, "total_ending_liability_cents": tel, "non_negative_ok": all(r["ending_liability_cents"] >= 0 for r in rows)}


def _v_nsf(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rs = d["receipts"]
    if not _shape_ok(rs, {"receipt_id", "invoice_id", "amount_cents"}):
        return _bad(tid, "bad_shape")
    fe, ret = _ib(d["nsf_fee_cents"], 0, 10**6), d["returned_ids"]
    if fe is None or type(rs) is not list or type(ret) is not list or not (1 <= len(rs) <= 64) or not (1 <= len(ret) <= 64):
        return _bad(tid, "bad_value")
    rm: dict[str, tuple[str, int]] = {}
    for r in rs:
        ri, ii, am = _tok(r["receipt_id"]), _tok(r["invoice_id"]), _ib(r["amount_cents"], 1, 10**12)
        if ri is None or ri in rm or ii is None or am is None:
            return _bad(tid, "bad_value")
        rm[ri] = (ii, am)
    sr: set[str] = set()
    invs, bdeb = [], 0
    for x in ret:
        ri = _tok(x)
        if ri is None or ri in sr or ri not in rm:
            return _bad(tid, "bad_value")
        sr.add(ri)
        invs.append(rm[ri][0]); bdeb += rm[ri][1]
    ft = fe * len(sr)
    ar = bdeb + ft
    return {"task_id": tid, "status": "valid", "reinstated_invoice_ids": sorted(set(invs)), "bank_debit_cents": bdeb, "nsf_fee_total_cents": ft, "total_ar_reinstated_cents": ar, "journal_entry": {"debit_ar_cents": ar, "credit_cash_cents": bdeb, "credit_nsf_fee_income_cents": ft, "balanced": ar == bdeb + ft}}


VERIFIERS = {
    "fin-ap-blanket-po-drawdown": _v_bpo,
    "fin-ap-vendor-deposit-apply": _v_vdep,
    "fin-ap-24pct-backup-withholding": _v_bwh,
    "fin-ap-pcard-receipt-mcc-audit": _v_pcard,
    "fin-ap-gsa-per-diem-cap-split": _v_gsa,
    "fin-ap-utility-meter-accrual": _v_util,
    "fin-ap-customs-7501-broker-tie": _v_c7501,
    "fin-ap-retailer-chargeback-log": _v_rcb,
    "fin-ar-parent-child-stmt-rollup": _v_par,
    "fin-ar-chargeback-dispute-tie": _v_cd,
    "fin-ar-commission-clawback-calc": _v_cb,
    "fin-ar-unbilled-ar-rollforward": _v_uar,
    "fin-ar-customer-deposit-roll": _v_cdep,
    "fin-ar-gift-card-breakage-calc": _v_gb,
    "fin-ar-nsf-check-reinstatement": _v_nsf,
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
    if tid == "fin-ap-utility-meter-accrual":
        if payload is None:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": ["prior_bill_cents", "prior_days", "unbilled_days"]}
        if type(payload) is not dict or not set(payload).issubset({"prior_bill_cents", "prior_days", "prior_bills", "unbilled_days", "include_daily_rate"}):
            return tid, _bad(tid, "bad_shape")
        if "prior_bills" in payload and ("prior_bill_cents" in payload or "prior_days" in payload):
            return tid, _bad(tid, "bad_shape")
        req_u = ("prior_bills", "unbilled_days") if "prior_bills" in payload else ("prior_bill_cents", "prior_days", "unbilled_days")
        missing = sorted(k for k in req_u if k not in payload or payload[k] is None)
        if missing:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
        return tid, VERIFIERS[tid](tid, payload)
    req = REQ_FIELDS[tid] if False else REQ_BY_TASK[tid]
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(req):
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
    ap = argparse.ArgumentParser(description="Verify fin-ap-blanket-po-drawdown output")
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
