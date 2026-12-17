#!/usr/bin/env python3
"""Deterministic renderer for cx-partial-refund-promo-prorate."""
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
  "cx-partial-refund-promo-prorate": "cx-partial-refund-promo-prorate",
  "cx-payout-fx-spread-audit": "cx-payout-fx-spread-audit",
  "cx-pinterest-feed-date-lint": "cx-pinterest-feed-date-lint",
  "cx-planogram-bay-width-check": "cx-planogram-bay-width-check",
  "cx-pos-modifier-bounds-check": "cx-pos-modifier-bounds-check",
  "cx-product-qa-spec-factcheck": "cx-product-qa-spec-factcheck",
  "cx-product-recall-lot-notify": "cx-product-recall-lot-notify",
  "cx-promo-stack-conflict-check": "cx-promo-stack-conflict-check",
  "cx-prop65-ce-cert-sku-audit": "cx-prop65-ce-cert-sku-audit",
  "cx-rental-deposit-latefee-tie": "cx-rental-deposit-latefee-tie",
  "cx-repeat-buyer-90d-payback": "cx-repeat-buyer-90d-payback",
  "cx-repricer-floor-ceiling-audit": "cx-repricer-floor-ceiling-audit",
  "cx-retail-otb-budget-math": "cx-retail-otb-budget-math",
  "cx-retail-shrink-reason-tie": "cx-retail-shrink-reason-tie",
  "cx-returnless-refund-break-even": "cx-returnless-refund-break-even",
  "cx-review-bot-burst-audit": "cx-review-bot-burst-audit",
  "cx-review-wilson-rating-calc": "cx-review-wilson-rating-calc",
  "cx-ring-size-mm-table-check": "cx-ring-size-mm-table-check",
  "cx-rma-label-vs-receipt-audit": "cx-rma-label-vs-receipt-audit",
  "cx-safety-stock-leadtime-var": "cx-safety-stock-leadtime-var"
}
REQ_FIELDS = {
  "cx-partial-refund-promo-prorate": [
    "order_subtotal_cents",
    "discount_cents",
    "tax_cents",
    "items"
  ],
  "cx-payout-fx-spread-audit": [
    "payout_minor",
    "applied_rate_ppm",
    "mid_rate_ppm",
    "currency"
  ],
  "cx-pinterest-feed-date-lint": [
    "regular_price_cents",
    "sale_price_cents",
    "sale_start",
    "sale_end",
    "category"
  ],
  "cx-planogram-bay-width-check": [
    "bay_width_mm",
    "clearance_mm",
    "rows",
    "rows_csv"
  ],
  "cx-pos-modifier-bounds-check": [
    "item_id",
    "groups"
  ],
  "cx-product-qa-spec-factcheck": [
    "sku",
    "spec_weight_g",
    "answer_weight_g",
    "spec_mah",
    "answer_mah",
    "spec_ip",
    "answer_ip"
  ],
  "cx-product-recall-lot-notify": [
    "recall_id",
    "lot_start",
    "lot_end"
  ],
  "cx-promo-stack-conflict-check": [
    "sku",
    "cap_pct",
    "promos"
  ],
  "cx-prop65-ce-cert-sku-audit": [
    "sku",
    "category",
    "ship_ca",
    "cert_type",
    "cert_expiry",
    "prop65_code",
    "audit_date"
  ],
  "cx-rental-deposit-latefee-tie": [
    "rental_id",
    "due_date",
    "return_date",
    "deposit_cents",
    "daily_rate_cents",
    "grace_days",
    "damage_cents"
  ],
  "cx-repeat-buyer-90d-payback": [
    "cohort_buyers",
    "cac_cents"
  ],
  "cx-repricer-floor-ceiling-audit": [
    "skus"
  ],
  "cx-retail-otb-budget-math": [
    "reported_otb_cents"
  ],
  "cx-retail-shrink-reason-tie": [
    "book_inventory_cents",
    "physical_inventory_cents",
    "sales_cents"
  ],
  "cx-returnless-refund-break-even": [
    "price_cents",
    "resale_bps",
    "label_cents",
    "inspection_cents",
    "refurb_cents"
  ],
  "cx-review-bot-burst-audit": [
    "jacc_pct",
    "burst_n",
    "reviews"
  ],
  "cx-review-wilson-rating-calc": [
    "counts"
  ],
  "cx-ring-size-mm-table-check": [
    "rows"
  ],
  "cx-rma-label-vs-receipt-audit": [
    "labels",
    "receipts"
  ],
  "cx-safety-stock-leadtime-var": [
    "z_milli",
    "lt_milli",
    "d_avg_milli",
    "sigma_d_milli",
    "sigma_lt_milli"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-partial-refund-promo-prorate": [
    "discount_cents",
    "items",
    "order_id",
    "order_subtotal_cents",
    "tax_cents"
  ],
  "cx-payout-fx-spread-audit": [
    "applied_rate_ppm",
    "currency",
    "mid_rate_ppm",
    "payout_id",
    "payout_minor"
  ],
  "cx-pinterest-feed-date-lint": [
    "category",
    "item_id",
    "regular_price_cents",
    "sale_end",
    "sale_price_cents",
    "sale_start"
  ],
  "cx-planogram-bay-width-check": [
    "bay_width_mm",
    "clearance_mm",
    "fixture_id",
    "rows",
    "rows_csv"
  ],
  "cx-pos-modifier-bounds-check": [
    "groups",
    "item_id"
  ],
  "cx-product-qa-spec-factcheck": [
    "answer_ip",
    "answer_len_mm",
    "answer_mah",
    "answer_weight_g",
    "sku",
    "spec_ip",
    "spec_len_mm",
    "spec_mah",
    "spec_weight_g"
  ],
  "cx-product-recall-lot-notify": [
    "lot_end",
    "lot_start",
    "recall_id",
    "shipments",
    "shipments_csv"
  ],
  "cx-promo-stack-conflict-check": [
    "cap_pct",
    "promos",
    "sku"
  ],
  "cx-prop65-ce-cert-sku-audit": [
    "audit_date",
    "category",
    "cert_expiry",
    "cert_type",
    "prop65_code",
    "ship_ca",
    "sku"
  ],
  "cx-rental-deposit-latefee-tie": [
    "daily_rate_cents",
    "damage_cents",
    "deposit_cents",
    "due_date",
    "grace_days",
    "rental_id",
    "return_date"
  ],
  "cx-repeat-buyer-90d-payback": [
    "cac_cents",
    "cohort_buyers",
    "orders",
    "orders_csv"
  ],
  "cx-repricer-floor-ceiling-audit": [
    "skus"
  ],
  "cx-retail-otb-budget-math": [
    "categories",
    "categories_csv",
    "reported_otb_cents"
  ],
  "cx-retail-shrink-reason-tie": [
    "book_inventory_cents",
    "physical_inventory_cents",
    "reasons",
    "reasons_csv",
    "sales_cents"
  ],
  "cx-returnless-refund-break-even": [
    "inspection_cents",
    "label_cents",
    "price_cents",
    "refurb_cents",
    "resale_bps"
  ],
  "cx-review-bot-burst-audit": [
    "burst_n",
    "jacc_pct",
    "reviews"
  ],
  "cx-review-wilson-rating-calc": [
    "counts",
    "counts_csv"
  ],
  "cx-ring-size-mm-table-check": [
    "rows"
  ],
  "cx-rma-label-vs-receipt-audit": [
    "labels",
    "labels_csv",
    "receipts"
  ],
  "cx-safety-stock-leadtime-var": [
    "d_avg_milli",
    "lt_milli",
    "sigma_d_milli",
    "sigma_lt_milli",
    "z_milli"
  ]
}.items()}
CSV_MODES = {
  "cx-planogram-bay-width-check": [
    "rows",
    "rows_csv"
  ],
  "cx-product-recall-lot-notify": [
    "shipments",
    "shipments_csv"
  ],
  "cx-repeat-buyer-90d-payback": [
    "orders",
    "orders_csv"
  ],
  "cx-retail-otb-budget-math": [
    "categories",
    "categories_csv"
  ],
  "cx-retail-shrink-reason-tie": [
    "reasons",
    "reasons_csv"
  ],
  "cx-review-wilson-rating-calc": [
    "counts",
    "counts_csv"
  ],
  "cx-rma-label-vs-receipt-audit": [
    "labels",
    "labels_csv"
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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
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
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_refund_prorate(tid, d, u):
        req = ("order_subtotal_cents", "discount_cents", "tax_cents", "items")
        if not isinstance(d, dict): return u.need(tid, list(req))
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        sub = u.int_in(d["order_subtotal_cents"], 1, 1000000000)
        if sub is None: return u.inv(tid, "bad_subtotal")
        dis = u.int_in(d["discount_cents"], 0, sub)
        if dis is None: return u.inv(tid, "bad_discount")
        tax = u.int_in(d["tax_cents"], 0, 1000000000)
        if tax is None: return u.inv(tid, "bad_tax")
        if d.get("order_id") is not None and u.str_id(d["order_id"], cap=80) is None: return u.inv(tid, "bad_order_id")
        items = d["items"]
        if not isinstance(items, list) or len(items) < 1 or len(items) > 50: return u.inv(tid, "bad_items")
        lines = []; rets = []
        for it in items:
            if not isinstance(it, dict): return u.inv(tid, "bad_item")
            lc = u.int_in(it.get("line_cents"), 1, sub); rv = it.get("returned")
            if lc is None or type(rv) is not bool: return u.inv(tid, "bad_item")
            lines.append(lc); rets.append(rv)
        if sum(lines) != sub: return u.inv(tid, "items_sum_mismatch")
        paid = sub - dis + tax; outs = []; cap = paid
        for i in range(len(lines)):
            if rets[i]:
                r = u.div_he(lines[i] * paid, sub)
                if r > cap: r = cap
                if r < 0: r = 0
                outs.append(r); cap -= r
            else: outs.append(0)
        return {"task_id": tid, "status": "valid", "paid_total_cents": paid, "refund_cents": sum(outs), "line_refunds": outs}

    def fn_render_fx_spread(tid, d, u):
        req = ("payout_minor", "applied_rate_ppm", "mid_rate_ppm", "currency")
        if not isinstance(d, dict): return u.need(tid, list(req))
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        pay = u.int_in(d["payout_minor"], 0, 1000000000000)
        if pay is None: return u.inv(tid, "bad_payout")
        app = u.int_in(d["applied_rate_ppm"], 1, 1000000000)
        if app is None: return u.inv(tid, "bad_applied_rate")
        mid = u.int_in(d["mid_rate_ppm"], 1, 1000000000)
        if mid is None: return u.inv(tid, "bad_mid_rate")
        if u.str_id(d["currency"], cap=8) is None: return u.inv(tid, "bad_currency")
        if d.get("payout_id") is not None and u.str_id(d["payout_id"], cap=80) is None: return u.inv(tid, "bad_payout_id")
        if app < mid: return u.inv(tid, "rate_below_mid")
        return {"task_id": tid, "status": "valid", "spread_bps": u.div_he((app - mid) * 10000, mid), "leakage_minor": u.div_he(pay * (app - mid), mid)}

    def fn_render_pinterest_feed(tid, d, u):
        req = ("regular_price_cents", "sale_price_cents", "sale_start", "sale_end", "category")
        if not isinstance(d, dict): return u.need(tid, list(req))
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        reg = u.int_in(d["regular_price_cents"], 1, 1000000000)
        if reg is None: return u.inv(tid, "bad_regular_price")
        sale = u.int_in(d["sale_price_cents"], 0, 1000000000)
        if sale is None: return u.inv(tid, "bad_sale_price")
        if sale >= reg: return u.inv(tid, "price_order")
        start = u.parse_date(d["sale_start"])
        if start is None: return u.inv(tid, "bad_start_date")
        end = u.parse_date(d["sale_end"])
        if end is None: return u.inv(tid, "bad_end_date")
        if not start < end: return u.inv(tid, "date_order")
        cat = u.str_id(d["category"], cap=60)
        if cat is None: return u.inv(tid, "bad_category")
        cats = ("Home Decor", "Apparel", "Food & Beverage", "Beauty", "Electronics", "Toys", "Jewelry", "Art")
        if cat not in cats: return u.inv(tid, "bad_category")
        if d.get("item_id") is not None and u.str_id(d["item_id"], cap=80) is None: return u.inv(tid, "bad_item_id")
        return {"task_id": tid, "status": "valid", "discount_bps": u.div_he((reg - sale) * 10000, reg), "sale_days": (end - start).days}

    def fn_render_planogram_bay(tid, d, u):
        if not isinstance(d, dict): return u.need(tid, ["bay_width_mm", "clearance_mm", "rows", "rows_csv"])
        miss = [f for f in ("bay_width_mm", "clearance_mm") if d.get(f) is None]
        if miss: return u.need(tid, miss)
        hj = d.get("rows") is not None; hc = d.get("rows_csv") is not None
        if not hj and not hc: return u.need(tid, ["rows", "rows_csv"])
        if hj and hc: return u.inv(tid, "both_sources")
        bay = u.int_in(d["bay_width_mm"], 1, 1000000)
        if bay is None: return u.inv(tid, "bad_bay_width")
        clr = u.int_in(d["clearance_mm"], 1, 1000000)
        if clr is None: return u.inv(tid, "bad_clearance")
        if d.get("fixture_id") is not None and u.str_id(d["fixture_id"], cap=80) is None: return u.inv(tid, "bad_fixture_id")
        parsed = []
        if hj:
            rr = d["rows"]
            if not isinstance(rr, list) or len(rr) < 1 or len(rr) > 50: return u.inv(tid, "bad_rows")
            for row in rr:
                if not isinstance(row, dict): return u.inv(tid, "bad_rows")
                sku = u.str_id(row.get("sku"), cap=80)
                w = u.int_in(row.get("width_mm"), 1, 1000000)
                h = u.int_in(row.get("height_mm"), 1, 1000000)
                fa = u.int_in(row.get("facings"), 1, 10000)
                ga = u.int_in(row.get("gap_mm"), 0, 1000000)
                on = row.get("on_shelf")
                if sku is None or w is None or h is None or fa is None or ga is None or type(on) is not bool: return u.inv(tid, "bad_row")
                parsed.append((w, h, fa, ga, on))
        else:
            raw = d["rows_csv"]
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(raw, ("sku", "width_mm", "height_mm", "facings", "gap_mm", "on_shelf"), max_rows=50)
            if not isinstance(tbl, list): return u.inv(tid, "bad_csv")
            if len(tbl) > 0 and isinstance(tbl[0], list) and len(tbl[0]) == 6 and tbl[0][0] == "sku" and tbl[0][1] == "width_mm": tbl = tbl[1:]
            if len(tbl) < 1 or len(tbl) > 50: return u.inv(tid, "bad_csv")
            for row in tbl:
                if not isinstance(row, list) or len(row) != 6: return u.inv(tid, "bad_csv")
                sku = u.str_id(row[0], cap=80)
                w = u.csv_int(row[1], 1, 1000000)
                h = u.csv_int(row[2], 1, 1000000)
                fa = u.csv_int(row[3], 1, 10000)
                ga = u.csv_int(row[4], 0, 1000000)
                on = u.csv_bool(row[5])
                if sku is None or w is None or h is None or fa is None or ga is None or on is None: return u.inv(tid, "bad_csv")
                parsed.append((w, h, fa, ga, on))
        used = 0; maxh = 0; active = 0
        for w, h, fa, ga, on in parsed:
            if on:
                active += 1; used += w * fa + ga
                if h > maxh: maxh = h
        if active == 0: return u.inv(tid, "no_active_rows")
        if used > bay: return u.inv(tid, "bay_overflow")
        if maxh > clr: return u.inv(tid, "height_overflow")
        return {"task_id": tid, "status": "valid", "used_mm": used, "slack_mm": bay - used, "max_height_mm": maxh}

    def fn_render_pos_modifier(tid, d, u):
        req = ("item_id", "groups")
        if not isinstance(d, dict): return u.need(tid, list(req))
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        if u.str_id(d["item_id"], cap=80) is None: return u.inv(tid, "bad_item_id")
        groups = d["groups"]
        if not isinstance(groups, list) or len(groups) < 1 or len(groups) > 50: return u.inv(tid, "bad_groups")
        total = 0
        for grp in groups:
            if not isinstance(grp, dict): return u.inv(tid, "bad_group")
            mn = u.int_in(grp.get("min_select"), 0, 10000)
            mx = u.int_in(grp.get("max_select"), 0, 10000)
            oc = u.int_in(grp.get("option_count"), 0, 10000)
            if mn is None or mx is None or oc is None: return u.inv(tid, "bad_group")
            prices = grp.get("prices")
            if not isinstance(prices, list) or len(prices) != oc: return u.inv(tid, "bad_prices")
            for price in prices:
                if u.int_in(price, 0, 1000000000) is None: return u.inv(tid, "bad_prices")
            if mn > mx: return u.inv(tid, "min_gt_max")
            if mx > oc: return u.inv(tid, "max_gt_options")
            total += oc
        return {"task_id": tid, "status": "valid", "group_count": len(groups), "option_total": total}

    RENDER_FNS = {
        "cx-partial-refund-promo-prorate": fn_render_refund_prorate,
        "cx-payout-fx-spread-audit": fn_render_fx_spread,
        "cx-pinterest-feed-date-lint": fn_render_pinterest_feed,
        "cx-planogram-bay-width-check": fn_render_planogram_bay,
        "cx-pos-modifier-bounds-check": fn_render_pos_modifier,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("sku", "spec_weight_g", "answer_weight_g", "spec_mah", "answer_mah", "spec_ip", "answer_ip")
        allowed = {"sku", "spec_weight_g", "answer_weight_g", "spec_mah", "answer_mah", "spec_ip", "answer_ip", "spec_len_mm", "answer_len_mm"}
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "BAD_FIELD")
        if not isinstance(d.get("sku"), str) or u.str_id(d.get("sku")) is None:
            return u.inv(tid, "BAD_SKU")
        nums = []
        for k in ("spec_weight_g", "answer_weight_g", "spec_mah", "answer_mah"):
            v = u.int_in(d.get(k), 0, 1000000)
            if v is None:
                return u.inv(tid, "BAD_NUMBER")
            nums.append(v)
        w1, w2, m1, m2 = nums
        ips = {"IPX0", "IPX1", "IPX2", "IPX3", "IPX4", "IPX5", "IPX6", "IPX7", "IPX8"}
        ip1 = d.get("spec_ip")
        ip2 = d.get("answer_ip")
        if not isinstance(ip1, str) or not isinstance(ip2, str) or ip1 not in ips or ip2 not in ips:
            return u.inv(tid, "BAD_IP")
        lens = []
        for k in ("spec_len_mm", "answer_len_mm"):
            if k in d and d.get(k) is not None:
                v = u.int_in(d.get(k), 1, 1000000)
                if v is None:
                    return u.inv(tid, "BAD_NUMBER")
                lens.append(v)
        if len(lens) == 1 or (len(lens) == 2 and lens[0] != lens[1]):
            return u.inv(tid, "SPEC_MISMATCH")
        if w1 != w2 or m1 != m2 or ip1 != ip2:
            return u.inv(tid, "SPEC_MISMATCH")
        return {"task_id": tid, "status": "valid", "weight_g": w1, "mah": m1, "waterproof": ip1 in {"IPX7", "IPX8"}}

    def fn_render_recall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        miss = []
        for k in ("recall_id", "lot_start", "lot_end"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if d.get("shipments") is None and d.get("shipments_csv") is None:
            miss.append("shipments")
        if miss:
            return u.need(tid, sorted(miss))
        allowed = {"recall_id", "lot_start", "lot_end", "shipments", "shipments_csv"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "BAD_FIELD")
        if not isinstance(d.get("recall_id"), str) or u.str_id(d.get("recall_id")) is None:
            return u.inv(tid, "BAD_ID")
        lo = u.int_in(d.get("lot_start"), 0, 1000000000)
        hi = u.int_in(d.get("lot_end"), 0, 1000000000)
        if lo is None or hi is None or lo > hi:
            return u.inv(tid, "BAD_RANGE")
        rows = []
        if d.get("shipments_csv") is not None:
            raw = d.get("shipments_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            parsed = u.parse_csv(raw, ("order", "email", "lot", "units", "notified"), 50)
            if not isinstance(parsed, list):
                return u.inv(tid, "BAD_CSV")
            if parsed and isinstance(parsed[0], (list, tuple)) and list(parsed[0]) == ["order", "email", "lot", "units", "notified"]:
                parsed = parsed[1:]
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "BAD_CSV")
                if not isinstance(r[0], str) or not isinstance(r[1], str):
                    return u.inv(tid, "BAD_CSV")
                lot = u.csv_int(r[2], 0, 1000000000)
                units = u.csv_int(r[3], 0, 1000000000)
                notd = u.csv_bool(r[4])
                if lot is None or units is None or notd is None:
                    return u.inv(tid, "BAD_CSV")
                rows.append((r[0], r[1], lot, units, notd))
        else:
            sh = d.get("shipments")
            if not isinstance(sh, list):
                return u.inv(tid, "BAD_SHIPMENTS")
            for item in sh:
                if not isinstance(item, dict):
                    return u.inv(tid, "BAD_SHIPMENTS")
                if not isinstance(item.get("order"), str) or not isinstance(item.get("email"), str):
                    return u.inv(tid, "BAD_SHIPMENTS")
                lot = u.int_in(item.get("lot"), 0, 1000000000)
                units = u.int_in(item.get("units"), 0, 1000000000)
                notd = item.get("notified")
                if lot is None or units is None or not isinstance(notd, bool):
                    return u.inv(tid, "BAD_SHIPMENTS")
                rows.append((item.get("order"), item.get("email"), lot, units, notd))
        orders = 0
        units_total = 0
        emails = set()
        uncovered = False
        for order, email, lot, units, notd in rows:
            if lo <= lot <= hi:
                orders += 1
                units_total += units
                emails.add(email)
                if notd is not True:
                    uncovered = True
        if uncovered:
            return u.inv(tid, "UNCOVERED")
        return {"task_id": tid, "status": "valid", "affected_orders": orders, "affected_units": units_total, "unique_emails": len(emails)}

    def fn_render_promo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("sku", "cap_pct", "promos")
        allowed = {"sku", "cap_pct", "promos"}
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "BAD_FIELD")
        if not isinstance(d.get("sku"), str) or u.str_id(d.get("sku")) is None:
            return u.inv(tid, "BAD_SKU")
        cap = u.int_in(d.get("cap_pct"), 0, 100)
        if cap is None:
            return u.inv(tid, "BAD_CAP")
        plist = d.get("promos")
        if not isinstance(plist, list) or len(plist) == 0 or len(plist) > 12:
            return u.inv(tid, "BAD_PROMO")
        parsed = []
        for p in plist:
            if not isinstance(p, dict):
                return u.inv(tid, "BAD_PROMO")
            for k in ("s", "e", "pct", "stack"):
                if k not in p:
                    return u.inv(tid, "BAD_PROMO")
            s = u.parse_date(p.get("s"))
            e = u.parse_date(p.get("e"))
            if s is None or e is None or s > e:
                return u.inv(tid, "BAD_DATE")
            pct = u.int_in(p.get("pct"), 0, 100)
            if pct is None:
                return u.inv(tid, "BAD_PCT")
            st = p.get("stack")
            if not isinstance(st, bool):
                return u.inv(tid, "BAD_STACK")
            parsed.append((s, e, pct, st))
        overlaps = 0
        conflicts = 0
        total = len(parsed)
        for i in range(total):
            si, ei, pi, ti = parsed[i]
            for j in range(i + 1, total):
                sj, ej, pj, tj = parsed[j]
                if si <= ej and sj <= ei:
                    overlaps += 1
                    if ti and tj and pi + pj > cap:
                        conflicts += 1
        if conflicts > 0:
            return u.inv(tid, "STACK_CONFLICT")
        return {"task_id": tid, "status": "valid", "promo_count": total, "overlap_pairs": overlaps}

    def fn_render_prop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("sku", "category", "ship_ca", "cert_type", "cert_expiry", "prop65_code", "audit_date")
        allowed = set(req)
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "BAD_FIELD")
        if not isinstance(d.get("sku"), str) or u.str_id(d.get("sku")) is None:
            return u.inv(tid, "BAD_SKU")
        cats = {"electronics", "toys", "apparel", "general"}
        certs = {"CE", "FCC", "RoHS", "NONE"}
        codes = {"P65_NONE", "P65_SHORT", "P65_LONG"}
        cat = d.get("category")
        ct = d.get("cert_type")
        pc = d.get("prop65_code")
        ca = d.get("ship_ca")
        if not isinstance(cat, str) or cat not in cats:
            return u.inv(tid, "BAD_ENUM")
        if not isinstance(ct, str) or ct not in certs:
            return u.inv(tid, "BAD_ENUM")
        if not isinstance(pc, str) or pc not in codes:
            return u.inv(tid, "BAD_ENUM")
        if not isinstance(ca, bool):
            return u.inv(tid, "BAD_BOOL")
        exp = u.parse_date(d.get("cert_expiry"))
        asof = u.parse_date(d.get("audit_date"))
        if exp is None or asof is None:
            return u.inv(tid, "BAD_DATE")
        regulated = cat in ("electronics", "toys")
        if regulated:
            if ct == "NONE":
                return u.inv(tid, "CERT_REQUIRED")
            if exp < asof:
                return u.inv(tid, "CERT_EXPIRED")
        if ca and regulated and pc == "P65_NONE":
            return u.inv(tid, "PROP65_REQUIRED")
        return {"task_id": tid, "status": "valid", "regulated": regulated, "ca_shipped": ca, "cert_ok": True, "prop65_ok": True}

    def fn_render_rental(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("rental_id", "due_date", "return_date", "deposit_cents", "daily_rate_cents", "grace_days", "damage_cents")
        allowed = set(req)
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "BAD_FIELD")
        if not isinstance(d.get("rental_id"), str) or u.str_id(d.get("rental_id")) is None:
            return u.inv(tid, "BAD_ID")
        due = u.parse_date(d.get("due_date"))
        ret = u.parse_date(d.get("return_date"))
        if due is None or ret is None:
            return u.inv(tid, "BAD_DATE")
        if ret < due:
            return u.inv(tid, "BAD_DATE_RANGE")
        dep = u.int_in(d.get("deposit_cents"), 0, 1000000000)
        rate = u.int_in(d.get("daily_rate_cents"), 0, 1000000000)
        grace = u.int_in(d.get("grace_days"), 0, 365)
        dmg = u.int_in(d.get("damage_cents"), 0, 1000000000)
        if dep is None or rate is None or grace is None or dmg is None:
            return u.inv(tid, "BAD_AMOUNT")
        overdue = (ret - due).days - grace
        if overdue < 0:
            overdue = 0
        t1 = min(overdue, 3)
        t2 = min(max(overdue - 3, 0), 4)
        t3 = max(overdue - 7, 0)
        fee = t1 * rate + t2 * u.div_he(rate * 3, 2) + t3 * (rate * 2)
        total = fee + dmg
        if total > dep:
            refund = 0
            balance = total - dep
        else:
            refund = dep - total
            balance = 0
        return {"task_id": tid, "status": "valid", "overdue_days": overdue, "late_fee_cents": fee, "refund_cents": refund, "balance_due_cents": balance}

    RENDER_FNS = {
        "cx-product-qa-spec-factcheck": fn_render_qa,
        "cx-product-recall-lot-notify": fn_render_recall,
        "cx-promo-stack-conflict-check": fn_render_promo,
        "cx-prop65-ce-cert-sku-audit": fn_render_prop,
        "cx-rental-deposit-latefee-tie": fn_render_rental,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_repeat_buyer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("cohort_buyers", "cac_cents") if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        buyers = u.int_in(d.get("cohort_buyers"), 1, 1000000)
        cac = u.int_in(d.get("cac_cents"), 0, 1000000000)
        if buyers is None or cac is None:
            return u.inv(tid, "bad_input")
        rows = []
        if "orders" in d:
            raw = d.get("orders")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                bid = u.str_id(item.get("buyer_id"), 80)
                day = u.int_in(item.get("day"), 0, 3650)
                rev = u.int_in(item.get("revenue_cents"), 0, 1000000000)
                mar = u.int_in(item.get("margin_cents"), 0, 1000000000)
                if bid is None or day is None or rev is None or mar is None:
                    return u.inv(tid, "bad_input")
                rows.append((bid, day, rev, mar))
        elif "orders_csv" in d:
            raw = d.get("orders_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("buyer_id", "day", "revenue_cents", "margin_cents"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_input")
            for row in table:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                bid = u.str_id(row[0], 80)
                day = u.csv_int(row[1], 0, 3650)
                rev = u.csv_int(row[2], 0, 1000000000)
                mar = u.csv_int(row[3], 0, 1000000000)
                if bid is None or day is None or rev is None or mar is None:
                    return u.inv(tid, "bad_input")
                rows.append((bid, day, rev, mar))
        else:
            return u.need(tid, ["orders"])
        if not rows:
            return u.inv(tid, "bad_input")
        counts = {}
        first_day = {}
        first_rev = {}
        for bid, day, rev, mar in rows:
            counts[bid] = counts.get(bid, 0) + 1
            if bid not in first_day or day < first_day[bid]:
                first_day[bid] = day
                first_rev[bid] = rev
        if len(counts) != buyers:
            return u.inv(tid, "bad_input")
        repeat_count = sum(1 for k in counts if counts[k] > 1)
        first_sum = sum(first_rev[k] for k in first_rev)
        aov = u.div_he(first_sum, buyers)
        repeat_bps = u.div_he(repeat_count * 10000, buyers)
        m30 = sum(mar for bid, day, rev, mar in rows if day <= 30)
        m60 = sum(mar for bid, day, rev, mar in rows if day <= 60)
        m90 = sum(mar for bid, day, rev, mar in rows if day <= 90)
        cm30 = u.div_he(m30, buyers)
        cm60 = u.div_he(m60, buyers)
        cm90 = u.div_he(m90, buyers)
        target = cac * buyers
        payback_day = 0 if target <= 0 else -1
        if target > 0:
            cum = 0
            for bid, day, rev, mar in sorted(rows, key=lambda x: x[1]):
                cum += mar
                if cum >= target:
                    payback_day = day
                    break
        return {
            "task_id": tid, "status": "valid",
            "cohort_buyers": buyers, "first_order_aov_cents": aov,
            "repeat_buyers": repeat_count, "repeat_rate_bps": repeat_bps,
            "cm_per_buyer_30_cents": cm30, "cm_per_buyer_60_cents": cm60,
            "cm_per_buyer_90_cents": cm90, "payback_day": payback_day,
            "paid_back": payback_day >= 0,
        }

    def fn_render_repricer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "skus" not in d:
            return u.need(tid, ["skus"])
        items = d.get("skus")
        if not isinstance(items, list) or not items:
            return u.inv(tid, "bad_input")
        checked = 0
        passed = 0
        floor_bad = 0
        bounds_bad = 0
        box_ok = 0
        bad_ids = []
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            sid = u.str_id(it.get("sku_id"), 80)
            lo = u.int_in(it.get("min"), 0, 1000000000)
            tgt = u.int_in(it.get("target"), 0, 1000000000)
            hi = u.int_in(it.get("max"), 0, 1000000000)
            fee = u.int_in(it.get("fee"), 0, 1000000000)
            cogs = u.int_in(it.get("cogs"), 0, 1000000000)
            margin = u.int_in(it.get("margin"), 0, 1000000000)
            box = it.get("buy_box")
            if not isinstance(box, bool):
                return u.inv(tid, "bad_input")
            if sid is None or lo is None or tgt is None or hi is None or fee is None or cogs is None or margin is None:
                return u.inv(tid, "bad_input")
            checked += 1
            required_floor = fee + cogs + margin
            floor_ok = lo >= required_floor and lo <= tgt
            bounds_ok = lo <= tgt and tgt <= hi
            if not floor_ok:
                floor_bad += 1
                bad_ids.append(sid)
            if not bounds_ok:
                bounds_bad += 1
                bad_ids.append(sid)
            if floor_ok and bounds_ok:
                passed += 1
            if box and floor_ok and bounds_ok:
                box_ok += 1
        return {
            "task_id": tid, "status": "valid",
            "checked": checked, "passed": passed,
            "floor_violations": floor_bad, "bounds_violations": bounds_bad,
            "buy_box_ok": box_ok,
            "all_ok": floor_bad == 0 and bounds_bad == 0,
            "violations": sorted(set(bad_ids)),
        }

    def fn_render_otb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "reported_otb_cents" not in d:
            return u.need(tid, ["reported_otb_cents"])
        reported = u.int_in(d.get("reported_otb_cents"), -1000000000, 1000000000)
        if reported is None:
            return u.inv(tid, "bad_input")
        rows = []
        if "categories" in d:
            raw = d.get("categories")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                cat = u.str_id(item.get("category"), 80)
                sales = u.int_in(item.get("sales"), 0, 1000000000)
                md = u.int_in(item.get("markdowns"), 0, 1000000000)
                eom = u.int_in(item.get("eom"), 0, 1000000000)
                bom = u.int_in(item.get("bom"), 0, 1000000000)
                onorder = u.int_in(item.get("on_order"), 0, 1000000000)
                if cat is None or sales is None or md is None or eom is None or bom is None or onorder is None:
                    return u.inv(tid, "bad_input")
                rows.append((cat, sales, md, eom, bom, onorder))
        elif "categories_csv" in d:
            raw = d.get("categories_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("category", "sales", "markdowns", "eom", "bom", "on_order"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_input")
            for row in table:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad_input")
                cat = u.str_id(row[0], 80)
                sales = u.csv_int(row[1], 0, 1000000000)
                md = u.csv_int(row[2], 0, 1000000000)
                eom = u.csv_int(row[3], 0, 1000000000)
                bom = u.csv_int(row[4], 0, 1000000000)
                onorder = u.csv_int(row[5], 0, 1000000000)
                if cat is None or sales is None or md is None or eom is None or bom is None or onorder is None:
                    return u.inv(tid, "bad_input")
                rows.append((cat, sales, md, eom, bom, onorder))
        else:
            return u.need(tid, ["categories"])
        if not rows:
            return u.inv(tid, "bad_input")
        tot_sales = sum(r[1] for r in rows)
        tot_md = sum(r[2] for r in rows)
        tot_eom = sum(r[3] for r in rows)
        tot_bom = sum(r[4] for r in rows)
        tot_onorder = sum(r[5] for r in rows)
        tot_otb = sum(r[1] + r[2] + r[3] - r[4] - r[5] for r in rows)
        return {
            "task_id": tid, "status": "valid",
            "category_count": len(rows),
            "planned_sales_cents": tot_sales, "planned_markdowns_cents": tot_md,
            "planned_eom_cents": tot_eom, "bom_cents": tot_bom,
            "on_order_cents": tot_onorder, "total_otb_cents": tot_otb,
            "reported_otb_cents": reported, "tie_out": tot_otb == reported,
        }

    def fn_render_shrink(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("book_inventory_cents", "physical_inventory_cents", "sales_cents")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        book = u.int_in(d.get("book_inventory_cents"), 0, 1000000000)
        physical = u.int_in(d.get("physical_inventory_cents"), 0, 1000000000)
        sales = u.int_in(d.get("sales_cents"), 1, 1000000000)
        if book is None or physical is None or sales is None:
            return u.inv(tid, "bad_input")
        rows = []
        if "reasons" in d:
            raw = d.get("reasons")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                reason = u.str_id(item.get("reason"), 80)
                amount = u.int_in(item.get("amount"), 0, 1000000000)
                counted = item.get("counted")
                if not isinstance(counted, bool):
                    return u.inv(tid, "bad_input")
                if reason not in ("damage", "vendor_defect", "cashier_error"):
                    return u.inv(tid, "bad_input")
                if amount is None:
                    return u.inv(tid, "bad_input")
                rows.append((reason, amount, counted))
        elif "reasons_csv" in d:
            raw = d.get("reasons_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("reason", "amount", "counted"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_input")
            for row in table:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_input")
                reason = u.str_id(row[0], 80)
                amount = u.csv_int(row[1], 0, 1000000000)
                counted = u.csv_bool(row[2])
                if reason not in ("damage", "vendor_defect", "cashier_error"):
                    return u.inv(tid, "bad_input")
                if amount is None or counted is None:
                    return u.inv(tid, "bad_input")
                rows.append((reason, amount, counted))
        else:
            return u.need(tid, ["reasons"])
        if not rows:
            return u.inv(tid, "bad_input")
        variance = book - physical
        if variance < 0:
            return u.inv(tid, "bad_input")
        damage = sum(r[1] for r in rows if r[2] and r[0] == "damage")
        vendor = sum(r[1] for r in rows if r[2] and r[0] == "vendor_defect")
        cashier = sum(r[1] for r in rows if r[2] and r[0] == "cashier_error")
        documented = damage + vendor + cashier
        return {
            "task_id": tid, "status": "valid",
            "variance_cents": variance, "documented_cents": documented,
            "damage_cents": damage, "vendor_defect_cents": vendor,
            "cashier_error_cents": cashier, "tie_out": documented == variance,
            "shrink_rate_bps": u.div_he(variance * 10000, sales),
        }

    def fn_render_returnless(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("price_cents", "resale_bps", "label_cents", "inspection_cents", "refurb_cents")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        price = u.int_in(d.get("price_cents"), 0, 1000000000)
        prob = u.int_in(d.get("resale_bps"), 0, 10000)
        label = u.int_in(d.get("label_cents"), 0, 1000000000)
        inspection = u.int_in(d.get("inspection_cents"), 0, 1000000000)
        refurb = u.int_in(d.get("refurb_cents"), 0, 1000000000)
        if price is None or prob is None or label is None or inspection is None or refurb is None:
            return u.inv(tid, "bad_input")
        recovery = u.div_he(price * prob, 10000)
        net = recovery - label - inspection - refurb
        return {
            "task_id": tid, "status": "valid",
            "expected_recovery_cents": recovery, "net_cents": net,
            "returnless_refund": net <= 0,
        }

    RENDER_FNS = {
        "cx-repeat-buyer-90d-payback": fn_render_repeat_buyer,
        "cx-repricer-floor-ceiling-audit": fn_render_repricer,
        "cx-retail-otb-budget-math": fn_render_otb,
        "cx-retail-shrink-reason-tie": fn_render_shrink,
        "cx-returnless-refund-break-even": fn_render_returnless,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_review_burst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()) <= {"jacc_pct", "burst_n", "reviews"}:
            return u.inv(tid, "bad_shape")
        miss = [k for k in ("jacc_pct", "burst_n", "reviews") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        jacc = u.int_in(d["jacc_pct"], 1, 100)
        burst = u.int_in(d["burst_n"], 1, 1000)
        if jacc is None or burst is None:
            return u.inv(tid, "bad_shape")
        revs = d["reviews"]
        if type(revs) is not list or len(revs) < 1 or len(revs) > 50:
            return u.inv(tid, "bad_shape")
        parsed = []
        ids = set()
        for r in revs:
            if type(r) is not dict or set(r.keys()) != {"i", "t", "p", "h"}:
                return u.inv(tid, "bad_shape")
            rid = u.str_id(r["i"], 40)
            txt = u.str_id(r["t"], 200)
            peer = u.str_id(r["p"], 80)
            hh = u.int_in(r["h"], 0, 23)
            if rid is None or txt is None or peer is None or hh is None or rid in ids:
                return u.inv(tid, "bad_shape")
            ids.add(rid)
            toks = set(txt.lower().split())
            if not toks:
                return u.inv(tid, "bad_shape")
            parsed.append((rid, toks, peer, hh))
        n = len(parsed)
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a, b):
            ra = find(a)
            rb = find(b)
            if ra != rb:
                parent[rb] = ra

        groups = {}
        for idx, item in enumerate(parsed):
            groups.setdefault((item[2], item[3]), []).append(idx)
        burst_ids = []
        for key in sorted(groups.keys()):
            mem = groups[key]
            if len(mem) > burst:
                for idx in mem:
                    burst_ids.append(parsed[idx][0])
                for idx in mem[1:]:
                    union(mem[0], idx)
        for i in range(n):
            for j in range(i + 1, n):
                a = parsed[i][1]
                b = parsed[j][1]
                inter = len(a & b)
                uni = len(a | b)
                if 100 * inter >= jacc * uni:
                    union(i, j)
        comp = {}
        for i in range(n):
            comp.setdefault(find(i), []).append(parsed[i][0])
        clusters = sorted(sorted(x) for x in comp.values() if len(x) >= 2)
        flagged = sorted(x for cl in clusters for x in cl)
        burst_ids.sort()
        return {"task_id": tid, "status": "valid", "flagged_ids": flagged, "burst_ids": burst_ids, "clusters": clusters, "cluster_count": len(clusters)}

    def fn_render_wilson_rating(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()) <= {"counts", "counts_csv"}:
            return u.inv(tid, "bad_shape")
        if "counts" in d and "counts_csv" in d:
            return u.inv(tid, "bad_shape")
        miss = []
        if "counts_csv" in d:
            if d["counts_csv"] is None:
                miss.append("counts_csv")
        elif "counts" not in d or d["counts"] is None:
            miss.append("counts")
        if miss:
            return u.need(tid, miss)
        if "counts_csv" in d:
            rows = u.parse_csv(d["counts_csv"], ("stars", "count"), 5)
            if rows is None or len(rows) != 5:
                return u.inv(tid, "bad_shape")
            counts = [0, 0, 0, 0, 0]
            seen = set()
            for row in rows:
                star = u.csv_int(row[0], 1, 5)
                cnt = u.csv_int(row[1], 0, 1_000_000_000)
                if star is None or cnt is None or star in seen:
                    return u.inv(tid, "bad_shape")
                seen.add(star)
                counts[star - 1] = cnt
            if len(seen) != 5:
                return u.inv(tid, "bad_shape")
        else:
            val = d["counts"]
            if type(val) is not list or len(val) != 5:
                return u.inv(tid, "bad_shape")
            counts = []
            for item in val:
                cnt = u.int_in(item, 0, 1_000_000_000)
                if cnt is None:
                    return u.inv(tid, "bad_shape")
                counts.append(cnt)
        n = sum(counts)
        if n < 1:
            return u.inv(tid, "bad_shape")
        star_sum = counts[0] + 2 * counts[1] + 3 * counts[2] + 4 * counts[3] + 5 * counts[4]
        mean_micros = u.div_he(star_sum * 1_000_000, n)
        a = 100 * star_sum * (5 * n - star_sum) + 2401 * n
        b = 250 * star_sum * n + 2401 * n
        e = 2 * n * (625 * n + 2401)
        m = (5_000_000 * 49) * (5_000_000 * 49) * a * n
        import math
        t = math.isqrt(m)
        num = 5_000_000 * b - t
        q, r = divmod(num, e)
        if r == 0 and m != t * t:
            q -= 1
        return {"task_id": tid, "status": "valid", "total_reviews": n, "star_sum": star_sum, "mean_micros": mean_micros, "wilson_lower_micros": q}

    def fn_render_ring_size(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()) <= {"rows"}:
            return u.inv(tid, "bad_shape")
        if "rows" not in d or d["rows"] is None:
            return u.need(tid, ["rows"])
        rows = d["rows"]
        if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_shape")
        vals = []
        for r in rows:
            if type(r) is not dict or set(r.keys()) != {"us", "uk", "eu", "d", "c"}:
                return u.inv(tid, "bad_shape")
            for k in ("us", "uk", "eu"):
                if u.str_id(r[k], 24) is None:
                    return u.inv(tid, "bad_shape")
            dd = u.int_in(r["d"], 1, 10000)
            cc = u.int_in(r["c"], 1, 40000)
            if dd is None or cc is None:
                return u.inv(tid, "bad_shape")
            vals.append((dd, cc))
        tol_fail = []
        mono_fail = []
        pi_n = 3141593
        pi_d = 1000000
        tol = 10 * pi_d
        for i in range(len(vals)):
            dd, cc = vals[i]
            err = cc * pi_d - pi_n * dd
            if err < 0:
                err = -err
            if err > tol:
                tol_fail.append(i)
            if i > 0:
                if dd <= vals[i - 1][0] or cc <= vals[i - 1][1]:
                    mono_fail.append(i)
        return {"task_id": tid, "status": "valid", "row_count": len(vals), "tol_fail": tol_fail, "mono_fail": mono_fail, "all_ok": not tol_fail and not mono_fail}

    def fn_render_rma_audit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()) <= {"labels", "labels_csv", "receipts"}:
            return u.inv(tid, "bad_shape")
        if "labels" in d and "labels_csv" in d:
            return u.inv(tid, "bad_shape")
        miss = []
        if "receipts" not in d or d["receipts"] is None:
            miss.append("receipts")
        if "labels_csv" in d:
            if d["labels_csv"] is None:
                miss.append("labels_csv")
        elif "labels" not in d or d["labels"] is None:
            miss.append("labels")
        if miss:
            return u.need(tid, miss)
        receipts = d["receipts"]
        if type(receipts) is not list or len(receipts) > 50:
            return u.inv(tid, "bad_shape")
        rec_ids = set()
        for rc in receipts:
            if type(rc) is not dict or set(rc.keys()) != {"id", "date"}:
                return u.inv(tid, "bad_shape")
            rid = u.str_id(rc["id"], 40)
            day = u.parse_date(rc["date"])
            if rid is None or day is None or rid in rec_ids:
                return u.inv(tid, "bad_shape")
            rec_ids.add(rid)
        labels = []
        if "labels_csv" in d:
            rows = u.parse_csv(d["labels_csv"], ("rma_id", "scan", "delivered", "refunded"), 50)
            if rows is None:
                return u.inv(tid, "bad_shape")
            seen = set()
            for row in rows:
                rid = u.str_id(row[0], 40)
                if rid is None or rid in seen:
                    return u.inv(tid, "bad_shape")
                seen.add(rid)
                scan = None
                deliv = None
                if row[1] != "":
                    scan = u.parse_date(row[1])
                    if scan is None:
                        return u.inv(tid, "bad_shape")
                if row[2] != "":
                    deliv = u.parse_date(row[2])
                    if deliv is None:
                        return u.inv(tid, "bad_shape")
                ref = u.csv_bool(row[3])
                if ref is None:
                    return u.inv(tid, "bad_shape")
                labels.append((rid, scan, deliv, ref))
        else:
            raw = d["labels"]
            if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "bad_shape")
            seen = set()
            for item in raw:
                if type(item) is not dict or set(item.keys()) != {"id", "scan", "deliv", "refunded"}:
                    return u.inv(tid, "bad_shape")
                rid = u.str_id(item["id"], 40)
                if rid is None or rid in seen:
                    return u.inv(tid, "bad_shape")
                seen.add(rid)
                if type(item["scan"]) is not str or type(item["deliv"]) is not str:
                    return u.inv(tid, "bad_shape")
                if item["scan"] == "":
                    scan = None
                else:
                    scan = u.parse_date(item["scan"])
                    if scan is None:
                        return u.inv(tid, "bad_shape")
                if item["deliv"] == "":
                    deliv = None
                else:
                    deliv = u.parse_date(item["deliv"])
                    if deliv is None:
                        return u.inv(tid, "bad_shape")
                ref = item["refunded"]
                if type(ref) is not bool:
                    return u.inv(tid, "bad_shape")
                labels.append((rid, scan, deliv, ref))
        label_ids = {x[0] for x in labels}
        returned = 0
        open_count = 0
        rwr = []
        lost = []
        for rid, scan, deliv, ref in labels:
            if rid in rec_ids:
                returned += 1
            elif ref:
                rwr.append(rid)
            elif scan is not None and deliv is None:
                lost.append(rid)
            else:
                open_count += 1
        orphan = sorted(x for x in rec_ids if x not in label_ids)
        rwr.sort()
        lost.sort()
        return {"task_id": tid, "status": "valid", "total_labels": len(labels), "returned_count": returned, "open_count": open_count, "refunded_without_return": rwr, "lost_parcel": lost, "orphan_receipts": orphan, "flagged_count": len(rwr) + len(lost) + len(orphan)}

    def fn_render_safety_stock(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        fields = ("z_milli", "lt_milli", "d_avg_milli", "sigma_d_milli", "sigma_lt_milli")
        if not set(d.keys()) <= set(fields):
            return u.inv(tid, "bad_shape")
        miss = [k for k in fields if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        z = u.int_in(d["z_milli"], 0, 100000)
        lt = u.int_in(d["lt_milli"], 0, 1_000_000)
        davg = u.int_in(d["d_avg_milli"], 0, 10_000_000)
        sd = u.int_in(d["sigma_d_milli"], 0, 10_000_000)
        slt = u.int_in(d["sigma_lt_milli"], 0, 1_000_000)
        if z is None or lt is None or davg is None or sd is None or slt is None:
            return u.inv(tid, "bad_shape")
        demand_term = 1000 * lt * sd * sd
        lt_term = davg * davg * slt * slt
        k = demand_term + lt_term
        m = z * z * k
        import math
        t = math.isqrt(m)
        if t * t < m:
            t += 1
        den = 1_000_000_000
        ans = (t + den - 1) // den
        return {"task_id": tid, "status": "valid", "safety_stock_units": ans, "variance_scaled": k, "sqrt_ceil_scaled": t}

    RENDER_FNS = {
        "cx-review-bot-burst-audit": fn_render_review_burst,
        "cx-review-wilson-rating-calc": fn_render_wilson_rating,
        "cx-ring-size-mm-table-check": fn_render_ring_size,
        "cx-rma-label-vs-receipt-audit": fn_render_rma_audit,
        "cx-safety-stock-leadtime-var": fn_render_safety_stock,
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
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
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
