#!/usr/bin/env python3
"""Clean-room independent verifier for cx-partial-refund-promo-prorate."""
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
    def fn_check_refund_prorate(tid, d, u):
        req = ("order_subtotal_cents", "discount_cents", "tax_cents", "items")
        if not isinstance(d, dict): return u.need(tid, list(req))
        bad = []
        for f in req:
            if d.get(f) is None: bad.append(f)
        if bad: return u.need(tid, bad)
        sub = u.int_in(d["order_subtotal_cents"], 1, 1000000000)
        if sub is None: return u.inv(tid, "bad_subtotal")
        dis = u.int_in(d["discount_cents"], 0, sub)
        if dis is None: return u.inv(tid, "bad_discount")
        tax = u.int_in(d["tax_cents"], 0, 1000000000)
        if tax is None: return u.inv(tid, "bad_tax")
        if d.get("order_id") is not None and not u.str_id(d["order_id"], cap=80): return u.inv(tid, "bad_order_id")
        items = d["items"]
        if not isinstance(items, list) or len(items) < 1 or len(items) > 50: return u.inv(tid, "bad_items")
        nums = []; flags = []
        for row in items:
            if not isinstance(row, dict): return u.inv(tid, "bad_item")
            val = u.int_in(row.get("line_cents"), 1, sub); fl = row.get("returned")
            if val is None or not (fl is True or fl is False): return u.inv(tid, "bad_item")
            nums.append(val); flags.append(fl)
        if sum(nums) != sub: return u.inv(tid, "items_sum_mismatch")
        total = sub - dis + tax; part = []; left = total
        for j in range(len(nums)):
            if flags[j] is True:
                x = u.div_he(nums[j] * total, sub)
                if x > left: x = left
                if x < 0: x = 0
                part.append(x); left -= x
            else:
                part.append(0)
        return {"task_id": tid, "status": "valid", "paid_total_cents": total, "refund_cents": sum(part), "line_refunds": part}

    def fn_check_fx_spread(tid, d, u):
        req = ("payout_minor", "applied_rate_ppm", "mid_rate_ppm", "currency")
        if not isinstance(d, dict): return u.need(tid, list(req))
        absent = []
        for f in req:
            if d.get(f) is None: absent.append(f)
        if absent: return u.need(tid, absent)
        pay = u.int_in(d["payout_minor"], 0, 1000000000000)
        if pay is None: return u.inv(tid, "bad_payout")
        app = u.int_in(d["applied_rate_ppm"], 1, 1000000000)
        if app is None: return u.inv(tid, "bad_applied_rate")
        mid = u.int_in(d["mid_rate_ppm"], 1, 1000000000)
        if mid is None: return u.inv(tid, "bad_mid_rate")
        if not u.str_id(d["currency"], cap=8): return u.inv(tid, "bad_currency")
        if d.get("payout_id") is not None and not u.str_id(d["payout_id"], cap=80): return u.inv(tid, "bad_payout_id")
        if app < mid: return u.inv(tid, "rate_below_mid")
        delta = app - mid
        return {"task_id": tid, "status": "valid", "spread_bps": u.div_he(delta * 10000, mid), "leakage_minor": u.div_he(pay * delta, mid)}

    def fn_check_pinterest_feed(tid, d, u):
        req = ("regular_price_cents", "sale_price_cents", "sale_start", "sale_end", "category")
        if not isinstance(d, dict): return u.need(tid, list(req))
        absent = []
        for f in req:
            if d.get(f) is None: absent.append(f)
        if absent: return u.need(tid, absent)
        reg = u.int_in(d["regular_price_cents"], 1, 1000000000)
        if reg is None: return u.inv(tid, "bad_regular_price")
        sale = u.int_in(d["sale_price_cents"], 0, 1000000000)
        if sale is None: return u.inv(tid, "bad_sale_price")
        if not sale < reg: return u.inv(tid, "price_order")
        a = u.parse_date(d["sale_start"])
        if a is None: return u.inv(tid, "bad_start_date")
        b = u.parse_date(d["sale_end"])
        if b is None: return u.inv(tid, "bad_end_date")
        if a >= b: return u.inv(tid, "date_order")
        cat = u.str_id(d["category"], cap=60)
        if cat is None: return u.inv(tid, "bad_category")
        allowed = ("Home Decor", "Apparel", "Food & Beverage", "Beauty", "Electronics", "Toys", "Jewelry", "Art")
        if cat not in allowed: return u.inv(tid, "bad_category")
        if d.get("item_id") is not None and not u.str_id(d["item_id"], cap=80): return u.inv(tid, "bad_item_id")
        return {"task_id": tid, "status": "valid", "discount_bps": u.div_he((reg - sale) * 10000, reg), "sale_days": (b - a).days}

    def fn_check_planogram_bay(tid, d, u):
        if not isinstance(d, dict): return u.need(tid, ["bay_width_mm", "clearance_mm", "rows", "rows_csv"])
        absent = []
        for key in ("bay_width_mm", "clearance_mm"):
            if d.get(key) is None: absent.append(key)
        if absent: return u.need(tid, absent)
        use_j = d.get("rows") is not None; use_c = d.get("rows_csv") is not None
        if not use_j and not use_c: return u.need(tid, ["rows", "rows_csv"])
        if use_j and use_c: return u.inv(tid, "both_sources")
        bay = u.int_in(d["bay_width_mm"], 1, 1000000)
        if bay is None: return u.inv(tid, "bad_bay_width")
        clr = u.int_in(d["clearance_mm"], 1, 1000000)
        if clr is None: return u.inv(tid, "bad_clearance")
        if d.get("fixture_id") is not None and not u.str_id(d["fixture_id"], cap=80): return u.inv(tid, "bad_fixture_id")
        records = []
        if use_j:
            src = d["rows"]
            if not isinstance(src, list) or len(src) < 1 or len(src) > 50: return u.inv(tid, "bad_rows")
            for rec in src:
                if not isinstance(rec, dict): return u.inv(tid, "bad_rows")
                sku = u.str_id(rec.get("sku"), cap=80)
                w = u.int_in(rec.get("width_mm"), 1, 1000000)
                h = u.int_in(rec.get("height_mm"), 1, 1000000)
                fa = u.int_in(rec.get("facings"), 1, 10000)
                ga = u.int_in(rec.get("gap_mm"), 0, 1000000)
                on = rec.get("on_shelf")
                if sku is None or w is None or h is None or fa is None or ga is None or not (on is True or on is False): return u.inv(tid, "bad_row")
                records.append((w, h, fa, ga, on))
        else:
            txt = d["rows_csv"]
            if not isinstance(txt, str): return u.inv(tid, "bad_csv")
            table = u.parse_csv(txt, ("sku", "width_mm", "height_mm", "facings", "gap_mm", "on_shelf"), max_rows=50)
            if not isinstance(table, list): return u.inv(tid, "bad_csv")
            if len(table) > 0 and isinstance(table[0], list) and len(table[0]) == 6 and table[0][0] == "sku" and table[0][1] == "width_mm": table = table[1:]
            if len(table) < 1 or len(table) > 50: return u.inv(tid, "bad_csv")
            for cells in table:
                if not isinstance(cells, list) or len(cells) != 6: return u.inv(tid, "bad_csv")
                sku = u.str_id(cells[0], cap=80)
                w = u.csv_int(cells[1], 1, 1000000)
                h = u.csv_int(cells[2], 1, 1000000)
                fa = u.csv_int(cells[3], 1, 10000)
                ga = u.csv_int(cells[4], 0, 1000000)
                on = u.csv_bool(cells[5])
                if sku is None or w is None or h is None or fa is None or ga is None or on is None: return u.inv(tid, "bad_csv")
                records.append((w, h, fa, ga, on))
        used = 0; tallest = 0; count = 0
        for w, h, fa, ga, on in records:
            if on:
                count += 1; used += w * fa + ga
                if h > tallest: tallest = h
        if count == 0: return u.inv(tid, "no_active_rows")
        if used > bay: return u.inv(tid, "bay_overflow")
        if tallest > clr: return u.inv(tid, "height_overflow")
        return {"task_id": tid, "status": "valid", "used_mm": used, "slack_mm": bay - used, "max_height_mm": tallest}

    def fn_check_pos_modifier(tid, d, u):
        req = ("item_id", "groups")
        if not isinstance(d, dict): return u.need(tid, list(req))
        absent = []
        for f in req:
            if d.get(f) is None: absent.append(f)
        if absent: return u.need(tid, absent)
        if not u.str_id(d["item_id"], cap=80): return u.inv(tid, "bad_item_id")
        groups = d["groups"]
        if not isinstance(groups, list) or len(groups) < 1 or len(groups) > 50: return u.inv(tid, "bad_groups")
        total = 0
        for group in groups:
            if not isinstance(group, dict): return u.inv(tid, "bad_group")
            low = u.int_in(group.get("min_select"), 0, 10000)
            high = u.int_in(group.get("max_select"), 0, 10000)
            cnt = u.int_in(group.get("option_count"), 0, 10000)
            if low is None or high is None or cnt is None: return u.inv(tid, "bad_group")
            prices = group.get("prices")
            if not isinstance(prices, list) or len(prices) != cnt: return u.inv(tid, "bad_prices")
            for delta in prices:
                if u.int_in(delta, 0, 1000000000) is None: return u.inv(tid, "bad_prices")
            if low > high: return u.inv(tid, "min_gt_max")
            if high > cnt: return u.inv(tid, "max_gt_options")
            total += cnt
        return {"task_id": tid, "status": "valid", "group_count": len(groups), "option_total": total}

    CHECK_FNS = {
        "cx-partial-refund-promo-prorate": fn_check_refund_prorate,
        "cx-payout-fx-spread-audit": fn_check_fx_spread,
        "cx-pinterest-feed-date-lint": fn_check_pinterest_feed,
        "cx-planogram-bay-width-check": fn_check_planogram_bay,
        "cx-pos-modifier-bounds-check": fn_check_pos_modifier,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        required = ("sku", "spec_weight_g", "answer_weight_g", "spec_mah", "answer_mah", "spec_ip", "answer_ip")
        allowed = {"sku", "spec_weight_g", "answer_weight_g", "spec_mah", "answer_mah", "spec_ip", "answer_ip", "spec_len_mm", "answer_len_mm"}
        absent = []
        for name in required:
            if name not in d or d.get(name) is None:
                absent.append(name)
        absent.sort()
        if absent:
            return u.need(tid, absent)
        for name in d:
            if name not in allowed:
                return u.inv(tid, "BAD_FIELD")
        if not isinstance(d.get("sku"), str):
            return u.inv(tid, "BAD_SKU")
        if u.str_id(d.get("sku")) is None:
            return u.inv(tid, "BAD_SKU")
        sw = u.int_in(d.get("spec_weight_g"), 0, 1000000)
        aw = u.int_in(d.get("answer_weight_g"), 0, 1000000)
        sm = u.int_in(d.get("spec_mah"), 0, 1000000)
        am = u.int_in(d.get("answer_mah"), 0, 1000000)
        if sw is None or aw is None or sm is None or am is None:
            return u.inv(tid, "BAD_NUMBER")
        ipx = {"IPX0", "IPX1", "IPX2", "IPX3", "IPX4", "IPX5", "IPX6", "IPX7", "IPX8"}
        sip = d.get("spec_ip")
        aip = d.get("answer_ip")
        if not isinstance(sip, str) or not isinstance(aip, str):
            return u.inv(tid, "BAD_IP")
        if sip not in ipx or aip not in ipx:
            return u.inv(tid, "BAD_IP")
        lvals = []
        for name in ("spec_len_mm", "answer_len_mm"):
            if name in d and d.get(name) is not None:
                lv = u.int_in(d.get(name), 1, 1000000)
                if lv is None:
                    return u.inv(tid, "BAD_NUMBER")
                lvals.append(lv)
        if len(lvals) == 1 or (len(lvals) == 2 and lvals[0] != lvals[1]):
            return u.inv(tid, "SPEC_MISMATCH")
        if sw != aw or sm != am or sip != aip:
            return u.inv(tid, "SPEC_MISMATCH")
        return {"task_id": tid, "status": "valid", "weight_g": sw, "mah": sm, "waterproof": sip in {"IPX7", "IPX8"}}

    def fn_check_recall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        absent = []
        for name in ("recall_id", "lot_start", "lot_end"):
            if name not in d or d.get(name) is None:
                absent.append(name)
        if d.get("shipments") is None and d.get("shipments_csv") is None:
            absent.append("shipments")
        absent.sort()
        if absent:
            return u.need(tid, absent)
        allowed = {"recall_id", "lot_start", "lot_end", "shipments", "shipments_csv"}
        for name in d:
            if name not in allowed:
                return u.inv(tid, "BAD_FIELD")
        if not isinstance(d.get("recall_id"), str) or u.str_id(d.get("recall_id")) is None:
            return u.inv(tid, "BAD_ID")
        start = u.int_in(d.get("lot_start"), 0, 1000000000)
        end = u.int_in(d.get("lot_end"), 0, 1000000000)
        if start is None or end is None or start > end:
            return u.inv(tid, "BAD_RANGE")
        recs = []
        if d.get("shipments_csv") is not None:
            blob = d.get("shipments_csv")
            if not isinstance(blob, str):
                return u.inv(tid, "BAD_CSV")
            table = u.parse_csv(blob, ("order", "email", "lot", "units", "notified"), 50)
            if not isinstance(table, list):
                return u.inv(tid, "BAD_CSV")
            if len(table) > 0 and isinstance(table[0], (list, tuple)) and list(table[0]) == ["order", "email", "lot", "units", "notified"]:
                table = table[1:]
            for cells in table:
                if not isinstance(cells, (list, tuple)) or len(cells) != 5:
                    return u.inv(tid, "BAD_CSV")
                if not isinstance(cells[0], str) or not isinstance(cells[1], str):
                    return u.inv(tid, "BAD_CSV")
                ln = u.csv_int(cells[2], 0, 1000000000)
                un = u.csv_int(cells[3], 0, 1000000000)
                nn = u.csv_bool(cells[4])
                if ln is None or un is None or nn is None:
                    return u.inv(tid, "BAD_CSV")
                recs.append((cells[0], cells[1], ln, un, nn))
        else:
            lst = d.get("shipments")
            if not isinstance(lst, list):
                return u.inv(tid, "BAD_SHIPMENTS")
            for entry in lst:
                if not isinstance(entry, dict):
                    return u.inv(tid, "BAD_SHIPMENTS")
                if not isinstance(entry.get("order"), str) or not isinstance(entry.get("email"), str):
                    return u.inv(tid, "BAD_SHIPMENTS")
                ln = u.int_in(entry.get("lot"), 0, 1000000000)
                un = u.int_in(entry.get("units"), 0, 1000000000)
                nn = entry.get("notified")
                if ln is None or un is None or not isinstance(nn, bool):
                    return u.inv(tid, "BAD_SHIPMENTS")
                recs.append((entry.get("order"), entry.get("email"), ln, un, nn))
        count = 0
        total_units = 0
        seen = set()
        missing_notice = False
        for rec in recs:
            if start <= rec[2] <= end:
                count += 1
                total_units += rec[3]
                seen.add(rec[1])
                if rec[4] is not True:
                    missing_notice = True
        if missing_notice:
            return u.inv(tid, "UNCOVERED")
        return {"task_id": tid, "status": "valid", "affected_orders": count, "affected_units": total_units, "unique_emails": len(seen)}

    def fn_check_promo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        required = ("sku", "cap_pct", "promos")
        allowed = {"sku", "cap_pct", "promos"}
        absent = []
        for name in required:
            if name not in d or d.get(name) is None:
                absent.append(name)
        absent.sort()
        if absent:
            return u.need(tid, absent)
        for name in d:
            if name not in allowed:
                return u.inv(tid, "BAD_FIELD")
        if not isinstance(d.get("sku"), str) or u.str_id(d.get("sku")) is None:
            return u.inv(tid, "BAD_SKU")
        limit = u.int_in(d.get("cap_pct"), 0, 100)
        if limit is None:
            return u.inv(tid, "BAD_CAP")
        entries = d.get("promos")
        if not isinstance(entries, list) or len(entries) == 0 or len(entries) > 12:
            return u.inv(tid, "BAD_PROMO")
        clean = []
        for entry in entries:
            if not isinstance(entry, dict):
                return u.inv(tid, "BAD_PROMO")
            if "s" not in entry or "e" not in entry or "pct" not in entry or "stack" not in entry:
                return u.inv(tid, "BAD_PROMO")
            start = u.parse_date(entry.get("s"))
            end = u.parse_date(entry.get("e"))
            if start is None or end is None or start > end:
                return u.inv(tid, "BAD_DATE")
            pct = u.int_in(entry.get("pct"), 0, 100)
            if pct is None:
                return u.inv(tid, "BAD_PCT")
            stack = entry.get("stack")
            if not isinstance(stack, bool):
                return u.inv(tid, "BAD_STACK")
            clean.append((start, end, pct, stack))
        overlap_count = 0
        bad_count = 0
        count = len(clean)
        for a in range(count):
            for b in range(a + 1, count):
                left = clean[a]
                right = clean[b]
                if left[0] <= right[1] and right[0] <= left[1]:
                    overlap_count += 1
                    if left[3] and right[3] and left[2] + right[2] > limit:
                        bad_count += 1
        if bad_count > 0:
            return u.inv(tid, "STACK_CONFLICT")
        return {"task_id": tid, "status": "valid", "promo_count": count, "overlap_pairs": overlap_count}

    def fn_check_prop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        required = ("sku", "category", "ship_ca", "cert_type", "cert_expiry", "prop65_code", "audit_date")
        allowed = set(required)
        absent = []
        for name in required:
            if name not in d or d.get(name) is None:
                absent.append(name)
        absent.sort()
        if absent:
            return u.need(tid, absent)
        for name in d:
            if name not in allowed:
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
        expiry = u.parse_date(d.get("cert_expiry"))
        audit = u.parse_date(d.get("audit_date"))
        if expiry is None or audit is None:
            return u.inv(tid, "BAD_DATE")
        regulated = cat in ("electronics", "toys")
        if regulated:
            if ct == "NONE":
                return u.inv(tid, "CERT_REQUIRED")
            if expiry < audit:
                return u.inv(tid, "CERT_EXPIRED")
        if ca and regulated and pc == "P65_NONE":
            return u.inv(tid, "PROP65_REQUIRED")
        return {"task_id": tid, "status": "valid", "regulated": regulated, "ca_shipped": ca, "cert_ok": True, "prop65_ok": True}

    def fn_check_rental(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        required = ("rental_id", "due_date", "return_date", "deposit_cents", "daily_rate_cents", "grace_days", "damage_cents")
        allowed = set(required)
        absent = []
        for name in required:
            if name not in d or d.get(name) is None:
                absent.append(name)
        absent.sort()
        if absent:
            return u.need(tid, absent)
        for name in d:
            if name not in allowed:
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
        late_days = (ret - due).days - grace
        if late_days < 0:
            late_days = 0
        band1 = min(late_days, 3)
        band2 = min(max(late_days - 3, 0), 4)
        band3 = max(late_days - 7, 0)
        fee = band1 * rate + band2 * u.div_he(rate * 3, 2) + band3 * (rate * 2)
        charge = fee + dmg
        if charge > dep:
            refund = 0
            due_extra = charge - dep
        else:
            refund = dep - charge
            due_extra = 0
        return {"task_id": tid, "status": "valid", "overdue_days": late_days, "late_fee_cents": fee, "refund_cents": refund, "balance_due_cents": due_extra}

    CHECK_FNS = {
        "cx-product-qa-spec-factcheck": fn_check_qa,
        "cx-product-recall-lot-notify": fn_check_recall,
        "cx-promo-stack-conflict-check": fn_check_promo,
        "cx-prop65-ce-cert-sku-audit": fn_check_prop,
        "cx-rental-deposit-latefee-tie": fn_check_rental,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_repeat_buyer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ["cohort_buyers", "cac_cents"]
        absent = sorted(k for k in req if k not in d)
        if absent:
            return u.need(tid, absent)
        n_buyers = u.int_in(d.get("cohort_buyers"), 1, 1000000)
        first_cac = u.int_in(d.get("cac_cents"), 0, 1000000000)
        if n_buyers is None or first_cac is None:
            return u.inv(tid, "bad_input")
        recs = []
        if "orders" in d:
            src = d.get("orders")
            if not isinstance(src, list):
                return u.inv(tid, "bad_input")
            for rec in src:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                buyer = u.str_id(rec.get("buyer_id"), 80)
                dnum = u.int_in(rec.get("day"), 0, 3650)
                money = u.int_in(rec.get("revenue_cents"), 0, 1000000000)
                gain = u.int_in(rec.get("margin_cents"), 0, 1000000000)
                if buyer is None or dnum is None or money is None or gain is None:
                    return u.inv(tid, "bad_input")
                recs.append((buyer, dnum, money, gain))
        elif "orders_csv" in d:
            src = d.get("orders_csv")
            if not isinstance(src, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src, ("buyer_id", "day", "revenue_cents", "margin_cents"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for line in parsed:
                if not isinstance(line, list) or len(line) != 4:
                    return u.inv(tid, "bad_input")
                buyer = u.str_id(line[0], 80)
                dnum = u.csv_int(line[1], 0, 3650)
                money = u.csv_int(line[2], 0, 1000000000)
                gain = u.csv_int(line[3], 0, 1000000000)
                if buyer is None or dnum is None or money is None or gain is None:
                    return u.inv(tid, "bad_input")
                recs.append((buyer, dnum, money, gain))
        else:
            return u.need(tid, ["orders"])
        if len(recs) == 0:
            return u.inv(tid, "bad_input")
        freq = {}
        best_day = {}
        best_rev = {}
        for buyer, dnum, money, gain in recs:
            freq[buyer] = freq.get(buyer, 0) + 1
            if buyer not in best_day or dnum < best_day[buyer]:
                best_day[buyer] = dnum
                best_rev[buyer] = money
        if len(freq) != n_buyers:
            return u.inv(tid, "bad_input")
        repeats = sum(1 for k in freq if freq[k] > 1)
        first_total = sum(best_rev[k] for k in best_rev)
        aov_cents = u.div_he(first_total, n_buyers)
        repeat_bps = u.div_he(repeats * 10000, n_buyers)
        w30 = sum(gain for buyer, dnum, money, gain in recs if dnum <= 30)
        w60 = sum(gain for buyer, dnum, money, gain in recs if dnum <= 60)
        w90 = sum(gain for buyer, dnum, money, gain in recs if dnum <= 90)
        cm30_cents = u.div_he(w30, n_buyers)
        cm60_cents = u.div_he(w60, n_buyers)
        cm90_cents = u.div_he(w90, n_buyers)
        needed = first_cac * n_buyers
        pay_day = 0 if needed <= 0 else -1
        if needed > 0:
            acc = 0
            for buyer, dnum, money, gain in sorted(recs, key=lambda x: x[1]):
                acc += gain
                if acc >= needed:
                    pay_day = dnum
                    break
        return {
            "task_id": tid, "status": "valid",
            "cohort_buyers": n_buyers, "first_order_aov_cents": aov_cents,
            "repeat_buyers": repeats, "repeat_rate_bps": repeat_bps,
            "cm_per_buyer_30_cents": cm30_cents, "cm_per_buyer_60_cents": cm60_cents,
            "cm_per_buyer_90_cents": cm90_cents, "payback_day": pay_day,
            "paid_back": pay_day >= 0,
        }

    def fn_check_repricer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "skus" not in d:
            return u.need(tid, ["skus"])
        rows = d.get("skus")
        if not isinstance(rows, list) or len(rows) == 0:
            return u.inv(tid, "bad_input")
        total = 0
        ok_count = 0
        bad_floor = 0
        bad_bounds = 0
        good_box = 0
        failed = []
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            sku = u.str_id(row.get("sku_id"), 80)
            low = u.int_in(row.get("min"), 0, 1000000000)
            target = u.int_in(row.get("target"), 0, 1000000000)
            high = u.int_in(row.get("max"), 0, 1000000000)
            fee = u.int_in(row.get("fee"), 0, 1000000000)
            cogs = u.int_in(row.get("cogs"), 0, 1000000000)
            margin = u.int_in(row.get("margin"), 0, 1000000000)
            buy_box = row.get("buy_box")
            if not isinstance(buy_box, bool):
                return u.inv(tid, "bad_input")
            if sku is None or low is None or target is None or high is None or fee is None or cogs is None or margin is None:
                return u.inv(tid, "bad_input")
            total += 1
            min_required = fee + cogs + margin
            floor_pass = low >= min_required and low <= target
            bounds_pass = low <= target and target <= high
            if not floor_pass:
                bad_floor += 1
                failed.append(sku)
            if not bounds_pass:
                bad_bounds += 1
                failed.append(sku)
            if floor_pass and bounds_pass:
                ok_count += 1
            if buy_box is True and floor_pass and bounds_pass:
                good_box += 1
        return {
            "task_id": tid, "status": "valid",
            "checked": total, "passed": ok_count,
            "floor_violations": bad_floor, "bounds_violations": bad_bounds,
            "buy_box_ok": good_box,
            "all_ok": bad_floor == 0 and bad_bounds == 0,
            "violations": sorted(set(failed)),
        }

    def fn_check_otb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "reported_otb_cents" not in d:
            return u.need(tid, ["reported_otb_cents"])
        reported_total = u.int_in(d.get("reported_otb_cents"), -1000000000, 1000000000)
        if reported_total is None:
            return u.inv(tid, "bad_input")
        data = []
        if "categories" in d:
            src = d.get("categories")
            if not isinstance(src, list):
                return u.inv(tid, "bad_input")
            for entry in src:
                if not isinstance(entry, dict):
                    return u.inv(tid, "bad_input")
                label = u.str_id(entry.get("category"), 80)
                sales = u.int_in(entry.get("sales"), 0, 1000000000)
                markdowns = u.int_in(entry.get("markdowns"), 0, 1000000000)
                eom = u.int_in(entry.get("eom"), 0, 1000000000)
                bom = u.int_in(entry.get("bom"), 0, 1000000000)
                onorder = u.int_in(entry.get("on_order"), 0, 1000000000)
                if label is None or sales is None or markdowns is None or eom is None or bom is None or onorder is None:
                    return u.inv(tid, "bad_input")
                data.append((label, sales, markdowns, eom, bom, onorder))
        elif "categories_csv" in d:
            src = d.get("categories_csv")
            if not isinstance(src, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src, ("category", "sales", "markdowns", "eom", "bom", "on_order"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for line in parsed:
                if not isinstance(line, list) or len(line) != 6:
                    return u.inv(tid, "bad_input")
                label = u.str_id(line[0], 80)
                sales = u.csv_int(line[1], 0, 1000000000)
                markdowns = u.csv_int(line[2], 0, 1000000000)
                eom = u.csv_int(line[3], 0, 1000000000)
                bom = u.csv_int(line[4], 0, 1000000000)
                onorder = u.csv_int(line[5], 0, 1000000000)
                if label is None or sales is None or markdowns is None or eom is None or bom is None or onorder is None:
                    return u.inv(tid, "bad_input")
                data.append((label, sales, markdowns, eom, bom, onorder))
        else:
            return u.need(tid, ["categories"])
        if len(data) == 0:
            return u.inv(tid, "bad_input")
        sales_sum = sum(r[1] for r in data)
        md_sum = sum(r[2] for r in data)
        eom_sum = sum(r[3] for r in data)
        bom_sum = sum(r[4] for r in data)
        onorder_sum = sum(r[5] for r in data)
        otb_sum = sum(r[1] + r[2] + r[3] - r[4] - r[5] for r in data)
        return {
            "task_id": tid, "status": "valid",
            "category_count": len(data),
            "planned_sales_cents": sales_sum, "planned_markdowns_cents": md_sum,
            "planned_eom_cents": eom_sum, "bom_cents": bom_sum,
            "on_order_cents": onorder_sum, "total_otb_cents": otb_sum,
            "reported_otb_cents": reported_total, "tie_out": otb_sum == reported_total,
        }

    def fn_check_shrink(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ["book_inventory_cents", "physical_inventory_cents", "sales_cents"]
        absent = sorted(k for k in req if k not in d)
        if absent:
            return u.need(tid, absent)
        book_val = u.int_in(d.get("book_inventory_cents"), 0, 1000000000)
        phys_val = u.int_in(d.get("physical_inventory_cents"), 0, 1000000000)
        sales_val = u.int_in(d.get("sales_cents"), 1, 1000000000)
        if book_val is None or phys_val is None or sales_val is None:
            return u.inv(tid, "bad_input")
        log = []
        if "reasons" in d:
            src = d.get("reasons")
            if not isinstance(src, list):
                return u.inv(tid, "bad_input")
            for entry in src:
                if not isinstance(entry, dict):
                    return u.inv(tid, "bad_input")
                why = u.str_id(entry.get("reason"), 80)
                cents = u.int_in(entry.get("amount"), 0, 1000000000)
                counted = entry.get("counted")
                if not isinstance(counted, bool):
                    return u.inv(tid, "bad_input")
                if why not in ("damage", "vendor_defect", "cashier_error"):
                    return u.inv(tid, "bad_input")
                if cents is None:
                    return u.inv(tid, "bad_input")
                log.append((why, cents, counted))
        elif "reasons_csv" in d:
            src = d.get("reasons_csv")
            if not isinstance(src, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src, ("reason", "amount", "counted"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for line in parsed:
                if not isinstance(line, list) or len(line) != 3:
                    return u.inv(tid, "bad_input")
                why = u.str_id(line[0], 80)
                cents = u.csv_int(line[1], 0, 1000000000)
                counted = u.csv_bool(line[2])
                if why not in ("damage", "vendor_defect", "cashier_error"):
                    return u.inv(tid, "bad_input")
                if cents is None or counted is None:
                    return u.inv(tid, "bad_input")
                log.append((why, cents, counted))
        else:
            return u.need(tid, ["reasons"])
        if len(log) == 0:
            return u.inv(tid, "bad_input")
        gap = book_val - phys_val
        if gap < 0:
            return u.inv(tid, "bad_input")
        dmg = sum(e[1] for e in log if e[2] is True and e[0] == "damage")
        vend = sum(e[1] for e in log if e[2] is True and e[0] == "vendor_defect")
        cash = sum(e[1] for e in log if e[2] is True and e[0] == "cashier_error")
        documented = dmg + vend + cash
        return {
            "task_id": tid, "status": "valid",
            "variance_cents": gap, "documented_cents": documented,
            "damage_cents": dmg, "vendor_defect_cents": vend,
            "cashier_error_cents": cash, "tie_out": documented == gap,
            "shrink_rate_bps": u.div_he(gap * 10000, sales_val),
        }

    def fn_check_returnless(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ["price_cents", "resale_bps", "label_cents", "inspection_cents", "refurb_cents"]
        absent = sorted(k for k in req if k not in d)
        if absent:
            return u.need(tid, absent)
        price_val = u.int_in(d.get("price_cents"), 0, 1000000000)
        prob_val = u.int_in(d.get("resale_bps"), 0, 10000)
        label_val = u.int_in(d.get("label_cents"), 0, 1000000000)
        inspect_val = u.int_in(d.get("inspection_cents"), 0, 1000000000)
        refurb_val = u.int_in(d.get("refurb_cents"), 0, 1000000000)
        if price_val is None or prob_val is None or label_val is None or inspect_val is None or refurb_val is None:
            return u.inv(tid, "bad_input")
        recovery_cents = u.div_he(price_val * prob_val, 10000)
        net_cents = recovery_cents - label_val - inspect_val - refurb_val
        return {
            "task_id": tid, "status": "valid",
            "expected_recovery_cents": recovery_cents, "net_cents": net_cents,
            "returnless_refund": net_cents <= 0,
        }

    CHECK_FNS = {
        "cx-repeat-buyer-90d-payback": fn_check_repeat_buyer,
        "cx-repricer-floor-ceiling-audit": fn_check_repricer,
        "cx-retail-otb-budget-math": fn_check_otb,
        "cx-retail-shrink-reason-tie": fn_check_shrink,
        "cx-returnless-refund-break-even": fn_check_returnless,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_review_burst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()) <= {"jacc_pct", "burst_n", "reviews"}:
            return u.inv(tid, "bad_shape")
        missing = [f for f in ("jacc_pct", "burst_n", "reviews") if d.get(f) is None or f not in d]
        if missing:
            return u.need(tid, missing)
        jacc = u.int_in(d["jacc_pct"], 1, 100)
        burst = u.int_in(d["burst_n"], 1, 1000)
        if jacc is None or burst is None:
            return u.inv(tid, "bad_shape")
        items = d["reviews"]
        if type(items) is not list or not (1 <= len(items) <= 50):
            return u.inv(tid, "bad_shape")
        recs = []
        used = set()
        for obj in items:
            if type(obj) is not dict:
                return u.inv(tid, "bad_shape")
            if set(obj.keys()) != {"i", "t", "p", "h"}:
                return u.inv(tid, "bad_shape")
            rid = u.str_id(obj["i"], 40)
            text = u.str_id(obj["t"], 200)
            ip = u.str_id(obj["p"], 80)
            hour = u.int_in(obj["h"], 0, 23)
            if None in (rid, text, ip, hour) or rid in used:
                return u.inv(tid, "bad_shape")
            used.add(rid)
            words = set(text.lower().split())
            if len(words) == 0:
                return u.inv(tid, "bad_shape")
            recs.append((rid, words, ip, hour))
        buckets = {}
        for k, rec in enumerate(recs):
            buckets.setdefault((rec[2], rec[3]), []).append(k)
        burst_members = set()
        adj = {rec[0]: set() for rec in recs}
        for key, idxs in buckets.items():
            if len(idxs) > burst:
                for k in idxs:
                    burst_members.add(recs[k][0])
                for a in idxs:
                    for b in idxs:
                        if a != b:
                            adj[recs[a][0]].add(recs[b][0])
        for a in range(len(recs)):
            for b in range(a + 1, len(recs)):
                wa = recs[a][1]
                wb = recs[b][1]
                common = len(wa.intersection(wb))
                combined = len(wa) + len(wb) - common
                if common * 100 >= jacc * combined:
                    adj[recs[a][0]].add(recs[b][0])
                    adj[recs[b][0]].add(recs[a][0])
        visited = set()
        clusters = []
        for rid in sorted(adj.keys()):
            if rid in visited:
                continue
            stack = [rid]
            comp = []
            while stack:
                cur = stack.pop()
                if cur in visited:
                    continue
                visited.add(cur)
                comp.append(cur)
                for nxt in adj[cur]:
                    if nxt not in visited:
                        stack.append(nxt)
            if len(comp) >= 2:
                clusters.append(sorted(comp))
        clusters.sort()
        flagged = []
        for cl in clusters:
            flagged.extend(cl)
        flagged.sort()
        return {"task_id": tid, "status": "valid", "flagged_ids": flagged, "burst_ids": sorted(burst_members), "clusters": clusters, "cluster_count": len(clusters)}

    def fn_check_wilson_rating(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()) <= {"counts", "counts_csv"}:
            return u.inv(tid, "bad_shape")
        if "counts" in d and "counts_csv" in d:
            return u.inv(tid, "bad_shape")
        missing = []
        if "counts_csv" in d:
            if d["counts_csv"] is None:
                missing.append("counts_csv")
        elif d.get("counts") is None:
            missing.append("counts")
        if missing:
            return u.need(tid, missing)
        counts = None
        if "counts_csv" in d:
            table = u.parse_csv(d["counts_csv"], ("stars", "count"), 5)
            if table is None or len(table) != 5:
                return u.inv(tid, "bad_shape")
            counts = [0, 0, 0, 0, 0]
            seen_stars = set()
            for line in table:
                s = u.csv_int(line[0], 1, 5)
                c = u.csv_int(line[1], 0, 1_000_000_000)
                if s is None or c is None or s in seen_stars:
                    return u.inv(tid, "bad_shape")
                seen_stars.add(s)
                counts[s - 1] = c
            if len(seen_stars) != 5:
                return u.inv(tid, "bad_shape")
        else:
            seq = d["counts"]
            if type(seq) is not list or len(seq) != 5:
                return u.inv(tid, "bad_shape")
            counts = []
            for cell in seq:
                c = u.int_in(cell, 0, 1_000_000_000)
                if c is None:
                    return u.inv(tid, "bad_shape")
                counts.append(c)
        n = sum(counts)
        if n == 0:
            return u.inv(tid, "bad_shape")
        star_sum = sum((i + 1) * counts[i] for i in range(5))
        mean_micros = u.div_he(star_sum * 1_000_000, n)
        aa = 100 * star_sum * (5 * n - star_sum) + 2401 * n
        bb = 250 * star_sum * n + 2401 * n
        ee = 2 * n * (625 * n + 2401)
        mm = (5_000_000 * 49) ** 2 * aa * n
        pp = 5_000_000 * bb
        lo, hi = 0, 5_000_000
        while lo < hi:
            mid = (lo + hi + 1) // 2
            lhs = pp - ee * mid
            if lhs >= 0 and lhs * lhs >= mm:
                lo = mid
            else:
                hi = mid - 1
        return {"task_id": tid, "status": "valid", "total_reviews": n, "star_sum": star_sum, "mean_micros": mean_micros, "wilson_lower_micros": lo}

    def fn_check_ring_size(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()) <= {"rows"}:
            return u.inv(tid, "bad_shape")
        if d.get("rows") is None:
            return u.need(tid, ["rows"])
        rows = d["rows"]
        if type(rows) is not list or not (1 <= len(rows) <= 50):
            return u.inv(tid, "bad_shape")
        pairs = []
        for obj in rows:
            if type(obj) is not dict:
                return u.inv(tid, "bad_shape")
            if set(obj.keys()) != {"us", "uk", "eu", "d", "c"}:
                return u.inv(tid, "bad_shape")
            if u.str_id(obj["us"], 24) is None or u.str_id(obj["uk"], 24) is None or u.str_id(obj["eu"], 24) is None:
                return u.inv(tid, "bad_shape")
            dval = u.int_in(obj["d"], 1, 10000)
            cval = u.int_in(obj["c"], 1, 40000)
            if dval is None or cval is None:
                return u.inv(tid, "bad_shape")
            pairs.append((dval, cval))
        pi_num = 3141593
        pi_den = 1000000
        limit = 10 * pi_den
        bad_tol = []
        bad_mono = []
        prev = None
        for pos, pair in enumerate(pairs):
            dv, cv = pair
            delta = cv * pi_den - pi_num * dv
            if delta < 0:
                delta = -delta
            if delta > limit:
                bad_tol.append(pos)
            if prev is not None and (dv <= prev[0] or cv <= prev[1]):
                bad_mono.append(pos)
            prev = pair
        return {"task_id": tid, "status": "valid", "row_count": len(pairs), "tol_fail": bad_tol, "mono_fail": bad_mono, "all_ok": len(bad_tol) == 0 and len(bad_mono) == 0}

    def fn_check_rma_audit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()) <= {"labels", "labels_csv", "receipts"}:
            return u.inv(tid, "bad_shape")
        if "labels" in d and "labels_csv" in d:
            return u.inv(tid, "bad_shape")
        missing = []
        if d.get("receipts") is None:
            missing.append("receipts")
        if "labels_csv" in d:
            if d["labels_csv"] is None:
                missing.append("labels_csv")
        elif d.get("labels") is None:
            missing.append("labels")
        if missing:
            return u.need(tid, missing)
        receipts = d["receipts"]
        if type(receipts) is not list or len(receipts) > 50:
            return u.inv(tid, "bad_shape")
        receipt_set = set()
        for entry in receipts:
            if type(entry) is not dict or set(entry.keys()) != {"id", "date"}:
                return u.inv(tid, "bad_shape")
            rid = u.str_id(entry["id"], 40)
            when = u.parse_date(entry["date"])
            if rid is None or when is None or rid in receipt_set:
                return u.inv(tid, "bad_shape")
            receipt_set.add(rid)
        parsed_labels = []
        label_set = set()
        if "labels_csv" in d:
            parsed = u.parse_csv(d["labels_csv"], ("rma_id", "scan", "delivered", "refunded"), 50)
            if parsed is None:
                return u.inv(tid, "bad_shape")
            for cells in parsed:
                rid = u.str_id(cells[0], 40)
                if rid is None or rid in label_set:
                    return u.inv(tid, "bad_shape")
                label_set.add(rid)
                first = None
                done = None
                if cells[1] != "":
                    first = u.parse_date(cells[1])
                    if first is None:
                        return u.inv(tid, "bad_shape")
                if cells[2] != "":
                    done = u.parse_date(cells[2])
                    if done is None:
                        return u.inv(tid, "bad_shape")
                flag = u.csv_bool(cells[3])
                if flag is None:
                    return u.inv(tid, "bad_shape")
                parsed_labels.append((rid, first, done, flag))
        else:
            seq = d["labels"]
            if type(seq) is not list or not (1 <= len(seq) <= 50):
                return u.inv(tid, "bad_shape")
            for entry in seq:
                if type(entry) is not dict or set(entry.keys()) != {"id", "scan", "deliv", "refunded"}:
                    return u.inv(tid, "bad_shape")
                rid = u.str_id(entry["id"], 40)
                if rid is None or rid in label_set:
                    return u.inv(tid, "bad_shape")
                label_set.add(rid)
                if type(entry["scan"]) is not str or type(entry["deliv"]) is not str:
                    return u.inv(tid, "bad_shape")
                first = None
                if entry["scan"] != "":
                    first = u.parse_date(entry["scan"])
                    if first is None:
                        return u.inv(tid, "bad_shape")
                done = None
                if entry["deliv"] != "":
                    done = u.parse_date(entry["deliv"])
                    if done is None:
                        return u.inv(tid, "bad_shape")
                flag = entry["refunded"]
                if type(flag) is not bool:
                    return u.inv(tid, "bad_shape")
                parsed_labels.append((rid, first, done, flag))
        returned = 0
        open_count = 0
        rwr = []
        lost = []
        for rid, first, done, flag in parsed_labels:
            if rid in receipt_set:
                returned += 1
            elif flag:
                rwr.append(rid)
            elif first is not None and done is None:
                lost.append(rid)
            else:
                open_count += 1
        orphans = sorted(x for x in receipt_set if x not in label_set)
        rwr.sort()
        lost.sort()
        return {"task_id": tid, "status": "valid", "total_labels": len(parsed_labels), "returned_count": returned, "open_count": open_count, "refunded_without_return": rwr, "lost_parcel": lost, "orphan_receipts": orphans, "flagged_count": len(rwr) + len(lost) + len(orphans)}

    def fn_check_safety_stock(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        fields = ("z_milli", "lt_milli", "d_avg_milli", "sigma_d_milli", "sigma_lt_milli")
        if not set(d.keys()) <= set(fields):
            return u.inv(tid, "bad_shape")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        z = u.int_in(d["z_milli"], 0, 100000)
        lt = u.int_in(d["lt_milli"], 0, 1_000_000)
        davg = u.int_in(d["d_avg_milli"], 0, 10_000_000)
        sd = u.int_in(d["sigma_d_milli"], 0, 10_000_000)
        slt = u.int_in(d["sigma_lt_milli"], 0, 1_000_000)
        if z is None or lt is None or davg is None or sd is None or slt is None:
            return u.inv(tid, "bad_shape")
        term_a = 1000 * lt * (sd ** 2)
        term_b = (davg ** 2) * (slt ** 2)
        k = term_a + term_b
        m = (z ** 2) * k
        import math
        t = math.isqrt(m)
        if t * t != m:
            t += 1
        scale = 1_000_000_000
        lo = 0
        hi = math.isqrt(m) // scale + 2
        while lo < hi:
            mid = (lo + hi) // 2
            sq = (mid * scale) * (mid * scale)
            if sq >= m:
                hi = mid
            else:
                lo = mid + 1
        return {"task_id": tid, "status": "valid", "safety_stock_units": lo, "variance_scaled": k, "sqrt_ceil_scaled": t}

    CHECK_FNS = {
        "cx-review-bot-burst-audit": fn_check_review_burst,
        "cx-review-wilson-rating-calc": fn_check_wilson_rating,
        "cx-ring-size-mm-table-check": fn_check_ring_size,
        "cx-rma-label-vs-receipt-audit": fn_check_rma_audit,
        "cx-safety-stock-leadtime-var": fn_check_safety_stock,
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
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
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
