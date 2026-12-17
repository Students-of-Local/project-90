#!/usr/bin/env python3
"""Deterministic renderer for fin-ar-coupa-ariba-reject-fix (20 accounting-bookkeeping tasks)."""

from __future__ import annotations

import argparse
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import sys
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

REQ_FIELDS: dict[str, tuple[str, ...]] = {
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


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate key: {k}")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"non-standard constant: {tok}")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_no_const)


def _inv(tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}


def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}


def _ascii_digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    if type(v) is not int:
        return None
    return v if lo <= v <= hi else None


def _str_id(v: Any, max_len: int = 80) -> str | None:
    if type(v) is not str:
        return None
    s = v.strip()
    if not s or len(s) > max_len or s != v:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in s):
        return None
    return s


def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    ys, ms, ds = v[0:4], v[5:7], v[8:10]
    if not (_ascii_digits(ys) and _ascii_digits(ms) and _ascii_digits(ds)):
        return None
    y, m, d = int(ys), int(ms), int(ds)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _parse_ym(v: Any) -> str | None:
    if type(v) is not str or len(v) != 7 or v[4] != "-":
        return None
    ys, ms = v[0:4], v[5:7]
    if not (_ascii_digits(ys) and _ascii_digits(ms)):
        return None
    y, m = int(ys), int(ms)
    if not (1900 <= y <= 2100 and 1 <= m <= 12):
        return None
    return v


def _round_even(f: Fraction) -> int:
    n, d = f.numerator, f.denominator
    neg = n < 0
    an = -n if neg else n
    q, r = divmod(an, d)
    two_r = r * 2
    if two_r > d or (two_r == d and (q & 1) == 1):
        q += 1
    return -q if neg else q


def _div_he(num: int, den: int) -> int:
    return _round_even(Fraction(num, den))


def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg = False
    body = cell
    if cell[0] == "-":
        if lo >= 0 or len(cell) == 1:
            return None
        neg = True
        body = cell[1:]
    if not _ascii_digits(body):
        return None
    sig = body.lstrip("0") or "0"
    max_sig_len = max(len(str(abs(lo))), len(str(abs(hi))))
    if len(sig) > max_sig_len:
        return None
    val = int(sig)
    if neg:
        val = -val
    return val if lo <= val <= hi else None


def _csv_bool(cell: str) -> bool | None:
    if cell == "true":
        return True
    if cell == "false":
        return False
    return None


def _parse_strict_csv(raw: Any, header: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = False
    field_start = True
    just_closed_q = False
    i = 0
    n = len(raw)
    ncols = len(header)
    while i < n:
        ch = raw[i]
        if in_q:
            if ch == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"')
                    if len(buf) > 4096:
                        return None
                    i += 2
                else:
                    in_q = False
                    just_closed_q = True
                    i += 1
            else:
                buf.append(ch)
                if len(buf) > 4096:
                    return None
                i += 1
        else:
            if just_closed_q:
                if ch == ",":
                    row.append("".join(buf))
                    buf = []
                    just_closed_q = False
                    field_start = True
                    i += 1
                elif ch == "\n":
                    row.append("".join(buf))
                    buf = []
                    rows.append(row)
                    row = []
                    just_closed_q = False
                    field_start = True
                    i += 1
                elif ch == "\r":
                    if i + 1 < n and raw[i + 1] == "\n":
                        row.append("".join(buf))
                        buf = []
                        rows.append(row)
                        row = []
                        just_closed_q = False
                        field_start = True
                        i += 2
                    else:
                        return None
                else:
                    return None
            elif field_start and ch == '"':
                in_q = True
                field_start = False
                i += 1
            elif ch == '"':
                return None
            elif ch == ",":
                row.append("".join(buf))
                buf = []
                field_start = True
                i += 1
            elif ch == "\n":
                if not row and not buf:
                    return None
                row.append("".join(buf))
                buf = []
                rows.append(row)
                row = []
                field_start = True
                i += 1
            elif ch == "\r":
                if i + 1 < n and raw[i + 1] == "\n":
                    if not row and not buf:
                        return None
                    row.append("".join(buf))
                    buf = []
                    rows.append(row)
                    row = []
                    field_start = True
                    i += 2
                else:
                    return None
            else:
                buf.append(ch)
                if len(buf) > 4096:
                    return None
                field_start = False
                i += 1
        if len(rows) > max_rows + 1:
            return None
    if in_q:
        return None
    if row or buf or just_closed_q:
        row.append("".join(buf))
        rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1:
        return None
    if tuple(rows[0]) != header:
        return None
    data = rows[1:]
    for r in data:
        if len(r) != ncols:
            return None
    return data


def _parse_edi(raw: Any) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 8000:
        return None
    for ch in raw:
        o = ord(ch)
        if o < 32 or o > 126:
            return None
    s = raw.strip()
    if not s or s[-1] != "~":
        return None
    parts = s[:-1].split("~")
    segs: list[list[str]] = []
    for part in parts:
        if not part:
            return None
        els = part.split("*")
        for e in els:
            if not e:
                return None
        segs.append(els)
    return segs


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    if payload is None:
        return _need(tid, list(REQ_FIELDS[tid]))
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    ks = set(payload.keys())
    req = REQ_FIELDS[tid]
    if tid == "fin-ar-interco-service-markup":
        allowed = {"markup_bp", "pools", "pools_csv"}
        if not ks.issubset(allowed) or ("pools" in payload and "pools_csv" in payload):
            return _inv(tid, "bad_shape")
        miss = [k for k in ("markup_bp",) if k not in payload or payload[k] is None]
        if "pools_csv" in payload:
            if payload["pools_csv"] is None:
                miss.append("pools_csv")
        elif "pools" not in payload or payload["pools"] is None:
            miss.append("pools")
        return _need(tid, miss) if miss else None
    if not ks.issubset(set(req)):
        return _inv(tid, "bad_shape")
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _need(tid, miss) if miss else None


def _ap_reject_fix(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    tax = _int_in(d["tax"], 0, 10**11)
    pos = d["pos"]
    inv = d["inv"]
    if tax is None or type(pos) is not list or not (1 <= len(pos) <= 20) or type(inv) is not list or not (1 <= len(inv) <= 20):
        return _inv(tid, "bad_value")
    po_map: dict[str, tuple[int, str, int]] = {}
    for p in pos:
        if type(p) is not dict or set(p.keys()) != {"no", "qty", "uom", "price"}:
            return _inv(tid, "bad_shape")
        no = _str_id(p["no"], 20)
        qty = _int_in(p["qty"], 1, 10**9)
        uom = _str_id(p["uom"], 8)
        price = _int_in(p["price"], 1, 10**11)
        if no is None or qty is None or uom not in UOMS or price is None or no in po_map:
            return _inv(tid, "bad_value")
        po_map[no] = (qty, uom, price)
    seen: set[str] = set()
    rejections: list[dict[str, Any]] = []
    clean: list[tuple[str, str, int, int]] = []
    unknown_flag = False
    for ln in inv:
        if type(ln) is not dict or set(ln.keys()) != {"id", "no", "qty", "uom", "price", "line_tax"}:
            return _inv(tid, "bad_shape")
        iid = _str_id(ln["id"], 40)
        no = _str_id(ln["no"], 20)
        qty = _int_in(ln["qty"], 1, 10**9)
        uom = _str_id(ln["uom"], 8)
        price = _int_in(ln["price"], 1, 10**11)
        ltax = _int_in(ln["line_tax"], 0, 10**11)
        if iid is None or no is None or qty is None or uom not in UOMS or price is None or ltax is None or iid in seen:
            return _inv(tid, "bad_value")
        seen.add(iid)
        reasons: list[str] = []
        if no not in po_map:
            reasons.append("unknown_po_line")
            unknown_flag = True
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
            rejections.append({"line_id": iid, "reasons": reasons})
    clean.sort(key=lambda x: x[0])
    clean_out = [
        {"po_line_no": no, "uom": uom, "qty": qty, "unit_price_cents": price, "amount_cents": qty * price}
        for no, uom, qty, price in clean
    ]
    subtotal = sum(x["amount_cents"] for x in clean_out)
    return {
        "task_id": tid,
        "status": "valid",
        "rejection_count": len(rejections),
        "rejections": rejections,
        "resubmittable": not unknown_flag,
        "clean_lines": clean_out,
        "subtotal_cents": subtotal,
        "tax_cents": tax,
        "total_cents": subtotal + tax,
    }


def _term_buyout(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    months = _int_in(d["months"], 1, 120)
    fee = _int_in(d["monthly_fee_cents"], 1, 10**9)
    pbp = _int_in(d["penalty_bp"], 0, 10000)
    defr = _int_in(d["deferred_cents"], 0, 10**14)
    if None in (months, fee, pbp, defr):
        return _inv(tid, "bad_value")
    assert months is not None and fee is not None and pbp is not None and defr is not None
    remaining = months * fee
    penalty = _div_he(remaining * pbp, 10000)
    bill = remaining + penalty
    return {
        "task_id": tid,
        "status": "valid",
        "remaining_months": months,
        "remaining_unbilled_cents": remaining,
        "penalty_bp": pbp,
        "early_term_fee_cents": penalty,
        "buyout_bill_cents": bill,
        "deferred_revenue_closed_cents": defr,
        "total_revenue_cents": bill + defr,
    }


def _edi810(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    segs = _parse_edi(d["edi"])
    if segs is None:
        return _inv(tid, "bad_edi")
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
                return _inv(tid, "bad_edi")
            big = 1
        elif tag == "IT1":
            if len(els) != 5:
                return _inv(tid, "bad_edi")
            no = _str_id(els[1], 20)
            qty = _csv_int(els[2], 1, 10**9)
            uom = _str_id(els[3], 8)
            price = _csv_int(els[4], 0, 10**11)
            if no is None or qty is None or uom is None or price is None or no in seen_no:
                return _inv(tid, "bad_edi")
            seen_no.add(no)
            lines.append((qty, price))
        elif tag in ("SAC", "TXI"):
            if len(els) != 3:
                return _inv(tid, "bad_edi")
            code = _str_id(els[1], 8)
            amt = _csv_int(els[2], -10**11, 10**11)
            if code is None or amt is None:
                return _inv(tid, "bad_edi")
            adj += amt
        elif tag == "TDS":
            if len(els) != 2 or tds is not None:
                return _inv(tid, "bad_edi")
            val = _csv_int(els[1], 0, 10**15)
            if val is None:
                return _inv(tid, "bad_edi")
            tds = val
        elif tag == "CTT":
            if len(els) != 2 or ctt is not None:
                return _inv(tid, "bad_edi")
            val = _csv_int(els[1], 0, 10000)
            if val is None:
                return _inv(tid, "bad_edi")
            ctt = val
        else:
            return _inv(tid, "bad_edi")
    if not big or tds is None or ctt is None or not lines:
        return _inv(tid, "bad_edi")
    computed = sum(q * p for q, p in lines) + adj
    line_count = len(lines)
    ctt_ok = ctt == line_count
    tds_ok = tds == computed
    return {
        "task_id": tid,
        "status": "valid",
        "line_count": line_count,
        "ctt_count": ctt,
        "ctt_matches": ctt_ok,
        "computed_total_cents": computed,
        "tds_total_cents": tds,
        "tds_matches": tds_ok,
        "all_checks_pass": ctt_ok and tds_ok,
    }


def _edi820(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    segs = _parse_edi(d["edi"])
    if segs is None:
        return _inv(tid, "bad_edi")
    bpr: int | None = None
    rmr_map: dict[str, int] = {}
    adx_codes: set[str] = set()
    adx_total = 0
    for els in segs:
        tag = els[0]
        if tag == "BPR":
            if len(els) != 2 or bpr is not None:
                return _inv(tid, "bad_edi")
            val = _csv_int(els[1], 0, 10**15)
            if val is None:
                return _inv(tid, "bad_edi")
            bpr = val
        elif tag == "RMR":
            if len(els) != 3:
                return _inv(tid, "bad_edi")
            iid = _str_id(els[1], 40)
            paid = _csv_int(els[2], 0, 10**15)
            if iid is None or paid is None or iid in rmr_map:
                return _inv(tid, "bad_edi")
            rmr_map[iid] = paid
        elif tag == "ADX":
            if len(els) != 4:
                return _inv(tid, "bad_edi")
            iid = _str_id(els[1], 40)
            code = _str_id(els[2], 16)
            amt = _csv_int(els[3], -10**15, 10**15)
            if iid is None or code is None or amt is None:
                return _inv(tid, "bad_edi")
            adx_codes.add(code)
            adx_total += amt
        else:
            return _inv(tid, "bad_edi")
    if bpr is None or not rmr_map:
        return _inv(tid, "bad_edi")
    rmr_total = sum(rmr_map.values())
    return {
        "task_id": tid,
        "status": "valid",
        "payment_total_cents": bpr,
        "invoice_count": len(rmr_map),
        "rmr_total_cents": rmr_total,
        "rmr_matches_bpr": rmr_total == bpr,
        "adx_total_cents": adx_total,
        "net_applied_cents": rmr_total + adx_total,
        "adx_codes": sorted(adx_codes),
        "balanced": rmr_total == bpr,
    }


def _era835(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    segs = _parse_edi(d["edi"])
    if segs is None:
        return _inv(tid, "bad_edi")
    bpr: int | None = None
    claims: dict[str, tuple[int, int]] = {}
    co = pr = oa = 0
    carc: set[str] = set()
    rarc_pairs: list[tuple[str, str]] = []
    for els in segs:
        tag = els[0]
        if tag == "BPR":
            if len(els) != 2 or bpr is not None:
                return _inv(tid, "bad_edi")
            val = _csv_int(els[1], 0, 10**15)
            if val is None:
                return _inv(tid, "bad_edi")
            bpr = val
        elif tag == "CLP":
            if len(els) != 4:
                return _inv(tid, "bad_edi")
            cid = _str_id(els[1], 40)
            billed = _csv_int(els[2], 0, 10**15)
            paid = _csv_int(els[3], 0, 10**15)
            if cid is None or billed is None or paid is None or cid in claims:
                return _inv(tid, "bad_edi")
            claims[cid] = (billed, paid)
        elif tag == "CAS":
            if len(els) != 4:
                return _inv(tid, "bad_edi")
            grp = _str_id(els[1], 4)
            code = _str_id(els[2], 16)
            amt = _csv_int(els[3], 0, 10**15)
            if grp not in ("CO", "PR", "OA") or code is None or amt is None:
                return _inv(tid, "bad_edi")
            carc.add(code)
            if grp == "CO":
                co += amt
            elif grp == "PR":
                pr += amt
            else:
                oa += amt
        elif tag == "RARC":
            if len(els) != 3:
                return _inv(tid, "bad_edi")
            cid = _str_id(els[1], 40)
            code = _str_id(els[2], 16)
            if cid is None or code is None:
                return _inv(tid, "bad_edi")
            rarc_pairs.append((cid, code))
        else:
            return _inv(tid, "bad_edi")
    if bpr is None or not claims:
        return _inv(tid, "bad_edi")
    rarc: set[str] = set()
    for cid, code in rarc_pairs:
        if cid not in claims:
            return _inv(tid, "bad_edi")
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


def _escrow_draw(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    funded = _int_in(d["funded_cents"], 0, 10**14)
    fee_bp = _int_in(d["fee_bp"], 0, 5000)
    ar_open = _int_in(d["ar_open_cents"], 0, 10**14)
    miles = d["milestones"]
    if None in (funded, fee_bp, ar_open) or type(miles) is not list or not (1 <= len(miles) <= 20):
        return _inv(tid, "bad_value")
    assert funded is not None and fee_bp is not None and ar_open is not None
    seen: set[str] = set()
    approved = 0
    unsigned = 0
    for m in miles:
        if type(m) is not dict or set(m.keys()) != {"id", "amount_cents", "signed_off"}:
            return _inv(tid, "bad_shape")
        mid = _str_id(m["id"], 40)
        amt = _int_in(m["amount_cents"], 1, 10**12)
        so = m["signed_off"]
        if mid is None or mid in seen or amt is None or type(so) is not bool:
            return _inv(tid, "bad_value")
        seen.add(mid)
        if so:
            approved += amt
        else:
            unsigned += 1
    gross = funded if funded <= approved else approved
    fee = _div_he(gross * fee_bp, 10000)
    net = gross - fee
    variance = net - ar_open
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
        "ar_tie_variance_cents": variance,
        "ties_out": variance == 0,
    }


def _freight_accessorial(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    free_min = _int_in(d["free_min"], 0, 10000)
    rate = _int_in(d["detention_rate_cents"], 0, 10**8)
    t_in = _int_in(d["in_min"], 0, 1440)
    t_out = _int_in(d["out_min"], 0, 2880)
    lift = d["liftgate"]
    lift_cents = _int_in(d["liftgate_cents"], 0, 10**9)
    lumper = _int_in(d["lumper_cents"], 0, 10**9)
    if None in (free_min, rate, t_in, t_out, lift_cents, lumper) or type(lift) is not bool:
        return _inv(tid, "bad_value")
    assert free_min is not None and rate is not None and t_in is not None and t_out is not None
    assert lift_cents is not None and lumper is not None
    if t_out < t_in:
        return _inv(tid, "bad_value")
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


def _fx_wire_clearing(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    fc = _int_in(d["fc_minor"], 1, 10**13)
    rate = _int_in(d["settle_rate_micros"], 1, 10**10)
    bank_fee = _int_in(d["bank_fee_cents"], 0, 10**11)
    booked = _int_in(d["booked_ar_cents"], 1, 10**15)
    if None in (fc, rate, bank_fee, booked):
        return _inv(tid, "bad_value")
    assert fc is not None and rate is not None and bank_fee is not None and booked is not None
    gross = _div_he(fc * rate, 1000000)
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


def _fx_ar_reval(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    invs = d["invoices"]
    if type(invs) is not list or not (1 <= len(invs) <= 20):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    booked_total = 0
    reval_total = 0
    for iv in invs:
        if type(iv) is not dict or set(iv.keys()) != {"id", "fc_minor", "book_rate_micros", "spot_rate_micros"}:
            return _inv(tid, "bad_shape")
        iid = _str_id(iv["id"], 40)
        fc = _int_in(iv["fc_minor"], 1, 10**13)
        br = _int_in(iv["book_rate_micros"], 1, 10**10)
        sr = _int_in(iv["spot_rate_micros"], 1, 10**10)
        if iid is None or iid in seen or None in (fc, br, sr):
            return _inv(tid, "bad_value")
        assert fc is not None and br is not None and sr is not None
        seen.add(iid)
        booked_total += _div_he(fc * br, 1000000)
        reval_total += _div_he(fc * sr, 1000000)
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


def _installment_current(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    balance = _int_in(d["balance_cents"], 1, 10**14)
    rate_bp = _int_in(d["annual_rate_bp"], 0, 10000)
    payment = _int_in(d["payment_cents"], 1, 10**12)
    term = _int_in(d["term_months"], 1, 360)
    if None in (balance, rate_bp, payment, term):
        return _inv(tid, "bad_value")
    assert balance is not None and rate_bp is not None and payment is not None
    if _div_he(balance * rate_bp, 120000) >= payment:
        return _inv(tid, "bad_value")
    bal = balance
    current = 0
    interest_sum = 0
    assert term is not None
    horizon = 12 if term >= 12 else term
    for _ in range(horizon):
        if bal == 0:
            break
        interest = _div_he(bal * rate_bp, 120000)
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


def _installment_tax_point(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    contract = _int_in(d["contract_cents"], 1, 10**14)
    tax_bp = _int_in(d["tax_bp"], 0, 5000)
    point = _str_id(d["tax_point"], 16)
    insts = d["installments"]
    if None in (contract, tax_bp) or point not in ("upfront", "prorata") or type(insts) is not list or not (1 <= len(insts) <= 24):
        return _inv(tid, "bad_value")
    assert contract is not None and tax_bp is not None
    vals: list[int] = []
    for x in insts:
        v = _int_in(x, 1, 10**14)
        if v is None:
            return _inv(tid, "bad_value")
        vals.append(v)
    if sum(vals) != contract:
        return _inv(tid, "bad_value")
    total_tax = _div_he(contract * tax_bp, 10000)
    taxes: list[int] = []
    if point == "upfront":
        taxes = [total_tax] + [0] * (len(vals) - 1)
    else:
        acc = 0
        for i, v in enumerate(vals):
            if i == len(vals) - 1:
                t = total_tax - acc
            else:
                t = _div_he(total_tax * v, contract)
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


def _interco_markup(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    markup_bp = _int_in(d["markup_bp"], 0, 5000)
    if markup_bp is None:
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    items: list[tuple[str, int]] = []
    if "pools_csv" in d:
        rows = _parse_strict_csv(d["pools_csv"], ("entity", "cost_cents"), max_rows=50)
        if rows is None:
            return _inv(tid, "bad_csv")
        for r in rows:
            ent = _str_id(r[0], 40)
            cost = _csv_int(r[1], 1, 10**14)
            if ent is None or ent in seen or cost is None:
                return _inv(tid, "bad_value")
            seen.add(ent)
            items.append((ent, cost))
    else:
        pools = d["pools"]
        if type(pools) is not list or not (1 <= len(pools) <= 50):
            return _inv(tid, "bad_value")
        for p in pools:
            if type(p) is not dict or set(p.keys()) != {"entity", "cost_cents"}:
                return _inv(tid, "bad_shape")
            ent = _str_id(p["entity"], 40)
            cost = _int_in(p["cost_cents"], 1, 10**14)
            if ent is None or ent in seen or cost is None:
                return _inv(tid, "bad_value")
            seen.add(ent)
            items.append((ent, cost))
    rows_out: list[dict[str, Any]] = []
    total_cost = 0
    total_markup = 0
    for ent, cost in sorted(items, key=lambda x: x[0]):
        mk = _div_he(cost * markup_bp, 10000)
        total_cost += cost
        total_markup += mk
        rows_out.append({
            "entity": ent,
            "cost_cents": cost,
            "markup_cents": mk,
            "billing_cents": cost + mk,
        })
    total_billing = total_cost + total_markup
    return {
        "task_id": tid,
        "status": "valid",
        "entity_count": len(rows_out),
        "total_cost_cents": total_cost,
        "total_markup_cents": total_markup,
        "total_billing_cents": total_billing,
        "balanced": total_billing == total_cost + total_markup,
        "entities": rows_out,
        "ap_keys": sorted(seen),
    }


def _iolta_transfer(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bals = d["balances"]
    bills = d["bills"]
    if type(bals) is not list or not (1 <= len(bals) <= 20) or type(bills) is not list or not (1 <= len(bills) <= 20):
        return _inv(tid, "bad_value")
    bal_map: dict[str, int] = {}
    for b in bals:
        if type(b) is not dict or set(b.keys()) != {"client", "balance_cents"}:
            return _inv(tid, "bad_shape")
        client = _str_id(b["client"], 40)
        bal = _int_in(b["balance_cents"], 0, 10**14)
        if client is None or client in bal_map or bal is None:
            return _inv(tid, "bad_value")
        bal_map[client] = bal
    seen_bills: set[str] = set()
    requested: dict[str, int] = {}
    for bill in bills:
        if type(bill) is not dict or set(bill.keys()) != {"bill_id", "client", "amount_cents"}:
            return _inv(tid, "bad_shape")
        bid = _str_id(bill["bill_id"], 40)
        client = _str_id(bill["client"], 40)
        amt = _int_in(bill["amount_cents"], 1, 10**14)
        if bid is None or bid in seen_bills or client is None or client not in bal_map or amt is None:
            return _inv(tid, "bad_value")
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


def _cam_trueup(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    opex = _int_in(d["opex_cents"], 1, 10**14)
    occ = _int_in(d["occupancy_bp"], 1, 10000)
    t_sqft = _int_in(d["tenant_sqft"], 1, 10**8)
    b_sqft = _int_in(d["building_sqft"], 1, 10**8)
    stop = _int_in(d["base_year_stop_cents"], 0, 10**14)
    est = _int_in(d["est_paid_cents"], 0, 10**14)
    if None in (opex, occ, t_sqft, b_sqft, stop, est):
        return _inv(tid, "bad_value")
    assert opex is not None and occ is not None and t_sqft is not None and b_sqft is not None
    assert stop is not None and est is not None
    if t_sqft > b_sqft:
        return _inv(tid, "bad_value")
    grossed = _div_he(opex * 10000, occ)
    share = _div_he(grossed * t_sqft, b_sqft)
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


def _late_fee_waive(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    fc = _int_in(d["fc_cents"], 0, 10**12)
    wbp = _int_in(d["waiver_bp"], 0, 10000)
    cap = _int_in(d["cap_cents"], 0, 10**12)
    prior = _int_in(d["prior_waivers"], 0, 100)
    vip = d["vip"]
    if None in (fc, wbp, cap, prior) or type(vip) is not bool:
        return _inv(tid, "bad_value")
    assert fc is not None and wbp is not None and cap is not None and prior is not None
    applied_bp = wbp if (vip or prior == 0) else 0
    requested = _div_he(fc * applied_bp, 10000)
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


def _law_wip_prebill(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    cap = _int_in(d["cap_cents"], 1, 10**14)
    markdown_bp = _int_in(d["markdown_bp"], 0, 10000)
    entries = d["entries"]
    if None in (cap, markdown_bp) or type(entries) is not list or not (1 <= len(entries) <= 50):
        return _inv(tid, "bad_value")
    assert cap is not None and markdown_bp is not None
    seen: set[str] = set()
    gross = 0
    for e in entries:
        if type(e) is not dict or set(e.keys()) != {"id", "hours_hundredths", "rate_cents"}:
            return _inv(tid, "bad_shape")
        eid = _str_id(e["id"], 40)
        hrs = _int_in(e["hours_hundredths"], 0, 10**7)
        rate = _int_in(e["rate_cents"], 0, 10**9)
        if eid is None or eid in seen or hrs is None or rate is None:
            return _inv(tid, "bad_value")
        seen.add(eid)
        gross += _div_he(hrs * rate, 100)
    markdown = _div_he(gross * markdown_bp, 10000)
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


def _layaway_forfeit(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    price = _int_in(d["price_cents"], 1, 10**12)
    fee_bp = _int_in(d["fee_bp"], 0, 5000)
    deps = d["deposits"]
    if None in (price, fee_bp) or type(deps) is not list or not (1 <= len(deps) <= 20):
        return _inv(tid, "bad_value")
    assert price is not None and fee_bp is not None
    seen: set[str] = set()
    total = 0
    for dp in deps:
        if type(dp) is not dict or set(dp.keys()) != {"id", "amount_cents"}:
            return _inv(tid, "bad_shape")
        did = _str_id(dp["id"], 40)
        amt = _int_in(dp["amount_cents"], 1, 10**12)
        if did is None or did in seen or amt is None:
            return _inv(tid, "bad_value")
        seen.add(did)
        total += amt
    fee = _div_he(price * fee_bp, 10000)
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


def _loyalty_asc606(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    opening = _int_in(d["opening_points"], 0, 10**12)
    issued = _int_in(d["issued_points"], 0, 10**12)
    redeemed = _int_in(d["redeemed_points"], 0, 10**12)
    expired = _int_in(d["expired_points"], 0, 10**12)
    value = _int_in(d["value_hundredths"], 1, 10**8)
    breakage_bp = _int_in(d["breakage_bp"], 0, 10000)
    if None in (opening, issued, redeemed, expired, value, breakage_bp):
        return _inv(tid, "bad_value")
    assert opening is not None and issued is not None and redeemed is not None and expired is not None
    assert value is not None and breakage_bp is not None
    if redeemed + expired > opening + issued:
        return _inv(tid, "bad_value")
    outstanding = opening + issued - redeemed - expired
    opening_liab = _div_he(opening * value, 100)
    issued_value = _div_he(issued * value, 100)
    breakage = _div_he(issued_value * breakage_bp, 10000)
    deferred_added = issued_value
    rec_redeem = _div_he(redeemed * value, 100)
    rec_expire = _div_he(expired * value, 100)
    recognized = rec_redeem + rec_expire
    ending = max(0, opening_liab + deferred_added - recognized)
    expected_ending = _div_he(outstanding * value, 100)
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


def _marketplace_take(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    take_bp = _int_in(d["take_bp"], 0, 5000)
    proc_bp = _int_in(d["processing_bp"], 0, 5000)
    orders = d["orders"]
    if None in (take_bp, proc_bp) or type(orders) is not list or not (1 <= len(orders) <= 50):
        return _inv(tid, "bad_value")
    assert take_bp is not None and proc_bp is not None
    seen: set[str] = set()
    gross_sum = buyer_sum = comm_sum = proc_sum = coupon_sum = payout_sum = 0
    for o in orders:
        if type(o) is not dict or set(o.keys()) != {"id", "seller", "gross_cents", "coupon_cents"}:
            return _inv(tid, "bad_shape")
        oid = _str_id(o["id"], 40)
        seller = _str_id(o["seller"], 40)
        gross = _int_in(o["gross_cents"], 1, 10**12)
        coupon = _int_in(o["coupon_cents"], 0, 10**12)
        if oid is None or oid in seen or seller is None or gross is None or coupon is None or coupon > gross:
            return _inv(tid, "bad_value")
        seen.add(oid)
        comm = _div_he(gross * take_bp, 10000)
        proc = _div_he(gross * proc_bp, 10000)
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


def _min_commit_shortfall(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    min_commit = _int_in(d["min_commit_cents"], 1, 10**14)
    usage = _int_in(d["invoiced_usage_cents"], 0, 10**14)
    if None in (min_commit, usage):
        return _inv(tid, "bad_value")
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
        "utilization_bp": _div_he(usage * 10000, min_commit),
    }


HANDLERS = {
    "fin-ar-coupa-ariba-reject-fix": _ap_reject_fix,
    "fin-ar-early-term-fee-invoice": _term_buyout,
    "fin-ar-edi-810-segment-validate": _edi810,
    "fin-ar-edi-820-remit-cash-app": _edi820,
    "fin-ar-era-835-payer-reconcile": _era835,
    "fin-ar-escrow-milestone-draw": _escrow_draw,
    "fin-ar-freight-accessorial-bill": _freight_accessorial,
    "fin-ar-fx-lockbox-wire-clearing": _fx_wire_clearing,
    "fin-ar-fx-open-ar-reval-sched": _fx_ar_reval,
    "fin-ar-installment-rec-current": _installment_current,
    "fin-ar-installment-tax-point": _installment_tax_point,
    "fin-ar-interco-service-markup": _interco_markup,
    "fin-ar-iolta-trust-transfer": _iolta_transfer,
    "fin-ar-landlord-cam-bill-pool": _cam_trueup,
    "fin-ar-late-fee-goodwill-waive": _late_fee_waive,
    "fin-ar-law-firm-wip-prebill": _law_wip_prebill,
    "fin-ar-layaway-forfeit-split": _layaway_forfeit,
    "fin-ar-loyalty-points-asc606": _loyalty_asc606,
    "fin-ar-marketplace-take-rate": _marketplace_take,
    "fin-ar-min-commit-shortfall-bill": _min_commit_shortfall,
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
    ap = argparse.ArgumentParser(description="Deterministic renderer for fin-ar-coupa-ariba-reject-fix")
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
