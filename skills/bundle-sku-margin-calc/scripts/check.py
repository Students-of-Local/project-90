#!/usr/bin/env python3
"""Clean-room independent verifier for bundle-sku-margin-calc."""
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
  "bundle-sku-margin-calc": "bundle-sku-margin-calc",
  "cx-abc-xyz-service-level-map": "cx-abc-xyz-service-level-map",
  "cx-affiliate-coupon-leak-audit": "cx-affiliate-coupon-leak-audit",
  "cx-age-state-ship-block-qa": "cx-age-state-ship-block-qa",
  "cx-asin-fnsku-format-check": "cx-asin-fnsku-format-check",
  "cx-carrier-scan-manifest-tie": "cx-carrier-scan-manifest-tie",
  "cx-carrier-zone-invoice-audit": "cx-carrier-zone-invoice-audit",
  "cx-carton-binpack-selector": "cx-carton-binpack-selector",
  "cx-case-pack-unit-math": "cx-case-pack-unit-math",
  "cx-catalog-title-policy-lint": "cx-catalog-title-policy-lint",
  "cx-channel-buffer-oversell-check": "cx-channel-buffer-oversell-check",
  "cx-early-pay-2ten-net30-calc": "cx-early-pay-2ten-net30-calc",
  "cx-ebay-aspect-coverage-check": "cx-ebay-aspect-coverage-check",
  "cx-edi-832-catalog-lint": "cx-edi-832-catalog-lint",
  "cx-edi-846-inv-feed-check": "cx-edi-846-inv-feed-check",
  "cx-sales-tax-nexus-threshold": "cx-sales-tax-nexus-threshold",
  "cx-size-curve-po-allocation": "cx-size-curve-po-allocation",
  "cx-sku-contribution-margin": "cx-sku-contribution-margin",
  "cx-sku-deprecation-map-verify": "cx-sku-deprecation-map-verify",
  "cx-sku-segment-grammar-lint": "cx-sku-segment-grammar-lint"
}
REQ_FIELDS = {
  "bundle-sku-margin-calc": [
    "components",
    "packaging_cents",
    "fulfillment_cents",
    "bundle_price_cents"
  ],
  "cx-abc-xyz-service-level-map": [
    "skus",
    "review_days"
  ],
  "cx-affiliate-coupon-leak-audit": [
    "payouts",
    "public_codes"
  ],
  "cx-age-state-ship-block-qa": [
    "state",
    "zip",
    "customer_age",
    "items"
  ],
  "cx-asin-fnsku-format-check": [
    "items"
  ],
  "cx-carrier-scan-manifest-tie": [
    "p",
    "m"
  ],
  "cx-carrier-zone-invoice-audit": [
    "rows",
    "rates"
  ],
  "cx-carton-binpack-selector": [
    "items",
    "boxes",
    "pad",
    "div"
  ],
  "cx-case-pack-unit-math": [
    "cases"
  ],
  "cx-catalog-title-policy-lint": [
    "title",
    "bullets"
  ],
  "cx-channel-buffer-oversell-check": [
    "sku",
    "on_hand",
    "safety_buffer",
    "allocations"
  ],
  "cx-early-pay-2ten-net30-calc": [
    "invoice_cents",
    "cost_capital_bps"
  ],
  "cx-ebay-aspect-coverage-check": [
    "category",
    "specs",
    "listings"
  ],
  "cx-edi-832-catalog-lint": [
    "edi"
  ],
  "cx-edi-846-inv-feed-check": [
    "edi",
    "prior"
  ],
  "cx-sales-tax-nexus-threshold": [],
  "cx-size-curve-po-allocation": [
    "total_units",
    "curve"
  ],
  "cx-sku-contribution-margin": [],
  "cx-sku-deprecation-map-verify": [],
  "cx-sku-segment-grammar-lint": [
    "skus",
    "cats",
    "colors",
    "sizes"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "bundle-sku-margin-calc": [
    "bundle_price_cents",
    "components",
    "fulfillment_cents",
    "packaging_cents"
  ],
  "cx-abc-xyz-service-level-map": [
    "review_days",
    "skus"
  ],
  "cx-affiliate-coupon-leak-audit": [
    "payouts",
    "public_codes"
  ],
  "cx-age-state-ship-block-qa": [
    "customer_age",
    "items",
    "state",
    "zip"
  ],
  "cx-asin-fnsku-format-check": [
    "items"
  ],
  "cx-carrier-scan-manifest-tie": [
    "m",
    "p"
  ],
  "cx-carrier-zone-invoice-audit": [
    "rates",
    "rows",
    "rows_csv"
  ],
  "cx-carton-binpack-selector": [
    "boxes",
    "div",
    "items",
    "pad"
  ],
  "cx-case-pack-unit-math": [
    "cases",
    "cases_csv"
  ],
  "cx-catalog-title-policy-lint": [
    "bullets",
    "title"
  ],
  "cx-channel-buffer-oversell-check": [
    "allocations",
    "on_hand",
    "safety_buffer",
    "sku"
  ],
  "cx-early-pay-2ten-net30-calc": [
    "cost_capital_bps",
    "invoice_cents"
  ],
  "cx-ebay-aspect-coverage-check": [
    "category",
    "listings",
    "specs"
  ],
  "cx-edi-832-catalog-lint": [
    "edi"
  ],
  "cx-edi-846-inv-feed-check": [
    "edi",
    "prior"
  ],
  "cx-sales-tax-nexus-threshold": [
    "rows",
    "sales_csv"
  ],
  "cx-size-curve-po-allocation": [
    "curve",
    "total_units"
  ],
  "cx-sku-contribution-margin": [
    "pnl_csv",
    "rows"
  ],
  "cx-sku-deprecation-map-verify": [
    "map_csv",
    "rows"
  ],
  "cx-sku-segment-grammar-lint": [
    "cats",
    "colors",
    "sizes",
    "skus"
  ]
}.items()}
CSV_MODES = {
  "cx-carrier-zone-invoice-audit": [
    "rows",
    "rows_csv"
  ],
  "cx-case-pack-unit-math": [
    "cases",
    "cases_csv"
  ],
  "cx-sales-tax-nexus-threshold": [
    "rows",
    "sales_csv"
  ],
  "cx-sku-contribution-margin": [
    "rows",
    "pnl_csv"
  ],
  "cx-sku-deprecation-map-verify": [
    "rows",
    "map_csv"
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
    def fn_check_bundle(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("components", "packaging_cents", "fulfillment_cents", "bundle_price_cents")
        miss = [k for k in req if (k not in d) or (d[k] is None)]
        if miss:
            return u.need(tid, miss)
        comps = d["components"]
        if not isinstance(comps, list) or len(comps) < 1 or len(comps) > 100:
            return u.inv(tid, "bad_input")
        units = 0
        cogs = 0
        for row in comps:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            a = u.str_id(row.get("sku"))
            b = u.int_in(row.get("cost_cents"), 0, 1000000000)
            c = u.int_in(row.get("qty"), 1, 1000000)
            if a is None or b is None or c is None:
                return u.inv(tid, "bad_input")
            units = units + c
            cogs = cogs + b * c
        p = u.int_in(d["packaging_cents"], 0, 1000000000)
        f = u.int_in(d["fulfillment_cents"], 0, 1000000000)
        price = u.int_in(d["bundle_price_cents"], 0, 1000000000)
        if p is None or f is None or price is None:
            return u.inv(tid, "bad_input")
        cogs = cogs + p + f
        gp = price - cogs
        if price == 0:
            mb = 0
        elif gp < 0:
            mb = -u.div_he((-gp) * 10000, price)
        else:
            mb = u.div_he(gp * 10000, price)
        return {"task_id": tid, "status": "valid", "total_units": units, "cogs_cents": cogs, "gross_profit_cents": gp, "margin_bps": mb}

    def fn_check_abcxyz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("skus", "review_days")
        miss = [k for k in req if (k not in d) or (d[k] is None)]
        if miss:
            return u.need(tid, miss)
        rows = d["skus"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 200:
            return u.inv(tid, "bad_input")
        base = u.int_in(d["review_days"], 1, 90)
        if base is None:
            return u.inv(tid, "bad_input")
        table = {
            "AX": (9900, 233, 1), "AY": (9700, 188, 2), "AZ": (9500, 164, 4),
            "BX": (9500, 164, 1), "BY": (9300, 148, 2), "BZ": (9000, 128, 4),
            "CX": (9000, 128, 1), "CY": (8500, 104, 2), "CZ": (8000, 84, 4),
        }
        used = set()
        pol = []
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            sku = u.str_id(row.get("sku"))
            a = row.get("abc")
            x = row.get("xyz")
            if sku is None:
                return u.inv(tid, "bad_input")
            if not isinstance(a, str) or a not in ("A", "B", "C"):
                return u.inv(tid, "bad_input")
            if not isinstance(x, str) or x not in ("X", "Y", "Z"):
                return u.inv(tid, "bad_input")
            if sku in used:
                return u.inv(tid, "bad_input")
            used.add(sku)
            cell = a + x
            sl, zc, mult = table[cell]
            pol.append({"sku": sku, "cell": cell, "service_level_bps": sl, "z_x100": zc, "review_days": base * mult})
        pol.sort(key=lambda e: e["sku"])
        return {"task_id": tid, "status": "valid", "count": len(pol), "policies": pol}

    def fn_check_coupon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("payouts", "public_codes")
        miss = [k for k in req if (k not in d) or (d[k] is None)]
        if miss:
            return u.need(tid, miss)
        rows = d["payouts"]
        pcs = d["public_codes"]
        if not isinstance(rows, list) or len(rows) > 200:
            return u.inv(tid, "bad_input")
        if not isinstance(pcs, list) or len(pcs) > 200:
            return u.inv(tid, "bad_input")
        pub = set()
        for c in pcs:
            cc = u.str_id(c)
            if cc is None:
                return u.inv(tid, "bad_input")
            pub.add(cc)
        bad_ids = []
        leak = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            pid = u.str_id(row.get("id"))
            code = u.str_id(row.get("code"))
            ext = row.get("ext")
            cents = u.int_in(row.get("cents"), 0, 1000000000)
            click = row.get("click")
            if pid is None or code is None or cents is None:
                return u.inv(tid, "bad_input")
            if not isinstance(ext, bool):
                return u.inv(tid, "bad_input")
            if not isinstance(click, str):
                return u.inv(tid, "bad_input")
            if click != "" and u.parse_date(click) is None:
                return u.inv(tid, "bad_input")
            if ext is True and click == "" and code in pub:
                bad_ids.append(pid)
                leak = leak + cents
        bad_ids.sort()
        return {"task_id": tid, "status": "valid", "payout_count": len(rows), "flagged_count": len(bad_ids), "flagged_ids": bad_ids, "leaked_cents": leak}

    def fn_check_ship(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("state", "zip", "customer_age", "items")
        miss = [k for k in req if (k not in d) or (d[k] is None)]
        if miss:
            return u.need(tid, miss)
        states = ("AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC")
        st = d["state"]
        if not isinstance(st, str) or st not in states:
            return u.inv(tid, "bad_input")
        zp = d["zip"]
        if not isinstance(zp, str) or len(zp) != 5:
            return u.inv(tid, "bad_input")
        for ch in zp:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_input")
        age = u.int_in(d["customer_age"], 0, 130)
        if age is None:
            return u.inv(tid, "bad_input")
        cart = d["items"]
        if not isinstance(cart, list) or len(cart) < 1 or len(cart) > 100:
            return u.inv(tid, "bad_input")
        cats = ("knife", "vape", "wine", "seeds", "general")
        ban = {"knife": ("CA", "NY", "NJ", "MA"), "vape": ("MA", "RI", "UT"), "wine": ("AL", "AK", "AR", "DE", "MS", "UT"), "seeds": ("CA", "WA", "OR")}
        need_age = 0
        ban_hit = False
        for row in cart:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            sku = u.str_id(row.get("sku"))
            cat = row.get("cat")
            minage = u.int_in(row.get("min_age"), 0, 21)
            qty = u.int_in(row.get("qty"), 1, 1000)
            if sku is None or qty is None:
                return u.inv(tid, "bad_input")
            if not isinstance(cat, str) or cat not in cats:
                return u.inv(tid, "bad_input")
            if minage is None or minage not in (0, 18, 21):
                return u.inv(tid, "bad_input")
            if minage > need_age:
                need_age = minage
            if cat in ban and st in ban[cat]:
                ban_hit = True
        reason = None
        if ban_hit:
            reason = "state_ban"
        elif age < need_age:
            if need_age == 21:
                reason = "age_gate_21"
            else:
                reason = "age_gate_18"
        ok = reason is None
        return {"task_id": tid, "status": "valid", "allowed": ok, "blocked_reason": reason, "required_min_age": need_age, "signature_required": need_age >= 18, "item_count": len(cart)}

    def fn_check_asin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("items",)
        miss = [k for k in req if (k not in d) or (d[k] is None)]
        if miss:
            return u.need(tid, miss)
        rows = d["items"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 200:
            return u.inv(tid, "bad_input")
        alnum = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        asins = set()
        mskus = set()
        pmap = {}
        child_count = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            asin = row.get("asin")
            fnsku = row.get("fnsku")
            if not isinstance(asin, str) or len(asin) != 10:
                return u.inv(tid, "bad_input")
            good_asin = False
            if asin[:2] == "B0":
                good_asin = True
                for ch in asin:
                    if ch not in alnum:
                        good_asin = False
                        break
            else:
                digits_ok = True
                for ch in asin[:9]:
                    if ch < "0" or ch > "9":
                        digits_ok = False
                        break
                if digits_ok and ((asin[9] >= "0" and asin[9] <= "9") or asin[9] == "X"):
                    good_asin = True
            if not good_asin:
                return u.inv(tid, "bad_input")
            if not isinstance(fnsku, str) or len(fnsku) != 10:
                return u.inv(tid, "bad_input")
            if not (fnsku[:3] == "X00" or fnsku[:2] == "B0"):
                return u.inv(tid, "bad_input")
            for ch in fnsku:
                if ch not in alnum:
                    return u.inv(tid, "bad_input")
            msku = u.str_id(row.get("msku"))
            if msku is None:
                return u.inv(tid, "bad_input")
            parent = row.get("parent")
            if not isinstance(parent, str):
                return u.inv(tid, "bad_input")
            if parent != "":
                if len(parent) != 10:
                    return u.inv(tid, "bad_input")
                child_count += 1
            if msku in mskus:
                return u.inv(tid, "bad_input")
            if asin in asins:
                return u.inv(tid, "bad_input")
            mskus.add(msku)
            asins.add(asin)
            pmap[asin] = parent
        for key in pmap:
            par = pmap[key]
            if par == "":
                continue
            if par not in asins:
                return u.inv(tid, "bad_input")
            seen = set()
            cur = key
            while cur != "":
                if cur in seen:
                    return u.inv(tid, "bad_input")
                seen.add(cur)
                cur = pmap.get(cur, "")
                if cur != "" and cur not in asins:
                    return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "asin_count": len(asins), "msku_count": len(mskus), "child_count": child_count, "root_count": len(asins) - child_count, "acyclic": True}

    CHECK_FNS = {
        "bundle-sku-margin-calc": fn_check_bundle,
        "cx-abc-xyz-service-level-map": fn_check_abcxyz,
        "cx-affiliate-coupon-leak-audit": fn_check_coupon,
        "cx-age-state-ship-block-qa": fn_check_ship,
        "cx-asin-fnsku-format-check": fn_check_asin,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_manifest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        packed, manifest = d.get("p"), d.get("m")
        if type(packed) is not list or type(manifest) is not list:
            return u.inv(tid, "bad_shape")
        if len(packed) > 100 or len(manifest) > 100:
            return u.inv(tid, "bad_shape")
        pmap, mmap = {}, {}
        for bucket, src in ((pmap, packed), (mmap, manifest)):
            for row in src:
                if type(row) is not dict or set(row.keys()) != {"t", "s", "w"}:
                    return u.inv(tid, "bad_item")
                tr = u.str_id(row["t"], 64)
                sv = u.str_id(row["s"], 16)
                wt = u.int_in(row["w"], 1, 1000000000)
                if tr is None or sv is None or wt is None or tr in bucket:
                    return u.inv(tid, "bad_item")
                bucket[tr] = (sv, wt)
        missing = sorted(k for k in pmap if k not in mmap)
        surplus = sorted(k for k in mmap if k not in pmap)
        diff = sorted(k for k in pmap if k in mmap and pmap[k] != mmap[k])
        pwt = sum(v[1] for v in pmap.values())
        mwt = sum(v[1] for v in mmap.values())
        return {"task_id": tid, "status": "valid",
                "ok": not missing and not surplus and not diff and pwt == mwt,
                "unmanifested": missing, "extra": surplus, "mismatch": diff,
                "packed_count": len(pmap), "manifest_count": len(mmap),
                "packed_weight_g": pwt, "manifest_weight_g": mwt}

    def fn_check_invoice(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if ("rows" in d) and ("rows_csv" in d):
            return u.inv(tid, "bad_shape")
        rates = d.get("rates")
        if type(rates) is not list or len(rates) < 1 or len(rates) > 100:
            return u.inv(tid, "bad_rates")
        table = {}
        for rate in rates:
            if type(rate) is not dict or set(rate.keys()) != {"z", "b", "r", "d", "f"}:
                return u.inv(tid, "bad_rates")
            zv = u.int_in(rate["z"], 1, 999)
            bv = u.int_in(rate["b"], 0, 1000000000)
            rv = u.int_in(rate["r"], 0, 1000000000)
            dv = u.int_in(rate["d"], 0, 1000000000)
            fv = u.int_in(rate["f"], 0, 10000)
            if zv is None or bv is None or rv is None or dv is None or fv is None or zv in table:
                return u.inv(tid, "bad_rates")
            table[zv] = (bv, rv, dv, fv)
        parsed_rows = []
        if "rows_csv" in d:
            grid = u.parse_csv(d.get("rows_csv"), ("t", "z", "r", "d", "c"))
            if grid is None:
                return u.inv(tid, "bad_csv")
            for cells in grid:
                tr = u.str_id(cells[0], 64)
                zn = u.csv_int(cells[1], 1, 999)
                rf = u.csv_bool(cells[2])
                df = u.csv_bool(cells[3])
                ch = u.csv_int(cells[4], 0, 1000000000)
                if tr is None or zn is None or rf is None or df is None or ch is None:
                    return u.inv(tid, "bad_row")
                parsed_rows.append((tr, zn, rf, df, ch))
        else:
            src = d.get("rows")
            if type(src) is not list or len(src) < 1 or len(src) > 200:
                return u.inv(tid, "bad_row")
            for entry in src:
                if type(entry) is not dict or set(entry.keys()) != {"t", "z", "r", "d", "c"}:
                    return u.inv(tid, "bad_row")
                tr = u.str_id(entry["t"], 64)
                zn = u.int_in(entry["z"], 1, 999)
                rf = entry["r"]
                df = entry["d"]
                ch = u.int_in(entry["c"], 0, 1000000000)
                if type(rf) is not bool or type(df) is not bool:
                    return u.inv(tid, "bad_row")
                if tr is None or zn is None or ch is None:
                    return u.inv(tid, "bad_row")
                parsed_rows.append((tr, zn, rf, df, ch))
        seen = set()
        flagged = []
        exp_total = chg_total = over_total = 0
        for tr, zn, rf, df, ch in parsed_rows:
            if tr in seen:
                return u.inv(tid, "bad_dup")
            seen.add(tr)
            if zn not in table:
                return u.inv(tid, "bad_zone")
            base, res, das, fuel = table[zn]
            subtotal = base + (res if rf else 0) + (das if df else 0)
            expected = subtotal + u.div_he(subtotal * fuel, 10000)
            delta = ch - expected
            exp_total += expected
            chg_total += ch
            if delta > 0:
                over_total += delta
            if delta != 0:
                flagged.append({"t": tr, "diff": delta})
        flagged.sort(key=lambda x: x["t"])
        return {"task_id": tid, "status": "valid", "ok": not flagged, "rows": len(parsed_rows),
                "expected_total_cents": exp_total, "charged_total_cents": chg_total,
                "overcharge_cents": over_total, "flagged": flagged}

    def fn_check_carton(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        items, boxes = d.get("items"), d.get("boxes")
        pad = u.int_in(d.get("pad"), 0, 1000)
        div = u.int_in(d.get("div"), 1, 100000)
        if type(items) is not list or type(boxes) is not list or pad is None or div is None:
            return u.inv(tid, "bad_shape")
        if len(items) < 1 or len(items) > 50 or len(boxes) < 1 or len(boxes) > 50:
            return u.inv(tid, "bad_shape")
        parts = []
        for it in items:
            if type(it) is not dict or set(it.keys()) != {"l", "w", "h"}:
                return u.inv(tid, "bad_item")
            lv = u.int_in(it["l"], 1, 100000)
            wv = u.int_in(it["w"], 1, 100000)
            hv = u.int_in(it["h"], 1, 100000)
            if lv is None or wv is None or hv is None:
                return u.inv(tid, "bad_item")
            parts.append((lv + pad, wv + pad, hv + pad))
        cartons = []
        used_ids = set()
        for bx in boxes:
            if type(bx) is not dict or set(bx.keys()) != {"i", "l", "w", "h"}:
                return u.inv(tid, "bad_box")
            idv = u.str_id(bx["i"], 32)
            lv = u.int_in(bx["l"], 1, 100000)
            wv = u.int_in(bx["w"], 1, 100000)
            hv = u.int_in(bx["h"], 1, 100000)
            if idv is None or lv is None or wv is None or hv is None or idv in used_ids:
                return u.inv(tid, "bad_box")
            used_ids.add(idv)
            cartons.append((idv, lv, wv, hv))
        orient = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]
        winner = None
        winner_key = None
        winner_dim = None
        fit_total = 0
        for idv, lv, wv, hv in cartons:
            dims = (lv, wv, hv)
            can_fit = False
            for o in orient:
                base_l, base_w, base_h = dims[o[0]], dims[o[1]], dims[o[2]]
                stack_h = 0
                fits_all = True
                for il, iw, ih in parts:
                    pd = (il, iw, ih)
                    lowest = None
                    for p in orient:
                        x, y, z = pd[p[0]], pd[p[1]], pd[p[2]]
                        if x <= base_l and y <= base_w:
                            if lowest is None or z < lowest:
                                lowest = z
                    if lowest is None:
                        fits_all = False
                        break
                    stack_h += lowest
                if fits_all and stack_h <= base_h:
                    can_fit = True
                    break
            if can_fit:
                fit_total += 1
                volume = lv * wv * hv
                dimw = u.div_he(volume, div)
                key = (dimw, volume, idv)
                if winner_key is None or key < winner_key:
                    winner_key = key
                    winner = idv
                    winner_dim = dimw
        if winner is None:
            return {"task_id": tid, "status": "valid", "selected": None, "dim_weight": None, "fit_count": 0}
        return {"task_id": tid, "status": "valid", "selected": winner, "dim_weight": winner_dim, "fit_count": fit_total}

    def fn_check_case(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "cases" in d and "cases_csv" in d:
            return u.inv(tid, "bad_shape")
        rows = []
        if "cases_csv" in d:
            grid = u.parse_csv(d.get("cases_csv"), ("s", "ip", "upi", "mu", "cq", "uc", "cp"))
            if grid is None:
                return u.inv(tid, "bad_csv")
            for cells in grid:
                sv = u.str_id(cells[0], 32)
                vals = [u.csv_int(cells[1], 1, 100000), u.csv_int(cells[2], 1, 100000),
                        u.csv_int(cells[3], 1, 1000000000), u.csv_int(cells[4], 1, 1000000),
                        u.csv_int(cells[5], 0, 100000000), u.csv_int(cells[6], 0, 1000000000)]
                if sv is None or any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                rows.append((sv, vals[0], vals[1], vals[2], vals[3], vals[4], vals[5]))
        else:
            src = d.get("cases")
            if type(src) is not list or len(src) < 1 or len(src) > 100:
                return u.inv(tid, "bad_row")
            for entry in src:
                if type(entry) is not dict or set(entry.keys()) != {"s", "ip", "upi", "mu", "cq", "uc", "cp"}:
                    return u.inv(tid, "bad_row")
                sv = u.str_id(entry["s"], 32)
                vals = [u.int_in(entry["ip"], 1, 100000), u.int_in(entry["upi"], 1, 100000),
                        u.int_in(entry["mu"], 1, 1000000000), u.int_in(entry["cq"], 1, 1000000),
                        u.int_in(entry["uc"], 0, 100000000), u.int_in(entry["cp"], 0, 1000000000)]
                if sv is None or any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                rows.append((sv, vals[0], vals[1], vals[2], vals[3], vals[4], vals[5]))
        seen, items, bad_q, bad_p = set(), [], [], []
        total = 0
        for sv, ip, upi, mu, cq, uc, cp in rows:
            if sv in seen:
                return u.inv(tid, "bad_dup")
            seen.add(sv)
            qty_ok = (mu == ip * upi)
            cent_ok = (uc * cq == cp)
            if not qty_ok:
                bad_q.append(sv)
            if not cent_ok:
                bad_p.append(sv)
            total += cp
            items.append({"s": sv, "each_cents": u.div_he(cp, cq), "pack_ok": qty_ok, "price_ok": cent_ok})
        items.sort(key=lambda x: x["s"])
        return {"task_id": tid, "status": "valid", "ok": not bad_q and not bad_p, "items": items,
                "bad_qty": sorted(bad_q), "bad_price": sorted(bad_p), "total_case_price_cents": total}

    def fn_check_title(tid, d, u):
        import re
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        title = u.str_id(d.get("title"), 400)
        bullets = d.get("bullets")
        if title is None or type(bullets) is not list:
            return u.inv(tid, "bad_text")
        if len(bullets) > 20:
            return u.inv(tid, "bad_text")
        texts = [title]
        for b in bullets:
            sb = u.str_id(b, 1000)
            if sb is None:
                return u.inv(tid, "bad_text")
            texts.append(sb)
        blob = "\n".join(texts)
        tags = sorted(set(re.findall(r"<\s*/?\s*[A-Za-z][^>]*>", blob)))
        caps = sorted(set(w for w in re.findall(r"[A-Za-z]{2,}", blob) if w.isupper()))
        pat = r"(?i)(?<![a-z0-9])(?:best|cheapest|guaranteed?|#1|100%|cure|miracle|perfect|lowest|top rated|no\.1)(?![a-z0-9])"
        banned = sorted(set(m.lower() for m in re.findall(pat, blob)))
        tlen = len(title)
        title_ok = (tlen <= 80)
        bullets_ok = all(len(x) <= 200 for x in texts[1:])
        ok = (not tags) and (not caps) and (not banned) and title_ok and bullets_ok
        return {"task_id": tid, "status": "valid", "ok": ok, "html_tags": tags,
                "caps_words": caps, "banned_claims": banned, "title_len": tlen,
                "title_ok": title_ok, "bullets_ok": bullets_ok}

    CHECK_FNS = {
        "cx-carrier-scan-manifest-tie": fn_check_manifest,
        "cx-carrier-zone-invoice-audit": fn_check_invoice,
        "cx-carton-binpack-selector": fn_check_carton,
        "cx-case-pack-unit-math": fn_check_case,
        "cx-catalog-title-policy-lint": fn_check_title,
    }
    return CHECK_FNS


def _init_b2():
    def fn_render_oversell(tid, d, u):
        sku = u.str_id(d.get("sku"))
        if sku is None: return u.inv(tid, "bad_sku")
        oh = u.int_in(d.get("on_hand"), 0, 10**9); sb = u.int_in(d.get("safety_buffer"), 0, 10**9)
        if oh is None or sb is None: return u.inv(tid, "bad_int")
        al = d.get("allocations")
        if type(al) is not list or len(al) > 100: return u.inv(tid, "bad_alloc")
        tot = 0
        for a in al:
            if type(a) is not dict: return u.inv(tid, "bad_alloc")
            ch = u.str_id(a.get("channel"), 40); q = u.int_in(a.get("qty"), 0, 10**9)
            if ch is None or q is None: return u.inv(tid, "bad_alloc")
            tot += q
        atp = oh - sb - tot; ex = -atp if atp < 0 else 0
        return {"task_id": tid, "status": "valid", "sku": sku, "on_hand": oh, "safety_buffer": sb,
                "allocated_total": tot, "atp": atp, "oversell_exposure": ex, "verdict": "risk" if atp < 0 else "ok"}

    def fn_check_oversell(tid, d, u):
        sku = u.str_id(d.get("sku"))
        if sku is None: return u.inv(tid, "bad_sku")
        oh = u.int_in(d.get("on_hand"), 0, 10**9); sb = u.int_in(d.get("safety_buffer"), 0, 10**9)
        if oh is None or sb is None: return u.inv(tid, "bad_int")
        rows = d.get("allocations")
        if type(rows) is not list or len(rows) > 100: return u.inv(tid, "bad_alloc")
        total = 0
        for row in rows:
            if type(row) is not dict: return u.inv(tid, "bad_alloc")
            c = u.str_id(row.get("channel"), 40); q = u.int_in(row.get("qty"), 0, 10**9)
            if c is None or q is None: return u.inv(tid, "bad_alloc")
            total = total + q
        left = oh - sb - total
        return {"task_id": tid, "status": "valid", "sku": sku, "on_hand": oh, "safety_buffer": sb,
                "allocated_total": total, "atp": left, "oversell_exposure": max(0, sb + total - oh),
                "verdict": "ok" if left >= 0 else "risk"}

    def fn_render_early_pay(tid, d, u):
        inv = u.int_in(d.get("invoice_cents"), 1, 10**12); cost = u.int_in(d.get("cost_capital_bps"), 0, 100000)
        if inv is None or cost is None: return u.inv(tid, "bad_int")
        cut = u.div_he(inv * 2, 100)
        return {"task_id": tid, "status": "valid", "invoice_cents": inv, "discount_cents": cut,
                "net_due_cents": inv - cut, "apr_bps": u.div_he(2 * 365 * 10000, 98 * 20),
                "apr_fraction": "73/196", "recommendation": "take" if 2 * 365 * 10000 > cost * 98 * 20 else "skip"}

    def fn_check_early_pay(tid, d, u):
        amount = u.int_in(d.get("invoice_cents"), 1, 10**12); cap = u.int_in(d.get("cost_capital_bps"), 0, 100000)
        if amount is None or cap is None: return u.inv(tid, "bad_int")
        cut = u.div_he(amount * 2, 100)
        return {"task_id": tid, "status": "valid", "invoice_cents": amount, "discount_cents": cut,
                "net_due_cents": amount - cut, "apr_bps": u.div_he(7300000, 1960),
                "apr_fraction": "73/196", "recommendation": "take" if 7300000 > cap * 1960 else "skip"}

    def fn_render_ebay(tid, d, u):
        cat = u.str_id(d.get("category"), 40)
        if cat is None: return u.inv(tid, "bad_cat")
        specs = d.get("specs")
        if type(specs) is not list or not (1 <= len(specs) <= 50): return u.inv(tid, "bad_spec")
        rules = []; names = set()
        for sp in specs:
            if type(sp) is not dict: return u.inv(tid, "bad_spec")
            nm = u.str_id(sp.get("name"), 40); al = sp.get("allowed")
            if nm is None or nm in names or type(al) is not list or len(al) > 50: return u.inv(tid, "bad_spec")
            vs = set()
            for x in al:
                v = u.str_id(x, 40)
                if v is None: return u.inv(tid, "bad_spec")
                vs.add(v)
            names.add(nm); rules.append((nm, vs))
        listings = d.get("listings")
        if type(listings) is not list or not (1 <= len(listings) <= 100): return u.inv(tid, "bad_listing")
        clean = []
        for li in listings:
            if type(li) is not dict: return u.inv(tid, "bad_listing")
            sku = u.str_id(li.get("sku")); asp = li.get("aspects")
            if sku is None or type(asp) is not dict or len(asp) > 100: return u.inv(tid, "bad_listing")
            am = {}
            for k, v in asp.items():
                kk = u.str_id(k, 40); vv = u.str_id(v, 80)
                if kk is None or vv is None or kk in am: return u.inv(tid, "bad_listing")
                am[kk] = vv
            clean.append((sku, am))
        res = []
        for sku, am in clean:
            miss = []; bad = []
            for nm, vs in rules:
                if nm not in am: miss.append(nm)
                elif vs and am[nm] not in vs: bad.append(nm + "=" + am[nm])
            res.append({"sku": sku, "missing": sorted(miss), "invalid_values": sorted(bad), "ok": not miss and not bad})
        return {"task_id": tid, "status": "valid", "category": cat, "results": res, "all_ok": all(r["ok"] for r in res)}

    def fn_check_ebay(tid, d, u):
        cat = u.str_id(d.get("category"), 40)
        if cat is None: return u.inv(tid, "bad_cat")
        specs = d.get("specs")
        if type(specs) is not list or len(specs) < 1 or len(specs) > 50: return u.inv(tid, "bad_spec")
        rules = []; used = set()
        for row in specs:
            if type(row) is not dict: return u.inv(tid, "bad_spec")
            nm = u.str_id(row.get("name"), 40); allowed = row.get("allowed")
            if nm is None or nm in used or type(allowed) is not list or len(allowed) > 50: return u.inv(tid, "bad_spec")
            aset = set()
            for elem in allowed:
                e = u.str_id(elem, 40)
                if e is None: return u.inv(tid, "bad_spec")
                aset.add(e)
            used.add(nm); rules.append((nm, aset))
        listings = d.get("listings")
        if type(listings) is not list or len(listings) < 1 or len(listings) > 100: return u.inv(tid, "bad_listing")
        checked = []
        for row in listings:
            if type(row) is not dict: return u.inv(tid, "bad_listing")
            sku = u.str_id(row.get("sku")); aspects = row.get("aspects")
            if sku is None or type(aspects) is not dict or len(aspects) > 100: return u.inv(tid, "bad_listing")
            amap = {}
            for key, val in aspects.items():
                k = u.str_id(key, 40); v = u.str_id(val, 80)
                if k is None or v is None or k in amap: return u.inv(tid, "bad_listing")
                amap[k] = v
            checked.append((sku, amap))
        out = []
        for sku, amap in checked:
            miss = []; wrong = []
            for nm, aset in rules:
                if nm not in amap: miss.append(nm)
                elif len(aset) > 0 and amap[nm] not in aset: wrong.append(nm + "=" + amap[nm])
            miss.sort(); wrong.sort()
            out.append({"sku": sku, "missing": miss, "invalid_values": wrong, "ok": len(miss) == 0 and len(wrong) == 0})
        return {"task_id": tid, "status": "valid", "category": cat, "results": out, "all_ok": all(x["ok"] for x in out)}

    def fn_render_edi832(tid, d, u):
        s = d.get("edi")
        if type(s) is not str or not s or len(s) > 4096 or any(ord(c) < 32 or ord(c) == 127 for c in s) or not s.endswith("~"):
            return u.inv(tid, "bad_edi")
        raw = s.split("~")[:-1]
        if len(raw) < 2 or any(not x for x in raw): return u.inv(tid, "bad_edi")
        segs = [x.split("*") for x in raw]; st = segs[0]; last = segs[-1]
        if len(st) != 3 or st[0] != "ST" or st[1] != "832" or not st[2] or len(st[2]) > 20 or st[2] != st[2].strip():
            return u.inv(tid, "bad_edi")
        ctl = st[2]
        if len(last) != 3 or last[0] != "SE": return u.inv(tid, "bad_se")
        if not last[1] or len(last[1]) > 9 or any(c < "0" or c > "9" for c in last[1]): return u.inv(tid, "bad_se")
        se = int(last[1])
        if se != len(segs) or last[2] != ctl: return u.inv(tid, "bad_se")
        items = []; cur = None
        for p in segs[1:-1]:
            tag = p[0]
            if tag == "LIN":
                sku = u.str_id(p[3]) if len(p) >= 4 else None
                if len(p) < 4 or p[2] not in ("UP", "EN", "SK") or sku is None: return u.inv(tid, "bad_lin")
                cur = [sku, p[2], None, None]; items.append(cur)
            elif tag == "CTP":
                if cur is None or len(p) < 4 or not p[1] or not p[2] or "." not in p[3]: return u.inv(tid, "bad_ctp")
                a, b = p[3].split(".", 1)
                if not a or len(a) > 12 or len(b) != 2 or any(c < "0" or c > "9" for c in a + b): return u.inv(tid, "bad_ctp")
                cur[2] = int(a) * 100 + int(b)
            elif tag == "G39":
                if cur is None or len(p) < 2 or len(p) > 7: return u.inv(tid, "bad_g39")
                ds = []
                for f in p[1:]:
                    if not f or len(f) > 12: return u.inv(tid, "bad_g39")
                    if "." in f:
                        a, b = f.split(".", 1)
                        if not a or not b or len(b) > 3 or any(c < "0" or c > "9" for c in a + b): return u.inv(tid, "bad_g39")
                        v = int(a) * 1000 + int(b.ljust(3, "0"))
                    else:
                        if any(c < "0" or c > "9" for c in f): return u.inv(tid, "bad_g39")
                        v = int(f) * 1000
                    if v <= 0: return u.inv(tid, "bad_g39")
                    ds.append(v)
                cur[3] = ds
            else: return u.inv(tid, "bad_seg")
        if not items: return u.inv(tid, "bad_item")
        out = []
        for it in items:
            if it[2] is None or it[3] is None: return u.inv(tid, "bad_item")
            out.append({"sku": it[0], "qualifier": it[1], "unit_price_cents": it[2], "dims_milli": it[3]})
        return {"task_id": tid, "status": "valid", "items": out, "segment_count": len(segs), "se_count": se, "control": ctl}

    def fn_check_edi832(tid, d, u):
        raw = d.get("edi")
        if type(raw) is not str or len(raw) == 0 or len(raw) > 4096 or any(ord(x) < 32 or ord(x) == 127 for x in raw):
            return u.inv(tid, "bad_edi")
        if raw[-1:] != "~": return u.inv(tid, "bad_edi")
        chunks = raw.split("~")[:-1]
        if len(chunks) < 2 or any(len(c) == 0 for c in chunks): return u.inv(tid, "bad_edi")
        segs = [c.split("*") for c in chunks]; st = segs[0]; se = segs[-1]
        if len(st) != 3 or st[0] != "ST" or st[1] != "832": return u.inv(tid, "bad_edi")
        ctl = st[2]
        if len(ctl) == 0 or len(ctl) > 20 or ctl != ctl.strip(): return u.inv(tid, "bad_edi")
        if len(se) != 3 or se[0] != "SE": return u.inv(tid, "bad_se")
        numtxt = se[1]
        if len(numtxt) == 0 or len(numtxt) > 9 or any(x < "0" or x > "9" for x in numtxt): return u.inv(tid, "bad_se")
        declared = int(numtxt)
        if declared != len(segs) or se[2] != ctl: return u.inv(tid, "bad_se")
        lines = []; active = None
        for seg in segs[1:-1]:
            tag = seg[0]
            if tag == "LIN":
                if len(seg) < 4 or seg[2] not in ("UP", "EN", "SK"): return u.inv(tid, "bad_lin")
                sku = u.str_id(seg[3])
                if sku is None: return u.inv(tid, "bad_lin")
                active = {"sku": sku, "qualifier": seg[2], "price": None, "dims": None}; lines.append(active)
            elif tag == "CTP":
                if active is None or len(seg) < 4 or len(seg[1]) == 0 or len(seg[2]) == 0 or "." not in seg[3]: return u.inv(tid, "bad_ctp")
                whole, frac = seg[3].split(".", 1)
                if len(whole) == 0 or len(whole) > 12 or len(frac) != 2: return u.inv(tid, "bad_ctp")
                if any(x < "0" or x > "9" for x in whole + frac): return u.inv(tid, "bad_ctp")
                active["price"] = int(whole) * 100 + int(frac)
            elif tag == "G39":
                if active is None or len(seg) < 2 or len(seg) > 7: return u.inv(tid, "bad_g39")
                vals = []
                for fld in seg[1:]:
                    if len(fld) == 0 or len(fld) > 12: return u.inv(tid, "bad_g39")
                    if "." in fld:
                        whole, frac = fld.split(".", 1)
                        if len(whole) == 0 or len(frac) == 0 or len(frac) > 3: return u.inv(tid, "bad_g39")
                        if any(x < "0" or x > "9" for x in whole + frac): return u.inv(tid, "bad_g39")
                        scaled = int(whole) * 1000 + int(frac + "0" * (3 - len(frac)))
                    else:
                        if any(x < "0" or x > "9" for x in fld): return u.inv(tid, "bad_g39")
                        scaled = int(fld) * 1000
                    if scaled <= 0: return u.inv(tid, "bad_g39")
                    vals.append(scaled)
                active["dims"] = vals
            else: return u.inv(tid, "bad_seg")
        if len(lines) == 0: return u.inv(tid, "bad_item")
        output = []
        for row in lines:
            if row["price"] is None or row["dims"] is None: return u.inv(tid, "bad_item")
            output.append({"sku": row["sku"], "qualifier": row["qualifier"], "unit_price_cents": row["price"], "dims_milli": row["dims"]})
        return {"task_id": tid, "status": "valid", "items": output, "segment_count": len(segs), "se_count": declared, "control": ctl}

    def fn_render_edi846(tid, d, u):
        s = d.get("edi")
        if type(s) is not str or not s or len(s) > 4096 or any(ord(c) < 32 or ord(c) == 127 for c in s) or not s.endswith("~"):
            return u.inv(tid, "bad_edi")
        raw = s.split("~")[:-1]
        if len(raw) < 2 or any(not x for x in raw): return u.inv(tid, "bad_edi")
        segs = [x.split("*") for x in raw]; st = segs[0]; last = segs[-1]
        if len(st) != 3 or st[0] != "ST" or st[1] != "846" or not st[2] or len(st[2]) > 20 or st[2] != st[2].strip():
            return u.inv(tid, "bad_edi")
        ctl = st[2]
        if len(last) != 3 or last[0] != "SE": return u.inv(tid, "bad_se")
        if not last[1] or len(last[1]) > 9 or any(c < "0" or c > "9" for c in last[1]): return u.inv(tid, "bad_se")
        se = int(last[1])
        if se != len(segs) or last[2] != ctl: return u.inv(tid, "bad_se")
        items = []; cur = None
        for p in segs[1:-1]:
            tag = p[0]
            if tag == "LIN":
                sku = u.str_id(p[3]) if len(p) >= 4 else None
                if len(p) < 4 or p[2] not in ("UP", "EN", "SK") or sku is None: return u.inv(tid, "bad_lin")
                cur = [sku, None]; items.append(cur)
            elif tag == "QTY":
                if cur is None or len(p) < 3 or p[1] != "33": return u.inv(tid, "bad_qty")
                qtxt = p[2]
                if not qtxt or len(qtxt) > 9 or any(c < "0" or c > "9" for c in qtxt): return u.inv(tid, "bad_qty")
                cur[1] = int(qtxt)
            else: return u.inv(tid, "bad_seg")
        if not items: return u.inv(tid, "bad_item")
        for it in items:
            if it[1] is None: return u.inv(tid, "bad_item")
        prior_rows = d.get("prior")
        if type(prior_rows) is not list or len(prior_rows) > 1000: return u.inv(tid, "bad_prior")
        prior = {}
        for row in prior_rows:
            if type(row) is not dict: return u.inv(tid, "bad_prior")
            sku = u.str_id(row.get("sku")); qty = u.int_in(row.get("qty"), 0, 10**9)
            if sku is None or qty is None or sku in prior: return u.inv(tid, "bad_prior")
            prior[sku] = qty
        out = []; flagged = 0
        for it in items:
            sku, qty = it[0], it[1]; avail = 0 if qty <= 3 else qty; prev = prior.get(sku)
            flag = prev is not None and prev > 0 and qty < prev and (prev - qty) * 100 > 80 * prev
            if flag: flagged += 1
            out.append({"sku": sku, "raw_qty": qty, "avail": avail, "prior_qty": prev, "drop_flagged": flag})
        return {"task_id": tid, "status": "valid", "items": out, "flagged_count": flagged, "segment_count": len(segs), "se_count": se}

    def fn_check_edi846(tid, d, u):
        raw = d.get("edi")
        if type(raw) is not str or len(raw) == 0 or len(raw) > 4096 or any(ord(x) < 32 or ord(x) == 127 for x in raw):
            return u.inv(tid, "bad_edi")
        if raw[-1:] != "~": return u.inv(tid, "bad_edi")
        chunks = raw.split("~")[:-1]
        if len(chunks) < 2 or any(len(c) == 0 for c in chunks): return u.inv(tid, "bad_edi")
        segs = [c.split("*") for c in chunks]; st = segs[0]; se = segs[-1]
        if len(st) != 3 or st[0] != "ST" or st[1] != "846": return u.inv(tid, "bad_edi")
        ctl = st[2]
        if len(ctl) == 0 or len(ctl) > 20 or ctl != ctl.strip(): return u.inv(tid, "bad_edi")
        if len(se) != 3 or se[0] != "SE": return u.inv(tid, "bad_se")
        numtxt = se[1]
        if len(numtxt) == 0 or len(numtxt) > 9 or any(x < "0" or x > "9" for x in numtxt): return u.inv(tid, "bad_se")
        declared = int(numtxt)
        if declared != len(segs) or se[2] != ctl: return u.inv(tid, "bad_se")
        lines = []; active = None
        for seg in segs[1:-1]:
            tag = seg[0]
            if tag == "LIN":
                if len(seg) < 4 or seg[2] not in ("UP", "EN", "SK"): return u.inv(tid, "bad_lin")
                sku = u.str_id(seg[3])
                if sku is None: return u.inv(tid, "bad_lin")
                active = {"sku": sku, "qty": None}; lines.append(active)
            elif tag == "QTY":
                if active is None or len(seg) < 3 or seg[1] != "33": return u.inv(tid, "bad_qty")
                qtxt = seg[2]
                if len(qtxt) == 0 or len(qtxt) > 9 or any(x < "0" or x > "9" for x in qtxt): return u.inv(tid, "bad_qty")
                active["qty"] = int(qtxt)
            else: return u.inv(tid, "bad_seg")
        if len(lines) == 0: return u.inv(tid, "bad_item")
        for row in lines:
            if row["qty"] is None: return u.inv(tid, "bad_item")
        prior_rows = d.get("prior")
        if type(prior_rows) is not list or len(prior_rows) > 1000: return u.inv(tid, "bad_prior")
        prior = {}
        for row in prior_rows:
            if type(row) is not dict: return u.inv(tid, "bad_prior")
            sku = u.str_id(row.get("sku")); qty = u.int_in(row.get("qty"), 0, 10**9)
            if sku is None or qty is None or sku in prior: return u.inv(tid, "bad_prior")
            prior[sku] = qty
        output = []; flagged = 0
        for row in lines:
            sku = row["sku"]; q = row["qty"]; adjusted = 0 if q <= 3 else q; prev = prior.get(sku)
            drop = prev is not None and prev > 0 and q < prev and (prev - q) * 100 > 80 * prev
            if drop: flagged += 1
            output.append({"sku": sku, "raw_qty": q, "avail": adjusted, "prior_qty": prev, "drop_flagged": drop})
        return {"task_id": tid, "status": "valid", "items": output, "flagged_count": flagged, "segment_count": len(segs), "se_count": declared}

    CHECK_FNS = {t: fn for t, fn in (
        ("cx-channel-buffer-oversell-check", fn_check_oversell),
        ("cx-early-pay-2ten-net30-calc", fn_check_early_pay),
        ("cx-ebay-aspect-coverage-check", fn_check_ebay),
        ("cx-edi-832-catalog-lint", fn_check_edi832),
        ("cx-edi-846-inv-feed-check", fn_check_edi846),
    )}
    return CHECK_FNS


def _init_b3():
    def fn_check_sales_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "rows" not in d and "sales_csv" not in d:
            return u.need(tid, ["rows", "sales_csv"])
        records = []
        if "rows" in d:
            src = d.get("rows")
            if not isinstance(src, list):
                return u.inv(tid, "bad_input")
            for item in src:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                st = item.get("state")
                g = u.int_in(item.get("gross_cents"), 0, 10**15)
                t = u.int_in(item.get("taxable_cents"), 0, 10**15)
                o = u.int_in(item.get("orders"), 0, 10**12)
                records.append((st, g, t, o))
        else:
            src = d.get("sales_csv")
            if not isinstance(src, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src, ("state", "gross_cents", "taxable_cents", "orders"))
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                records.append((row[0], u.csv_int(row[1], 0, 10**15),
                                u.csv_int(row[2], 0, 10**15), u.csv_int(row[3], 0, 10**12)))
        merged = {}
        for st, g, t, o in records:
            if not isinstance(st, str) or len(st) != 2 or not st.isascii() or not st.isalpha() or not st.isupper():
                return u.inv(tid, "bad_input")
            if g is None or t is None or o is None or t > g:
                return u.inv(tid, "bad_input")
            if st in merged:
                merged[st][0] += g
                merged[st][1] += t
                merged[st][2] += o
            else:
                merged[st] = [g, t, o]
        alerts = []
        tg = 0
        to = 0
        for st in sorted(merged.keys()):
            g, t, o = merged[st]
            tg += g
            to += o
            if (g >= 10000000) or (o >= 200):
                alerts.append({"state": st, "gross_cents": g, "taxable_cents": t, "orders": o})
        return {"task_id": tid, "status": "valid", "alerts": alerts,
                "total_gross_cents": tg, "total_orders": to}

    def fn_check_size_curve(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if "total_units" not in d:
            miss.append("total_units")
        if "curve" not in d:
            miss.append("curve")
        if miss:
            return u.need(tid, miss)
        total = u.int_in(d.get("total_units"), 1, 10**12)
        curve = d.get("curve")
        sizes = ["XS", "S", "M", "L", "XL", "XXL"]
        if total is None or not isinstance(curve, dict) or len(curve) != 6:
            return u.inv(tid, "bad_input")
        weights = []
        for name in sizes:
            if name not in curve:
                return u.inv(tid, "bad_input")
            val = u.int_in(curve.get(name), 0, 10**6)
            if val is None:
                return u.inv(tid, "bad_input")
            weights.append(val)
        denom = sum(weights)
        if denom <= 0:
            return u.inv(tid, "bad_input")
        out = {}
        leftovers = []
        assigned = 0
        for idx, name in enumerate(sizes):
            prod = total * weights[idx]
            base = prod // denom
            out[name] = base
            assigned += base
            leftovers.append((prod - base * denom, idx, name))
        need = total - assigned
        leftovers.sort(key=lambda x: (-x[0], x[1]))
        for j in range(need):
            out[leftovers[j][2]] += 1
        alloc = {}
        for name in sizes:
            alloc[name] = out[name]
        return {"task_id": tid, "status": "valid", "allocation": alloc, "total_units": total}

    def fn_check_sku_cm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "rows" not in d and "pnl_csv" not in d:
            return u.need(tid, ["rows", "pnl_csv"])
        cols = ("sku", "units", "revenue_cents", "cogs_cents", "pick_pack_cents",
                "freight_cents", "return_cents", "ad_cents")
        rows = []
        if "rows" in d:
            raw_rows = d.get("rows")
            if not isinstance(raw_rows, list):
                return u.inv(tid, "bad_input")
            for r in raw_rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                sk = u.str_id(r.get("sku"), 40)
                un = u.int_in(r.get("units"), 1, 10**9)
                rc = u.int_in(r.get("revenue_cents"), 0, 10**15)
                cg = u.int_in(r.get("cogs_cents"), 0, 10**15)
                pk = u.int_in(r.get("pick_pack_cents"), 0, 10**15)
                fg = u.int_in(r.get("freight_cents"), 0, 10**15)
                rt = u.int_in(r.get("return_cents"), 0, 10**15)
                aa = u.int_in(r.get("ad_cents"), 0, 10**15)
                rows.append((sk, un, rc, cg, pk, fg, rt, aa))
        else:
            raw = d.get("pnl_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, cols)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 8:
                    return u.inv(tid, "bad_input")
                sk = u.str_id(row[0], 40)
                un = u.csv_int(row[1], 1, 10**9)
                rc = u.csv_int(row[2], 0, 10**15)
                cg = u.csv_int(row[3], 0, 10**15)
                pk = u.csv_int(row[4], 0, 10**15)
                fg = u.csv_int(row[5], 0, 10**15)
                rt = u.csv_int(row[6], 0, 10**15)
                aa = u.csv_int(row[7], 0, 10**15)
                rows.append((sk, un, rc, cg, pk, fg, rt, aa))
        seen = set()
        items = []
        sums = {c: 0 for c in cols[1:]}
        sums["cm_cents"] = 0
        for sk, un, rc, cg, pk, fg, rt, aa in rows:
            if sk is None or un is None or rc is None or cg is None or pk is None or fg is None or rt is None or aa is None:
                return u.inv(tid, "bad_input")
            if sk in seen:
                return u.inv(tid, "bad_input")
            seen.add(sk)
            cm = rc - cg - pk - fg - rt - aa
            bps = u.div_he(cm * 10000, rc) if rc > 0 else 0
            items.append({"sku": sk, "units": un, "revenue_cents": rc, "cogs_cents": cg,
                          "pick_pack_cents": pk, "freight_cents": fg, "return_cents": rt,
                          "ad_cents": aa, "cm_cents": cm, "cm_pct_bps": bps})
            sums["units"] += un
            sums["revenue_cents"] += rc
            sums["cogs_cents"] += cg
            sums["pick_pack_cents"] += pk
            sums["freight_cents"] += fg
            sums["return_cents"] += rt
            sums["ad_cents"] += aa
            sums["cm_cents"] += cm
        items.sort(key=lambda x: x["sku"])
        tb = u.div_he(sums["cm_cents"] * 10000, sums["revenue_cents"]) if sums["revenue_cents"] > 0 else 0
        totals = {"units": sums["units"], "revenue_cents": sums["revenue_cents"],
                  "cogs_cents": sums["cogs_cents"], "pick_pack_cents": sums["pick_pack_cents"],
                  "freight_cents": sums["freight_cents"], "return_cents": sums["return_cents"],
                  "ad_cents": sums["ad_cents"], "cm_cents": sums["cm_cents"], "cm_pct_bps": tb}
        return {"task_id": tid, "status": "valid", "skus": items, "totals": totals}

    def fn_check_deprecation(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "rows" not in d and "map_csv" not in d:
            return u.need(tid, ["rows", "map_csv"])
        edges = {}
        if "rows" in d:
            src = d.get("rows")
            if not isinstance(src, list):
                return u.inv(tid, "bad_input")
            for r in src:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                sk = u.str_id(r.get("sku"), 40)
                rv = r.get("replacement")
                if rv is None or rv == "":
                    rep = ""
                else:
                    rep = u.str_id(rv, 40)
                act = r.get("active")
                if sk is None or rep is None or not isinstance(act, bool) or sk in edges:
                    return u.inv(tid, "bad_input")
                edges[sk] = (rep, act)
        else:
            src = d.get("map_csv")
            if not isinstance(src, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src, ("sku", "replacement", "active"))
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_input")
                sk = u.str_id(row[0], 40)
                rep = "" if row[1] == "" else u.str_id(row[1], 40)
                act = u.csv_bool(row[2])
                if sk is None or rep is None or act is None or sk in edges:
                    return u.inv(tid, "bad_input")
                edges[sk] = (rep, act)
        resolved = {}
        cycles = set()
        dead = set()
        for start in edges.keys():
            seen = []
            index = {}
            cur = start
            outcome = ""
            terminal = ""
            while True:
                if cur in index:
                    k = index[cur]
                    while k < len(seen):
                        cycles.add(seen[k])
                        k += 1
                    outcome = "cycle"
                    break
                if cur not in edges:
                    outcome = "dead"
                    break
                index[cur] = len(seen)
                seen.append(cur)
                nxt, is_active = edges[cur]
                if nxt == "":
                    if is_active:
                        outcome = "ok"
                        terminal = cur
                    else:
                        outcome = "dead"
                    break
                cur = nxt
            if outcome == "ok":
                resolved[start] = terminal
            elif outcome == "dead":
                dead.add(start)
        ordered = {}
        for key in sorted(resolved.keys()):
            ordered[key] = resolved[key]
        return {"task_id": tid, "status": "valid", "cycle_free": len(cycles) == 0,
                "all_active": len(resolved) == len(edges), "resolved": ordered,
                "cycles": sorted(cycles), "dead_ends": sorted(dead)}

    def fn_check_grammar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("skus", "cats", "colors", "sizes")
        miss = [k for k in required if k not in d]
        if miss:
            return u.need(tid, miss)
        skus = d.get("skus")
        if not isinstance(skus, list):
            return u.inv(tid, "bad_input")
        allowed = {}
        for key in ("cats", "colors", "sizes"):
            raw = d.get(key)
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            codes = set()
            for tok in raw.split(","):
                code = tok.strip()
                if code == "":
                    continue
                if not code.isascii() or not code.isalnum() or not code.isupper() or len(code) > 12:
                    return u.inv(tid, "bad_input")
                codes.add(code)
            if not codes:
                return u.inv(tid, "bad_input")
            allowed[key] = codes
        items = []
        all_valid = True
        for raw_sku in skus:
            sku = u.str_id(raw_sku, 80)
            if sku is None:
                return u.inv(tid, "bad_input")
            parts = sku.split("-")
            starts = []
            cursor = 0
            for p in parts:
                starts.append(cursor)
                cursor += len(p) + 1
            issues = []
            limit = len(parts)
            if limit > 4:
                limit = 4
            idx = 0
            while idx < limit:
                seg = parts[idx]
                if idx == 0:
                    good = 1 <= len(seg) <= 12 and seg.isascii() and seg.isalnum() and seg.isupper()
                elif idx == 1:
                    good = seg in allowed["cats"]
                elif idx == 2:
                    good = seg in allowed["colors"]
                else:
                    good = seg in allowed["sizes"]
                if not good:
                    issues.append({"segment": idx, "offset": starts[idx]})
                idx += 1
            if len(parts) < 4:
                issues.append({"segment": len(parts), "offset": len(sku)})
            elif len(parts) > 4:
                issues.append({"segment": 4, "offset": starts[4]})
            if issues:
                all_valid = False
                items.append({"sku": sku, "valid": False, "issues": issues})
            else:
                items.append({"sku": sku, "valid": True, "issues": []})
        return {"task_id": tid, "status": "valid", "all_valid": all_valid, "items": items}

    CHECK_FNS = {
        "cx-sales-tax-nexus-threshold": fn_check_sales_tax,
        "cx-size-curve-po-allocation": fn_check_size_curve,
        "cx-sku-contribution-margin": fn_check_sku_cm,
        "cx-sku-deprecation-map-verify": fn_check_deprecation,
        "cx-sku-segment-grammar-lint": fn_check_grammar,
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
