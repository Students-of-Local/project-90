#!/usr/bin/env python3
"""Clean-room independent verifier for cx-auction-lot-settlement-calc."""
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
    def fn_check_auction(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        fields = ("reserve_cents", "winning_bid_cents", "tier1_cap_cents",
                  "tier1_bps", "tier2_bps", "tax_bps", "seller_commission_bps")
        absent = [f for f in fields if f not in d or d[f] is None or (isinstance(d[f], str) and not d[f].strip())]
        if absent:
            return u.need(tid, absent)
        reserve = u.int_in(d["reserve_cents"], 0, 10**12)
        bid = u.int_in(d["winning_bid_cents"], 0, 10**12)
        tcap = u.int_in(d["tier1_cap_cents"], 0, 10**12)
        r1 = u.int_in(d["tier1_bps"], 0, 10000)
        r2 = u.int_in(d["tier2_bps"], 0, 10000)
        tr = u.int_in(d["tax_bps"], 0, 10000)
        cr = u.int_in(d["seller_commission_bps"], 0, 10000)
        if any(x is None for x in (reserve, bid, tcap, r1, r2, tr, cr)) or bid < reserve:
            return u.inv(tid, "invalid_input")
        low = tcap if bid > tcap else bid
        high = bid - low
        prem = u.div_he(low * r1, 10000) + u.div_he(high * r2, 10000)
        tax = u.div_he((bid + prem) * tr, 10000)
        invoice = bid + prem + tax
        comm = u.div_he(bid * cr, 10000)
        net = bid - comm
        return {
            "task_id": tid, "status": "valid", "reserve_met": True,
            "hammer_cents": bid, "buyer_premium_cents": prem, "tax_cents": tax,
            "buyer_invoice_cents": invoice, "seller_commission_cents": comm,
            "seller_net_cents": net, "reconcile_ok": invoice == bid + prem + tax and net >= 0,
        }

    def fn_check_credit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        fields = ("credit_limit_cents", "open_ar_cents", "pending_cart_cents", "past_due_days")
        absent = [f for f in fields if f not in d or d[f] is None or (isinstance(d[f], str) and not d[f].strip())]
        if absent:
            return u.need(tid, absent)
        lim = u.int_in(d["credit_limit_cents"], 0, 10**12)
        ar = u.int_in(d["open_ar_cents"], 0, 10**12)
        cart = u.int_in(d["pending_cart_cents"], 0, 10**12)
        days = u.int_in(d["past_due_days"], 0, 100000)
        if lim is None or ar is None or cart is None or days is None:
            return u.inv(tid, "invalid_input")
        exposure = ar + cart
        return {
            "task_id": tid, "status": "valid", "credit_limit_cents": lim,
            "total_exposure_cents": exposure, "over_limit": exposure > lim,
            "past_due_flag": days > 30, "credit_hold": exposure > lim or days > 30,
        }

    def fn_check_moq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = [f for f in ("min_order_cents", "lines") if f not in d or d[f] is None or (isinstance(d[f], str) and not d[f].strip())]
        if absent:
            return u.need(tid, absent)
        minimum = u.int_in(d["min_order_cents"], 0, 10**12)
        lines = d["lines"]
        if minimum is None or not isinstance(lines, list) or not (1 <= len(lines) <= 50):
            return u.inv(tid, "invalid_input")
        subtotal = 0
        moq_bad = 0
        pack_bad = 0
        for row in lines:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            sku = u.str_id(row.get("sku"))
            qty = u.int_in(row.get("qty"), 1, 10**7)
            moq = u.int_in(row.get("moq"), 1, 10**7)
            pack = u.int_in(row.get("pack"), 1, 10**7)
            price = u.int_in(row.get("price_cents"), 0, 10**12)
            if sku is None or qty is None or moq is None or pack is None or price is None:
                return u.inv(tid, "invalid_input")
            subtotal += qty * price
            moq_bad += int(qty < moq)
            pack_bad += int(qty % pack != 0)
        short = minimum - subtotal
        if short < 0:
            short = 0
        return {
            "task_id": tid, "status": "valid", "line_count": len(lines),
            "subtotal_cents": subtotal, "moq_violations": moq_bad,
            "case_pack_violations": pack_bad, "min_order_shortfall_cents": short,
            "ok": moq_bad == 0 and pack_bad == 0 and short == 0,
        }

    def fn_check_waitlist(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = [f for f in ("sku", "units", "mult") if f not in d or d[f] is None or (isinstance(d[f], str) and not d[f].strip())]
        if absent:
            return u.need(tid, absent)
        sku = u.str_id(d["sku"])
        units = u.int_in(d["units"], 0, 10**6)
        mult = u.int_in(d["mult"], 0, 10**6)
        if sku is None or units is None or mult is None:
            return u.inv(tid, "invalid_input")
        csv_text = d.get("waitlist_csv")
        if isinstance(csv_text, str) and csv_text.strip():
            parsed = u.parse_csv(csv_text, ("id", "d", "unsub"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            source = parsed
        elif d.get("waitlist") is not None:
            source = d["waitlist"]
            if not isinstance(source, list) or len(source) > 50:
                return u.inv(tid, "invalid_input")
        else:
            return u.need(tid, ["waitlist"])
        parsed_rows = []
        for row in source:
            if isinstance(row, dict):
                sid = u.str_id(row.get("id"))
                day = u.parse_date(row.get("d"))
                flag = row.get("unsub")
                if type(flag) is not bool:
                    return u.inv(tid, "invalid_input")
            elif isinstance(row, (list, tuple)) and len(row) == 3:
                sid = u.str_id(row[0])
                day = u.parse_date(row[1])
                flag = u.csv_bool(row[2])
            else:
                return u.inv(tid, "invalid_input")
            if sid is None or day is None or flag is None:
                return u.inv(tid, "invalid_input")
            parsed_rows.append((sid, day, flag))
        excluded = sum(1 for _, _, f in parsed_rows if f)
        elig = sorted((day, sid) for sid, day, flag in parsed_rows if not flag)
        cap = units * mult
        ids = [sid for _, sid in elig[:cap]]
        return {
            "task_id": tid, "status": "valid", "sku": sku,
            "total_waitlist": len(parsed_rows), "excluded_unsubscribed": excluded,
            "eligible_count": len(elig), "wave_cap": cap,
            "wave_count": len(ids), "wave_ids": ids, "capped": len(elig) > cap,
        }

    def fn_check_auth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = [f for f in ("order_id", "auth_date", "as_of") if f not in d or d[f] is None or (isinstance(d[f], str) and not d[f].strip())]
        if absent:
            return u.need(tid, absent)
        oid = u.str_id(d["order_id"])
        auth = u.parse_date(d["auth_date"])
        today = u.parse_date(d["as_of"])
        if oid is None or auth is None or today is None or today < auth:
            return u.inv(tid, "invalid_input")
        hours = (today - auth).days * 24
        return {
            "task_id": tid, "status": "valid", "order_id": oid,
            "auth_age_hours": hours, "capture_window_hours": 168,
            "needs_reauth": hours > 168,
        }

    CHECK_FNS = {
        "cx-auction-lot-settlement-calc": fn_check_auction,
        "cx-b2b-credit-limit-hold-eval": fn_check_credit,
        "cx-b2b-moq-case-cart-lint": fn_check_moq,
        "cx-backinstock-waitlist-alloc": fn_check_waitlist,
        "cx-backorder-auth-expiry-qa": fn_check_auth,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_edi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ["sku", "ordered_qty", "shipped_qty", "invoiced_qty", "po_cents", "inv_cents"]
        missing = []
        for key in required:
            if key not in d:
                missing.append(key)
            else:
                val = d[key]
                if val is None or (isinstance(val, str) and val.strip() == ""):
                    missing.append(key)
        if missing:
            return u.need(tid, sorted(missing))
        sku = u.str_id(d["sku"])
        vals = [
            u.int_in(d["ordered_qty"], 0, 1000000000),
            u.int_in(d["shipped_qty"], 0, 1000000000),
            u.int_in(d["invoiced_qty"], 0, 1000000000),
            u.int_in(d["po_cents"], 0, 1000000000000),
            u.int_in(d["inv_cents"], 0, 1000000000000),
        ]
        if sku is None or any(v is None for v in vals):
            return u.inv(tid, "bad_input")
        oq, sq, iq, pc, ic = vals
        flag_set = set()
        if sq < oq:
            flag_set.add("short_ship")
        if iq != sq:
            flag_set.add("inv_qty_mismatch")
        if ic != pc:
            flag_set.add("price_diff")
        short = max(0, oq - sq)
        return {
            "task_id": tid,
            "status": "valid",
            "sku": sku,
            "short_ship_qty": short,
            "inv_qty_diff": iq - sq,
            "price_diff_cents": ic - pc,
            "flags": sorted(flag_set),
            "match": (oq == sq and sq == iq and ic == pc),
        }

    def fn_check_endcap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("stock", "pack_size", "stores"):
            if key not in d or d[key] is None or (isinstance(d[key], str) and d[key].strip() == ""):
                missing.append(key)
        if missing:
            return u.need(tid, sorted(missing))
        stock = u.int_in(d["stock"], 0, 1000000000000)
        pack = u.int_in(d["pack_size"], 1, 1000000000)
        if stock is None or pack is None:
            return u.inv(tid, "bad_input")
        stores = d["stores"]
        if not isinstance(stores, list) or not stores or len(stores) > 200:
            return u.inv(tid, "bad_input")
        parsed = []
        seen = set()
        for entry in stores:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_input")
            sid = u.str_id(entry.get("id"))
            tier = u.int_in(entry.get("tier"), 1, 3)
            vel = u.int_in(entry.get("velocity"), 0, 1000000000)
            if sid is None or tier is None or vel is None or sid in seen:
                return u.inv(tid, "bad_input")
            seen.add(sid)
            parsed.append((sid, tier, vel))
        parsed.sort(key=lambda x: x[0])
        tv = sum(x[2] for x in parsed)
        if tv == 0:
            return u.inv(tid, "bad_input")
        tp = stock // pack
        packs = {}
        rems = {}
        for sid, tier, vel in parsed:
            num = tp * vel
            packs[sid] = num // tv
            rems[sid] = num % tv
        remaining = tp - sum(packs.values())
        rank = sorted([x[0] for x in parsed], key=lambda s: (-rems[s], s))
        i = 0
        while i < remaining:
            packs[rank[i]] += 1
            i += 1
        tier_by_id = {sid: tier for sid, tier, vel in parsed}
        allocs = []
        allocated_units = 0
        for sid, tier, vel in parsed:
            p = packs[sid]
            units = p * pack
            allocated_units += units
            allocs.append({"store": sid, "tier": tier_by_id[sid], "packs": p, "units": units})
        return {
            "task_id": tid,
            "status": "valid",
            "pack_size": pack,
            "total_packs": tp,
            "allocated_units": allocated_units,
            "unallocated_units": stock - allocated_units,
            "allocations": allocs,
        }

    def fn_check_facet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "facet" not in d or d["facet"] is None or (isinstance(d["facet"], str) and d["facet"].strip() == ""):
            missing.append("facet")
        has_json = False
        if "rows" in d and d["rows"] is not None:
            rv = d["rows"]
            if not (isinstance(rv, str) and rv.strip() == ""):
                has_json = True
        has_csv = False
        if "rows_csv" in d and d["rows_csv"] is not None:
            cv = d["rows_csv"]
            if not (isinstance(cv, str) and cv.strip() == ""):
                has_csv = True
        if not has_json and not has_csv:
            missing.extend(["rows", "rows_csv"])
        if missing:
            return u.need(tid, sorted(missing))
        facet = u.str_id(d["facet"])
        if facet is None:
            return u.inv(tid, "bad_input")
        if has_json and has_csv:
            return u.inv(tid, "bad_input")
        buckets = {}
        if has_csv:
            raw = d["rows_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            data = u.parse_csv(raw, ("value", "sku"), max_rows=50)
            if data is None:
                return u.inv(tid, "bad_input")
            for rec in data:
                if not isinstance(rec, (list, tuple)) or len(rec) != 2:
                    return u.inv(tid, "bad_input")
                v = u.str_id(rec[0])
                s = u.str_id(rec[1])
                if v is None or s is None:
                    return u.inv(tid, "bad_input")
                if v not in buckets:
                    buckets[v] = set()
                buckets[v].add(s)
        else:
            raw = d["rows"]
            if not isinstance(raw, list) or len(raw) > 200:
                return u.inv(tid, "bad_input")
            for rec in raw:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                v = u.str_id(rec.get("value"))
                s = u.str_id(rec.get("sku"))
                if v is None or s is None:
                    return u.inv(tid, "bad_input")
                if v not in buckets:
                    buckets[v] = set()
                buckets[v].add(s)
        vc = {}
        for k in sorted(buckets.keys()):
            vc[k] = len(buckets[k])
        thin = sorted([k for k in vc if vc[k] < 3])
        n = len(vc)
        bloated = n > 50
        return {
            "task_id": tid,
            "status": "valid",
            "facet": facet,
            "option_count": n,
            "bloated": bloated,
            "thin_values": thin,
            "value_counts": vc,
            "flagged": bool(bloated or thin),
        }

    def fn_check_fba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "po_totals" not in d or d["po_totals"] is None or (isinstance(d["po_totals"], str) and d["po_totals"].strip() == ""):
            missing.append("po_totals")
        bj = False
        if "boxes" in d and d["boxes"] is not None:
            bv = d["boxes"]
            if not (isinstance(bv, str) and bv.strip() == ""):
                bj = True
        bc = False
        if "boxes_csv" in d and d["boxes_csv"] is not None:
            cv = d["boxes_csv"]
            if not (isinstance(cv, str) and cv.strip() == ""):
                bc = True
        if not bj and not bc:
            missing.extend(["boxes", "boxes_csv"])
        if missing:
            return u.need(tid, sorted(missing))
        raw_po = d["po_totals"]
        if not isinstance(raw_po, dict) or len(raw_po) > 200:
            return u.inv(tid, "bad_input")
        po_map = {}
        for k, v in raw_po.items():
            sku = u.str_id(k)
            qty = u.int_in(v, 0, 1000000000000)
            if sku is None or qty is None or sku in po_map:
                return u.inv(tid, "bad_input")
            po_map[sku] = qty
        if bj and bc:
            return u.inv(tid, "bad_input")
        records = []
        if bc:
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
                records.append((carton, sku, qty, wt, dim, over))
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
                records.append((carton, sku, qty, wt, dim, over))
        totals = {}
        cartons = set()
        violations_set = set()
        for carton, sku, qty, wt, dim, over in records:
            cartons.add(carton)
            totals[sku] = totals.get(sku, 0) + qty
            if (not over) and (wt > 50 or dim > 25):
                violations_set.add(carton)
        mismatches = []
        for sku in sorted(set(po_map.keys()) | set(totals.keys())):
            p = po_map.get(sku, 0)
            b = totals.get(sku, 0)
            if p != b:
                mismatches.append({"sku": sku, "po": p, "boxed": b})
        sku_totals = {k: totals[k] for k in sorted(totals.keys())}
        viols = sorted(violations_set)
        tied = not mismatches
        return {
            "task_id": tid,
            "status": "valid",
            "carton_count": len(cartons),
            "carton_ids": sorted(cartons),
            "sku_totals": sku_totals,
            "mismatches": mismatches,
            "threshold_violations": viols,
            "tied_out": tied,
            "clean": tied and not viols,
        }

    def fn_check_fefo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("as_of", "min_shelf_days", "demand", "lots"):
            if key not in d or d[key] is None or (isinstance(d[key], str) and d[key].strip() == ""):
                missing.append(key)
        if missing:
            return u.need(tid, sorted(missing))
        as_of = u.parse_date(d["as_of"])
        min_days = u.int_in(d["min_shelf_days"], 0, 100000)
        demand = u.int_in(d["demand"], 0, 1000000000000)
        if as_of is None or min_days is None or demand is None:
            return u.inv(tid, "bad_input")
        lots = d["lots"]
        if not isinstance(lots, list) or not lots or len(lots) > 200:
            return u.inv(tid, "bad_input")
        parsed = []
        ids = set()
        for entry in lots:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_input")
            lid = u.str_id(entry.get("lot"))
            qty = u.int_in(entry.get("qty"), 0, 1000000000000)
            exp = u.parse_date(entry.get("expiry"))
            if lid is None or qty is None or exp is None or lid in ids:
                return u.inv(tid, "bad_input")
            ids.add(lid)
            parsed.append((lid, qty, exp))
        left_by_lot = {}
        candidates = []
        for lid, qty, exp in parsed:
            left_by_lot[lid] = qty
            if (exp - as_of).days >= min_days:
                candidates.append((exp, lid))
        candidates.sort(key=lambda x: (x[0], x[1]))
        to_fill = demand
        alloc = []
        for exp, lid in candidates:
            if to_fill == 0:
                break
            avail = left_by_lot[lid]
            take = avail if avail <= to_fill else to_fill
            if take > 0:
                left_by_lot[lid] = avail - take
                to_fill -= take
                alloc.append({"lot": lid, "expiry": exp.isoformat(), "qty": take})
        rem = {}
        for lid in sorted(left_by_lot.keys()):
            rem[lid] = left_by_lot[lid]
        filled = demand - to_fill
        return {
            "task_id": tid,
            "status": "valid",
            "as_of": as_of.isoformat(),
            "min_shelf_days": min_days,
            "demand": demand,
            "allocated": alloc,
            "allocated_qty": filled,
            "unfilled": to_fill,
            "remaining": rem,
            "fulfilled": to_fill == 0,
        }

    CHECK_FNS = {
        "cx-edi-850-856-810-match": fn_check_edi,
        "cx-endcap-display-stock-alloc": fn_check_endcap,
        "cx-facet-filter-index-audit": fn_check_facet,
        "cx-fba-inbound-carton-tieout": fn_check_fba,
        "cx-fefo-lot-expiry-allocate": fn_check_fefo,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_hs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        miss = []
        for f in ("hs_code", "category"):
            if f not in d or d.get(f) is None or (isinstance(d.get(f), str) and d.get(f) == ""):
                miss.append(f)
        if miss:
            return u.need(tid, sorted(miss))
        if any(k not in {"hs_code", "category"} for k in d):
            return u.inv(tid, "unknown_field")
        category = u.str_id(d.get("category"), cap=40)
        if category is None or category not in ("electronics", "apparel", "food", "cosmetics", "furniture"):
            return u.inv(tid, "bad_category")
        code = u.str_id(d.get("hs_code"), cap=20)
        if code is None or len(code) not in (6, 10):
            return u.inv(tid, "bad_hs_code")
        if any(ch < "0" or ch > "9" for ch in code):
            return u.inv(tid, "bad_hs_code")
        chapter = code[:2]
        table = {"electronics": ("84", "85"), "apparel": ("61", "62"), "food": ("16", "19", "20", "21"), "cosmetics": ("33",), "furniture": ("94",)}
        if chapter not in table[category]:
            return u.inv(tid, "category_mismatch")
        return {"task_id": tid, "status": "valid", "chapter": chapter, "category": category, "length": len(code), "valid_heading": True}

    def fn_check_nutrition(tid, d, u):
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
        prot = u.int_in(d.get("protein_g"), 0, 1000)
        carb = u.int_in(d.get("carbs_g"), 0, 1000)
        fat = u.int_in(d.get("fat_g"), 0, 1000)
        if prot is None or carb is None or fat is None:
            return u.inv(tid, "bad_macro")
        declared = u.int_in(d.get("declared_kcal"), 0, 10000)
        if declared is None:
            return u.inv(tid, "bad_kcal")
        sodium = u.int_in(d.get("sodium_mg"), 0, 100000)
        if sodium is None:
            return u.inv(tid, "bad_sodium")
        dv_decl = u.int_in(d.get("sodium_dv_pct"), 0, 1000)
        if dv_decl is None:
            return u.inv(tid, "bad_dv")
        calc = 4 * prot + 4 * carb + 9 * fat
        if abs(declared - calc) > 5:
            return u.inv(tid, "kcal_mismatch")
        dv_calc = u.div_he(sodium * 100, 2300)
        if dv_decl != dv_calc:
            return u.inv(tid, "dv_mismatch")
        return {"task_id": tid, "status": "valid", "calc_kcal": calc, "declared_kcal": declared, "sodium_dv_pct": dv_decl, "kcal_ok": True, "dv_ok": True}

    def fn_check_fraud(tid, d, u):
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
        velocity = u.int_in(d.get("velocity_24h"), 0, 100)
        if velocity is None:
            return u.inv(tid, "bad_velocity")
        mismatch = d.get("geo_mismatch")
        if not isinstance(mismatch, bool):
            return u.inv(tid, "bad_geo")
        avs_code = u.str_id(d.get("avs"), cap=4)
        if avs_code is None or avs_code not in ("Y", "N"):
            return u.inv(tid, "bad_avs")
        cvv_code = u.str_id(d.get("cvv"), cap=4)
        if cvv_code is None or cvv_code not in ("M", "N"):
            return u.inv(tid, "bad_cvv")
        free_mail = d.get("free_email")
        if not isinstance(free_mail, bool):
            return u.inv(tid, "bad_free_email")
        points = 0
        if velocity >= 10:
            points += 30
        elif velocity >= 5:
            points += 15
        if mismatch:
            points += 20
        if avs_code == "N":
            points += 15
        if cvv_code == "N":
            points += 15
        if free_mail:
            points += 10
        if points >= 60:
            decision = "cancel"
        elif points >= 30:
            decision = "hold"
        else:
            decision = "approve"
        return {"task_id": tid, "status": "valid", "points": points, "decision": decision}

    def fn_check_origin(tid, d, u):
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
        origin = u.str_id(d.get("origin"), cap=8)
        if origin is None or len(origin) != 2 or not ("A" <= origin[0] <= "Z") or not ("A" <= origin[1] <= "Z") or origin not in iso:
            return u.inv(tid, "bad_origin")
        cotton = u.int_in(d.get("cotton_pct"), 0, 100)
        poly = u.int_in(d.get("polyester_pct"), 0, 100)
        elastane = u.int_in(d.get("elastane_pct"), 0, 100)
        if cotton is None or poly is None or elastane is None:
            return u.inv(tid, "bad_fiber_pct")
        total = cotton + poly + elastane
        if total != 100:
            return u.inv(tid, "fiber_sum_not_100")
        return {"task_id": tid, "status": "valid", "origin": origin, "fiber_sum": total, "blend_ok": True}

    def fn_check_packaging(tid, d, u):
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
        for ch in upc:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_upc")
        nums = [ord(ch) - 48 for ch in upc]
        odd_sum = nums[0] + nums[2] + nums[4] + nums[6] + nums[8] + nums[10]
        even_sum = nums[1] + nums[3] + nums[5] + nums[7] + nums[9]
        check = (10 - ((odd_sum * 3 + even_sum) % 10)) % 10
        if nums[11] != check:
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

    CHECK_FNS = {
        "cx-hs-tariff-code-validate": fn_check_hs,
        "cx-nutrition-panel-kcal-math": fn_check_nutrition,
        "cx-order-fraud-signal-rule-eval": fn_check_fraud,
        "cx-origin-fiber-pct-100": fn_check_origin,
        "cx-packaging-netwt-label-lint": fn_check_packaging,
    }
    return CHECK_FNS


def _init_b3():
    ALLOWED_FIELDS["cx-product-dim-unit-tieout"] = {"rows", "specs_csv"}

    DIM_HDR = ("sku", "dim_unit", "l", "w", "h", "weight_unit", "net", "gross", "active")

    def fn_check_till(tid, d, u):
        reg = u.str_id(d.get("register_id"), 40)
        if reg is None:
            return u.inv(tid, "bad_id")
        f0 = u.int_in(d.get("float_cents"), 0, 1000000000)
        p0 = u.int_in(d.get("pos_cash_cents"), 0, 1000000000)
        if f0 is None or p0 is None:
            return u.inv(tid, "bad_cents")
        rows = d.get("counts")
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_counts")
        counted = 0
        for row in rows:
            if type(row) is not dict or len(row) != 2:
                return u.inv(tid, "bad_counts")
            if "denom_cents" not in row or "qty" not in row:
                return u.inv(tid, "bad_counts")
            dv = u.int_in(row.get("denom_cents"), 1, 1000000)
            qv = u.int_in(row.get("qty"), 0, 1000000)
            if dv is None or qv is None:
                return u.inv(tid, "bad_counts")
            counted = counted + dv * qv
        exp = f0 + p0
        diff = counted - exp
        state = "ok"
        if diff > 500:
            state = "over"
        elif diff < -500:
            state = "short"
        return {
            "task_id": tid, "status": "valid", "register_id": reg,
            "counted_cents": counted, "expected_cents": exp,
            "variance_cents": diff, "over_short": state,
        }

    def fn_check_ztape(tid, d, u):
        store = u.str_id(d.get("store_id"), 40)
        if store is None:
            return u.inv(tid, "bad_id")
        gross = u.int_in(d.get("gross_cents"), 0, 1000000000000)
        returns = u.int_in(d.get("returns_cents"), 0, 1000000000000)
        tax = u.int_in(d.get("tax_cents"), 0, 1000000000000)
        cash = u.int_in(d.get("cash_cents"), 0, 1000000000000)
        visa = u.int_in(d.get("visa_mc_cents"), 0, 1000000000000)
        amex = u.int_in(d.get("amex_cents"), 0, 1000000000000)
        gift = u.int_in(d.get("gift_cents"), 0, 1000000000000)
        mobile = u.int_in(d.get("mobile_cents"), 0, 1000000000000)
        for v in (gross, returns, tax, cash, visa, amex, gift, mobile):
            if v is None:
                return u.inv(tid, "bad_cents")
        due = gross - returns + tax
        tendered = cash + visa + amex + gift + mobile
        delta = due - tendered
        return {
            "task_id": tid, "status": "valid", "store_id": store,
            "net_due_cents": due, "tender_total_cents": tendered,
            "variance_cents": delta, "tied": delta == 0,
        }

    def fn_check_preorder(tid, d, u):
        today = u.parse_date(d.get("as_of"))
        if today is None:
            return u.inv(tid, "bad_date")
        orders = d.get("orders")
        if type(orders) is not list or len(orders) < 1 or len(orders) > 50:
            return u.inv(tid, "bad_order")
        expired = []
        ids = set()
        keys = {"order_id", "deposit_cents", "capture_cents", "total_cents", "auth_expires"}
        for order in orders:
            if type(order) is not dict or set(order.keys()) != keys:
                return u.inv(tid, "bad_order")
            oid = u.str_id(order.get("order_id"), 40)
            if oid is None or oid in ids:
                return u.inv(tid, "bad_order")
            ids.add(oid)
            dep = u.int_in(order.get("deposit_cents"), 0, 1000000000000)
            cap = u.int_in(order.get("capture_cents"), 0, 1000000000000)
            tot = u.int_in(order.get("total_cents"), 0, 1000000000000)
            if dep is None or cap is None or tot is None:
                return u.inv(tid, "bad_cents")
            auth = u.parse_date(order.get("auth_expires"))
            if auth is None:
                return u.inv(tid, "bad_date")
            if dep + cap != tot:
                return u.inv(tid, "untied")
            if auth < today:
                expired.append(oid)
        expired.sort()
        return {
            "task_id": tid, "status": "valid", "as_of": today.isoformat(),
            "order_count": len(orders), "expired_ids": expired,
            "expired_count": len(expired),
        }

    def fn_check_dim(tid, d, u):
        records = []
        if "specs_csv" in d and d.get("specs_csv") is not None:
            rows = u.parse_csv(d.get("specs_csv"), DIM_HDR, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                records.append((
                    u.str_id(r[0], 40), r[1],
                    u.csv_int(r[2], 1, 1000000000), u.csv_int(r[3], 1, 1000000000),
                    u.csv_int(r[4], 1, 1000000000), r[5],
                    u.csv_int(r[6], 0, 1000000000000), u.csv_int(r[7], 0, 1000000000000),
                    u.csv_bool(r[8]),
                ))
        else:
            rows = d.get("rows")
            if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_row")
            keys = {"sku", "dim_unit", "l", "w", "h", "weight_unit", "net", "gross", "active"}
            for it in rows:
                if type(it) is not dict or set(it.keys()) != keys:
                    return u.inv(tid, "bad_row")
                records.append((
                    u.str_id(it.get("sku"), 40), it.get("dim_unit"),
                    u.int_in(it.get("l"), 1, 1000000000), u.int_in(it.get("w"), 1, 1000000000),
                    u.int_in(it.get("h"), 1, 1000000000), it.get("weight_unit"),
                    u.int_in(it.get("net"), 0, 1000000000000), u.int_in(it.get("gross"), 0, 1000000000000),
                    it.get("active"),
                ))
        out = []
        for sku, du, lv, wv, hv, wu, nv, gv, act in records:
            if sku is None or du not in ("mm", "in100") or wu not in ("g", "lb100"):
                return u.inv(tid, "bad_unit")
            if lv is None or wv is None or hv is None or nv is None or gv is None:
                return u.inv(tid, "bad_num")
            if type(act) is not bool:
                return u.inv(tid, "bad_bool")
            dscale = 1000 if du == "mm" else 254
            wscale = 1000000000 if wu == "g" else 4535923700
            lum = lv * dscale
            wum = wv * dscale
            hum = hv * dscale
            nng = nv * wscale
            gng = gv * wscale
            if gng < nng:
                return u.inv(tid, "gross_lt")
            if act:
                out.append({
                    "sku": sku,
                    "l_cm100": u.div_he(lum, 100), "w_cm100": u.div_he(wum, 100), "h_cm100": u.div_he(hum, 100),
                    "l_in100": u.div_he(lum, 254), "w_in100": u.div_he(wum, 254), "h_in100": u.div_he(hum, 254),
                    "net_g": u.div_he(nng, 1000000000), "gross_g": u.div_he(gng, 1000000000),
                    "net_lb100": u.div_he(nng, 4535923700), "gross_lb100": u.div_he(gng, 4535923700),
                })
        if not out:
            return u.inv(tid, "bad_active")
        return {"task_id": tid, "status": "valid", "sku_count": len(out), "rows": out}

    def fn_check_image(tid, d, u):
        cat = d.get("catalog")
        media = d.get("media")
        if type(cat) is not list or len(cat) < 1 or len(cat) > 50:
            return u.inv(tid, "bad_shape")
        known = set()
        active = set()
        for row in cat:
            if type(row) is not dict or set(row.keys()) != {"sku", "active"}:
                return u.inv(tid, "bad_shape")
            sku = u.str_id(row.get("sku"), 40)
            if sku is None or sku in known:
                return u.inv(tid, "bad_sku")
            known.add(sku)
            flag = row.get("active")
            if type(flag) is not bool:
                return u.inv(tid, "bad_bool")
            if flag:
                active.add(sku)
        if not active:
            return u.inv(tid, "bad_shape")
        if type(media) is not list or len(media) < 1 or len(media) > 200:
            return u.inv(tid, "bad_shape")
        grouped = {}
        for row in media:
            if type(row) is not dict or set(row.keys()) != {"sku", "url", "width", "height", "slot", "hero"}:
                return u.inv(tid, "bad_shape")
            sku = u.str_id(row.get("sku"), 40)
            if sku is None or sku not in known:
                return u.inv(tid, "bad_sku")
            url = u.str_id(row.get("url"), 500)
            if url is None or not url.startswith("https://") or len(url) < 9 or " " in url:
                return u.inv(tid, "bad_url")
            w = u.int_in(row.get("width"), 1, 20000)
            h = u.int_in(row.get("height"), 1, 20000)
            if w is None or h is None:
                return u.inv(tid, "bad_dim")
            slot = u.int_in(row.get("slot"), 1, 50)
            if slot is None:
                return u.inv(tid, "bad_slot")
            hero = row.get("hero")
            if type(hero) is not bool:
                return u.inv(tid, "bad_bool")
            grouped.setdefault(sku, []).append((w, h, slot, hero))
        summary = []
        for sku in sorted(active):
            imgs = grouped.get(sku, [])
            if not imgs:
                return u.inv(tid, "no_hero")
            order = sorted(im[2] for im in imgs)
            if order != list(range(1, len(imgs) + 1)):
                return u.inv(tid, "seq_bad")
            good_hero = False
            for w, h, slot, hero in imgs:
                if w * 4 < h or h * 4 < w:
                    return u.inv(tid, "ratio_bad")
                if hero and w >= 1000 and h >= 1000:
                    good_hero = True
            if not good_hero:
                return u.inv(tid, "no_hero")
            summary.append({
                "sku": sku, "image_count": len(imgs),
                "hero_count": sum(1 for im in imgs if im[3]),
            })
        return {
            "task_id": tid, "status": "valid", "active_sku_count": len(active),
            "image_count": len(media), "sku_summary": summary,
        }

    CHECK_FNS = {
        "cx-pos-till-blind-count-tie": fn_check_till,
        "cx-pos-ztape-tender-tieout": fn_check_ztape,
        "cx-preorder-deposit-capture-tie": fn_check_preorder,
        "cx-product-dim-unit-tieout": fn_check_dim,
        "cx-product-image-spec-audit": fn_check_image,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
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
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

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
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
    ap = argparse.ArgumentParser()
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
