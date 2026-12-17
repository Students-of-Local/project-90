#!/usr/bin/env python3
"""Deterministic renderer for cx-auction-lot-settlement-calc."""
from __future__ import annotations
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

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

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "cx-auction-lot-settlement-calc": "cx-auction-lot-settlement-calc",
  "cx-b2b-credit-limit-hold-eval": "cx-b2b-credit-limit-hold-eval",
  "cx-b2b-moq-case-cart-lint": "cx-b2b-moq-case-cart-lint",
  "cx-backinstock-waitlist-alloc": "cx-backinstock-waitlist-alloc",
  "cx-backorder-auth-expiry-qa": "cx-backorder-auth-expiry-qa",
  "cx-edi-850-856-810-match": "cx-edi-850-856-810-match",
  "cx-endcap-display-stock-alloc": "cx-endcap-display-stock-alloc",
  "cx-facet-filter-index-audit": "cx-facet-filter-index-audit",
  "cx-fba-inbound-carton-tieout": "cx-fba-inbound-carton-tieout",
  "cx-fefo-lot-expiry-allocate": "cx-fefo-lot-expiry-allocate",
  "cx-hs-tariff-code-validate": "cx-hs-tariff-code-validate",
  "cx-nutrition-panel-kcal-math": "cx-nutrition-panel-kcal-math",
  "cx-order-fraud-signal-rule-eval": "cx-order-fraud-signal-rule-eval",
  "cx-origin-fiber-pct-100": "cx-origin-fiber-pct-100",
  "cx-packaging-netwt-label-lint": "cx-packaging-netwt-label-lint",
  "cx-pos-till-blind-count-tie": "cx-pos-till-blind-count-tie",
  "cx-pos-ztape-tender-tieout": "cx-pos-ztape-tender-tieout",
  "cx-preorder-deposit-capture-tie": "cx-preorder-deposit-capture-tie",
  "cx-product-dim-unit-tieout": "cx-product-dim-unit-tieout",
  "cx-product-image-spec-audit": "cx-product-image-spec-audit"
}
REQ_FIELDS = {
  "cx-auction-lot-settlement-calc": [
    "reserve_cents",
    "winning_bid_cents",
    "tier1_cap_cents",
    "tier1_bps",
    "tier2_bps",
    "tax_bps",
    "seller_commission_bps"
  ],
  "cx-b2b-credit-limit-hold-eval": [
    "credit_limit_cents",
    "open_ar_cents",
    "pending_cart_cents",
    "past_due_days"
  ],
  "cx-b2b-moq-case-cart-lint": [
    "min_order_cents",
    "lines"
  ],
  "cx-backinstock-waitlist-alloc": [
    "sku",
    "units",
    "mult"
  ],
  "cx-backorder-auth-expiry-qa": [
    "order_id",
    "auth_date",
    "as_of"
  ],
  "cx-edi-850-856-810-match": [
    "sku",
    "ordered_qty",
    "shipped_qty",
    "invoiced_qty",
    "po_cents",
    "inv_cents"
  ],
  "cx-endcap-display-stock-alloc": [
    "stock",
    "pack_size",
    "stores"
  ],
  "cx-facet-filter-index-audit": [
    "facet"
  ],
  "cx-fba-inbound-carton-tieout": [
    "po_totals"
  ],
  "cx-fefo-lot-expiry-allocate": [
    "as_of",
    "min_shelf_days",
    "demand",
    "lots"
  ],
  "cx-hs-tariff-code-validate": [
    "hs_code",
    "category"
  ],
  "cx-nutrition-panel-kcal-math": [
    "protein_g",
    "carbs_g",
    "fat_g",
    "declared_kcal",
    "sodium_mg",
    "sodium_dv_pct"
  ],
  "cx-order-fraud-signal-rule-eval": [
    "velocity_24h",
    "geo_mismatch",
    "avs",
    "cvv",
    "free_email"
  ],
  "cx-origin-fiber-pct-100": [
    "origin",
    "cotton_pct",
    "polyester_pct",
    "elastane_pct"
  ],
  "cx-packaging-netwt-label-lint": [
    "grams",
    "ounces_hundredths",
    "upc",
    "ingredients",
    "weights_g",
    "quiet_zone_mm"
  ],
  "cx-pos-till-blind-count-tie": [
    "register_id",
    "float_cents",
    "pos_cash_cents",
    "counts"
  ],
  "cx-pos-ztape-tender-tieout": [
    "store_id",
    "gross_cents",
    "returns_cents",
    "tax_cents",
    "cash_cents",
    "visa_mc_cents",
    "amex_cents",
    "gift_cents",
    "mobile_cents"
  ],
  "cx-preorder-deposit-capture-tie": [
    "as_of",
    "orders"
  ],
  "cx-product-dim-unit-tieout": [
    "rows"
  ],
  "cx-product-image-spec-audit": [
    "catalog",
    "media"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-auction-lot-settlement-calc": [
    "reserve_cents",
    "seller_commission_bps",
    "tax_bps",
    "tier1_bps",
    "tier1_cap_cents",
    "tier2_bps",
    "winning_bid_cents"
  ],
  "cx-b2b-credit-limit-hold-eval": [
    "credit_limit_cents",
    "open_ar_cents",
    "past_due_days",
    "pending_cart_cents"
  ],
  "cx-b2b-moq-case-cart-lint": [
    "lines",
    "min_order_cents"
  ],
  "cx-backinstock-waitlist-alloc": [
    "mult",
    "sku",
    "units",
    "waitlist",
    "waitlist_csv"
  ],
  "cx-backorder-auth-expiry-qa": [
    "as_of",
    "auth_date",
    "order_id"
  ],
  "cx-edi-850-856-810-match": [
    "inv_cents",
    "invoiced_qty",
    "ordered_qty",
    "po_cents",
    "shipped_qty",
    "sku"
  ],
  "cx-endcap-display-stock-alloc": [
    "pack_size",
    "stock",
    "stores"
  ],
  "cx-facet-filter-index-audit": [
    "facet",
    "rows",
    "rows_csv"
  ],
  "cx-fba-inbound-carton-tieout": [
    "boxes",
    "boxes_csv",
    "po_totals"
  ],
  "cx-fefo-lot-expiry-allocate": [
    "as_of",
    "demand",
    "lots",
    "min_shelf_days"
  ],
  "cx-hs-tariff-code-validate": [
    "category",
    "hs_code"
  ],
  "cx-nutrition-panel-kcal-math": [
    "carbs_g",
    "declared_kcal",
    "fat_g",
    "protein_g",
    "sodium_dv_pct",
    "sodium_mg"
  ],
  "cx-order-fraud-signal-rule-eval": [
    "avs",
    "cvv",
    "free_email",
    "geo_mismatch",
    "velocity_24h"
  ],
  "cx-origin-fiber-pct-100": [
    "cotton_pct",
    "elastane_pct",
    "origin",
    "polyester_pct"
  ],
  "cx-packaging-netwt-label-lint": [
    "grams",
    "ingredients",
    "ounces_hundredths",
    "quiet_zone_mm",
    "upc",
    "weights_g"
  ],
  "cx-pos-till-blind-count-tie": [
    "counts",
    "float_cents",
    "pos_cash_cents",
    "register_id"
  ],
  "cx-pos-ztape-tender-tieout": [
    "amex_cents",
    "cash_cents",
    "gift_cents",
    "gross_cents",
    "mobile_cents",
    "returns_cents",
    "store_id",
    "tax_cents",
    "visa_mc_cents"
  ],
  "cx-preorder-deposit-capture-tie": [
    "as_of",
    "orders"
  ],
  "cx-product-dim-unit-tieout": [
    "rows",
    "specs_csv"
  ],
  "cx-product-image-spec-audit": [
    "catalog",
    "media"
  ]
}.items()}
CSV_MODES = {
  "cx-backinstock-waitlist-alloc": [
    "waitlist",
    "waitlist_csv"
  ],
  "cx-facet-filter-index-audit": [
    "rows",
    "rows_csv"
  ],
  "cx-fba-inbound-carton-tieout": [
    "boxes",
    "boxes_csv"
  ],
  "cx-product-dim-unit-tieout": [
    "rows",
    "specs_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _H.need(tid, list(req))
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k != jf and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_auction(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("reserve_cents", "winning_bid_cents", "tier1_cap_cents",
               "tier1_bps", "tier2_bps", "tax_bps", "seller_commission_bps")
        missing = []
        for f in req:
            if f not in d or d[f] is None or (isinstance(d[f], str) and d[f].strip() == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        reserve = u.int_in(d.get("reserve_cents"), 0, 10**12)
        bid = u.int_in(d.get("winning_bid_cents"), 0, 10**12)
        cap = u.int_in(d.get("tier1_cap_cents"), 0, 10**12)
        bps1 = u.int_in(d.get("tier1_bps"), 0, 10000)
        bps2 = u.int_in(d.get("tier2_bps"), 0, 10000)
        tax_bps = u.int_in(d.get("tax_bps"), 0, 10000)
        comm_bps = u.int_in(d.get("seller_commission_bps"), 0, 10000)
        if None in (reserve, bid, cap, bps1, bps2, tax_bps, comm_bps):
            return u.inv(tid, "invalid_input")
        if bid < reserve:
            return u.inv(tid, "invalid_input")
        base = min(bid, cap)
        excess = bid - base
        premium = u.div_he(base * bps1, 10000) + u.div_he(excess * bps2, 10000)
        tax = u.div_he((bid + premium) * tax_bps, 10000)
        invoice = bid + premium + tax
        commission = u.div_he(bid * comm_bps, 10000)
        seller_net = bid - commission
        ok = (invoice == bid + premium + tax) and seller_net >= 0
        return {
            "task_id": tid, "status": "valid", "reserve_met": True,
            "hammer_cents": bid, "buyer_premium_cents": premium, "tax_cents": tax,
            "buyer_invoice_cents": invoice, "seller_commission_cents": commission,
            "seller_net_cents": seller_net, "reconcile_ok": ok,
        }

    def fn_render_credit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("credit_limit_cents", "open_ar_cents", "pending_cart_cents", "past_due_days")
        missing = []
        for f in req:
            if f not in d or d[f] is None or (isinstance(d[f], str) and d[f].strip() == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        limit = u.int_in(d.get("credit_limit_cents"), 0, 10**12)
        ar = u.int_in(d.get("open_ar_cents"), 0, 10**12)
        cart = u.int_in(d.get("pending_cart_cents"), 0, 10**12)
        days = u.int_in(d.get("past_due_days"), 0, 100000)
        if None in (limit, ar, cart, days):
            return u.inv(tid, "invalid_input")
        total = ar + cart
        over = total > limit
        past_due = days > 30
        return {
            "task_id": tid, "status": "valid", "credit_limit_cents": limit,
            "total_exposure_cents": total, "over_limit": over,
            "past_due_flag": past_due, "credit_hold": bool(over or past_due),
        }

    def fn_render_moq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for f in ("min_order_cents", "lines"):
            if f not in d or d[f] is None or (isinstance(d[f], str) and d[f].strip() == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        min_order = u.int_in(d.get("min_order_cents"), 0, 10**12)
        lines = d.get("lines")
        if min_order is None or not isinstance(lines, list) or len(lines) < 1 or len(lines) > 50:
            return u.inv(tid, "invalid_input")
        moq_bad = 0
        pack_bad = 0
        subtotal = 0
        for item in lines:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            sku = u.str_id(item.get("sku"))
            qty = u.int_in(item.get("qty"), 1, 10**7)
            moq = u.int_in(item.get("moq"), 1, 10**7)
            pack = u.int_in(item.get("pack"), 1, 10**7)
            price = u.int_in(item.get("price_cents"), 0, 10**12)
            if None in (sku, qty, moq, pack, price):
                return u.inv(tid, "invalid_input")
            if qty < moq:
                moq_bad += 1
            if qty % pack != 0:
                pack_bad += 1
            subtotal += qty * price
        shortfall = max(0, min_order - subtotal)
        ok = moq_bad == 0 and pack_bad == 0 and shortfall == 0
        return {
            "task_id": tid, "status": "valid", "line_count": len(lines),
            "subtotal_cents": subtotal, "moq_violations": moq_bad,
            "case_pack_violations": pack_bad, "min_order_shortfall_cents": shortfall,
            "ok": ok,
        }

    def fn_render_waitlist(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for f in ("sku", "units", "mult"):
            if f not in d or d[f] is None or (isinstance(d[f], str) and d[f].strip() == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        sku = u.str_id(d.get("sku"))
        units = u.int_in(d.get("units"), 0, 10**6)
        mult = u.int_in(d.get("mult"), 0, 10**6)
        if None in (sku, units, mult):
            return u.inv(tid, "invalid_input")
        csvv = d.get("waitlist_csv")
        rows = None
        if isinstance(csvv, str) and csvv.strip() != "":
            parsed = u.parse_csv(csvv, ("id", "d", "unsub"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            rows = parsed
        elif "waitlist" in d and d["waitlist"] is not None:
            wl = d["waitlist"]
            if not isinstance(wl, list) or len(wl) > 50:
                return u.inv(tid, "invalid_input")
            rows = wl
        else:
            return u.need(tid, ["waitlist"])
        records = []
        for row in rows:
            if isinstance(row, dict):
                sid = u.str_id(row.get("id"))
                dt = u.parse_date(row.get("d"))
                un = row.get("unsub")
                if not isinstance(un, bool):
                    return u.inv(tid, "invalid_input")
            elif isinstance(row, (list, tuple)) and len(row) == 3:
                sid = u.str_id(row[0])
                dt = u.parse_date(row[1])
                un = u.csv_bool(row[2])
            else:
                return u.inv(tid, "invalid_input")
            if None in (sid, dt, un):
                return u.inv(tid, "invalid_input")
            records.append((sid, dt, un))
        excluded = 0
        eligible = []
        for sid, dt, un in records:
            if un:
                excluded += 1
            else:
                eligible.append((dt, sid))
        eligible.sort()
        cap = units * mult
        wave_ids = [sid for _, sid in eligible[:cap]]
        return {
            "task_id": tid, "status": "valid", "sku": sku,
            "total_waitlist": len(records), "excluded_unsubscribed": excluded,
            "eligible_count": len(eligible), "wave_cap": cap,
            "wave_count": len(wave_ids), "wave_ids": wave_ids,
            "capped": len(eligible) > cap,
        }

    def fn_render_auth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for f in ("order_id", "auth_date", "as_of"):
            if f not in d or d[f] is None or (isinstance(d[f], str) and d[f].strip() == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        oid = u.str_id(d.get("order_id"))
        auth = u.parse_date(d.get("auth_date"))
        as_of = u.parse_date(d.get("as_of"))
        if None in (oid, auth, as_of) or as_of < auth:
            return u.inv(tid, "invalid_input")
        age = (as_of - auth).days * 24
        return {
            "task_id": tid, "status": "valid", "order_id": oid,
            "auth_age_hours": age, "capture_window_hours": 168,
            "needs_reauth": age > 168,
        }

    RENDER_FNS = {
        "cx-auction-lot-settlement-calc": fn_render_auction,
        "cx-b2b-credit-limit-hold-eval": fn_render_credit,
        "cx-b2b-moq-case-cart-lint": fn_render_moq,
        "cx-backinstock-waitlist-alloc": fn_render_waitlist,
        "cx-backorder-auth-expiry-qa": fn_render_auth,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_edi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("sku", "ordered_qty", "shipped_qty", "invoiced_qty", "po_cents", "inv_cents"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        sku = u.str_id(d["sku"])
        oq = u.int_in(d["ordered_qty"], 0, 1000000000)
        sq = u.int_in(d["shipped_qty"], 0, 1000000000)
        iq = u.int_in(d["invoiced_qty"], 0, 1000000000)
        pc = u.int_in(d["po_cents"], 0, 1000000000000)
        ic = u.int_in(d["inv_cents"], 0, 1000000000000)
        if sku is None or oq is None or sq is None or iq is None or pc is None or ic is None:
            return u.inv(tid, "bad_input")
        flags = []
        short = oq - sq if sq < oq else 0
        if sq < oq:
            flags.append("short_ship")
        if iq != sq:
            flags.append("inv_qty_mismatch")
        if ic != pc:
            flags.append("price_diff")
        flags.sort()
        match = oq == sq == iq and ic == pc
        return {
            "task_id": tid,
            "status": "valid",
            "sku": sku,
            "short_ship_qty": short,
            "inv_qty_diff": iq - sq,
            "price_diff_cents": ic - pc,
            "flags": flags,
            "match": match,
        }

    def fn_render_endcap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("stock", "pack_size", "stores"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        stock = u.int_in(d["stock"], 0, 1000000000000)
        pack = u.int_in(d["pack_size"], 1, 1000000000)
        if stock is None or pack is None:
            return u.inv(tid, "bad_input")
        raw_stores = d["stores"]
        if not isinstance(raw_stores, list) or len(raw_stores) == 0 or len(raw_stores) > 200:
            return u.inv(tid, "bad_input")
        store_map = {}
        for item in raw_stores:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            sid = u.str_id(item.get("id"))
            tier = u.int_in(item.get("tier"), 1, 3)
            vel = u.int_in(item.get("velocity"), 0, 1000000000)
            if sid is None or tier is None or vel is None or sid in store_map:
                return u.inv(tid, "bad_input")
            store_map[sid] = (tier, vel)
        total_vel = sum(v[1] for v in store_map.values())
        if total_vel <= 0:
            return u.inv(tid, "bad_input")
        total_packs = stock // pack
        base = {}
        rem = {}
        used = 0
        for sid, (tier, vel) in store_map.items():
            num = total_packs * vel
            base[sid] = num // total_vel
            rem[sid] = num % total_vel
            used += base[sid]
        left = total_packs - used
        order = sorted(store_map.keys(), key=lambda s: (-rem[s], s))
        for sid in order[:left]:
            base[sid] += 1
        allocs = []
        allocated_units = 0
        for sid in sorted(store_map.keys()):
            tier = store_map[sid][0]
            packs = base[sid]
            units = packs * pack
            allocated_units += units
            allocs.append({"store": sid, "tier": tier, "packs": packs, "units": units})
        return {
            "task_id": tid,
            "status": "valid",
            "pack_size": pack,
            "total_packs": total_packs,
            "allocated_units": allocated_units,
            "unallocated_units": stock - allocated_units,
            "allocations": allocs,
        }

    def fn_render_facet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if "facet" not in d or d["facet"] is None or (isinstance(d["facet"], str) and d["facet"].strip() == ""):
            miss.append("facet")
        rows_present = "rows" in d and d["rows"] is not None and not (isinstance(d["rows"], str) and d["rows"].strip() == "")
        csv_present = "rows_csv" in d and d["rows_csv"] is not None and not (
            isinstance(d["rows_csv"], str) and d["rows_csv"].strip() == ""
        )
        if not rows_present and not csv_present:
            miss.extend(["rows", "rows_csv"])
        if miss:
            return u.need(tid, sorted(miss))
        facet = u.str_id(d["facet"])
        if facet is None:
            return u.inv(tid, "bad_input")
        if rows_present and csv_present:
            return u.inv(tid, "bad_input")
        counts = {}
        if csv_present:
            raw = d["rows_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("value", "sku"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                val = u.str_id(row[0])
                sku = u.str_id(row[1])
                if val is None or sku is None:
                    return u.inv(tid, "bad_input")
                counts.setdefault(val, set()).add(sku)
        else:
            raw = d["rows"]
            if not isinstance(raw, list) or len(raw) > 200:
                return u.inv(tid, "bad_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                val = u.str_id(item.get("value"))
                sku = u.str_id(item.get("sku"))
                if val is None or sku is None:
                    return u.inv(tid, "bad_input")
                counts.setdefault(val, set()).add(sku)
        value_counts = {k: len(counts[k]) for k in sorted(counts.keys())}
        thin = sorted([k for k, n in value_counts.items() if n < 3])
        option_count = len(value_counts)
        bloated = option_count > 50
        return {
            "task_id": tid,
            "status": "valid",
            "facet": facet,
            "option_count": option_count,
            "bloated": bloated,
            "thin_values": thin,
            "value_counts": value_counts,
            "flagged": bloated or bool(thin),
        }

    def fn_render_fba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if "po_totals" not in d or d["po_totals"] is None or (isinstance(d["po_totals"], str) and d["po_totals"].strip() == ""):
            miss.append("po_totals")
        boxes_present = "boxes" in d and d["boxes"] is not None and not (
            isinstance(d["boxes"], str) and d["boxes"].strip() == ""
        )
        csv_present = "boxes_csv" in d and d["boxes_csv"] is not None and not (
            isinstance(d["boxes_csv"], str) and d["boxes_csv"].strip() == ""
        )
        if not boxes_present and not csv_present:
            miss.extend(["boxes", "boxes_csv"])
        if miss:
            return u.need(tid, sorted(miss))
        raw_po = d["po_totals"]
        if not isinstance(raw_po, dict) or len(raw_po) > 200:
            return u.inv(tid, "bad_input")
        po = {}
        for k, v in raw_po.items():
            sku = u.str_id(k)
            q = u.int_in(v, 0, 1000000000000)
            if sku is None or q is None or sku in po:
                return u.inv(tid, "bad_input")
            po[sku] = q
        if boxes_present and csv_present:
            return u.inv(tid, "bad_input")
        rows = []
        if csv_present:
            raw = d["boxes_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            data = u.parse_csv(raw, ("carton", "sku", "qty", "weight_lb", "max_in", "oversize"), max_rows=50)
            if data is None:
                return u.inv(tid, "bad_input")
            for rec in data:
                if not isinstance(rec, (list, tuple)) or len(rec) != 6:
                    return u.inv(tid, "bad_input")
                carton = u.str_id(rec[0])
                sku = u.str_id(rec[1])
                qty = u.csv_int(rec[2], 1, 10000000)
                wt = u.csv_int(rec[3], 1, 10000)
                dim = u.csv_int(rec[4], 1, 500)
                over = u.csv_bool(rec[5])
                if carton is None or sku is None or qty is None or wt is None or dim is None or over is None:
                    return u.inv(tid, "bad_input")
                rows.append((carton, sku, qty, wt, dim, over))
        else:
            raw = d["boxes"]
            if not isinstance(raw, list) or len(raw) > 200:
                return u.inv(tid, "bad_input")
            for rec in raw:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                carton = u.str_id(rec.get("carton"))
                sku = u.str_id(rec.get("sku"))
                qty = u.int_in(rec.get("qty"), 1, 10000000)
                wt = u.int_in(rec.get("weight_lb"), 1, 10000)
                dim = u.int_in(rec.get("max_in"), 1, 500)
                over = rec.get("oversize")
                if not isinstance(over, bool):
                    return u.inv(tid, "bad_input")
                if carton is None or sku is None or qty is None or wt is None or dim is None:
                    return u.inv(tid, "bad_input")
                rows.append((carton, sku, qty, wt, dim, over))
        sku_totals = {}
        carton_ids = set()
        bad = set()
        for carton, sku, qty, wt, dim, over in rows:
            carton_ids.add(carton)
            sku_totals[sku] = sku_totals.get(sku, 0) + qty
            if not over and (wt > 50 or dim > 25):
                bad.add(carton)
        mismatch = []
        all_skus = sorted(set(po.keys()) | set(sku_totals.keys()))
        for sku in all_skus:
            p = po.get(sku, 0)
            b = sku_totals.get(sku, 0)
            if p != b:
                mismatch.append({"sku": sku, "po": p, "boxed": b})
        sorted_totals = {k: sku_totals[k] for k in sorted(sku_totals.keys())}
        violations = sorted(bad)
        tied = len(mismatch) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "carton_count": len(carton_ids),
            "carton_ids": sorted(carton_ids),
            "sku_totals": sorted_totals,
            "mismatches": mismatch,
            "threshold_violations": violations,
            "tied_out": tied,
            "clean": tied and not violations,
        }

    def fn_render_fefo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("as_of", "min_shelf_days", "demand", "lots"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        as_of = u.parse_date(d["as_of"])
        min_days = u.int_in(d["min_shelf_days"], 0, 100000)
        demand = u.int_in(d["demand"], 0, 1000000000000)
        if as_of is None or min_days is None or demand is None:
            return u.inv(tid, "bad_input")
        raw_lots = d["lots"]
        if not isinstance(raw_lots, list) or len(raw_lots) == 0 or len(raw_lots) > 200:
            return u.inv(tid, "bad_input")
        lots = []
        seen = set()
        for item in raw_lots:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            lot_id = u.str_id(item.get("lot"))
            qty = u.int_in(item.get("qty"), 0, 1000000000000)
            expiry = u.parse_date(item.get("expiry"))
            if lot_id is None or qty is None or expiry is None or lot_id in seen:
                return u.inv(tid, "bad_input")
            seen.add(lot_id)
            lots.append((lot_id, qty, expiry))
        eligible = []
        remaining = {}
        for lot_id, qty, expiry in lots:
            remaining[lot_id] = qty
            if (expiry - as_of).days >= min_days:
                eligible.append((expiry, lot_id))
        eligible.sort(key=lambda x: (x[0], x[1]))
        need = demand
        allocated = []
        for expiry, lot_id in eligible:
            if need <= 0:
                break
            take = remaining[lot_id] if remaining[lot_id] < need else need
            if take > 0:
                remaining[lot_id] -= take
                need -= take
                allocated.append({"lot": lot_id, "expiry": expiry.isoformat(), "qty": take})
        allocated_qty = demand - need
        rem_out = {k: remaining[k] for k in sorted(remaining.keys())}
        return {
            "task_id": tid,
            "status": "valid",
            "as_of": as_of.isoformat(),
            "min_shelf_days": min_days,
            "demand": demand,
            "allocated": allocated,
            "allocated_qty": allocated_qty,
            "unfilled": need,
            "remaining": rem_out,
            "fulfilled": need == 0,
        }

    RENDER_FNS = {
        "cx-edi-850-856-810-match": fn_render_edi,
        "cx-endcap-display-stock-alloc": fn_render_endcap,
        "cx-facet-filter-index-audit": fn_render_facet,
        "cx-fba-inbound-carton-tieout": fn_render_fba,
        "cx-fefo-lot-expiry-allocate": fn_render_fefo,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_hs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        req = ("hs_code", "category")
        missing = [f for f in req if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == "")]
        if missing:
            return u.need(tid, sorted(missing))
        allowed = {"hs_code", "category"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        c = u.str_id(d.get("category"), cap=40)
        if c is None or c not in ("electronics", "apparel", "food", "cosmetics", "furniture"):
            return u.inv(tid, "bad_category")
        h = u.str_id(d.get("hs_code"), cap=20)
        if h is None or len(h) not in (6, 10):
            return u.inv(tid, "bad_hs_code")
        for ch in h:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_hs_code")
        chapter = h[0:2]
        allowed_ch = {"electronics": ("84", "85"), "apparel": ("61", "62"), "food": ("16", "19", "20", "21"), "cosmetics": ("33",), "furniture": ("94",)}
        if chapter not in allowed_ch[c]:
            return u.inv(tid, "category_mismatch")
        return {"task_id": tid, "status": "valid", "chapter": chapter, "category": c, "length": len(h), "valid_heading": True}

    def fn_render_nutrition(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        req = ("protein_g", "carbs_g", "fat_g", "declared_kcal", "sodium_mg", "sodium_dv_pct")
        missing = [f for f in req if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == "")]
        if missing:
            return u.need(tid, sorted(missing))
        allowed = {"protein_g", "carbs_g", "fat_g", "declared_kcal", "sodium_mg", "sodium_dv_pct"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        p = u.int_in(d.get("protein_g"), 0, 1000)
        c = u.int_in(d.get("carbs_g"), 0, 1000)
        f = u.int_in(d.get("fat_g"), 0, 1000)
        if p is None or c is None or f is None:
            return u.inv(tid, "bad_macro")
        kcal = u.int_in(d.get("declared_kcal"), 0, 10000)
        if kcal is None:
            return u.inv(tid, "bad_kcal")
        sod = u.int_in(d.get("sodium_mg"), 0, 100000)
        if sod is None:
            return u.inv(tid, "bad_sodium")
        dv = u.int_in(d.get("sodium_dv_pct"), 0, 1000)
        if dv is None:
            return u.inv(tid, "bad_dv")
        calc = 4 * p + 4 * c + 9 * f
        if abs(kcal - calc) > 5:
            return u.inv(tid, "kcal_mismatch")
        expected_dv = u.div_he(sod * 100, 2300)
        if dv != expected_dv:
            return u.inv(tid, "dv_mismatch")
        return {"task_id": tid, "status": "valid", "calc_kcal": calc, "declared_kcal": kcal, "sodium_dv_pct": dv, "kcal_ok": True, "dv_ok": True}

    def fn_render_fraud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        req = ("velocity_24h", "geo_mismatch", "avs", "cvv", "free_email")
        missing = [f for f in req if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == "")]
        if missing:
            return u.need(tid, sorted(missing))
        allowed = {"velocity_24h", "geo_mismatch", "avs", "cvv", "free_email"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        vel = u.int_in(d.get("velocity_24h"), 0, 100)
        if vel is None:
            return u.inv(tid, "bad_velocity")
        geo = d.get("geo_mismatch")
        if not isinstance(geo, bool):
            return u.inv(tid, "bad_geo")
        avs = u.str_id(d.get("avs"), cap=4)
        if avs is None or avs not in ("Y", "N"):
            return u.inv(tid, "bad_avs")
        cvv = u.str_id(d.get("cvv"), cap=4)
        if cvv is None or cvv not in ("M", "N"):
            return u.inv(tid, "bad_cvv")
        free = d.get("free_email")
        if not isinstance(free, bool):
            return u.inv(tid, "bad_free_email")
        pts = 0
        if vel >= 10:
            pts += 30
        elif vel >= 5:
            pts += 15
        if geo:
            pts += 20
        if avs == "N":
            pts += 15
        if cvv == "N":
            pts += 15
        if free:
            pts += 10
        decision = "cancel" if pts >= 60 else ("hold" if pts >= 30 else "approve")
        return {"task_id": tid, "status": "valid", "points": pts, "decision": decision}

    def fn_render_origin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        req = ("origin", "cotton_pct", "polyester_pct", "elastane_pct")
        missing = [f for f in req if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == "")]
        if missing:
            return u.need(tid, sorted(missing))
        allowed = {"origin", "cotton_pct", "polyester_pct", "elastane_pct"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        iso = ("US", "CN", "VN", "IN", "BD", "TR", "PK", "ID", "MX", "DE", "FR", "IT", "ES", "PT", "GB", "JP", "KR", "TW", "TH", "MY", "KH", "LK", "EG", "MA", "TN", "RO", "BG", "PL", "HN", "GT", "SV", "NI", "CR", "DO", "HT", "PE", "CO", "BR", "AR", "CL", "AU", "NZ", "CA", "ZA", "ET", "KE", "TZ", "UG", "GH", "NG", "CI", "SN")
        o = u.str_id(d.get("origin"), cap=8)
        if o is None or len(o) != 2 or not ("A" <= o[0] <= "Z") or not ("A" <= o[1] <= "Z") or o not in iso:
            return u.inv(tid, "bad_origin")
        c = u.int_in(d.get("cotton_pct"), 0, 100)
        p = u.int_in(d.get("polyester_pct"), 0, 100)
        e = u.int_in(d.get("elastane_pct"), 0, 100)
        if c is None or p is None or e is None:
            return u.inv(tid, "bad_fiber_pct")
        total = c + p + e
        if total != 100:
            return u.inv(tid, "fiber_sum_not_100")
        return {"task_id": tid, "status": "valid", "origin": o, "fiber_sum": total, "blend_ok": True}

    def fn_render_packaging(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        req = ("grams", "ounces_hundredths", "upc", "ingredients", "weights_g", "quiet_zone_mm")
        missing = [f for f in req if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == "")]
        if missing:
            return u.need(tid, sorted(missing))
        allowed = {"grams", "ounces_hundredths", "upc", "ingredients", "weights_g", "quiet_zone_mm"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        grams = u.int_in(d.get("grams"), 1, 1000000)
        if grams is None:
            return u.inv(tid, "bad_grams")
        ounces = u.int_in(d.get("ounces_hundredths"), 0, 100000000)
        if ounces is None:
            return u.inv(tid, "bad_ounces")
        upc = u.str_id(d.get("upc"), cap=20)
        if upc is None or len(upc) != 12:
            return u.inv(tid, "bad_upc")
        digits = []
        for ch in upc:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_upc")
            digits.append(ord(ch) - 48)
        odd_sum = digits[0] + digits[2] + digits[4] + digits[6] + digits[8] + digits[10]
        even_sum = digits[1] + digits[3] + digits[5] + digits[7] + digits[9]
        check = (10 - ((odd_sum * 3 + even_sum) % 10)) % 10
        if digits[11] != check:
            return u.inv(tid, "bad_upc")
        ing = d.get("ingredients")
        if not isinstance(ing, list) or len(ing) == 0:
            return u.inv(tid, "bad_ingredients")
        for item in ing:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 80 or item.strip() == "":
                return u.inv(tid, "bad_ingredients")
        weights = d.get("weights_g")
        if not isinstance(weights, list) or len(weights) != len(ing):
            return u.inv(tid, "bad_weights")
        vals = []
        for item in weights:
            iv = u.int_in(item, 1, 100000000)
            if iv is None:
                return u.inv(tid, "bad_weights")
            vals.append(iv)
        for i in range(len(vals) - 1):
            if vals[i] <= vals[i + 1]:
                return u.inv(tid, "ingredients_not_descending")
        quiet = u.int_in(d.get("quiet_zone_mm"), 0, 100)
        if quiet is None:
            return u.inv(tid, "bad_quietzone")
        if quiet < 3:
            return u.inv(tid, "quiet_zone_too_small")
        expected = u.div_he(grams * 100000000000, 28349523125)
        if ounces != expected:
            return u.inv(tid, "bad_conversion")
        return {"task_id": tid, "status": "valid", "ounces_hundredths": expected, "quiet_zone_mm": quiet, "upc_ok": True, "order_ok": True, "conversion_ok": True}

    RENDER_FNS = {
        "cx-hs-tariff-code-validate": fn_render_hs,
        "cx-nutrition-panel-kcal-math": fn_render_nutrition,
        "cx-order-fraud-signal-rule-eval": fn_render_fraud,
        "cx-origin-fiber-pct-100": fn_render_origin,
        "cx-packaging-netwt-label-lint": fn_render_packaging,
    }
    return RENDER_FNS


def _init_b3():
    ALLOWED_FIELDS["cx-product-dim-unit-tieout"] = {"rows", "specs_csv"}

    DIM_HDR = ("sku", "dim_unit", "l", "w", "h", "weight_unit", "net", "gross", "active")

    def fn_render_till(tid, d, u):
        rid = u.str_id(d.get("register_id"), 40)
        if rid is None:
            return u.inv(tid, "bad_id")
        fl = u.int_in(d.get("float_cents"), 0, 1000000000)
        pc = u.int_in(d.get("pos_cash_cents"), 0, 1000000000)
        if fl is None or pc is None:
            return u.inv(tid, "bad_cents")
        counts = d.get("counts")
        if type(counts) is not list or not (1 <= len(counts) <= 50):
            return u.inv(tid, "bad_counts")
        total = 0
        for item in counts:
            if type(item) is not dict or set(item.keys()) != {"denom_cents", "qty"}:
                return u.inv(tid, "bad_counts")
            den = u.int_in(item.get("denom_cents"), 1, 1000000)
            qty = u.int_in(item.get("qty"), 0, 1000000)
            if den is None or qty is None:
                return u.inv(tid, "bad_counts")
            total += den * qty
        expected = fl + pc
        var = total - expected
        flag = "over" if var > 500 else ("short" if var < -500 else "ok")
        return {
            "task_id": tid, "status": "valid", "register_id": rid,
            "counted_cents": total, "expected_cents": expected,
            "variance_cents": var, "over_short": flag,
        }

    def fn_render_ztape(tid, d, u):
        sid = u.str_id(d.get("store_id"), 40)
        if sid is None:
            return u.inv(tid, "bad_id")
        names = ("gross_cents", "returns_cents", "tax_cents", "cash_cents",
                 "visa_mc_cents", "amex_cents", "gift_cents", "mobile_cents")
        vals = []
        for name in names:
            val = u.int_in(d.get(name), 0, 1000000000000)
            if val is None:
                return u.inv(tid, "bad_cents")
            vals.append(val)
        net = vals[0] - vals[1] + vals[2]
        tender = vals[3] + vals[4] + vals[5] + vals[6] + vals[7]
        diff = net - tender
        return {
            "task_id": tid, "status": "valid", "store_id": sid,
            "net_due_cents": net, "tender_total_cents": tender,
            "variance_cents": diff, "tied": diff == 0,
        }

    def fn_render_preorder(tid, d, u):
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_date")
        orders = d.get("orders")
        if type(orders) is not list or not (1 <= len(orders) <= 50):
            return u.inv(tid, "bad_order")
        expired = []
        seen = set()
        needed = {"order_id", "deposit_cents", "capture_cents", "total_cents", "auth_expires"}
        for order in orders:
            if type(order) is not dict or set(order.keys()) != needed:
                return u.inv(tid, "bad_order")
            oid = u.str_id(order.get("order_id"), 40)
            if oid is None or oid in seen:
                return u.inv(tid, "bad_order")
            seen.add(oid)
            dep = u.int_in(order.get("deposit_cents"), 0, 1000000000000)
            cap = u.int_in(order.get("capture_cents"), 0, 1000000000000)
            tot = u.int_in(order.get("total_cents"), 0, 1000000000000)
            if dep is None or cap is None or tot is None:
                return u.inv(tid, "bad_cents")
            exp = u.parse_date(order.get("auth_expires"))
            if exp is None:
                return u.inv(tid, "bad_date")
            if dep + cap != tot:
                return u.inv(tid, "untied")
            if exp < as_of:
                expired.append(oid)
        expired.sort()
        return {
            "task_id": tid, "status": "valid", "as_of": as_of.isoformat(),
            "order_count": len(orders), "expired_ids": expired,
            "expired_count": len(expired),
        }

    def fn_render_dim(tid, d, u):
        raw = None
        if "specs_csv" in d and d.get("specs_csv") is not None:
            parsed = u.parse_csv(d.get("specs_csv"), DIM_HDR, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            raw = []
            for row in parsed:
                raw.append({
                    "sku": u.str_id(row[0], 40), "dim_unit": row[1],
                    "l": u.csv_int(row[2], 1, 1000000000),
                    "w": u.csv_int(row[3], 1, 1000000000),
                    "h": u.csv_int(row[4], 1, 1000000000),
                    "weight_unit": row[5],
                    "net": u.csv_int(row[6], 0, 1000000000000),
                    "gross": u.csv_int(row[7], 0, 1000000000000),
                    "active": u.csv_bool(row[8]),
                })
        else:
            rows = d.get("rows")
            if type(rows) is not list or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_row")
            raw = []
            keys = {"sku", "dim_unit", "l", "w", "h", "weight_unit", "net", "gross", "active"}
            for item in rows:
                if type(item) is not dict or set(item.keys()) != keys:
                    return u.inv(tid, "bad_row")
                raw.append({
                    "sku": u.str_id(item.get("sku"), 40),
                    "dim_unit": item.get("dim_unit"),
                    "l": u.int_in(item.get("l"), 1, 1000000000),
                    "w": u.int_in(item.get("w"), 1, 1000000000),
                    "h": u.int_in(item.get("h"), 1, 1000000000),
                    "weight_unit": item.get("weight_unit"),
                    "net": u.int_in(item.get("net"), 0, 1000000000000),
                    "gross": u.int_in(item.get("gross"), 0, 1000000000000),
                    "active": item.get("active"),
                })
        out = []
        for item in raw:
            if item["sku"] is None or item["dim_unit"] not in ("mm", "in100") or item["weight_unit"] not in ("g", "lb100"):
                return u.inv(tid, "bad_unit")
            if item["l"] is None or item["w"] is None or item["h"] is None or item["net"] is None or item["gross"] is None:
                return u.inv(tid, "bad_num")
            if type(item["active"]) is not bool:
                return u.inv(tid, "bad_bool")
            mfac = 1000 if item["dim_unit"] == "mm" else 254
            wfac = 1000000000 if item["weight_unit"] == "g" else 4535923700
            lu = item["l"] * mfac
            wu = item["w"] * mfac
            hu = item["h"] * mfac
            nng = item["net"] * wfac
            gng = item["gross"] * wfac
            if gng < nng:
                return u.inv(tid, "gross_lt")
            if item["active"]:
                out.append({
                    "sku": item["sku"],
                    "l_cm100": u.div_he(lu, 100), "w_cm100": u.div_he(wu, 100), "h_cm100": u.div_he(hu, 100),
                    "l_in100": u.div_he(lu, 254), "w_in100": u.div_he(wu, 254), "h_in100": u.div_he(hu, 254),
                    "net_g": u.div_he(nng, 1000000000), "gross_g": u.div_he(gng, 1000000000),
                    "net_lb100": u.div_he(nng, 4535923700), "gross_lb100": u.div_he(gng, 4535923700),
                })
        if not out:
            return u.inv(tid, "bad_active")
        return {"task_id": tid, "status": "valid", "sku_count": len(out), "rows": out}

    def fn_render_image(tid, d, u):
        catalog = d.get("catalog")
        media = d.get("media")
        if type(catalog) is not list or not (1 <= len(catalog) <= 50):
            return u.inv(tid, "bad_shape")
        seen = set()
        active = set()
        for c in catalog:
            if type(c) is not dict or set(c.keys()) != {"sku", "active"}:
                return u.inv(tid, "bad_shape")
            sku = u.str_id(c.get("sku"), 40)
            if sku is None or sku in seen:
                return u.inv(tid, "bad_sku")
            seen.add(sku)
            act = c.get("active")
            if type(act) is not bool:
                return u.inv(tid, "bad_bool")
            if act:
                active.add(sku)
        if not active:
            return u.inv(tid, "bad_shape")
        if type(media) is not list or not (1 <= len(media) <= 200):
            return u.inv(tid, "bad_shape")
        by = {}
        for m in media:
            if type(m) is not dict or set(m.keys()) != {"sku", "url", "width", "height", "slot", "hero"}:
                return u.inv(tid, "bad_shape")
            sku = u.str_id(m.get("sku"), 40)
            if sku is None or sku not in seen:
                return u.inv(tid, "bad_sku")
            url = u.str_id(m.get("url"), 500)
            if url is None or not url.startswith("https://") or len(url) < 9 or " " in url:
                return u.inv(tid, "bad_url")
            w = u.int_in(m.get("width"), 1, 20000)
            h = u.int_in(m.get("height"), 1, 20000)
            if w is None or h is None:
                return u.inv(tid, "bad_dim")
            slot = u.int_in(m.get("slot"), 1, 50)
            if slot is None:
                return u.inv(tid, "bad_slot")
            hero = m.get("hero")
            if type(hero) is not bool:
                return u.inv(tid, "bad_bool")
            by.setdefault(sku, []).append({"w": w, "h": h, "slot": slot, "hero": hero})
        summary = []
        for sku in sorted(active):
            imgs = by.get(sku, [])
            if not imgs:
                return u.inv(tid, "no_hero")
            slots = sorted(im["slot"] for im in imgs)
            if slots != list(range(1, len(imgs) + 1)):
                return u.inv(tid, "seq_bad")
            has_hero = False
            for im in imgs:
                if im["w"] * 4 < im["h"] or im["h"] * 4 < im["w"]:
                    return u.inv(tid, "ratio_bad")
                if im["hero"] and im["w"] >= 1000 and im["h"] >= 1000:
                    has_hero = True
            if not has_hero:
                return u.inv(tid, "no_hero")
            summary.append({
                "sku": sku, "image_count": len(imgs),
                "hero_count": sum(1 for im in imgs if im["hero"]),
            })
        return {
            "task_id": tid, "status": "valid", "active_sku_count": len(active),
            "image_count": len(media), "sku_summary": summary,
        }

    RENDER_FNS = {
        "cx-pos-till-blind-count-tie": fn_render_till,
        "cx-pos-ztape-tender-tieout": fn_render_ztape,
        "cx-preorder-deposit-capture-tie": fn_render_preorder,
        "cx-product-dim-unit-tieout": fn_render_dim,
        "cx-product-image-spec-audit": fn_render_image,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is dict and len(inp) == 1 and next(iter(inp)) in KEY_TO_TASK:
        rk = next(iter(inp))
        if KEY_TO_TASK.get(rk) != handler:
            raise ValueError("handler does not match input route key")
        payload = inp[rk]
    else:
        payload = inp
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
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
