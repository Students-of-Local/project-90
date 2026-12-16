#!/usr/bin/env python3
"""Deterministic renderer for fin-ap-blanket-po-drawdown (15 accounting & rollforward standards)."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

ROUTE_MAP: dict[str, str] = {
    "fin-ap-blanket-po-drawdown": "blanket_po",
    "fin-ap-vendor-deposit-apply": "vendor_deposit",
    "fin-ap-24pct-backup-withholding": "backup_withhold",
    "fin-ap-pcard-receipt-mcc-audit": "pcard_audit",
    "fin-ap-gsa-per-diem-cap-split": "gsa_per_diem",
    "fin-ap-utility-meter-accrual": "utility_accrual",
    "fin-ap-customs-7501-broker-tie": "customs_7501",
    "fin-ap-retailer-chargeback-log": "retail_chargeback",
    "fin-ar-parent-child-stmt-rollup": "parent_ar_rollup",
    "fin-ar-chargeback-dispute-tie": "card_dispute",
    "fin-ar-commission-clawback-calc": "comm_clawback",
    "fin-ar-unbilled-ar-rollforward": "unbilled_ar",
    "fin-ar-customer-deposit-roll": "cust_deposit",
    "fin-ar-gift-card-breakage-calc": "gift_breakage",
    "fin-ar-nsf-check-reinstatement": "nsf_reinstate",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "fin-ap-blanket-po-drawdown": ("cap_cents", "expiry_date", "invoiced_cents", "releases"),
    "fin-ap-vendor-deposit-apply": ("opening_deposit_cents", "mode", "apply_bp", "invoices"),
    "fin-ap-24pct-backup-withholding": ("invoices",),
    "fin-ap-pcard-receipt-mcc-audit": ("receipt_threshold_cents", "banned_mccs", "charges", "receipts"),
    "fin-ap-gsa-per-diem-cap-split": ("mie_cap_cents", "lodging_cap_cents", "days"),
    "fin-ap-utility-meter-accrual": ("prior_bill_cents", "prior_days", "unbilled_days"),
    "fin-ap-customs-7501-broker-tie": ("entered_value_cents", "duty_bp", "mpf_bp", "mpf_min_cents", "mpf_max_cents", "hmf_bp", "broker_fee_cents", "broker_invoice_cents"),
    "fin-ap-retailer-chargeback-log": ("chargebacks",),
    "fin-ar-parent-child-stmt-rollup": ("as_of_date", "hierarchy", "invoices"),
    "fin-ar-chargeback-dispute-tie": ("opening_reserve_cents", "dispute_fee_cents", "disputes"),
    "fin-ar-commission-clawback-calc": ("window_days", "mode", "deals"),
    "fin-ar-unbilled-ar-rollforward": ("contracts",),
    "fin-ar-customer-deposit-roll": ("accounts",),
    "fin-ar-gift-card-breakage-calc": ("breakage_bp", "cohorts"),
    "fin-ar-nsf-check-reinstatement": ("nsf_fee_cents", "receipts", "returned_ids"),
}

_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$", re.ASCII)
_MCC_RE = re.compile(r"^\d{4}$", re.ASCII)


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
    return v if all(0x21 <= ord(c) <= 0x7E for c in v) else None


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


def _round_even_int(f: Fraction) -> int:
    neg = f < 0
    af = -f if neg else f
    q, rem = divmod(af.numerator, af.denominator)
    twice = rem * 2
    if twice > af.denominator or (twice == af.denominator and q % 2 == 1):
        q += 1
    return -q if neg else q


def _rows_shape_ok(rows: Any, keys: set[str], opt: set[str] | None = None) -> bool:
    if type(rows) is not list:
        return True
    allowed = keys if opt is None else (keys | opt)
    return all(type(r) is dict and keys.issubset(r) and set(r).issubset(allowed) for r in rows)


def _bp100(v: Any, hi_bp: int) -> int | None:
    if type(v) is int:
        return v * 100 if 0 <= v <= hi_bp else None
    if type(v) is float and math.isfinite(v):
        f = Fraction(str(v)) * 100
        if f.denominator == 1 and 0 <= f.numerator <= hi_bp * 100:
            return f.numerator
    return None


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    if tid == "fin-ap-utility-meter-accrual":
        if payload is None:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["prior_bill_cents", "prior_days", "unbilled_days"]}
        if type(payload) is not dict or not set(payload).issubset({"prior_bill_cents", "prior_days", "prior_bills", "unbilled_days", "include_daily_rate"}):
            return _inv(tid, "bad_shape")
        if "prior_bills" in payload and ("prior_bill_cents" in payload or "prior_days" in payload):
            return _inv(tid, "bad_shape")
        req_u = ("prior_bills", "unbilled_days") if "prior_bills" in payload else ("prior_bill_cents", "prior_days", "unbilled_days")
        missing = sorted(k for k in req_u if k not in payload or payload[k] is None)
        if missing:
            return {"task_id": tid, "status": "needs_more_data", "missing": missing}
        return None
    req = REQ_FIELDS[tid]
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(req):
        return _inv(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return None


# 1. fin-ap-blanket-po-drawdown
def _blanket_po(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rels = d["releases"]
    if not _rows_shape_ok(rels, {"release_id", "release_date", "amount_cents"}):
        return _inv(tid, "bad_shape")
    cap = _int_in(d["cap_cents"], 1, 10**12)
    exp = _iso_date(d["expiry_date"])
    invoiced = _int_in(d["invoiced_cents"], 0, 10**12)
    if cap is None or exp is None or invoiced is None or invoiced > cap or type(rels) is not list or not (1 <= len(rels) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    approved: list[str] = []
    blocked: list[dict[str, str]] = []
    cum_rel = 0
    for r in rels:
        rid = _tok(r["release_id"])
        rdt = _iso_date(r["release_date"])
        amt = _int_in(r["amount_cents"], 1, 10**12)
        if rid is None or rid in seen or rdt is None or amt is None:
            return _inv(tid, "bad_value")
        seen.add(rid)
        if rdt > exp:
            blocked.append({"release_id": rid, "reason": "expired"})
        elif cum_rel + amt > cap:
            blocked.append({"release_id": rid, "reason": "exceeds_cap"})
        else:
            cum_rel += amt
            approved.append(rid)
    rem_auth = cap - max(cum_rel, invoiced)
    open_unbilled = max(0, cum_rel - invoiced)
    overbilled = max(0, invoiced - cum_rel)
    return {
        "task_id": tid, "status": "valid",
        "approved_releases": approved, "blocked_releases": blocked,
        "cumulative_released_cents": cum_rel, "remaining_authority_cents": rem_auth,
        "open_unbilled_commitment_cents": open_unbilled,
        "overbilled_cents": overbilled,
        "tieout_ok": (max(cum_rel, invoiced) + rem_auth == cap) and (invoiced + open_unbilled - overbilled == cum_rel),
    }


# 2. fin-ap-vendor-deposit-apply
def _vendor_deposit(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    invs = d["invoices"]
    if not _rows_shape_ok(invs, {"invoice_id", "amount_cents"}):
        return _inv(tid, "bad_shape")
    op = _int_in(d["opening_deposit_cents"], 0, 10**12)
    mode = d["mode"]
    bp = _int_in(d["apply_bp"], 1, 10000)
    if op is None or type(mode) is not str or mode not in ("full", "proportional") or bp is None or type(invs) is not list or not (1 <= len(invs) <= 32):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rem = op
    sched: list[dict[str, Any]] = []
    tot_inv = tot_app = tot_cash = 0
    for inv in invs:
        iid = _tok(inv["invoice_id"])
        amt = _int_in(inv["amount_cents"], 1, 10**12)
        if iid is None or iid in seen or amt is None:
            return _inv(tid, "bad_value")
        seen.add(iid)
        target = amt if mode == "full" else _round_even_int(Fraction(amt * bp, 10000))
        applied = min(rem, amt, target)
        cash_due = amt - applied
        rem -= applied
        tot_inv += amt
        tot_app += applied
        tot_cash += cash_due
        sched.append({
            "invoice_id": iid, "invoice_cents": amt,
            "deposit_applied_cents": applied, "cash_due_cents": cash_due,
            "remaining_deposit_cents": rem,
        })
    return {
        "task_id": tid, "status": "valid",
        "schedule": sched, "total_invoiced_cents": tot_inv,
        "total_applied_cents": tot_app, "total_cash_due_cents": tot_cash,
        "ending_deposit_cents": rem,
        "tieout_ok": (tot_app + tot_cash == tot_inv) and (op - tot_app == rem) and rem >= 0,
    }


# 3. fin-ap-24pct-backup-withholding
def _backup_withhold(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    invs = d["invoices"]
    if not _rows_shape_ok(invs, {"invoice_id", "gross_cents"}):
        return _inv(tid, "bad_shape")
    if type(invs) is not list or not (1 <= len(invs) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tot_g = tot_w = tot_n = 0
    for inv in invs:
        iid = _tok(inv["invoice_id"])
        g = _int_in(inv["gross_cents"], 1, 10**12)
        if iid is None or iid in seen or g is None:
            return _inv(tid, "bad_value")
        seen.add(iid)
        wh = _round_even_int(Fraction(g * 24, 100))
        net = g - wh
        tot_g += g
        tot_w += wh
        tot_n += net
        rows.append({"invoice_id": iid, "gross_cents": g, "withholding_cents": wh, "net_vendor_cents": net})
    rows.sort(key=lambda x: x["invoice_id"])
    return {
        "task_id": tid, "status": "valid",
        "lines": rows, "total_gross_cents": tot_g,
        "form_945_withholding_cents": tot_w, "total_net_vendor_cents": tot_n,
        "tieout_ok": (tot_w + tot_n) == tot_g,
    }


# 4. fin-ap-pcard-receipt-mcc-audit
def _pcard_audit(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    chs, rcs = d["charges"], d["receipts"]
    if not _rows_shape_ok(chs, {"tx_id", "merchant", "date", "amount_cents", "mcc"}) or not _rows_shape_ok(rcs, {"receipt_id", "merchant", "date", "amount_cents"}, {"itemized"}):
        return _inv(tid, "bad_shape")
    thr = _int_in(d["receipt_threshold_cents"], 0, 10**9)
    bm = d["banned_mccs"]
    if thr is None or type(bm) is not list or len(bm) > 64 or type(chs) is not list or type(rcs) is not list or not (1 <= len(chs) <= 64) or len(rcs) > 64:
        return _inv(tid, "bad_value")
    banned: set[str] = set()
    for m in bm:
        if type(m) is not str or not _MCC_RE.fullmatch(m):
            return _inv(tid, "bad_value")
        banned.add(m)
    seen_r: set[str] = set()
    pool: Counter[tuple[str, str, int]] = Counter()
    for r in rcs:
        rid = _tok(r["receipt_id"])
        mer = _tok(r["merchant"])
        rdt = _iso_date(r["date"])
        amt = _int_in(r["amount_cents"], 1, 10**9)
        itemized = r.get("itemized", True)
        if rid is None or rid in seen_r or mer is None or rdt is None or amt is None or type(itemized) is not bool:
            return _inv(tid, "bad_value")
        seen_r.add(rid)
        if itemized:
            pool[(mer, r["date"], amt)] += 1
    seen_c: set[str] = set()
    parsed_c: list[tuple[str, str, str, int, str]] = []
    for c in chs:
        tx = _tok(c["tx_id"])
        mer = _tok(c["merchant"])
        cdt = _iso_date(c["date"])
        amt = _int_in(c["amount_cents"], 1, 10**9)
        mcc = c["mcc"]
        if tx is None or tx in seen_c or mer is None or cdt is None or amt is None or type(mcc) is not str or not _MCC_RE.fullmatch(mcc):
            return _inv(tid, "bad_value")
        seen_c.add(tx)
        parsed_c.append((tx, mer, c["date"], amt, mcc))
    parsed_c.sort(key=lambda x: x[0])
    miss_rcpt: list[str] = []
    banned_tx: list[str] = []
    tot_c = 0
    for tx, mer, cdt_s, amt, mcc in parsed_c:
        tot_c += amt
        if mcc in banned:
            banned_tx.append(tx)
        key = (mer, cdt_s, amt)
        if pool[key] > 0:
            pool[key] -= 1
        elif amt >= thr:
            miss_rcpt.append(tx)
    return {
        "task_id": tid, "status": "valid",
        "total_charges_cents": tot_c, "missing_receipt_tx_ids": miss_rcpt,
        "banned_mcc_tx_ids": banned_tx, "pass_all": not miss_rcpt and not banned_tx,
    }


# 5. fin-ap-gsa-per-diem-cap-split
def _gsa_per_diem(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    days = d["days"]
    if not _rows_shape_ok(days, {"day_no", "claimed_mie_cents", "claimed_lodging_cents"}, {"mie_cap_cents", "lodging_cap_cents"}):
        return _inv(tid, "bad_shape")
    mc = _int_in(d["mie_cap_cents"], 1, 10**6)
    lc = _int_in(d["lodging_cap_cents"], 0, 10**7)
    if mc is None or lc is None or type(days) is not list or not (1 <= len(days) <= 60):
        return _inv(tid, "bad_value")
    seen: set[int] = set()
    parsed: list[tuple[int, int, int, int, int]] = []
    for dy in days:
        dn = _int_in(dy["day_no"], 1, 60)
        cm = _int_in(dy["claimed_mie_cents"], 0, 10**7)
        cl = _int_in(dy["claimed_lodging_cents"], 0, 10**7)
        dmc = _int_in(dy["mie_cap_cents"], 1, 10**6) if "mie_cap_cents" in dy else mc
        dlc = _int_in(dy["lodging_cap_cents"], 0, 10**7) if "lodging_cap_cents" in dy else lc
        if dn is None or dn in seen or cm is None or cl is None or dmc is None or dlc is None:
            return _inv(tid, "bad_value")
        seen.add(dn)
        parsed.append((dn, cm, cl, dmc, dlc))
    if seen != set(range(1, len(parsed) + 1)):
        return _inv(tid, "bad_value")
    parsed.sort()
    n = len(parsed)
    out_days: list[dict[str, int]] = []
    tot_cl = tot_acc = tot_exc = 0
    for idx, (dn, cm, cl, dmc, dlc) in enumerate(parsed):
        m_cap = _round_even_int(Fraction(dmc * 3, 4)) if (idx == 0 or idx == n - 1) else dmc
        acc_m = min(cm, m_cap)
        exc_m = cm - acc_m
        acc_l = min(cl, dlc)
        exc_l = cl - acc_l
        tot_cl += cm + cl
        tot_acc += acc_m + acc_l
        tot_exc += exc_m + exc_l
        out_days.append({
            "day_no": dn, "mie_cap_applied_cents": m_cap,
            "accountable_cents": acc_m + acc_l, "excess_taxable_cents": exc_m + exc_l,
        })
    return {
        "task_id": tid, "status": "valid",
        "days": out_days, "total_claimed_cents": tot_cl,
        "total_accountable_cents": tot_acc, "total_excess_taxable_cents": tot_exc,
        "tieout_ok": (tot_acc + tot_exc) == tot_cl,
    }


# 6. fin-ap-utility-meter-accrual
def _utility_accrual(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    is_multi = "prior_bills" in d
    if is_multi and not _rows_shape_ok(d["prior_bills"], {"bill_cents", "days"}):
        return _inv(tid, "bad_shape")
    ud = _int_in(d["unbilled_days"], 0, 366)
    inc_rate = d.get("include_daily_rate", False)
    if ud is None or ("include_daily_rate" in d and type(inc_rate) is not bool):
        return _inv(tid, "bad_value")
    if is_multi:
        pbs = d["prior_bills"]
        if type(pbs) is not list or not (1 <= len(pbs) <= 24):
            return _inv(tid, "bad_value")
        tot_b = tot_d = 0
        for row in pbs:
            bc = _int_in(row["bill_cents"], 1, 10**11)
            dy = _int_in(row["days"], 1, 366)
            if bc is None or dy is None:
                return _inv(tid, "bad_value")
            tot_b += bc
            tot_d += dy
    else:
        pb = _int_in(d["prior_bill_cents"], 1, 10**11)
        pd = _int_in(d["prior_days"], 1, 366)
        if pb is None or pd is None:
            return _inv(tid, "bad_value")
        tot_b, tot_d = pb, pd
    rate = Fraction(tot_b, tot_d)
    accr = _round_even_int(rate * ud)
    res: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "accrual_cents": accr,
        "period_end_je": {"debit_utility_expense_cents": accr, "credit_accrued_utilities_cents": accr, "balanced": True},
        "reversal_je": {"debit_accrued_utilities_cents": accr, "credit_utility_expense_cents": accr, "balanced": True},
    }
    if is_multi:
        res["trailing_bill_cents"] = tot_b
        res["trailing_days"] = tot_d
        res["daily_rate_cents_exact"] = f"{rate.numerator}/{rate.denominator}"
    elif inc_rate:
        res["daily_rate_cents_exact"] = f"{rate.numerator}/{rate.denominator}"
    return res


# 7. fin-ap-customs-7501-broker-tie
def _customs_7501(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ev = _int_in(d["entered_value_cents"], 1, 10**12)
    dbp = _bp100(d["duty_bp"], 10000)
    mbp = _bp100(d["mpf_bp"], 1000)
    mmin = _int_in(d["mpf_min_cents"], 0, 10**8)
    mmax = _int_in(d["mpf_max_cents"], 0, 10**8)
    hbp = _bp100(d["hmf_bp"], 1000)
    bf = _int_in(d["broker_fee_cents"], 0, 10**9)
    bi = _int_in(d["broker_invoice_cents"], 0, 10**12)
    if None in (ev, dbp, mbp, mmin, mmax, hbp, bf, bi):
        return _inv(tid, "bad_value")
    assert ev is not None and dbp is not None and mbp is not None and mmin is not None and mmax is not None and hbp is not None and bf is not None and bi is not None
    if mmin > mmax:
        return _inv(tid, "bad_value")
    duty = _round_even_int(Fraction(ev * dbp, 1000000))
    raw_mpf = _round_even_int(Fraction(ev * mbp, 1000000))
    mpf = 0 if mbp == 0 else min(mmax, max(mmin, raw_mpf))
    hmf = _round_even_int(Fraction(ev * hbp, 1000000))
    comp = duty + mpf + hmf + bf
    var = bi - comp
    return {
        "task_id": tid, "status": "valid",
        "duty_cents": duty, "mpf_cents": mpf, "hmf_cents": hmf,
        "broker_fee_cents": bf, "computed_total_cents": comp,
        "variance_cents": var, "tieout_ok": var == 0,
    }


# 8. fin-ap-retailer-chargeback-log
def _retail_chargeback(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cbs = d["chargebacks"]
    if not _rows_shape_ok(cbs, {"cb_id", "claim_type", "amount_cents", "po_due_day", "pod_day", "asn_sent_before_delivery"}):
        return _inv(tid, "bad_shape")
    if type(cbs) is not list or not (1 <= len(cbs) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    valid_ids, disp_ids = [], []
    val_c = disp_c = 0
    for c in cbs:
        cid = _tok(c["cb_id"])
        ct = c["claim_type"]
        amt = _int_in(c["amount_cents"], 1, 10**10)
        due = _int_in(c["po_due_day"], 0, 10**6)
        pod = _int_in(c["pod_day"], 0, 10**6)
        asn = c["asn_sent_before_delivery"]
        if cid is None or cid in seen or type(ct) is not str or ct not in ("late_otif", "missing_asn") or None in (amt, due, pod) or type(asn) is not bool:
            return _inv(tid, "bad_value")
        assert amt is not None and due is not None and pod is not None
        seen.add(cid)
        is_valid = (pod > due) if ct == "late_otif" else (not asn)
        if is_valid:
            valid_ids.append(cid)
            val_c += amt
        else:
            disp_ids.append(cid)
            disp_c += amt
    return {
        "task_id": tid, "status": "valid",
        "valid_allowance_ids": sorted(valid_ids), "disputable_ids": sorted(disp_ids),
        "valid_allowance_cents": val_c, "disputable_cents": disp_c,
        "total_deductions_cents": val_c + disp_c,
    }


# 9. fin-ar-parent-child-stmt-rollup
def _parent_ar_rollup(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    hier, invs = d["hierarchy"], d["invoices"]
    if not _rows_shape_ok(hier, {"child_id", "parent_id"}) or not _rows_shape_ok(invs, {"invoice_id", "child_id", "due_date", "open_cents"}):
        return _inv(tid, "bad_shape")
    as_of = _iso_date(d["as_of_date"])
    if as_of is None or type(hier) is not list or type(invs) is not list or not (1 <= len(hier) <= 64) or not (1 <= len(invs) <= 64):
        return _inv(tid, "bad_value")
    c2p: dict[str, str] = {}
    for h in hier:
        ch, pr = _tok(h["child_id"]), _tok(h["parent_id"])
        if ch is None or ch in c2p or pr is None:
            return _inv(tid, "bad_value")
        c2p[ch] = pr
    roots: dict[str, str] = {}
    for ch in c2p:
        cur = ch
        vis: set[str] = set()
        while cur in c2p and c2p[cur] != cur:
            if cur in vis:
                return _inv(tid, "bad_value")
            vis.add(cur)
            cur = c2p[cur]
        roots[ch] = cur
    seen_i: set[str] = set()
    by_p: dict[str, dict[str, Any]] = {}
    tot = 0
    for inv in invs:
        iid = _tok(inv["invoice_id"])
        ch = _tok(inv["child_id"])
        ddt = _iso_date(inv["due_date"])
        amt = _int_in(inv["open_cents"], 1, 10**12)
        if iid is None or iid in seen_i or ch is None or ch not in roots or ddt is None or amt is None:
            return _inv(tid, "bad_value")
        seen_i.add(iid)
        par = roots[ch]
        rec = by_p.setdefault(par, {"parent_id": par, "total_cents": 0, "b_0_30": 0, "b_31_60": 0, "b_61_90": 0, "b_over_90": 0, "invoice_ids": []})
        age = max(0, (as_of - ddt).days)
        rec["total_cents"] += amt
        if age <= 30:
            rec["b_0_30"] += amt
        elif age <= 60:
            rec["b_31_60"] += amt
        elif age <= 90:
            rec["b_61_90"] += amt
        else:
            rec["b_over_90"] += amt
        rec["invoice_ids"].append(iid)
        tot += amt
    stmts = []
    for par in sorted(by_p):
        rec = by_p[par]
        rec["invoice_ids"].sort()
        stmts.append(rec)
    return {
        "task_id": tid, "status": "valid",
        "statements": stmts, "grand_total_cents": tot,
        "invoice_count": len(seen_i),
        "bijection_ok": sum(len(s["invoice_ids"]) for s in stmts) == len(seen_i),
    }


# 10. fin-ar-chargeback-dispute-tie
def _card_dispute(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    disps = d["disputes"]
    if not _rows_shape_ok(disps, {"dispute_id", "amount_cents", "outcome"}, {"in_opening_reserve"}):
        return _inv(tid, "bad_shape")
    op = _int_in(d["opening_reserve_cents"], 0, 10**12)
    fee = _int_in(d["dispute_fee_cents"], 0, 10**6)
    if op is None or fee is None or type(disps) is not list or not (1 <= len(disps) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    opened_c = rep_c = won_c = lost_c = 0
    op_claimed = new_add = released = new_cnt = 0
    for dp in disps:
        did = _tok(dp["dispute_id"])
        amt = _int_in(dp["amount_cents"], 1, 10**10)
        oc = dp["outcome"]
        in_op = dp.get("in_opening_reserve", False)
        if did is None or did in seen or amt is None or type(oc) is not str or oc not in ("opened", "represented", "won", "lost") or type(in_op) is not bool:
            return _inv(tid, "bad_value")
        seen.add(did)
        if oc == "opened":
            opened_c += amt
        elif oc == "represented":
            rep_c += amt
        elif oc == "won":
            won_c += amt
        else:
            lost_c += amt
        if in_op:
            op_claimed += amt
            if oc in ("won", "lost"):
                released += amt
        else:
            new_cnt += 1
            if oc in ("opened", "represented"):
                new_add += amt
    if op_claimed > op:
        return _inv(tid, "bad_value")
    fee_tot = fee * new_cnt
    end_res = op + new_add - released
    proc_ded = lost_c + fee_tot
    return {
        "task_id": tid, "status": "valid",
        "opened_cents": opened_c, "represented_cents": rep_c,
        "won_cents": won_c, "lost_cents": lost_c,
        "dispute_fees_cents": fee_tot, "ending_reserve_cents": end_res,
        "processor_deduction_cents": proc_ded,
        "journal_entry": {
            "debit_chargeback_loss_cents": lost_c,
            "debit_dispute_fee_expense_cents": fee_tot,
            "credit_processor_clearing_cents": proc_ded,
            "balanced": (lost_c + fee_tot) == proc_ded,
        },
    }


# 11. fin-ar-commission-clawback-calc
def _comm_clawback(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    deals = d["deals"]
    if not _rows_shape_ok(deals, {"deal_id", "rep_id", "commission_cents", "days_active"}):
        return _inv(tid, "bad_shape")
    win = _int_in(d["window_days"], 1, 730)
    mode = d["mode"]
    if win is None or type(mode) is not str or mode not in ("full", "prorated") or type(deals) is not list or not (1 <= len(deals) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    by_rep: dict[str, int] = {}
    rows: list[dict[str, Any]] = []
    tot_cb = 0
    for dl in deals:
        did = _tok(dl["deal_id"])
        rid = _tok(dl["rep_id"])
        cc = _int_in(dl["commission_cents"], 1, 10**10)
        da = _int_in(dl["days_active"], 0, 3650)
        if did is None or did in seen or rid is None or cc is None or da is None:
            return _inv(tid, "bad_value")
        seen.add(did)
        if da >= win:
            cb = 0
        elif mode == "full":
            cb = cc
        else:
            cb = _round_even_int(Fraction(cc * (win - da), win))
        tot_cb += cb
        by_rep[rid] = by_rep.get(rid, 0) + cb
        rows.append({"deal_id": did, "rep_id": rid, "clawback_cents": cb, "triggered": da < win})
    rows.sort(key=lambda x: x["deal_id"])
    return {
        "task_id": tid, "status": "valid",
        "deals": rows, "clawback_by_rep": dict(sorted(by_rep.items())),
        "total_clawback_cents": tot_cb,
    }


# 12. fin-ar-unbilled-ar-rollforward
def _unbilled_ar(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cs = d["contracts"]
    if not _rows_shape_ok(cs, {"contract_id", "opening_cents", "earned_cents", "billed_cents"}):
        return _inv(tid, "bad_shape")
    if type(cs) is not list or not (1 <= len(cs) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    to = te = tb = t_end = 0
    for c in cs:
        cid = _tok(c["contract_id"])
        op = _int_in(c["opening_cents"], 0, 10**12)
        er = _int_in(c["earned_cents"], 0, 10**12)
        bl = _int_in(c["billed_cents"], 0, 10**12)
        if cid is None or cid in seen or None in (op, er, bl):
            return _inv(tid, "bad_value")
        assert op is not None and er is not None and bl is not None
        end = op + er - bl
        if end < 0:
            return _inv(tid, "bad_value")
        seen.add(cid)
        to += op; te += er; tb += bl; t_end += end
        rows.append({"contract_id": cid, "ending_cents": end})
    rows.sort(key=lambda x: x["contract_id"])
    return {
        "task_id": tid, "status": "valid",
        "contracts": rows, "total_opening_cents": to, "total_earned_cents": te,
        "total_billed_cents": tb, "total_ending_cents": t_end,
        "tieout_ok": (to + te - tb) == t_end,
    }


# 13. fin-ar-customer-deposit-roll
def _cust_deposit(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    accts = d["accounts"]
    if not _rows_shape_ok(accts, {"account_id", "opening_cents", "new_deposits_cents", "applied_cents", "refunded_cents"}):
        return _inv(tid, "bad_shape")
    if type(accts) is not list or not (1 <= len(accts) <= 64):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    to = tn = ta = tr = t_end = 0
    for a in accts:
        aid = _tok(a["account_id"])
        op = _int_in(a["opening_cents"], 0, 10**12)
        nw = _int_in(a["new_deposits_cents"], 0, 10**12)
        ap = _int_in(a["applied_cents"], 0, 10**12)
        rf = _int_in(a["refunded_cents"], 0, 10**12)
        if aid is None or aid in seen or None in (op, nw, ap, rf):
            return _inv(tid, "bad_value")
        assert op is not None and nw is not None and ap is not None and rf is not None
        end = op + nw - ap - rf
        if end < 0:
            return _inv(tid, "bad_value")
        seen.add(aid)
        to += op; tn += nw; ta += ap; tr += rf; t_end += end
        rows.append({"account_id": aid, "ending_liability_cents": end})
    rows.sort(key=lambda x: x["account_id"])
    return {
        "task_id": tid, "status": "valid",
        "accounts": rows, "total_opening_cents": to, "total_new_deposits_cents": tn,
        "total_applied_cents": ta, "total_refunded_cents": tr,
        "total_ending_liability_cents": t_end,
        "tieout_ok": (to + tn - ta - tr) == t_end,
    }


# 14. fin-ar-gift-card-breakage-calc
def _gift_breakage(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cohorts = d["cohorts"]
    if not _rows_shape_ok(cohorts, {"cohort_id", "issued_cents", "prior_redeemed_cents", "current_redeemed_cents", "prior_breakage_cents"}):
        return _inv(tid, "bad_shape")
    bp = _int_in(d["breakage_bp"], 0, 5000)
    if bp is None or type(cohorts) is not list or not (1 <= len(cohorts) <= 32):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tot_cur_br = tot_end_liab = 0
    for c in cohorts:
        cid = _tok(c["cohort_id"])
        iss = _int_in(c["issued_cents"], 1, 10**12)
        pr = _int_in(c["prior_redeemed_cents"], 0, 10**12)
        cr = _int_in(c["current_redeemed_cents"], 0, 10**12)
        pb = _int_in(c["prior_breakage_cents"], 0, 10**12)
        if cid is None or cid in seen or None in (iss, pr, cr, pb):
            return _inv(tid, "bad_value")
        assert iss is not None and pr is not None and cr is not None and pb is not None
        cum_red = pr + cr
        if cum_red > iss or pr + pb > iss or cum_red + pb > iss:
            return _inv(tid, "bad_value")
        seen.add(cid)
        cum_target = _round_even_int(Fraction(cum_red * bp, 10000 - bp))
        cum_br = min(iss - cum_red, max(pb, cum_target))
        cur_br = cum_br - pb
        end_liab = iss - cum_red - cum_br
        tot_cur_br += cur_br
        tot_end_liab += end_liab
        rows.append({
            "cohort_id": cid, "current_breakage_cents": cur_br,
            "cumulative_breakage_cents": cum_br, "ending_liability_cents": end_liab,
        })
    rows.sort(key=lambda x: x["cohort_id"])
    return {
        "task_id": tid, "status": "valid",
        "cohorts": rows, "total_current_breakage_cents": tot_cur_br,
        "total_ending_liability_cents": tot_end_liab,
        "non_negative_ok": all(r["ending_liability_cents"] >= 0 for r in rows),
    }


# 15. fin-ar-nsf-check-reinstatement
def _nsf_reinstate(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rcpts = d["receipts"]
    if not _rows_shape_ok(rcpts, {"receipt_id", "invoice_id", "amount_cents"}):
        return _inv(tid, "bad_shape")
    fee = _int_in(d["nsf_fee_cents"], 0, 10**6)
    rets = d["returned_ids"]
    if fee is None or type(rcpts) is not list or type(rets) is not list or not (1 <= len(rcpts) <= 64) or not (1 <= len(rets) <= 64):
        return _inv(tid, "bad_value")
    rmap: dict[str, tuple[str, int]] = {}
    for r in rcpts:
        rid = _tok(r["receipt_id"])
        iid = _tok(r["invoice_id"])
        amt = _int_in(r["amount_cents"], 1, 10**12)
        if rid is None or rid in rmap or iid is None or amt is None:
            return _inv(tid, "bad_value")
        rmap[rid] = (iid, amt)
    seen_ret: set[str] = set()
    reinst_invs: list[str] = []
    bank_deb = 0
    for rid_raw in rets:
        rid = _tok(rid_raw)
        if rid is None or rid in seen_ret or rid not in rmap:
            return _inv(tid, "bad_value")
        seen_ret.add(rid)
        iid, amt = rmap[rid]
        reinst_invs.append(iid)
        bank_deb += amt
    fee_tot = fee * len(seen_ret)
    ar_tot = bank_deb + fee_tot
    return {
        "task_id": tid, "status": "valid",
        "reinstated_invoice_ids": sorted(set(reinst_invs)),
        "bank_debit_cents": bank_deb, "nsf_fee_total_cents": fee_tot,
        "total_ar_reinstated_cents": ar_tot,
        "journal_entry": {
            "debit_ar_cents": ar_tot,
            "credit_cash_cents": bank_deb,
            "credit_nsf_fee_income_cents": fee_tot,
            "balanced": ar_tot == (bank_deb + fee_tot),
        },
    }


HANDLERS = {
    "fin-ap-blanket-po-drawdown": _blanket_po,
    "fin-ap-vendor-deposit-apply": _vendor_deposit,
    "fin-ap-24pct-backup-withholding": _backup_withhold,
    "fin-ap-pcard-receipt-mcc-audit": _pcard_audit,
    "fin-ap-gsa-per-diem-cap-split": _gsa_per_diem,
    "fin-ap-utility-meter-accrual": _utility_accrual,
    "fin-ap-customs-7501-broker-tie": _customs_7501,
    "fin-ap-retailer-chargeback-log": _retail_chargeback,
    "fin-ar-parent-child-stmt-rollup": _parent_ar_rollup,
    "fin-ar-chargeback-dispute-tie": _card_dispute,
    "fin-ar-commission-clawback-calc": _comm_clawback,
    "fin-ar-unbilled-ar-rollforward": _unbilled_ar,
    "fin-ar-customer-deposit-roll": _cust_deposit,
    "fin-ar-gift-card-breakage-calc": _gift_breakage,
    "fin-ar-nsf-check-reinstatement": _nsf_reinstate,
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
    ap = argparse.ArgumentParser(description="Deterministic renderer for fin-ap-blanket-po-drawdown")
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
