#!/usr/bin/env python3
"""Deterministic renderer for cx-sub-box-cutoff-bill-calc."""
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
    max_bytes = max(65536, (max_rows + 1) * 512)
    if type(raw) is not str or not raw or len(raw) > max_bytes:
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
    if len(rows) < 1 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "cx-sub-box-cutoff-bill-calc": "cx-sub-box-cutoff-bill-calc",
  "cx-supplier-otif-scorecard": "cx-supplier-otif-scorecard",
  "cx-variant-matrix-gap-audit": "cx-variant-matrix-gap-audit",
  "cx-vendor-coop-ad-accrual-tie": "cx-vendor-coop-ad-accrual-tie",
  "cx-vendor-defective-claim-tie": "cx-vendor-defective-claim-tie",
  "fin-tres-callable-bond-ytc-ytw": "fin-tres-callable-bond-ytc-ytw",
  "fin-tres-ccc-dso-dio-dpo-tieout": "fin-tres-ccc-dso-dio-dpo-tieout",
  "fin-tres-commercial-paper-roll": "fin-tres-commercial-paper-roll",
  "fin-tres-covenant-dscr-fccr-lev": "fin-tres-covenant-dscr-fccr-lev",
  "fin-tres-crr-binomial-american": "fin-tres-crr-binomial-american",
  "med-x12-271-aaa-reject-parse": "med-x12-271-aaa-reject-parse",
  "med-x12-271-accumulator-net-calc": "med-x12-271-accumulator-net-calc",
  "med-x12-271-batch-roster-diff": "med-x12-271-batch-roster-diff",
  "med-x12-271-dual-coverage-overlap": "med-x12-271-dual-coverage-overlap",
  "med-x12-271-eb-benefit-extract": "med-x12-271-eb-benefit-extract",
  "order-webhook-normalize": "order-webhook-normalize",
  "product-attr-extract": "product-attr-extract",
  "promo-rule-matrix": "promo-rule-matrix",
  "review-aspect-tagger": "review-aspect-tagger",
  "rma-eligibility-route": "rma-eligibility-route"
}
REQ_FIELDS = {
  "cx-sub-box-cutoff-bill-calc": [
    "rows"
  ],
  "cx-supplier-otif-scorecard": [
    "rows"
  ],
  "cx-variant-matrix-gap-audit": [
    "parents",
    "sizes",
    "colors",
    "rows"
  ],
  "cx-vendor-coop-ad-accrual-tie": [
    "terms",
    "receipts",
    "claims"
  ],
  "cx-vendor-defective-claim-tie": [
    "po_costs",
    "rmas"
  ],
  "fin-tres-callable-bond-ytc-ytw": [
    "settle",
    "maturity",
    "coupon_bp",
    "price_bp",
    "calls"
  ],
  "fin-tres-ccc-dso-dio-dpo-tieout": [
    "revenue",
    "cogs",
    "ar_beg",
    "ar_end",
    "inv_beg",
    "inv_end",
    "ap_beg",
    "ap_end",
    "days",
    "basis"
  ],
  "fin-tres-commercial-paper-roll": [
    "par",
    "disc_bp",
    "deal_bp",
    "back_bp",
    "days",
    "roll"
  ],
  "fin-tres-covenant-dscr-fccr-lev": [
    "ebitda",
    "capex",
    "tax",
    "sen_debt",
    "tot_debt",
    "cash",
    "intr",
    "prin",
    "max_slev",
    "max_nlev",
    "min_dscr",
    "min_fccr"
  ],
  "fin-tres-crr-binomial-american": [
    "spot",
    "strike",
    "steps",
    "up_bp",
    "down_bp",
    "rate_bp",
    "kind"
  ],
  "med-x12-271-aaa-reject-parse": [
    "member_id",
    "aaa01",
    "aaa03",
    "aaa04"
  ],
  "med-x12-271-accumulator-net-calc": [
    "member_id",
    "ded_total_cents",
    "ded_rem_cents",
    "oop_rem_cents",
    "patient_resp_cents"
  ],
  "med-x12-271-batch-roster-diff": [
    "records"
  ],
  "med-x12-271-dual-coverage-overlap": [
    "member_id",
    "a_eff",
    "a_term",
    "b_eff",
    "b_term",
    "dos"
  ],
  "med-x12-271-eb-benefit-extract": [
    "member_id",
    "segments"
  ],
  "order-webhook-normalize": [
    "id",
    "source",
    "items"
  ],
  "product-attr-extract": [
    "sku",
    "copy"
  ],
  "promo-rule-matrix": [
    "campaign",
    "rule_type",
    "cart_items"
  ],
  "review-aspect-tagger": [
    "batch_id",
    "reviews"
  ],
  "rma-eligibility-route": [
    "rma_id",
    "order_date",
    "request_date",
    "category",
    "price_cents",
    "reason"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-sub-box-cutoff-bill-calc": [
    "rows",
    "rows_csv"
  ],
  "cx-supplier-otif-scorecard": [
    "rows",
    "rows_csv"
  ],
  "cx-variant-matrix-gap-audit": [
    "colors",
    "parents",
    "rows",
    "rows_csv",
    "sizes"
  ],
  "cx-vendor-coop-ad-accrual-tie": [
    "claims",
    "receipts",
    "terms"
  ],
  "cx-vendor-defective-claim-tie": [
    "po_costs",
    "rmas"
  ],
  "fin-tres-callable-bond-ytc-ytw": [
    "calls",
    "coupon_bp",
    "maturity",
    "price_bp",
    "settle"
  ],
  "fin-tres-ccc-dso-dio-dpo-tieout": [
    "ap_beg",
    "ap_end",
    "ar_beg",
    "ar_end",
    "basis",
    "cogs",
    "days",
    "inv_beg",
    "inv_end",
    "revenue"
  ],
  "fin-tres-commercial-paper-roll": [
    "back_bp",
    "days",
    "deal_bp",
    "disc_bp",
    "par",
    "roll"
  ],
  "fin-tres-covenant-dscr-fccr-lev": [
    "capex",
    "cash",
    "ebitda",
    "intr",
    "max_nlev",
    "max_slev",
    "min_dscr",
    "min_fccr",
    "prin",
    "sen_debt",
    "tax",
    "tot_debt"
  ],
  "fin-tres-crr-binomial-american": [
    "down_bp",
    "kind",
    "rate_bp",
    "spot",
    "steps",
    "strike",
    "up_bp"
  ],
  "med-x12-271-aaa-reject-parse": [
    "aaa01",
    "aaa03",
    "aaa04",
    "member_id"
  ],
  "med-x12-271-accumulator-net-calc": [
    "ded_rem_cents",
    "ded_total_cents",
    "member_id",
    "oop_rem_cents",
    "patient_resp_cents"
  ],
  "med-x12-271-batch-roster-diff": [
    "records",
    "records_csv"
  ],
  "med-x12-271-dual-coverage-overlap": [
    "a_eff",
    "a_term",
    "b_eff",
    "b_term",
    "dos",
    "member_id"
  ],
  "med-x12-271-eb-benefit-extract": [
    "member_id",
    "segments"
  ],
  "order-webhook-normalize": [
    "currency",
    "discount_cents",
    "id",
    "items",
    "shipping_cents",
    "source"
  ],
  "product-attr-extract": [
    "copy",
    "sku"
  ],
  "promo-rule-matrix": [
    "campaign",
    "cart_items",
    "discount_cents",
    "excluded_skus",
    "min_cart_cents",
    "percent",
    "rule_type"
  ],
  "review-aspect-tagger": [
    "batch_id",
    "reviews",
    "reviews_csv"
  ],
  "rma-eligibility-route": [
    "category",
    "order_date",
    "price_cents",
    "reason",
    "request_date",
    "rma_id"
  ]
}.items()}
CSV_MODES = {
  "cx-sub-box-cutoff-bill-calc": [
    "rows",
    "rows_csv"
  ],
  "cx-supplier-otif-scorecard": [
    "rows",
    "rows_csv"
  ],
  "cx-variant-matrix-gap-audit": [
    "rows",
    "rows_csv"
  ],
  "med-x12-271-batch-roster-diff": [
    "records",
    "records_csv"
  ],
  "review-aspect-tagger": [
    "reviews",
    "reviews_csv"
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
        return _check_envelope(tid, {})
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
    def _ts_ok_render(v, u):
        if type(v) is not str or len(v) != 16 or v[10] != "T" or v[13] != ":":
            return False
        if u.parse_date(v[0:10]) is None:
            return False
        hh = v[11:13]
        mm = v[14:16]
        if not (u.digits(hh) and u.digits(mm)):
            return False
        return 0 <= int(hh) <= 23 and 0 <= int(mm) <= 59

    def _ts_ok_check(v, u):
        if type(v) is not str or len(v) != 16 or v[10] != "T" or v[13] != ":":
            return False
        if u.parse_date(v[0:10]) is None:
            return False
        hh = v[11:13]
        mm = v[14:16]
        if not (u.digits(hh) and u.digits(mm)):
            return False
        return 0 <= int(hh) <= 23 and 0 <= int(mm) <= 59

    def fn_render_subbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if ("rows" not in d or d["rows"] is None) and ("rows_csv" not in d or d["rows_csv"] is None):
            return u.need(tid, ["rows"])
        header = ("sub", "act", "req_at", "cut_at", "base_cents", "addon_cents")
        csv_mode = not ("rows" in d and d["rows"] is not None)
        if csv_mode:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, header, max_rows=100)
            if parsed is None:
                return u.inv(tid, "invalid_input")
        else:
            parsed = d["rows"]
        if not isinstance(parsed, list) or len(parsed) > 100:
            return u.inv(tid, "invalid_input")
        items = []
        seen = set()
        billed = 0
        excluded = 0
        rejected = 0
        total = 0
        for row in parsed:
            if csv_mode:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "invalid_input")
                sub = u.str_id(row[0])
                act = u.str_id(row[1], 16)
                req_at = row[2]
                cut_at = row[3]
                base = u.csv_int(row[4], 0, 1000000000)
                addon = u.csv_int(row[5], 0, 1000000000)
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                sub = u.str_id(row.get("sub"))
                act = u.str_id(row.get("act"), 16)
                req_at = row.get("req_at")
                cut_at = row.get("cut_at")
                base = u.int_in(row.get("base_cents"), 0, 1000000000)
                addon = u.int_in(row.get("addon_cents"), 0, 1000000000)
            if sub is None or act not in ("bill", "skip", "pause", "swap"):
                return u.inv(tid, "invalid_input")
            if base is None or addon is None or sub in seen:
                return u.inv(tid, "invalid_input")
            if act == "swap":
                if addon < 1:
                    return u.inv(tid, "invalid_input")
            elif addon != 0:
                return u.inv(tid, "invalid_input")
            if type(req_at) is not str or type(cut_at) is not str:
                return u.inv(tid, "invalid_input")
            if not _ts_ok_render(req_at, u) or not _ts_ok_render(cut_at, u):
                return u.inv(tid, "invalid_input")
            seen.add(sub)
            before = req_at < cut_at
            if act == "bill":
                billable = True
                charged = base
            elif act in ("skip", "pause"):
                if before:
                    billable = False
                    charged = 0
                    excluded += 1
                else:
                    billable = True
                    charged = base
                    rejected += 1
            else:
                if before:
                    billable = True
                    charged = base + addon
                else:
                    billable = True
                    charged = base
                    rejected += 1
            if billable:
                billed += 1
            total += charged
            items.append({"subscriber": sub, "action": act, "billable": billable, "charged_cents": charged})
        items.sort(key=lambda x: x["subscriber"])
        return {
            "task_id": tid,
            "status": "valid",
            "items": items,
            "billed_count": billed,
            "excluded_count": excluded,
            "rejected_count": rejected,
            "total_billed_cents": total,
        }

    def fn_render_otif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if ("rows" not in d or d["rows"] is None) and ("rows_csv" not in d or d["rows_csv"] is None):
            return u.need(tid, ["rows"])
        header = ("vendor", "po_id", "promised_date", "received_date", "ordered_qty", "received_qty")
        csv_mode = not ("rows" in d and d["rows"] is not None)
        if csv_mode:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, header, max_rows=100)
            if parsed is None:
                return u.inv(tid, "invalid_input")
        else:
            parsed = d["rows"]
        if not isinstance(parsed, list) or len(parsed) > 100:
            return u.inv(tid, "invalid_input")
        seen_po = set()
        stats = {}
        total_po = 0
        total_otif = 0
        for row in parsed:
            if csv_mode:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "invalid_input")
                vendor = u.str_id(row[0])
                po_id = u.str_id(row[1])
                promised = u.parse_date(row[2])
                received = u.parse_date(row[3])
                ordered = u.csv_int(row[4], 1, 1000000000)
                got = u.csv_int(row[5], 0, 1000000000)
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                vendor = u.str_id(row.get("vendor"))
                po_id = u.str_id(row.get("po_id"))
                promised = u.parse_date(row.get("promised_date"))
                received = u.parse_date(row.get("received_date"))
                ordered = u.int_in(row.get("ordered_qty"), 1, 1000000000)
                got = u.int_in(row.get("received_qty"), 0, 1000000000)
            if vendor is None or po_id is None or promised is None or received is None:
                return u.inv(tid, "invalid_input")
            if ordered is None or got is None or po_id in seen_po:
                return u.inv(tid, "invalid_input")
            seen_po.add(po_id)
            rec = stats.get(vendor)
            if rec is None:
                rec = [0, 0, 0, 0]
                stats[vendor] = rec
            rec[0] += 1
            total_po += 1
            on_time = received <= promised
            in_full = got >= ordered
            if on_time:
                rec[1] += 1
            if in_full:
                rec[2] += 1
            if on_time and in_full:
                rec[3] += 1
                total_otif += 1
        vendors = []
        for v in sorted(stats):
            n, ot, inf, both = stats[v]
            vendors.append({
                "vendor": v,
                "po_count": n,
                "on_time_count": ot,
                "in_full_count": inf,
                "otif_count": both,
                "otif_bps": u.div_he(both * 10000, n),
            })
        total_bps = u.div_he(total_otif * 10000, total_po) if total_po > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "vendors": vendors,
            "total_po_count": total_po,
            "total_otif_count": total_otif,
            "total_otif_bps": total_bps,
        }

    def fn_render_variant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("parents", "sizes", "colors") if k not in d or d[k] is None]
        if ("rows" not in d or d["rows"] is None) and ("rows_csv" not in d or d["rows_csv"] is None):
            missing.append("rows")
        if missing:
            return u.need(tid, missing)
        parents_raw = d["parents"]
        sizes_raw = d["sizes"]
        colors_raw = d["colors"]
        if not isinstance(parents_raw, list) or not isinstance(sizes_raw, list) or not isinstance(colors_raw, list):
            return u.inv(tid, "invalid_input")
        if len(parents_raw) > 200 or len(sizes_raw) > 50 or len(colors_raw) > 50 or not sizes_raw or not colors_raw:
            return u.inv(tid, "invalid_input")
        parents = set()
        for x in parents_raw:
            p = u.str_id(x)
            if p is None or p in parents:
                return u.inv(tid, "invalid_input")
            parents.add(p)
        sizes = set()
        for x in sizes_raw:
            s = u.str_id(x)
            if s is None or s in sizes:
                return u.inv(tid, "invalid_input")
            sizes.add(s)
        colors = set()
        for x in colors_raw:
            c = u.str_id(x)
            if c is None or c in colors:
                return u.inv(tid, "invalid_input")
            colors.add(c)
        header = ("parent_sku", "child_sku", "size", "color")
        csv_mode = not ("rows" in d and d["rows"] is not None)
        if csv_mode:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, header, max_rows=2000)
            if parsed is None:
                return u.inv(tid, "invalid_input")
        else:
            parsed = d["rows"]
        if not isinstance(parsed, list) or len(parsed) > 2000:
            return u.inv(tid, "invalid_input")
        records = []
        seen_child = set()
        for row in parsed:
            if csv_mode:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "invalid_input")
                parent = u.str_id(row[0])
                child = u.str_id(row[1])
                size = u.str_id(row[2])
                color = u.str_id(row[3])
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                parent = u.str_id(row.get("parent_sku"))
                child = u.str_id(row.get("child_sku"))
                size = u.str_id(row.get("size"))
                color = u.str_id(row.get("color"))
            if parent is None or child is None or size is None or color is None:
                return u.inv(tid, "invalid_input")
            if child in seen_child or size not in sizes or color not in colors:
                return u.inv(tid, "invalid_input")
            seen_child.add(child)
            records.append((parent, child, size, color))
        present = {}
        combo_counts = {}
        orphans = []
        for parent, child, size, color in records:
            if parent not in parents:
                orphans.append({"child_sku": child, "parent_sku": parent})
                continue
            present.setdefault(parent, set()).add((size, color))
            counts = combo_counts.setdefault(parent, {})
            counts[(size, color)] = counts.get((size, color), 0) + 1
        orphans.sort(key=lambda x: (x["parent_sku"], x["child_sku"]))
        duplicates = []
        for parent in sorted(combo_counts):
            counts = combo_counts[parent]
            for key in sorted(counts):
                if counts[key] > 1:
                    duplicates.append({
                        "parent_sku": parent,
                        "size": key[0],
                        "color": key[1],
                        "count": counts[key],
                    })
        missing_cells = []
        for parent in sorted(parents):
            got = present.get(parent, set())
            for size in sorted(sizes):
                for color in sorted(colors):
                    if (size, color) not in got:
                        missing_cells.append({"parent_sku": parent, "size": size, "color": color})
        present_cell_count = sum(len(present[p]) for p in present)
        expected_cell_count = len(parents) * len(sizes) * len(colors)
        return {
            "task_id": tid,
            "status": "valid",
            "child_count": len(records),
            "expected_cell_count": expected_cell_count,
            "present_cell_count": present_cell_count,
            "missing_count": len(missing_cells),
            "missing_cells": missing_cells,
            "duplicate_count": len(duplicates),
            "duplicate_tuples": duplicates,
            "orphan_count": len(orphans),
            "orphan_children": orphans,
        }

    def fn_render_coop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("terms", "receipts", "claims") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        terms_raw, receipts_raw, claims_raw = d["terms"], d["receipts"], d["claims"]
        if not isinstance(terms_raw, list) or not isinstance(receipts_raw, list) or not isinstance(claims_raw, list):
            return u.inv(tid, "invalid_input")
        if len(terms_raw) > 200 or len(receipts_raw) > 2000 or len(claims_raw) > 2000:
            return u.inv(tid, "invalid_input")
        rates = {}
        for row in terms_raw:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            vendor = u.str_id(row.get("vendor"))
            bps = u.int_in(row.get("mdf_bps"), 0, 10000)
            if vendor is None or bps is None or vendor in rates:
                return u.inv(tid, "invalid_input")
            rates[vendor] = bps
        spend = {v: 0 for v in rates}
        seen_po = set()
        for row in receipts_raw:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            po_id = u.str_id(row.get("po_id"))
            vendor = u.str_id(row.get("vendor"))
            category = u.str_id(row.get("category"), 32)
            total_cents = u.int_in(row.get("total_cents"), 0, 1000000000000)
            if po_id is None or vendor is None or category not in ("eligible", "excluded") or total_cents is None:
                return u.inv(tid, "invalid_input")
            if po_id in seen_po or vendor not in rates:
                return u.inv(tid, "invalid_input")
            seen_po.add(po_id)
            if category == "eligible":
                spend[vendor] += total_cents
        valid_claims = {v: 0 for v in rates}
        seen_claim = set()
        rejected_claims = 0
        for row in claims_raw:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            claim_id = u.str_id(row.get("claim_id"))
            vendor = u.str_id(row.get("vendor"))
            claimed_cents = u.int_in(row.get("claimed_cents"), 0, 1000000000000)
            proof_ok = row.get("proof_ok")
            if claim_id is None or vendor is None or claimed_cents is None or type(proof_ok) is not bool:
                return u.inv(tid, "invalid_input")
            if claim_id in seen_claim or vendor not in rates:
                return u.inv(tid, "invalid_input")
            seen_claim.add(claim_id)
            if proof_ok:
                valid_claims[vendor] += claimed_cents
            else:
                rejected_claims += 1
        items = []
        total_accrued = 0
        total_applied = 0
        total_remaining = 0
        for vendor in sorted(rates):
            bps = rates[vendor]
            accrued = u.div_he(spend[vendor] * bps, 10000)
            valid_claim = valid_claims[vendor]
            applied = accrued if accrued < valid_claim else valid_claim
            remaining = accrued - applied
            excess = valid_claim - applied
            total_accrued += accrued
            total_applied += applied
            total_remaining += remaining
            items.append({
                "vendor": vendor,
                "mdf_bps": bps,
                "eligible_spend_cents": spend[vendor],
                "accrued_cents": accrued,
                "valid_claim_cents": valid_claim,
                "applied_claim_cents": applied,
                "remaining_balance_cents": remaining,
                "excess_claim_cents": excess,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "vendors": items,
            "rejected_claim_count": rejected_claims,
            "total_accrued_cents": total_accrued,
            "total_applied_cents": total_applied,
            "total_remaining_cents": total_remaining,
        }

    def fn_render_defect(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("po_costs", "rmas") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        costs_raw, rmas_raw = d["po_costs"], d["rmas"]
        if not isinstance(costs_raw, list) or not isinstance(rmas_raw, list):
            return u.inv(tid, "invalid_input")
        if len(costs_raw) > 1000 or len(rmas_raw) > 5000:
            return u.inv(tid, "invalid_input")
        costs = {}
        for row in costs_raw:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            sku = u.str_id(row.get("sku"))
            unit_cost = u.int_in(row.get("unit_cost_cents"), 0, 1000000000)
            freight = u.int_in(row.get("inbound_freight_per_unit_cents"), 0, 1000000000)
            if sku is None or unit_cost is None or freight is None or sku in costs:
                return u.inv(tid, "invalid_input")
            costs[sku] = (unit_cost, freight)
        units = {k: 0 for k in costs}
        seen_rma = set()
        verified_count = 0
        rejected_count = 0
        for row in rmas_raw:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            rma_id = u.str_id(row.get("rma_id"))
            sku = u.str_id(row.get("sku"))
            qty = u.int_in(row.get("qty"), 1, 1000000)
            verified = row.get("verified")
            if rma_id is None or sku is None or qty is None or type(verified) is not bool:
                return u.inv(tid, "invalid_input")
            if rma_id in seen_rma or sku not in costs:
                return u.inv(tid, "invalid_input")
            seen_rma.add(rma_id)
            if verified:
                units[sku] += qty
                verified_count += 1
            else:
                rejected_count += 1
        items = []
        total_units = 0
        total_claim = 0
        for sku in sorted(costs):
            qty = units[sku]
            if qty == 0:
                continue
            unit_cost, freight = costs[sku]
            per_unit = unit_cost + freight
            claim = qty * per_unit
            total_units += qty
            total_claim += claim
            items.append({
                "sku": sku,
                "verified_units": qty,
                "unit_cost_cents": unit_cost,
                "inbound_freight_per_unit_cents": freight,
                "credit_per_unit_cents": per_unit,
                "claim_cents": claim,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "items": items,
            "verified_rma_count": verified_count,
            "rejected_rma_count": rejected_count,
            "total_verified_units": total_units,
            "total_claim_cents": total_claim,
        }

    RENDER_FNS = {
        "cx-sub-box-cutoff-bill-calc": fn_render_subbox,
        "cx-supplier-otif-scorecard": fn_render_otif,
        "cx-variant-matrix-gap-audit": fn_render_variant,
        "cx-vendor-coop-ad-accrual-tie": fn_render_coop,
        "cx-vendor-defective-claim-tie": fn_render_defect,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_order(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("id", "source", "currency", "shipping_cents", "discount_cents", "items")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        missing = [f for f in ("id", "source", "items") if f not in d]
        if missing:
            return u.need(tid, missing)
        oid = u.str_id(d["id"])
        if oid is None:
            return u.inv(tid, "bad_id")
        source = d["source"]
        if not isinstance(source, str) or source not in ("shopify", "woo", "stripe"):
            return u.inv(tid, "bad_source")
        currency = d.get("currency", "USD")
        if not isinstance(currency, str) or currency not in ("USD", "EUR", "GBP", "CAD"):
            return u.inv(tid, "bad_currency")
        ship = u.int_in(d.get("shipping_cents", 0), 0, 10000000)
        if ship is None:
            return u.inv(tid, "bad_shipping")
        disc = u.int_in(d.get("discount_cents", 0), 0, 10000000)
        if disc is None:
            return u.inv(tid, "bad_discount")
        items = d["items"]
        if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
            return u.inv(tid, "bad_items")
        subtotal = 0
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_item")
            for ik in it:
                if not isinstance(ik, str) or ik not in ("sku", "qty", "price_cents"):
                    return u.inv(tid, "bad_item_field")
            if "sku" not in it or "qty" not in it or "price_cents" not in it:
                return u.inv(tid, "bad_item")
            sku = u.str_id(it["sku"])
            qty = u.int_in(it["qty"], 1, 999)
            price = u.int_in(it["price_cents"], 0, 10000000)
            if sku is None or qty is None or price is None:
                return u.inv(tid, "bad_item")
            subtotal += qty * price
        total = subtotal + ship - disc
        if total < 0:
            return u.inv(tid, "bad_total")
        return {"task_id": tid, "status": "valid", "order_id": oid, "source": source, "currency": currency,
                "line_count": len(items), "subtotal_cents": subtotal, "shipping_cents": ship,
                "discount_cents": disc, "total_cents": total}

    def fn_render_attr(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("sku", "copy")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        missing = [f for f in ("sku", "copy") if f not in d]
        if missing:
            return u.need(tid, missing)
        sku = u.str_id(d["sku"])
        if sku is None:
            return u.inv(tid, "bad_sku")
        copy = d["copy"]
        if not isinstance(copy, str) or len(copy) == 0 or len(copy) > 2000:
            return u.inv(tid, "bad_copy")
        low = copy.lower()
        toks = set(re.findall(r"[a-z0-9-]+", low))
        mats = [v for v in ("cotton", "wool", "leather", "steel", "aluminum", "plastic", "glass", "bamboo", "silk", "nylon", "polyester", "rubber", "ceramic", "wood") if v in toks]
        cols = [v for v in ("black", "white", "red", "blue", "green", "yellow", "gray", "grey", "brown", "pink", "purple", "orange", "silver", "gold", "beige", "navy") if v in toks]
        comp = [v for v in ("ios", "android", "windows", "macos", "linux", "usb-c", "bluetooth", "wifi") if v in toks]
        mv = re.search(r"(?<![a-z0-9])(\d{1,3})\s*v(?![a-z])", low)
        voltage = int(mv.group(1)) if mv else None
        md = re.search(r"(\d{1,4})\s*mm\s*x\s*(\d{1,4})\s*mm", low)
        width = int(md.group(1)) if md else None
        height = int(md.group(2)) if md else None
        return {"task_id": tid, "status": "valid", "sku": sku, "materials": mats, "colors": cols,
                "compatibility": comp, "voltage_v": voltage, "width_mm": width, "height_mm": height}

    def fn_render_promo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("campaign", "rule_type", "percent", "discount_cents", "min_cart_cents", "excluded_skus", "cart_items")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        missing = [f for f in ("campaign", "rule_type", "cart_items") if f not in d]
        if missing:
            return u.need(tid, missing)
        campaign = u.str_id(d["campaign"])
        if campaign is None:
            return u.inv(tid, "bad_campaign")
        rule_type = d["rule_type"]
        if not isinstance(rule_type, str) or rule_type not in ("bogo", "tiered_pct", "min_cart"):
            return u.inv(tid, "bad_rule_type")
        min_cart = u.int_in(d.get("min_cart_cents", 0), 0, 10000000)
        if min_cart is None:
            return u.inv(tid, "bad_min_cart")
        excluded = d.get("excluded_skus", [])
        if not isinstance(excluded, list) or len(excluded) > 50:
            return u.inv(tid, "bad_excluded")
        excluded_set = set()
        for ex in excluded:
            ex_id = u.str_id(ex)
            if ex_id is None:
                return u.inv(tid, "bad_excluded")
            excluded_set.add(ex_id)
        items = d["cart_items"]
        if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
            return u.inv(tid, "bad_items")
        subtotal = 0
        eligible_total = 0
        eligible_rows = []
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_item")
            for ik in it:
                if not isinstance(ik, str) or ik not in ("sku", "qty", "price_cents"):
                    return u.inv(tid, "bad_item_field")
            if "sku" not in it or "qty" not in it or "price_cents" not in it:
                return u.inv(tid, "bad_item")
            sku = u.str_id(it["sku"])
            qty = u.int_in(it["qty"], 1, 999)
            price = u.int_in(it["price_cents"], 0, 10000000)
            if sku is None or qty is None or price is None:
                return u.inv(tid, "bad_item")
            line = qty * price
            subtotal += line
            if sku not in excluded_set:
                eligible_total += line
                eligible_rows.append((qty, price))
        pct = None
        if "percent" in d:
            pct = u.int_in(d["percent"], 0, 100)
            if pct is None:
                return u.inv(tid, "bad_percent")
        fixed = None
        if "discount_cents" in d:
            fixed = u.int_in(d["discount_cents"], 0, 10000000)
            if fixed is None:
                return u.inv(tid, "bad_discount")
        if rule_type == "bogo":
            discount = 0
            for qty, price in eligible_rows:
                discount += (qty // 2) * price
        elif rule_type == "tiered_pct":
            if pct is None:
                return u.inv(tid, "bad_percent")
            discount = u.div_he(eligible_total * pct, 100) if eligible_total >= min_cart else 0
        else:
            if fixed is None:
                return u.inv(tid, "bad_discount")
            discount = (fixed if fixed < eligible_total else eligible_total) if eligible_total >= min_cart else 0
        if discount > subtotal:
            return u.inv(tid, "bad_discount")
        return {"task_id": tid, "status": "valid", "campaign": campaign, "rule_type": rule_type,
                "cart_count": len(items), "subtotal_cents": subtotal, "eligible_subtotal_cents": eligible_total,
                "discount_cents": discount, "total_cents": subtotal - discount,
                "excluded_count": len(excluded_set), "verified": True}

    def fn_render_review(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("batch_id", "reviews", "reviews_csv")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        if "batch_id" not in d:
            missing.append("batch_id")
        has_json = "reviews" in d
        has_csv = "reviews_csv" in d
        if not has_json and not has_csv:
            missing.append("reviews")
        if missing:
            return u.need(tid, missing)
        if has_json and has_csv:
            return u.inv(tid, "bad_shape")
        batch_id = u.str_id(d["batch_id"])
        if batch_id is None:
            return u.inv(tid, "bad_batch_id")
        rows = []
        if has_json:
            reviews = d["reviews"]
            if not isinstance(reviews, list) or len(reviews) == 0 or len(reviews) > 50:
                return u.inv(tid, "bad_reviews")
            for r in reviews:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_review")
                for rk in r:
                    if not isinstance(rk, str) or rk not in ("id", "text", "rating", "verified"):
                        return u.inv(tid, "bad_review_field")
                if "id" not in r or "text" not in r or "rating" not in r or "verified" not in r:
                    return u.inv(tid, "bad_review")
                rid = u.str_id(r["id"])
                text = r["text"]
                if rid is None:
                    return u.inv(tid, "bad_review_id")
                if not isinstance(text, str) or len(text) == 0 or len(text) > 1000:
                    return u.inv(tid, "bad_text")
                rating = u.int_in(r["rating"], 1, 5)
                if rating is None:
                    return u.inv(tid, "bad_rating")
                verified = r["verified"]
                if not isinstance(verified, bool):
                    return u.inv(tid, "bad_verified")
                rows.append((rid, text, rating, verified))
        else:
            raw = d["reviews_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("id", "text", "rating", "verified"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            if not isinstance(table, list) or len(table) == 0 or len(table) > 50:
                return u.inv(tid, "bad_reviews")
            for row in table:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                rid = u.str_id(row[0])
                if rid is None:
                    return u.inv(tid, "bad_review_id")
                text = row[1]
                if not isinstance(text, str) or len(text) == 0 or len(text) > 1000:
                    return u.inv(tid, "bad_text")
                rating = u.csv_int(row[2], 1, 5)
                if rating is None:
                    return u.inv(tid, "bad_rating")
                verified = u.csv_bool(row[3])
                if verified is None:
                    return u.inv(tid, "bad_verified")
                rows.append((rid, text, rating, verified))
        seen = set()
        out = []
        pos = 0
        neg = 0
        neu = 0
        for rid, text, rating, verified in rows:
            if rid in seen:
                return u.inv(tid, "dup_id")
            seen.add(rid)
            low = text.lower()
            aspects = []
            if any(k in low for k in ("size", "sizing", "fit", "small", "large", "tight", "loose")):
                aspects.append("sizing")
            if any(k in low for k in ("ship", "shipping", "delivery", "delivered", "arrived", "package", "late")):
                aspects.append("shipping")
            if any(k in low for k in ("battery", "charge", "charger", "power")):
                aspects.append("battery")
            if any(k in low for k in ("durable", "durability", "broke", "broken", "crack", "defect", "lasted", "quality")):
                aspects.append("durability")
            if rating >= 4:
                polarity = "positive"
                pos += 1
            elif rating <= 2:
                polarity = "negative"
                neg += 1
            else:
                polarity = "neutral"
                neu += 1
            out.append({"review_id": rid, "aspects": aspects, "polarity": polarity, "verified": verified})
        return {"task_id": tid, "status": "valid", "batch_id": batch_id, "review_count": len(out),
                "positive_count": pos, "negative_count": neg, "neutral_count": neu, "reviews": out}

    def fn_render_rma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("rma_id", "order_date", "request_date", "category", "price_cents", "reason")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        missing = [f for f in ("rma_id", "order_date", "request_date", "category", "price_cents", "reason") if f not in d]
        if missing:
            return u.need(tid, missing)
        rma_id = u.str_id(d["rma_id"])
        if rma_id is None:
            return u.inv(tid, "bad_rma_id")
        category = d["category"]
        if not isinstance(category, str) or category not in ("apparel", "footwear", "electronics", "beauty", "furniture", "final_sale"):
            return u.inv(tid, "bad_category")
        reason = d["reason"]
        if not isinstance(reason, str) or reason not in ("size_fit", "damaged", "defective", "changed_mind", "wrong_item", "late_delivery"):
            return u.inv(tid, "bad_reason")
        price = u.int_in(d["price_cents"], 0, 100000000)
        if price is None:
            return u.inv(tid, "bad_price")
        od = u.parse_date(d["order_date"])
        rd = u.parse_date(d["request_date"])
        if od is None or rd is None:
            return u.inv(tid, "bad_date")
        days = (rd - od).days
        if days < 0:
            return u.inv(tid, "bad_date_order")
        windows = {"apparel": 30, "footwear": 30, "electronics": 15, "beauty": 14, "furniture": 30, "final_sale": 0}
        window = windows[category]
        eligible = category != "final_sale" and days <= window
        if not eligible:
            fee = 0
            refund = 0
            route = "deny"
        else:
            rate = 0
            if reason not in ("damaged", "defective", "wrong_item"):
                if category == "electronics":
                    rate = 10
                elif category == "furniture":
                    rate = 15
            fee = u.div_he(price * rate, 100)
            refund = price - fee
            if reason in ("damaged", "defective", "wrong_item"):
                route = "auto_approve"
            elif fee > 0:
                route = "manual_review"
            else:
                route = "auto_approve"
        return {"task_id": tid, "status": "valid", "rma_id": rma_id, "order_date": d["order_date"],
                "request_date": d["request_date"], "days_since_order": days, "window_days": window,
                "category": category, "reason": reason, "eligible": eligible,
                "restocking_fee_cents": fee, "refund_cents": refund, "route": route}

    RENDER_FNS = {
        "order-webhook-normalize": fn_render_order,
        "product-attr-extract": fn_render_attr,
        "promo-rule-matrix": fn_render_promo,
        "review-aspect-tagger": fn_render_review,
        "rma-eligibility-route": fn_render_rma,
    }
    return RENDER_FNS


def _init_b2():
    def fn_bond_ytw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = ("settle", "maturity", "coupon_bp", "price_bp", "calls")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        sd, md = u.parse_date(d["settle"]), u.parse_date(d["maturity"])
        if sd is None or md is None:
            return u.inv(tid, "bad_date")
        if md <= sd:
            return u.inv(tid, "bad_order")
        cb, pb = u.int_in(d["coupon_bp"], 0, 5000), u.int_in(d["price_bp"], 100, 200000)
        if cb is None or pb is None:
            return u.inv(tid, "bad_int")
        calls = d["calls"]
        if type(calls) is not list or len(calls) > 20:
            return u.inv(tid, "bad_list")
        ytc, cds = [], []
        for c in calls:
            if type(c) is not list or len(c) != 2:
                return u.inv(tid, "bad_pair")
            cd = u.parse_date(c[0])
            if cd is None:
                return u.inv(tid, "bad_date")
            cp = u.int_in(c[1], 100, 200000)
            if cp is None:
                return u.inv(tid, "bad_int")
            if cd <= sd or cd >= md:
                return u.inv(tid, "bad_order")
            y = cb + u.div_he((cp - pb) * 365 * 10000, pb * (cd - sd).days)
            ytc.append(y)
            cds.append((cd, y))
        ytm = cb + u.div_he((10000 - pb) * 365 * 10000, pb * (md - sd).days)
        best_y, best_d = ytm, md
        for cd, y in cds:
            if y < best_y or (y == best_y and cd < best_d):
                best_y, best_d = y, cd
        return {"task_id": tid, "status": "valid", "ytm_bp": ytm, "ytc_bp": ytc, "worst_bp": best_y, "workout_date": best_d.isoformat()}

    def fn_ccc_days(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = ("revenue", "cogs", "ar_beg", "ar_end", "inv_beg", "inv_end", "ap_beg", "ap_end", "days", "basis")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        rev, cog = u.int_in(d["revenue"], 1, 10**12), u.int_in(d["cogs"], 1, 10**12)
        if rev is None or cog is None:
            return u.inv(tid, "bad_int")
        vals = {}
        for k in ("ar_beg", "ar_end", "inv_beg", "inv_end", "ap_beg", "ap_end"):
            vals[k] = u.int_in(d[k], 0, 10**12)
            if vals[k] is None:
                return u.inv(tid, "bad_int")
        dy = u.int_in(d["days"], 1, 366)
        if dy is None:
            return u.inv(tid, "bad_int")
        bs = d["basis"]
        if type(bs) is not str or bs not in ("avg", "ending"):
            return u.inv(tid, "bad_enum")
        if bs == "avg":
            ar = u.div_he(vals["ar_beg"] + vals["ar_end"], 2)
            iv = u.div_he(vals["inv_beg"] + vals["inv_end"], 2)
            ap = u.div_he(vals["ap_beg"] + vals["ap_end"], 2)
        else:
            ar, iv, ap = vals["ar_end"], vals["inv_end"], vals["ap_end"]
        dso = u.div_he(ar * dy * 100, rev)
        dio = u.div_he(iv * dy * 100, cog)
        dpo = u.div_he(ap * dy * 100, cog)
        return {"task_id": tid, "status": "valid", "dso_bp": dso, "dio_bp": dio, "dpo_bp": dpo, "ccc_bp": dso + dio - dpo}

    def fn_cp_roll(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = ("par", "disc_bp", "deal_bp", "back_bp", "days", "roll")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        par = u.int_in(d["par"], 1, 10**12)
        disc, deal, back = u.int_in(d["disc_bp"], 0, 5000), u.int_in(d["deal_bp"], 0, 5000), u.int_in(d["back_bp"], 0, 5000)
        dy = u.int_in(d["days"], 1, 360)
        if par is None or disc is None or deal is None or back is None or dy is None:
            return u.inv(tid, "bad_int")
        roll = d["roll"]
        if type(roll) is not list or len(roll) > 50:
            return u.inv(tid, "bad_list")
        rows = []
        for r in roll:
            if type(r) is not list or len(r) != 2:
                return u.inv(tid, "bad_pair")
            rd, rp = u.int_in(r[0], 1, 360), u.int_in(r[1], 1, 10**12)
            if rd is None or rp is None:
                return u.inv(tid, "bad_int")
            rows.append((rd, rp))
        da = u.div_he(par * disc * dy, 360 * 10000)
        df = u.div_he(par * deal * dy, 360 * 10000)
        bf = u.div_he(par * back * dy, 360 * 10000)
        net = par - da - df - bf
        if net <= 0:
            return u.inv(tid, "bad_range")
        cost = u.div_he((par - net) * 360 * 10000, net * dy)
        byday = {}
        for rd, rp in rows:
            byday[rd] = byday.get(rd, 0) + rp
        byday[dy] = byday.get(dy, 0) + par
        total, peak_day, peak_par = 0, 0, -1
        for k in sorted(byday):
            v = byday[k]
            total += v
            if v > peak_par:
                peak_par, peak_day = v, k
        share = u.div_he(peak_par * 10000, total)
        return {"task_id": tid, "status": "valid", "disc_amt": da, "deal_fee": df, "back_fee": bf, "net_proceeds": net, "cost_bp": cost, "peak_day": peak_day, "peak_share_bp": share}

    def fn_covenant_ratio(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = ("ebitda", "capex", "tax", "sen_debt", "tot_debt", "cash", "intr", "prin", "max_slev", "max_nlev", "min_dscr", "min_fccr")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        eb = u.int_in(d["ebitda"], 1, 10**12)
        if eb is None:
            return u.inv(tid, "bad_int")
        vals = {}
        for k in ("capex", "tax", "sen_debt", "tot_debt", "cash", "intr", "prin"):
            vals[k] = u.int_in(d[k], 0, 10**12)
            if vals[k] is None:
                return u.inv(tid, "bad_int")
        lims = {}
        for k in ("max_slev", "max_nlev", "min_dscr", "min_fccr"):
            lims[k] = u.int_in(d[k], 0, 10**7)
            if lims[k] is None:
                return u.inv(tid, "bad_int")
        den = vals["intr"] + vals["prin"]
        if den <= 0:
            return u.inv(tid, "zero_den")
        slev = u.div_he(vals["sen_debt"] * 10000, eb)
        nlev = u.div_he((vals["tot_debt"] - vals["cash"]) * 10000, eb)
        dscr = u.div_he(eb * 10000, den)
        fccr = u.div_he((eb - vals["capex"] - vals["tax"]) * 10000, den)
        hs, hn = lims["max_slev"] - slev, lims["max_nlev"] - nlev
        hd, hf = dscr - lims["min_dscr"], fccr - lims["min_fccr"]
        return {"task_id": tid, "status": "valid", "senior_lev_bp": slev, "net_lev_bp": nlev, "dscr_bp": dscr, "fccr_bp": fccr, "senior_head_bp": hs, "net_head_bp": hn, "dscr_head_bp": hd, "fccr_head_bp": hf, "pass": hs >= 0 and hn >= 0 and hd >= 0 and hf >= 0}

    def fn_crr_option(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = ("spot", "strike", "steps", "up_bp", "down_bp", "rate_bp", "kind")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "bad_shape")
        spot, strike = u.int_in(d["spot"], 1, 10**9), u.int_in(d["strike"], 0, 10**9)
        steps = u.int_in(d["steps"], 1, 10)
        up, down = u.int_in(d["up_bp"], 2, 30000), u.int_in(d["down_bp"], 1, 29999)
        rate = u.int_in(d["rate_bp"], -5000, 20000)
        if spot is None or strike is None or steps is None or up is None or down is None or rate is None:
            return u.inv(tid, "bad_int")
        kind = d["kind"]
        if type(kind) is not str or kind not in ("call", "put"):
            return u.inv(tid, "bad_enum")
        if up <= down:
            return u.inv(tid, "bad_factor")
        den = up - down
        pn = 10000 + rate - down
        if pn < 0 or pn > den or 10000 + rate <= 0:
            return u.inv(tid, "bad_factor")
        vals = []
        for j in range(steps + 1):
            px = u.div_he(spot * (up ** j) * (down ** (steps - j)), 10000 ** steps)
            iv = px - strike if kind == "call" else strike - px
            vals.append(iv if iv > 0 else 0)
        early = False
        for i in range(steps - 1, -1, -1):
            nxt = []
            for j in range(i + 1):
                cont = u.div_he((pn * vals[j + 1] + (den - pn) * vals[j]) * 10000, den * (10000 + rate))
                px = u.div_he(spot * (up ** j) * (down ** (i - j)), 10000 ** i)
                iv = px - strike if kind == "call" else strike - px
                if iv < 0:
                    iv = 0
                if iv > cont:
                    nxt.append(iv)
                    early = True
                else:
                    nxt.append(cont)
            vals = nxt
        iv0 = spot - strike if kind == "call" else strike - spot
        if iv0 < 0:
            iv0 = 0
        return {"task_id": tid, "status": "valid", "price": vals[0], "intrinsic0": iv0, "early_exercise": early, "steps": steps}

    RENDER_FNS = {
        "fin-tres-callable-bond-ytc-ytw": fn_bond_ytw,
        "fin-tres-ccc-dso-dio-dpo-tieout": fn_ccc_days,
        "fin-tres-commercial-paper-roll": fn_cp_roll,
        "fin-tres-covenant-dscr-fccr-lev": fn_covenant_ratio,
        "fin-tres-crr-binomial-american": fn_crr_option,
    }





    return RENDER_FNS


def _init_b3():
    def fn_render_aaa(tid, d, u):
        allowed = {"member_id", "aaa01", "aaa03", "aaa04"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = [f for f in ("member_id", "aaa01", "aaa03", "aaa04") if f not in d]
        if missing:
            return u.need(tid, missing)
        member = u.str_id(d["member_id"])
        if member is None:
            return u.inv(tid, "bad_member_id")
        flag = d["aaa01"]
        if not isinstance(flag, str) or flag not in {"Y", "N"}:
            return u.inv(tid, "bad_aaa01")
        codes = d["aaa03"]
        if not isinstance(codes, list) or not codes:
            return u.inv(tid, "bad_aaa03")
        if any(not isinstance(c, str) for c in codes):
            return u.inv(tid, "bad_aaa03")
        cset = set(codes)
        if not cset.issubset({"42", "72", "73", "75", "76", "77", "78", "79", "80"}):
            return u.inv(tid, "bad_aaa03")
        action = d["aaa04"]
        if not isinstance(action, str) or action not in {"C", "N", "R", "P", "S"}:
            return u.inv(tid, "bad_aaa04")
        return {"task_id": tid, "status": "valid", "member_id": member, "valid_flag": flag,
                "reject_codes": sorted(cset), "follow_up_action": action,
                "queue": "none" if flag == "Y" else "reject_review"}

    def fn_render_accum(tid, d, u):
        allowed = {"member_id", "ded_total_cents", "ded_rem_cents", "oop_rem_cents", "patient_resp_cents"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("member_id", "ded_total_cents", "ded_rem_cents", "oop_rem_cents", "patient_resp_cents")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        member = u.str_id(d["member_id"])
        if member is None:
            return u.inv(tid, "bad_member_id")
        vals = []
        for f in req[1:]:
            v = u.int_in(d[f], 0, 1000000000000)
            if v is None:
                return u.inv(tid, "bad_int")
            vals.append(v)
        total, rem, oop, resp = vals
        if rem > total:
            return u.inv(tid, "remaining_exceeds_total")
        capped = resp if resp <= oop else oop
        return {"task_id": tid, "status": "valid", "member_id": member, "ytd_met_cents": total - rem,
                "oop_cap_cents": oop, "capped_patient_resp_cents": capped, "was_capped": resp > oop}

    def fn_render_roster(tid, d, u):
        allowed = {"records", "records_csv"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        if "records_csv" not in d and "records" not in d:
            return u.need(tid, ["records"])
        raw_rows = []
        if "records_csv" in d:
            raw = d["records_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            header = ("mrn", "mem", "pa", "ca", "pp", "cp", "pd", "cd")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(parsed, list) or len(parsed) == 0 or len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 8:
                    return u.inv(tid, "bad_csv")
                if any(not isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_csv")
                raw_rows.append(list(row))
        else:
            recs = d["records"]
            if not isinstance(recs, list) or len(recs) == 0 or len(recs) > 50:
                return u.inv(tid, "bad_records")
            for rec in recs:
                if not isinstance(rec, dict) or set(rec.keys()) != {"mrn", "mem", "pa", "ca", "pp", "cp", "pd", "cd"}:
                    return u.inv(tid, "bad_records")
                if any(not isinstance(k, str) for k in rec.keys()):
                    return u.inv(tid, "bad_records")
                pa = rec["pa"]
                ca = rec["ca"]
                if isinstance(pa, bool):
                    pa_s = "true" if pa else "false"
                elif isinstance(pa, str):
                    pa_s = pa
                else:
                    return u.inv(tid, "bad_records")
                if isinstance(ca, bool):
                    ca_s = "true" if ca else "false"
                elif isinstance(ca, str):
                    ca_s = ca
                else:
                    return u.inv(tid, "bad_records")
                pd = rec["pd"]
                cd = rec["cd"]
                pd_s = str(pd) if isinstance(pd, int) and not isinstance(pd, bool) else pd
                cd_s = str(cd) if isinstance(cd, int) and not isinstance(cd, bool) else cd
                if not isinstance(pd_s, str) or not isinstance(cd_s, str):
                    return u.inv(tid, "bad_records")
                vals = [rec["mrn"], rec["mem"], pa_s, ca_s, rec["pp"], rec["cp"], pd_s, cd_s]
                if any(not isinstance(v, str) for v in vals):
                    return u.inv(tid, "bad_records")
                raw_rows.append(vals)
        seen_mrn = set()
        seen_mem = set()
        out = []
        for r in raw_rows:
            mrn = u.str_id(r[0])
            mem = u.str_id(r[1])
            pp = u.str_id(r[4])
            cp = u.str_id(r[5])
            pa = u.csv_bool(r[2])
            ca = u.csv_bool(r[3])
            pd = u.csv_int(r[6], 0, 1000000000000)
            cd = u.csv_int(r[7], 0, 1000000000000)
            if None in (mrn, mem, pp, cp, pd, cd) or pa is None or ca is None:
                return u.inv(tid, "bad_row")
            if mrn in seen_mrn or mem in seen_mem:
                return u.inv(tid, "duplicate_mrn")
            seen_mrn.add(mrn)
            seen_mem.add(mem)
            out.append({"mrn": mrn, "member_id": mem, "newly_termed": pa and not ca,
                        "plan_changed": pp != cp, "deductible_reset": cd < pd})
        out.sort(key=lambda x: (x["mrn"], x["member_id"]))
        return {"task_id": tid, "status": "valid", "rows": out, "row_count": len(out)}

    def fn_render_dual(tid, d, u):
        allowed = {"member_id", "a_eff", "a_term", "b_eff", "b_term", "dos"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("member_id", "a_eff", "a_term", "b_eff", "b_term", "dos")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        member = u.str_id(d["member_id"])
        if member is None:
            return u.inv(tid, "bad_member_id")
        dates = {}
        for f in ("a_eff", "a_term", "b_eff", "b_term", "dos"):
            raw = d[f]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_date")
            if f.endswith("_term") and raw == "":
                dates[f] = None
                continue
            parsed = u.parse_date(raw)
            if parsed is None:
                return u.inv(tid, "bad_date")
            dates[f] = parsed
        if dates["a_term"] is not None and dates["a_term"] < dates["a_eff"]:
            return u.inv(tid, "bad_interval")
        if dates["b_term"] is not None and dates["b_term"] < dates["b_eff"]:
            return u.inv(tid, "bad_interval")
        a_on = dates["a_eff"] <= dates["dos"] and (dates["a_term"] is None or dates["dos"] <= dates["a_term"])
        b_on = dates["b_eff"] <= dates["dos"] and (dates["b_term"] is None or dates["dos"] <= dates["b_term"])
        overlap = True
        if dates["a_term"] is not None and dates["a_term"] < dates["b_eff"]:
            overlap = False
        if dates["b_term"] is not None and dates["b_term"] < dates["a_eff"]:
            overlap = False
        switch = ((dates["a_term"] is not None and dates["a_term"] < dates["b_eff"]) or
                  (dates["b_term"] is not None and dates["b_term"] < dates["a_eff"]))
        return {"task_id": tid, "status": "valid", "member_id": member, "a_on_dos": a_on,
                "b_on_dos": b_on, "gap_on_dos": not (a_on or b_on),
                "cob_overlap_on_dos": a_on and b_on, "intervals_overlap": overlap, "plan_switch": switch}

    def fn_render_eb(tid, d, u):
        allowed = {"member_id", "segments"}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = [f for f in ("member_id", "segments") if f not in d]
        if missing:
            return u.need(tid, missing)
        member = u.str_id(d["member_id"])
        if member is None:
            return u.inv(tid, "bad_member_id")
        segs = d["segments"]
        if not isinstance(segs, list) or len(segs) == 0 or len(segs) > 50:
            return u.inv(tid, "bad_segments")
        keys = {"eb01", "eb03", "eb06", "eb07", "eb08", "eb12"}
        rows = []
        for seg in segs:
            if not isinstance(seg, dict) or set(seg.keys()) != keys:
                return u.inv(tid, "bad_segment")
            if any(not isinstance(k, str) for k in seg.keys()):
                return u.inv(tid, "bad_segment")
            if any(not isinstance(seg[k], str) for k in keys):
                return u.inv(tid, "bad_segment")
            eb01 = seg["eb01"]
            eb03 = seg["eb03"]
            eb06 = seg["eb06"]
            eb12 = seg["eb12"]
            if eb01 not in {"1", "6"}:
                return u.inv(tid, "bad_eb01")
            if eb03 not in {"30", "33", "35", "88", "98"}:
                return u.inv(tid, "bad_stc")
            if eb06 not in {"22", "23", "24", "25", "26", "27", "28", "29"}:
                return u.inv(tid, "bad_eb06")
            if eb12 not in {"Y", "N", "W"}:
                return u.inv(tid, "bad_eb12")
            money = seg["eb07"]
            cents = None
            if money != "":
                if money.count(".") > 1:
                    return u.inv(tid, "bad_money")
                parts = money.split(".")
                whole = parts[0]
                frac = parts[1] if len(parts) == 2 else ""
                if len(parts) == 2 and not (1 <= len(frac) <= 2):
                    return u.inv(tid, "bad_money")
                if not whole or len(whole) > 12 or not all("0" <= ch <= "9" for ch in whole):
                    return u.inv(tid, "bad_money")
                if any(not ("0" <= ch <= "9") for ch in frac):
                    return u.inv(tid, "bad_money")
                cents = int(whole) * 100 + (int((frac + "00")[:2]) if frac else 0)
            pct_raw = seg["eb08"]
            pct = None
            if pct_raw != "":
                if pct_raw.count(".") > 1:
                    return u.inv(tid, "bad_percent")
                pparts = pct_raw.split(".")
                pwhole = pparts[0]
                pfrac = pparts[1] if len(pparts) == 2 else ""
                if len(pparts) == 2 and not (1 <= len(pfrac) <= 2):
                    return u.inv(tid, "bad_percent")
                if not pwhole or len(pwhole) > 3 or not all("0" <= ch <= "9" for ch in pwhole):
                    return u.inv(tid, "bad_percent")
                if any(not ("0" <= ch <= "9") for ch in pfrac):
                    return u.inv(tid, "bad_percent")
                pct = int(pwhole) * 100 + (int((pfrac + "00")[:2]) if pfrac else 0)
                if pct > 10000:
                    return u.inv(tid, "bad_percent")
            rows.append({"eb01": eb01, "active": eb01 == "1", "stc": eb03, "time_qualifier": eb06,
                         "amount_cents": cents, "percent_bp": pct, "network": eb12})
        rows.sort(key=lambda r: (r["stc"], r["time_qualifier"], r["network"], r["eb01"],
                                 -1 if r["amount_cents"] is None else r["amount_cents"],
                                 -1 if r["percent_bp"] is None else r["percent_bp"]))
        return {"task_id": tid, "status": "valid", "member_id": member, "benefits": rows, "segment_count": len(rows)}

    RENDER_FNS = {
        "med-x12-271-aaa-reject-parse": fn_render_aaa,
        "med-x12-271-accumulator-net-calc": fn_render_accum,
        "med-x12-271-batch-roster-diff": fn_render_roster,
        "med-x12-271-dual-coverage-overlap": fn_render_dual,
        "med-x12-271-eb-benefit-extract": fn_render_eb,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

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
