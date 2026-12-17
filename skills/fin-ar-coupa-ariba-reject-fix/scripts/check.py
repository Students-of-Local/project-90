#!/usr/bin/env python3
"""Independent verifier for fin-ar-coupa-ariba-reject-fix (20 accounting-bookkeeping tasks)."""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "ap_reject_fix": "fin-ar-coupa-ariba-reject-fix",
    "term_buyout_bill": "fin-ar-early-term-fee-invoice",
    "edi810_validate": "fin-ar-edi-810-segment-validate",
    "edi820_apply": "fin-ar-edi-820-remit-cash-app",
    "era835_reconcile": "fin-ar-era-835-payer-reconcile",
    "escrow_draw": "fin-ar-escrow-milestone-draw",
    "freight_accessorial": "fin-ar-freight-accessorial-bill",
    "fx_wire_clearing": "fin-ar-fx-lockbox-wire-clearing",
    "fx_ar_reval": "fin-ar-fx-open-ar-reval-sched",
    "installment_current": "fin-ar-installment-rec-current",
    "installment_tax_point": "fin-ar-installment-tax-point",
    "interco_markup": "fin-ar-interco-service-markup",
    "iolta_transfer": "fin-ar-iolta-trust-transfer",
    "cam_trueup": "fin-ar-landlord-cam-bill-pool",
    "late_fee_waive": "fin-ar-late-fee-goodwill-waive",
    "law_wip_prebill": "fin-ar-law-firm-wip-prebill",
    "layaway_forfeit": "fin-ar-layaway-forfeit-split",
    "loyalty_asc606": "fin-ar-loyalty-points-asc606",
    "marketplace_take": "fin-ar-marketplace-take-rate",
    "min_commit_shortfall": "fin-ar-min-commit-shortfall-bill",
}

REQ_BY_TASK: dict[str, tuple[str, ...]] = {
    "fin-ar-coupa-ariba-reject-fix": ("tax", "pos", "inv"),
    "fin-ar-early-term-fee-invoice": ("months", "monthly_fee_cents", "penalty_bp", "deferred_cents"),
    "fin-ar-edi-810-segment-validate": ("edi",),
    "fin-ar-edi-820-remit-cash-app": ("edi",),
    "fin-ar-era-835-payer-reconcile": ("edi",),
    "fin-ar-escrow-milestone-draw": ("funded_cents", "fee_bp", "milestones", "ar_open_cents"),
    "fin-ar-freight-accessorial-bill": ("free_min", "detention_rate_cents", "in_min", "out_min", "liftgate", "liftgate_cents", "lumper_cents"),
    "fin-ar-fx-lockbox-wire-clearing": ("fc_minor", "settle_rate_micros", "bank_fee_cents", "booked_ar_cents"),
    "fin-ar-fx-open-ar-reval-sched": ("invoices",),
    "fin-ar-installment-rec-current": ("balance_cents", "annual_rate_bp", "payment_cents", "term_months"),
    "fin-ar-installment-tax-point": ("contract_cents", "tax_bp", "installments", "tax_point"),
    "fin-ar-interco-service-markup": ("markup_bp", "pools"),
    "fin-ar-iolta-trust-transfer": ("balances", "bills"),
    "fin-ar-landlord-cam-bill-pool": ("opex_cents", "occupancy_bp", "tenant_sqft", "building_sqft", "base_year_stop_cents", "est_paid_cents"),
    "fin-ar-late-fee-goodwill-waive": ("fc_cents", "waiver_bp", "cap_cents", "prior_waivers", "vip"),
    "fin-ar-law-firm-wip-prebill": ("cap_cents", "markdown_bp", "entries"),
    "fin-ar-layaway-forfeit-split": ("price_cents", "deposits", "fee_bp"),
    "fin-ar-loyalty-points-asc606": ("opening_points", "issued_points", "redeemed_points", "expired_points", "value_hundredths", "breakage_bp"),
    "fin-ar-marketplace-take-rate": ("take_bp", "processing_bp", "orders"),
    "fin-ar-min-commit-shortfall-bill": ("min_commit_cents", "invoiced_usage_cents"),
}

UOMS = ("EA", "CS", "HR", "LB")


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("dup")
        out[k] = v
    return out


def _no_const(_tok: str) -> Any:
    raise ValueError("const")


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


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _miss(tid: str, fields: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(fields))}


def _digits_only(s: str) -> bool:
    return len(s) > 0 and all("0" <= ch <= "9" for ch in s)


def _chk_int(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _chk_str(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str:
        return None
    if not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v


def _chk_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits_only(a) and _digits_only(b) and _digits_only(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _chk_ym(v: Any) -> str | None:
    if type(v) is not str or len(v) != 7 or v[4] != "-":
        return None
    a, b = v[0:4], v[5:7]
    if not (_digits_only(a) and _digits_only(b)):
        return None
    y, m = int(a), int(b)
    return v if (1900 <= y <= 2100 and 1 <= m <= 12) else None


def _div_even(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, rem = divmod(an, den)
    doubled = rem + rem
    if doubled > den or (doubled == den and (q % 2 == 1)):
        q += 1
    return -q if neg else q


def _chk_csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg = False
    s = cell
    if cell[0] == "-":
        if lo >= 0 or len(cell) == 1:
            return None
        neg = True
        s = cell[1:]
    if not _digits_only(s):
        return None
    sig = s.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    v = -int(sig) if neg else int(sig)
    return v if lo <= v <= hi else None


def _chk_csv_bool(cell: str) -> bool | None:
    if cell == "true":
        return True
    if cell == "false":
        return False
    return None


def _scan_csv(raw: Any, hdr: tuple[str, ...], limit: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    out: list[list[str]] = []
    cur_row: list[str] = []
    cur_cell: list[str] = []
    quoted = False
    at_start = True
    closed_q = False
    idx = 0
    total = len(raw)
    width = len(hdr)
    while idx < total:
        c = raw[idx]
        if quoted:
            if c == '"':
                if idx + 1 < total and raw[idx + 1] == '"':
                    cur_cell.append('"')
                    if len(cur_cell) > 4096:
                        return None
                    idx += 2
                else:
                    quoted = False
                    closed_q = True
                    idx += 1
            else:
                cur_cell.append(c)
                if len(cur_cell) > 4096:
                    return None
                idx += 1
        else:
            if closed_q:
                if c == ",":
                    cur_row.append("".join(cur_cell))
                    cur_cell = []
                    closed_q = False
                    at_start = True
                    idx += 1
                elif c == "\n":
                    cur_row.append("".join(cur_cell))
                    cur_cell = []
                    out.append(cur_row)
                    cur_row = []
                    closed_q = False
                    at_start = True
                    idx += 1
                elif c == "\r":
                    if idx + 1 < total and raw[idx + 1] == "\n":
                        cur_row.append("".join(cur_cell))
                        cur_cell = []
                        out.append(cur_row)
                        cur_row = []
                        closed_q = False
                        at_start = True
                        idx += 2
                    else:
                        return None
                else:
                    return None
            elif at_start and c == '"':
                quoted = True
                at_start = False
                idx += 1
            elif c == '"':
                return None
            elif c == ",":
                cur_row.append("".join(cur_cell))
                cur_cell = []
                at_start = True
                idx += 1
            elif c == "\n":
                if not cur_row and not cur_cell:
                    return None
                cur_row.append("".join(cur_cell))
                cur_cell = []
                out.append(cur_row)
                cur_row = []
                at_start = True
                idx += 1
            elif c == "\r":
                if idx + 1 < total and raw[idx + 1] == "\n":
                    if not cur_row and not cur_cell:
                        return None
                    cur_row.append("".join(cur_cell))
                    cur_cell = []
                    out.append(cur_row)
                    cur_row = []
                    at_start = True
                    idx += 2
                else:
                    return None
            else:
                cur_cell.append(c)
                if len(cur_cell) > 4096:
                    return None
                at_start = False
                idx += 1
        if len(out) > limit + 1:
            return None
    if quoted:
        return None
    if cur_row or cur_cell or closed_q:
        cur_row.append("".join(cur_cell))
        out.append(cur_row)
    if len(out) < 2 or len(out) > limit + 1 or tuple(out[0]) != hdr:
        return None
    body = out[1:]
    if any(len(r) != width for r in body):
        return None
    return body


def _scan_edi(raw: Any) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 8000:
        return None
    for c in raw:
        o = ord(c)
        if o < 32 or o > 126:
            return None
    s = raw.strip()
    if not s or s[-1] != "~":
        return None
    chunks = s[:-1].split("~")
    out: list[list[str]] = []
    for chunk in chunks:
        if not chunk:
            return None
        els = chunk.split("*")
        for e in els:
            if not e:
                return None
        out.append(els)
    return out


def _v_ap(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    tax = _chk_int(p["tax"], 0, 10**11)
    pos = p["pos"]
    inv = p["inv"]
    if tax is None or type(pos) is not list or not (1 <= len(pos) <= 20) or type(inv) is not list or not (1 <= len(inv) <= 20):
        return _bad(tid, "bad_value")
    po_map: dict[str, tuple[int, str, int]] = {}
    for po in pos:
        if type(po) is not dict or set(po.keys()) != {"no", "qty", "uom", "price"}:
            return _bad(tid, "bad_shape")
        no = _chk_str(po["no"], 20)
        qty = _chk_int(po["qty"], 1, 10**9)
        uom = _chk_str(po["uom"], 8)
        price = _chk_int(po["price"], 1, 10**11)
        if no is None or qty is None or uom not in UOMS or price is None or no in po_map:
            return _bad(tid, "bad_value")
        po_map[no] = (qty, uom, price)
    seen: set[str] = set()
    rej: list[dict[str, Any]] = []
    clean: list[tuple[str, str, int, int]] = []
    unknown = False
    for ln in inv:
        if type(ln) is not dict or set(ln.keys()) != {"id", "no", "qty", "uom", "price", "line_tax"}:
            return _bad(tid, "bad_shape")
        iid = _chk_str(ln["id"], 40)
        no = _chk_str(ln["no"], 20)
        qty = _chk_int(ln["qty"], 1, 10**9)
        uom = _chk_str(ln["uom"], 8)
        price = _chk_int(ln["price"], 1, 10**11)
        ltax = _chk_int(ln["line_tax"], 0, 10**11)
        if iid is None or no is None or qty is None or uom not in UOMS or price is None or ltax is None or iid in seen:
            return _bad(tid, "bad_value")
        seen.add(iid)
        reasons: list[str] = []
        if no not in po_map:
            reasons.append("unknown_po_line")
            unknown = True
        else:
            pq, pu, pp = po_map[no]
            if uom != pu:
                reasons.append("uom_mismatch")
            if price != pp:
                reasons.append("price_mismatch")
            if qty > pq:
                reasons.append("qty_over_po")
            cq = qty if qty <= pq else pq
            clean.append((no, pu, cq, pp))
        if ltax > 0:
            reasons.append("tax_on_line")
        if reasons:
            rej.append({"line_id": iid, "reasons": reasons})
    clean.sort(key=lambda x: x[0])
    lines_out = [
        {"po_line_no": no, "uom": uom, "qty": qty, "unit_price_cents": price, "amount_cents": qty * price}
        for no, uom, qty, price in clean
    ]
    subtotal = sum(x["amount_cents"] for x in lines_out)
    return {
        "task_id": tid,
        "status": "valid",
        "rejection_count": len(rej),
        "rejections": rej,
        "resubmittable": not unknown,
        "clean_lines": lines_out,
        "subtotal_cents": subtotal,
        "tax_cents": tax,
        "total_cents": subtotal + tax,
    }


def _v_term(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    months = _chk_int(p["months"], 1, 120)
    fee = _chk_int(p["monthly_fee_cents"], 1, 10**9)
    pbp = _chk_int(p["penalty_bp"], 0, 10000)
    defr = _chk_int(p["deferred_cents"], 0, 10**14)
    if None in (months, fee, pbp, defr):
        return _bad(tid, "bad_value")
    assert months is not None and fee is not None and pbp is not None and defr is not None
    rem = months * fee
    pen = _div_even(rem * pbp, 10000)
    bill = rem + pen
    return {
        "task_id": tid,
        "status": "valid",
        "remaining_months": months,
        "remaining_unbilled_cents": rem,
        "penalty_bp": pbp,
        "early_term_fee_cents": pen,
        "buyout_bill_cents": bill,
        "deferred_revenue_closed_cents": defr,
        "total_revenue_cents": bill + defr,
    }


def _v_810(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    segs = _scan_edi(p["edi"])
    if segs is None:
        return _bad(tid, "bad_edi")
    big = 0
    tds: int | None = None
    ctt: int | None = None
    lines: list[tuple[int, int]] = []
    seen_no: set[str] = set()
    adj = 0
    for els in segs:
        tag = els[0]
        if tag == "BIG":
            if len(els) < 2 or big:
                return _bad(tid, "bad_edi")
            big = 1
        elif tag == "IT1":
            if len(els) != 5:
                return _bad(tid, "bad_edi")
            no = _chk_str(els[1], 20)
            qty = _chk_csv_int(els[2], 1, 10**9)
            uom = _chk_str(els[3], 8)
            price = _chk_csv_int(els[4], 0, 10**11)
            if no is None or qty is None or uom is None or price is None or no in seen_no:
                return _bad(tid, "bad_edi")
            seen_no.add(no)
            lines.append((qty, price))
        elif tag in ("SAC", "TXI"):
            if len(els) != 3:
                return _bad(tid, "bad_edi")
            code = _chk_str(els[1], 8)
            amt = _chk_csv_int(els[2], -10**11, 10**11)
            if code is None or amt is None:
                return _bad(tid, "bad_edi")
            adj += amt
        elif tag == "TDS":
            if len(els) != 2 or tds is not None:
                return _bad(tid, "bad_edi")
            val = _chk_csv_int(els[1], 0, 10**15)
            if val is None:
                return _bad(tid, "bad_edi")
            tds = val
        elif tag == "CTT":
            if len(els) != 2 or ctt is not None:
                return _bad(tid, "bad_edi")
            val = _chk_csv_int(els[1], 0, 10000)
            if val is None:
                return _bad(tid, "bad_edi")
            ctt = val
        else:
            return _bad(tid, "bad_edi")
    if not big or tds is None or ctt is None or not lines:
        return _bad(tid, "bad_edi")
    computed = sum(q * pr for q, pr in lines) + adj
    lc = len(lines)
    ok_c = ctt == lc
    ok_t = tds == computed
    return {
        "task_id": tid,
        "status": "valid",
        "line_count": lc,
        "ctt_count": ctt,
        "ctt_matches": ok_c,
        "computed_total_cents": computed,
        "tds_total_cents": tds,
        "tds_matches": ok_t,
        "all_checks_pass": ok_c and ok_t,
    }


def _v_820(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    segs = _scan_edi(p["edi"])
    if segs is None:
        return _bad(tid, "bad_edi")
    bpr: int | None = None
    rmr: dict[str, int] = {}
    codes: set[str] = set()
    adx_total = 0
    for els in segs:
        tag = els[0]
        if tag == "BPR":
            if len(els) != 2 or bpr is not None:
                return _bad(tid, "bad_edi")
            val = _chk_csv_int(els[1], 0, 10**15)
            if val is None:
                return _bad(tid, "bad_edi")
            bpr = val
        elif tag == "RMR":
            if len(els) != 3:
                return _bad(tid, "bad_edi")
            iid = _chk_str(els[1], 40)
            paid = _chk_csv_int(els[2], 0, 10**15)
            if iid is None or paid is None or iid in rmr:
                return _bad(tid, "bad_edi")
            rmr[iid] = paid
        elif tag == "ADX":
            if len(els) != 4:
                return _bad(tid, "bad_edi")
            iid = _chk_str(els[1], 40)
            code = _chk_str(els[2], 16)
            amt = _chk_csv_int(els[3], -10**15, 10**15)
            if iid is None or code is None or amt is None:
                return _bad(tid, "bad_edi")
            codes.add(code)
            adx_total += amt
        else:
            return _bad(tid, "bad_edi")
    if bpr is None or not rmr:
        return _bad(tid, "bad_edi")
    rmr_total = sum(rmr.values())
    return {
        "task_id": tid,
        "status": "valid",
        "payment_total_cents": bpr,
        "invoice_count": len(rmr),
        "rmr_total_cents": rmr_total,
        "rmr_matches_bpr": rmr_total == bpr,
        "adx_total_cents": adx_total,
        "net_applied_cents": rmr_total + adx_total,
        "adx_codes": sorted(codes),
        "balanced": rmr_total == bpr,
    }


def _v_835(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    segs = _scan_edi(p["edi"])
    if segs is None:
        return _bad(tid, "bad_edi")
    bpr: int | None = None
    claims: dict[str, tuple[int, int]] = {}
    co = pr = oa = 0
    carc: set[str] = set()
    rarc_pairs: list[tuple[str, str]] = []
    for els in segs:
        tag = els[0]
        if tag == "BPR":
            if len(els) != 2 or bpr is not None:
                return _bad(tid, "bad_edi")
            val = _chk_csv_int(els[1], 0, 10**15)
            if val is None:
                return _bad(tid, "bad_edi")
            bpr = val
        elif tag == "CLP":
            if len(els) != 4:
                return _bad(tid, "bad_edi")
            cid = _chk_str(els[1], 40)
            billed = _chk_csv_int(els[2], 0, 10**15)
            paid = _chk_csv_int(els[3], 0, 10**15)
            if cid is None or billed is None or paid is None or cid in claims:
                return _bad(tid, "bad_edi")
            claims[cid] = (billed, paid)
        elif tag == "CAS":
            if len(els) != 4:
                return _bad(tid, "bad_edi")
            grp = _chk_str(els[1], 4)
            code = _chk_str(els[2], 16)
            amt = _chk_csv_int(els[3], 0, 10**15)
            if grp not in ("CO", "PR", "OA") or code is None or amt is None:
                return _bad(tid, "bad_edi")
            carc.add(code)
            if grp == "CO":
                co += amt
            elif grp == "PR":
                pr += amt
            else:
                oa += amt
        elif tag == "RARC":
            if len(els) != 3:
                return _bad(tid, "bad_edi")
            cid = _chk_str(els[1], 40)
            code = _chk_str(els[2], 16)
            if cid is None or code is None:
                return _bad(tid, "bad_edi")
            rarc_pairs.append((cid, code))
        else:
            return _bad(tid, "bad_edi")
    if bpr is None or not claims:
        return _bad(tid, "bad_edi")
    rarc: set[str] = set()
    for cid, code in rarc_pairs:
        if cid not in claims:
            return _bad(tid, "bad_edi")
        rarc.add(code)
    billed_total = sum(v[0] for v in claims.values())
    paid_total = sum(v[1] for v in claims.values())
    unexplained = billed_total - paid_total - co - pr - oa
    return {
        "task_id": tid,
        "status": "valid",
        "claim_count": len(claims),
        "billed_total_cents": billed_total,
        "paid_total_cents": paid_total,
        "eft_total_cents": bpr,
        "eft_matches": bpr == paid_total,
        "contractual_writeoff_cents": co,
        "patient_resp_cents": pr,
        "other_adj_cents": oa,
        "unexplained_cents": unexplained,
        "carc_codes": sorted(carc),
        "rarc_codes": sorted(rarc),
    }


def _v_escrow(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    funded = _chk_int(p["funded_cents"], 0, 10**14)
    fee_bp = _chk_int(p["fee_bp"], 0, 5000)
    ar_open = _chk_int(p["ar_open_cents"], 0, 10**14)
    miles = p["milestones"]
    if None in (funded, fee_bp, ar_open) or type(miles) is not list or not (1 <= len(miles) <= 20):
        return _bad(tid, "bad_value")
    assert funded is not None and fee_bp is not None and ar_open is not None
    seen: set[str] = set()
    approved = 0
    unsigned = 0
    for m in miles:
        if type(m) is not dict or set(m.keys()) != {"id", "amount_cents", "signed_off"}:
            return _bad(tid, "bad_shape")
        mid = _chk_str(m["id"], 40)
        amt = _chk_int(m["amount_cents"], 1, 10**12)
        so = m["signed_off"]
        if mid is None or mid in seen or amt is None or type(so) is not bool:
            return _bad(tid, "bad_value")
        seen.add(mid)
        if so:
            approved += amt
        else:
            unsigned += 1
    gross = funded if funded <= approved else approved
    fee = _div_even(gross * fee_bp, 10000)
    net = gross - fee
    var = net - ar_open
    return {
        "task_id": tid,
        "status": "valid",
        "funded_cents": funded,
        "approved_cents": approved,
        "unsigned_count": unsigned,
        "unfunded_shortfall_cents": max(0, approved - funded),
        "releasable_gross_cents": gross,
        "escrow_fee_cents": fee,
        "net_released_cents": net,
        "ar_open_cents": ar_open,
        "ar_tie_variance_cents": var,
        "ties_out": var == 0,
    }


def _v_freight(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    free_min = _chk_int(p["free_min"], 0, 10000)
    rate = _chk_int(p["detention_rate_cents"], 0, 10**8)
    t_in = _chk_int(p["in_min"], 0, 1440)
    t_out = _chk_int(p["out_min"], 0, 2880)
    lift = p["liftgate"]
    lift_cents = _chk_int(p["liftgate_cents"], 0, 10**9)
    lumper = _chk_int(p["lumper_cents"], 0, 10**9)
    if None in (free_min, rate, t_in, t_out, lift_cents, lumper) or type(lift) is not bool:
        return _bad(tid, "bad_value")
    assert free_min is not None and rate is not None and t_in is not None and t_out is not None
    assert lift_cents is not None and lumper is not None
    if t_out < t_in:
        return _bad(tid, "bad_value")
    total_min = t_out - t_in
    billable_min = total_min - free_min if total_min > free_min else 0
    quarters = (billable_min + 14) // 15
    detention = quarters * rate
    gate = lift_cents if lift else 0
    return {
        "task_id": tid,
        "status": "valid",
        "total_minutes": total_min,
        "billable_minutes": billable_min,
        "billable_quarters": quarters,
        "detention_charge_cents": detention,
        "liftgate_charge_cents": gate,
        "lumper_cents": lumper,
        "total_accessorial_cents": detention + gate + lumper,
    }


def _v_fxwire(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    fc = _chk_int(p["fc_minor"], 1, 10**13)
    rate = _chk_int(p["settle_rate_micros"], 1, 10**10)
    bank_fee = _chk_int(p["bank_fee_cents"], 0, 10**11)
    booked = _chk_int(p["booked_ar_cents"], 1, 10**15)
    if None in (fc, rate, bank_fee, booked):
        return _bad(tid, "bad_value")
    assert fc is not None and rate is not None and bank_fee is not None and booked is not None
    gross = _div_even(fc * rate, 1000000)
    net = gross - bank_fee
    fx_adj = booked - gross
    tie = booked - (net + bank_fee + fx_adj)
    return {
        "task_id": tid,
        "status": "valid",
        "fc_minor": fc,
        "settle_rate_micros": rate,
        "wire_gross_usd_cents": gross,
        "net_wire_deposit_cents": net,
        "bank_fee_cents": bank_fee,
        "fx_adjustment_cents": fx_adj,
        "booked_ar_cents": booked,
        "clearing_tie_cents": tie,
        "ties_out": tie == 0,
    }


def _v_reval(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    invs = p["invoices"]
    if type(invs) is not list or not (1 <= len(invs) <= 20):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    booked_total = 0
    reval_total = 0
    for iv in invs:
        if type(iv) is not dict or set(iv.keys()) != {"id", "fc_minor", "book_rate_micros", "spot_rate_micros"}:
            return _bad(tid, "bad_shape")
        iid = _chk_str(iv["id"], 40)
        fc = _chk_int(iv["fc_minor"], 1, 10**13)
        br = _chk_int(iv["book_rate_micros"], 1, 10**10)
        sr = _chk_int(iv["spot_rate_micros"], 1, 10**10)
        if iid is None or iid in seen or None in (fc, br, sr):
            return _bad(tid, "bad_value")
        assert fc is not None and br is not None and sr is not None
        seen.add(iid)
        booked_total += _div_even(fc * br, 1000000)
        reval_total += _div_even(fc * sr, 1000000)
    net = reval_total - booked_total
    return {
        "task_id": tid,
        "status": "valid",
        "invoice_count": len(seen),
        "total_booked_usd_cents": booked_total,
        "total_revalued_usd_cents": reval_total,
        "net_unrealized_cents": net,
        "day1_reversal_cents": -net,
    }


def _v_installment(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    balance = _chk_int(p["balance_cents"], 1, 10**14)
    rate_bp = _chk_int(p["annual_rate_bp"], 0, 10000)
    payment = _chk_int(p["payment_cents"], 1, 10**12)
    term = _chk_int(p["term_months"], 1, 360)
    if None in (balance, rate_bp, payment, term):
        return _bad(tid, "bad_value")
    assert balance is not None and rate_bp is not None and payment is not None
    if _div_even(balance * rate_bp, 120000) >= payment:
        return _bad(tid, "bad_value")
    bal = balance
    current = 0
    interest_sum = 0
    assert term is not None
    horizon = 12 if term >= 12 else term
    for _ in range(horizon):
        if bal == 0:
            break
        interest = _div_even(bal * rate_bp, 120000)
        prin = payment - interest
        if prin >= bal:
            prin = bal
            bal = 0
        else:
            bal -= prin
        current += prin
        interest_sum += interest
    if term <= 12 and bal > 0:
        current += bal
        bal = 0
    return {
        "task_id": tid,
        "status": "valid",
        "opening_balance_cents": balance,
        "annual_rate_bp": rate_bp,
        "payment_cents": payment,
        "term_months": term,
        "current_principal_cents": current,
        "noncurrent_principal_cents": bal,
        "next_12_interest_cents": interest_sum,
        "total_principal_cents": current + bal,
        "schedule_ties": current + bal == balance,
    }


def _v_taxpoint(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    contract = _chk_int(p["contract_cents"], 1, 10**14)
    tax_bp = _chk_int(p["tax_bp"], 0, 5000)
    point = _chk_str(p["tax_point"], 16)
    insts = p["installments"]
    if None in (contract, tax_bp) or point not in ("upfront", "prorata") or type(insts) is not list or not (1 <= len(insts) <= 24):
        return _bad(tid, "bad_value")
    assert contract is not None and tax_bp is not None
    vals: list[int] = []
    for x in insts:
        v = _chk_int(x, 1, 10**14)
        if v is None:
            return _bad(tid, "bad_value")
        vals.append(v)
    if sum(vals) != contract:
        return _bad(tid, "bad_value")
    total_tax = _div_even(contract * tax_bp, 10000)
    taxes: list[int] = []
    if point == "upfront":
        taxes = [total_tax] + [0] * (len(vals) - 1)
    else:
        acc = 0
        for i, v in enumerate(vals):
            if i == len(vals) - 1:
                t = total_tax - acc
            else:
                t = _div_even(total_tax * v, contract)
                acc += t
            taxes.append(t)
    return {
        "task_id": tid,
        "status": "valid",
        "tax_point": point,
        "bill_count": len(vals),
        "contract_cents": contract,
        "tax_bp": tax_bp,
        "total_tax_cents": total_tax,
        "tax_by_bill_cents": taxes,
        "first_bill_total_cents": vals[0] + taxes[0],
        "grand_total_cents": contract + total_tax,
    }


def _v_interco(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    markup_bp = _chk_int(p["markup_bp"], 0, 5000)
    if markup_bp is None:
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    items: list[tuple[str, int]] = []
    if "pools_csv" in p:
        rows = _scan_csv(p["pools_csv"], ("entity", "cost_cents"), 50)
        if rows is None:
            return _bad(tid, "bad_csv")
        for r in rows:
            ent = _chk_str(r[0], 40)
            cost = _chk_csv_int(r[1], 1, 10**14)
            if ent is None or ent in seen or cost is None:
                return _bad(tid, "bad_value")
            seen.add(ent)
            items.append((ent, cost))
    else:
        pools = p["pools"]
        if type(pools) is not list or not (1 <= len(pools) <= 50):
            return _bad(tid, "bad_value")
        for row in pools:
            if type(row) is not dict or set(row.keys()) != {"entity", "cost_cents"}:
                return _bad(tid, "bad_shape")
            ent = _chk_str(row["entity"], 40)
            cost = _chk_int(row["cost_cents"], 1, 10**14)
            if ent is None or ent in seen or cost is None:
                return _bad(tid, "bad_value")
            seen.add(ent)
            items.append((ent, cost))
    out: list[dict[str, Any]] = []
    total_cost = 0
    total_markup = 0
    for ent, cost in sorted(items, key=lambda x: x[0]):
        mk = _div_even(cost * markup_bp, 10000)
        total_cost += cost
        total_markup += mk
        out.append({
            "entity": ent,
            "cost_cents": cost,
            "markup_cents": mk,
            "billing_cents": cost + mk,
        })
    total_billing = total_cost + total_markup
    return {
        "task_id": tid,
        "status": "valid",
        "entity_count": len(out),
        "total_cost_cents": total_cost,
        "total_markup_cents": total_markup,
        "total_billing_cents": total_billing,
        "balanced": total_billing == total_cost + total_markup,
        "entities": out,
        "ap_keys": sorted(seen),
    }


def _v_iolta(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    bals = p["balances"]
    bills = p["bills"]
    if type(bals) is not list or not (1 <= len(bals) <= 20) or type(bills) is not list or not (1 <= len(bills) <= 20):
        return _bad(tid, "bad_value")
    bal_map: dict[str, int] = {}
    for b in bals:
        if type(b) is not dict or set(b.keys()) != {"client", "balance_cents"}:
            return _bad(tid, "bad_shape")
        client = _chk_str(b["client"], 40)
        bal = _chk_int(b["balance_cents"], 0, 10**14)
        if client is None or client in bal_map or bal is None:
            return _bad(tid, "bad_value")
        bal_map[client] = bal
    seen_bills: set[str] = set()
    requested: dict[str, int] = {}
    for bill in bills:
        if type(bill) is not dict or set(bill.keys()) != {"bill_id", "client", "amount_cents"}:
            return _bad(tid, "bad_shape")
        bid = _chk_str(bill["bill_id"], 40)
        client = _chk_str(bill["client"], 40)
        amt = _chk_int(bill["amount_cents"], 1, 10**14)
        if bid is None or bid in seen_bills or client is None or client not in bal_map or amt is None:
            return _bad(tid, "bad_value")
        seen_bills.add(bid)
        requested[client] = requested.get(client, 0) + amt
    shortfalls = sorted(c for c in requested if requested[c] > bal_map[c])
    shortfall_total = sum(requested[c] - bal_map[c] for c in shortfalls)
    batch = [
        {"client": c, "amount_cents": requested[c]}
        for c in sorted(requested)
        if requested[c] > 0
    ]
    total_transfer = sum(requested.values())
    return {
        "task_id": tid,
        "status": "valid",
        "client_count": len(bal_map),
        "bill_count": len(seen_bills),
        "total_transfer_cents": total_transfer,
        "shortfall_client_count": len(shortfalls),
        "shortfall_cents": shortfall_total,
        "shortfalls": shortfalls,
        "compliant": len(shortfalls) == 0,
        "trust_to_operating_ties": total_transfer == sum(requested.values()),
        "transfer_batch": batch,
    }


def _v_cam(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    opex = _chk_int(p["opex_cents"], 1, 10**14)
    occ = _chk_int(p["occupancy_bp"], 1, 10000)
    t_sqft = _chk_int(p["tenant_sqft"], 1, 10**8)
    b_sqft = _chk_int(p["building_sqft"], 1, 10**8)
    stop = _chk_int(p["base_year_stop_cents"], 0, 10**14)
    est = _chk_int(p["est_paid_cents"], 0, 10**14)
    if None in (opex, occ, t_sqft, b_sqft, stop, est):
        return _bad(tid, "bad_value")
    assert opex is not None and occ is not None and t_sqft is not None and b_sqft is not None
    assert stop is not None and est is not None
    if t_sqft > b_sqft:
        return _bad(tid, "bad_value")
    grossed = _div_even(opex * 10000, occ)
    share = _div_even(grossed * t_sqft, b_sqft)
    above = share - stop if share > stop else 0
    true_up = above - est
    return {
        "task_id": tid,
        "status": "valid",
        "grossed_up_opex_cents": grossed,
        "tenant_share_cents": share,
        "base_year_stop_cents": stop,
        "billable_above_stop_cents": above,
        "estimated_paid_cents": est,
        "true_up_cents": true_up,
        "is_credit": true_up < 0,
    }


def _v_latefee(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    fc = _chk_int(p["fc_cents"], 0, 10**12)
    wbp = _chk_int(p["waiver_bp"], 0, 10000)
    cap = _chk_int(p["cap_cents"], 0, 10**12)
    prior = _chk_int(p["prior_waivers"], 0, 100)
    vip = p["vip"]
    if None in (fc, wbp, cap, prior) or type(vip) is not bool:
        return _bad(tid, "bad_value")
    assert fc is not None and wbp is not None and cap is not None and prior is not None
    applied_bp = wbp if (vip or prior == 0) else 0
    requested = _div_even(fc * applied_bp, 10000)
    approved = requested if requested <= cap else cap
    return {
        "task_id": tid,
        "status": "valid",
        "finance_charge_cents": fc,
        "waiver_bp_applied": applied_bp,
        "waiver_requested_cents": requested,
        "waiver_approved_cents": approved,
        "credit_memo_cents": approved,
        "net_finance_charge_cents": fc - approved,
    }


def _v_wip(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    cap = _chk_int(p["cap_cents"], 1, 10**14)
    markdown_bp = _chk_int(p["markdown_bp"], 0, 10000)
    entries = p["entries"]
    if None in (cap, markdown_bp) or type(entries) is not list or not (1 <= len(entries) <= 50):
        return _bad(tid, "bad_value")
    assert cap is not None and markdown_bp is not None
    seen: set[str] = set()
    gross = 0
    for e in entries:
        if type(e) is not dict or set(e.keys()) != {"id", "hours_hundredths", "rate_cents"}:
            return _bad(tid, "bad_shape")
        eid = _chk_str(e["id"], 40)
        hrs = _chk_int(e["hours_hundredths"], 0, 10**7)
        rate = _chk_int(e["rate_cents"], 0, 10**9)
        if eid is None or eid in seen or hrs is None or rate is None:
            return _bad(tid, "bad_value")
        seen.add(eid)
        gross += _div_even(hrs * rate, 100)
    markdown = _div_even(gross * markdown_bp, 10000)
    after = gross - markdown
    cap_wo = after - cap if after > cap else 0
    net = after - cap_wo
    return {
        "task_id": tid,
        "status": "valid",
        "entry_count": len(seen),
        "gross_wip_cents": gross,
        "markdown_cents": markdown,
        "after_markdown_cents": after,
        "cap_cents": cap,
        "cap_writeoff_cents": cap_wo,
        "net_billable_cents": net,
        "reconciles": gross - markdown == after and after - cap_wo == net,
    }


def _v_layaway(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    price = _chk_int(p["price_cents"], 1, 10**12)
    fee_bp = _chk_int(p["fee_bp"], 0, 5000)
    deps = p["deposits"]
    if None in (price, fee_bp) or type(deps) is not list or not (1 <= len(deps) <= 20):
        return _bad(tid, "bad_value")
    assert price is not None and fee_bp is not None
    seen: set[str] = set()
    total = 0
    for dp in deps:
        if type(dp) is not dict or set(dp.keys()) != {"id", "amount_cents"}:
            return _bad(tid, "bad_shape")
        did = _chk_str(dp["id"], 40)
        amt = _chk_int(dp["amount_cents"], 1, 10**12)
        if did is None or did in seen or amt is None:
            return _bad(tid, "bad_value")
        seen.add(did)
        total += amt
    fee = _div_even(price * fee_bp, 10000)
    forfeited = total if total <= fee else fee
    refund = total - forfeited
    return {
        "task_id": tid,
        "status": "valid",
        "deposit_count": len(seen),
        "total_deposits_cents": total,
        "restocking_fee_cents": fee,
        "forfeited_cents": forfeited,
        "refund_cents": refund,
        "deposit_release_cents": total,
        "refund_plus_forfeit_ties": forfeited + refund == total,
    }


def _v_loyalty(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    opening = _chk_int(p["opening_points"], 0, 10**12)
    issued = _chk_int(p["issued_points"], 0, 10**12)
    redeemed = _chk_int(p["redeemed_points"], 0, 10**12)
    expired = _chk_int(p["expired_points"], 0, 10**12)
    value = _chk_int(p["value_hundredths"], 1, 10**8)
    breakage_bp = _chk_int(p["breakage_bp"], 0, 10000)
    if None in (opening, issued, redeemed, expired, value, breakage_bp):
        return _bad(tid, "bad_value")
    assert opening is not None and issued is not None and redeemed is not None and expired is not None
    assert value is not None and breakage_bp is not None
    if redeemed + expired > opening + issued:
        return _bad(tid, "bad_value")
    outstanding = opening + issued - redeemed - expired
    opening_liab = _div_even(opening * value, 100)
    issued_value = _div_even(issued * value, 100)
    breakage = _div_even(issued_value * breakage_bp, 10000)
    deferred_added = issued_value
    rec_redeem = _div_even(redeemed * value, 100)
    rec_expire = _div_even(expired * value, 100)
    recognized = rec_redeem + rec_expire
    ending = max(0, opening_liab + deferred_added - recognized)
    expected_ending = _div_even(outstanding * value, 100)
    return {
        "task_id": tid,
        "status": "valid",
        "outstanding_points": outstanding,
        "point_value_hundredths": value,
        "opening_liability_cents": opening_liab,
        "issued_value_cents": issued_value,
        "breakage_cents": breakage,
        "deferred_added_cents": deferred_added,
        "recognized_cents": recognized,
        "ending_liability_cents": ending,
        "roll_ties": ending >= 0 and abs(ending - expected_ending) <= 2,
    }


def _v_market(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    take_bp = _chk_int(p["take_bp"], 0, 5000)
    proc_bp = _chk_int(p["processing_bp"], 0, 5000)
    orders = p["orders"]
    if None in (take_bp, proc_bp) or type(orders) is not list or not (1 <= len(orders) <= 50):
        return _bad(tid, "bad_value")
    assert take_bp is not None and proc_bp is not None
    seen: set[str] = set()
    gross_sum = buyer_sum = comm_sum = proc_sum = coupon_sum = payout_sum = 0
    for o in orders:
        if type(o) is not dict or set(o.keys()) != {"id", "seller", "gross_cents", "coupon_cents"}:
            return _bad(tid, "bad_shape")
        oid = _chk_str(o["id"], 40)
        seller = _chk_str(o["seller"], 40)
        gross = _chk_int(o["gross_cents"], 1, 10**12)
        coupon = _chk_int(o["coupon_cents"], 0, 10**12)
        if oid is None or oid in seen or seller is None or gross is None or coupon is None or coupon > gross:
            return _bad(tid, "bad_value")
        seen.add(oid)
        comm = _div_even(gross * take_bp, 10000)
        proc = _div_even(gross * proc_bp, 10000)
        gross_sum += gross
        buyer_sum += gross - coupon
        comm_sum += comm
        proc_sum += proc
        coupon_sum += coupon
        payout_sum += gross - comm - proc
    platform_net = comm_sum + proc_sum - coupon_sum
    ties = (buyer_sum + coupon_sum == gross_sum) and (buyer_sum == payout_sum + comm_sum + proc_sum - coupon_sum)
    return {
        "task_id": tid,
        "status": "valid",
        "order_count": len(seen),
        "gross_order_cents": gross_sum,
        "buyer_paid_cents": buyer_sum,
        "commission_revenue_cents": comm_sum,
        "processing_fee_cents": proc_sum,
        "coupon_subsidy_cents": coupon_sum,
        "net_seller_payout_cents": payout_sum,
        "platform_net_cents": platform_net,
        "checkout_ties": ties,
    }


def _v_mincommit(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    min_commit = _chk_int(p["min_commit_cents"], 1, 10**14)
    usage = _chk_int(p["invoiced_usage_cents"], 0, 10**14)
    if None in (min_commit, usage):
        return _bad(tid, "bad_value")
    assert min_commit is not None and usage is not None
    shortfall = min_commit - usage if min_commit > usage else 0
    return {
        "task_id": tid,
        "status": "valid",
        "min_commit_cents": min_commit,
        "invoiced_usage_cents": usage,
        "shortfall_cents": shortfall,
        "true_up_invoice_cents": shortfall,
        "revenue_entry_cents": shortfall,
        "meets_minimum": shortfall == 0,
        "utilization_bp": _div_even(usage * 10000, min_commit),
    }


VERIFIERS = {
    "fin-ar-coupa-ariba-reject-fix": _v_ap,
    "fin-ar-early-term-fee-invoice": _v_term,
    "fin-ar-edi-810-segment-validate": _v_810,
    "fin-ar-edi-820-remit-cash-app": _v_820,
    "fin-ar-era-835-payer-reconcile": _v_835,
    "fin-ar-escrow-milestone-draw": _v_escrow,
    "fin-ar-freight-accessorial-bill": _v_freight,
    "fin-ar-fx-lockbox-wire-clearing": _v_fxwire,
    "fin-ar-fx-open-ar-reval-sched": _v_reval,
    "fin-ar-installment-rec-current": _v_installment,
    "fin-ar-installment-tax-point": _v_taxpoint,
    "fin-ar-interco-service-markup": _v_interco,
    "fin-ar-iolta-trust-transfer": _v_iolta,
    "fin-ar-landlord-cam-bill-pool": _v_cam,
    "fin-ar-late-fee-goodwill-waive": _v_latefee,
    "fin-ar-law-firm-wip-prebill": _v_wip,
    "fin-ar-layaway-forfeit-split": _v_layaway,
    "fin-ar-loyalty-points-asc606": _v_loyalty,
    "fin-ar-marketplace-take-rate": _v_market,
    "fin-ar-min-commit-shortfall-bill": _v_mincommit,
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
    p = doc[rk]
    if p is None:
        return tid, _miss(tid, list(REQ_BY_TASK[tid]))
    if type(p) is not dict:
        return tid, _bad(tid, "bad_shape")
    ks = set(p.keys())

    if tid == "fin-ar-interco-service-markup":
        allowed = {"markup_bp", "pools", "pools_csv"}
        if not ks.issubset(allowed) or ("pools" in p and "pools_csv" in p):
            return tid, _bad(tid, "bad_shape")
        ms = [k for k in ("markup_bp",) if k not in p or p[k] is None]
        if "pools_csv" in p:
            if p["pools_csv"] is None:
                ms.append("pools_csv")
        elif "pools" not in p or p["pools"] is None:
            ms.append("pools")
        return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))

    req = REQ_BY_TASK[tid]
    if not ks.issubset(set(req)):
        return tid, _bad(tid, "bad_shape")
    ms = [k for k in req if k not in p or p[k] is None]
    return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))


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
        return ["FIX: task_id is missing or not one of the 20 supported tasks."]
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
    ap = argparse.ArgumentParser(description="Verify fin-ar-coupa-ariba-reject-fix output")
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
