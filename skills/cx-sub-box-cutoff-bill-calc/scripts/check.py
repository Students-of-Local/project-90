#!/usr/bin/env python3
"""Clean-room independent verifier for cx-sub-box-cutoff-bill-calc."""
from __future__ import annotations
import re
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

    def fn_check_subbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if d.get("rows") is None and d.get("rows_csv") is None:
            return u.need(tid, ["rows"])
        header = ("sub", "act", "req_at", "cut_at", "base_cents", "addon_cents")
        use_csv = d.get("rows") is None
        if use_csv:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, header, max_rows=100)
            if rows is None:
                return u.inv(tid, "invalid_input")
        else:
            rows = d.get("rows")
        if not isinstance(rows, list) or len(rows) > 100:
            return u.inv(tid, "invalid_input")
        out_items = []
        seen_subs = set()
        billed_count = 0
        excluded_count = 0
        rejected_count = 0
        total_cents = 0
        for row in rows:
            if use_csv:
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
            if base is None or addon is None or sub in seen_subs:
                return u.inv(tid, "invalid_input")
            if act == "swap":
                if addon < 1:
                    return u.inv(tid, "invalid_input")
            elif addon != 0:
                return u.inv(tid, "invalid_input")
            if type(req_at) is not str or type(cut_at) is not str:
                return u.inv(tid, "invalid_input")
            if not _ts_ok_check(req_at, u) or not _ts_ok_check(cut_at, u):
                return u.inv(tid, "invalid_input")
            seen_subs.add(sub)
            before_cutoff = req_at < cut_at
            if act == "bill":
                billable = True
                charged = base
            elif act in ("skip", "pause"):
                if before_cutoff:
                    billable = False
                    charged = 0
                    excluded_count += 1
                else:
                    billable = True
                    charged = base
                    rejected_count += 1
            else:
                if before_cutoff:
                    billable = True
                    charged = base + addon
                else:
                    billable = True
                    charged = base
                    rejected_count += 1
            if billable:
                billed_count += 1
            total_cents += charged
            out_items.append({"subscriber": sub, "action": act, "billable": billable, "charged_cents": charged})
        out_items.sort(key=lambda x: x["subscriber"])
        return {
            "task_id": tid,
            "status": "valid",
            "items": out_items,
            "billed_count": billed_count,
            "excluded_count": excluded_count,
            "rejected_count": rejected_count,
            "total_billed_cents": total_cents,
        }

    def fn_check_otif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if d.get("rows") is None and d.get("rows_csv") is None:
            return u.need(tid, ["rows"])
        header = ("vendor", "po_id", "promised_date", "received_date", "ordered_qty", "received_qty")
        use_csv = d.get("rows") is None
        if use_csv:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, header, max_rows=100)
            if rows is None:
                return u.inv(tid, "invalid_input")
        else:
            rows = d.get("rows")
        if not isinstance(rows, list) or len(rows) > 100:
            return u.inv(tid, "invalid_input")
        seen_po = set()
        per_vendor = {}
        total_po_count = 0
        total_otif_count = 0
        for row in rows:
            if use_csv:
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
            bucket = per_vendor.get(vendor)
            if bucket is None:
                bucket = [0, 0, 0, 0]
                per_vendor[vendor] = bucket
            bucket[0] += 1
            total_po_count += 1
            on_time_flag = received <= promised
            in_full_flag = got >= ordered
            if on_time_flag:
                bucket[1] += 1
            if in_full_flag:
                bucket[2] += 1
            if on_time_flag and in_full_flag:
                bucket[3] += 1
                total_otif_count += 1
        vendor_rows = []
        for vendor in sorted(per_vendor):
            po_n, on_time_n, in_full_n, otif_n = per_vendor[vendor]
            vendor_rows.append({
                "vendor": vendor,
                "po_count": po_n,
                "on_time_count": on_time_n,
                "in_full_count": in_full_n,
                "otif_count": otif_n,
                "otif_bps": u.div_he(otif_n * 10000, po_n),
            })
        total_bps = u.div_he(total_otif_count * 10000, total_po_count) if total_po_count > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "vendors": vendor_rows,
            "total_po_count": total_po_count,
            "total_otif_count": total_otif_count,
            "total_otif_bps": total_bps,
        }

    def fn_check_variant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("parents", "sizes", "colors") if k not in d or d[k] is None]
        if ("rows" not in d or d["rows"] is None) and ("rows_csv" not in d or d["rows_csv"] is None):
            miss.append("rows")
        if miss:
            return u.need(tid, miss)
        parents_val = d.get("parents")
        sizes_val = d.get("sizes")
        colors_val = d.get("colors")
        if not isinstance(parents_val, list) or not isinstance(sizes_val, list) or not isinstance(colors_val, list):
            return u.inv(tid, "invalid_input")
        if len(parents_val) > 200 or len(sizes_val) > 50 or len(colors_val) > 50:
            return u.inv(tid, "invalid_input")
        if len(sizes_val) == 0 or len(colors_val) == 0:
            return u.inv(tid, "invalid_input")
        parent_set = set()
        for raw in parents_val:
            pid = u.str_id(raw)
            if pid is None or pid in parent_set:
                return u.inv(tid, "invalid_input")
            parent_set.add(pid)
        size_set = set()
        for raw in sizes_val:
            sid = u.str_id(raw)
            if sid is None or sid in size_set:
                return u.inv(tid, "invalid_input")
            size_set.add(sid)
        color_set = set()
        for raw in colors_val:
            cid = u.str_id(raw)
            if cid is None or cid in color_set:
                return u.inv(tid, "invalid_input")
            color_set.add(cid)
        header = ("parent_sku", "child_sku", "size", "color")
        use_csv = d.get("rows") is None
        if use_csv:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, header, max_rows=2000)
            if rows is None:
                return u.inv(tid, "invalid_input")
        else:
            rows = d.get("rows")
        if not isinstance(rows, list) or len(rows) > 2000:
            return u.inv(tid, "invalid_input")
        records = []
        child_seen = set()
        for row in rows:
            if use_csv:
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
            if child in child_seen or size not in size_set or color not in color_set:
                return u.inv(tid, "invalid_input")
            child_seen.add(child)
            records.append((parent, child, size, color))
        cells = {}
        counts_by_parent = {}
        orphan_rows = []
        for parent, child, size, color in records:
            if parent not in parent_set:
                orphan_rows.append({"child_sku": child, "parent_sku": parent})
                continue
            cells.setdefault(parent, set()).add((size, color))
            bucket = counts_by_parent.setdefault(parent, {})
            bucket[(size, color)] = bucket.get((size, color), 0) + 1
        orphan_rows.sort(key=lambda x: (x["parent_sku"], x["child_sku"]))
        dup_rows = []
        for parent in sorted(counts_by_parent):
            bucket = counts_by_parent[parent]
            for combo in sorted(bucket):
                if bucket[combo] > 1:
                    dup_rows.append({
                        "parent_sku": parent,
                        "size": combo[0],
                        "color": combo[1],
                        "count": bucket[combo],
                    })
        missing_rows = []
        for parent in sorted(parent_set):
            present_cells = cells.get(parent, set())
            for size in sorted(size_set):
                for color in sorted(color_set):
                    if (size, color) not in present_cells:
                        missing_rows.append({"parent_sku": parent, "size": size, "color": color})
        present_total = sum(len(cells[p]) for p in cells)
        expected_total = len(parent_set) * len(size_set) * len(color_set)
        return {
            "task_id": tid,
            "status": "valid",
            "child_count": len(records),
            "expected_cell_count": expected_total,
            "present_cell_count": present_total,
            "missing_count": len(missing_rows),
            "missing_cells": missing_rows,
            "duplicate_count": len(dup_rows),
            "duplicate_tuples": dup_rows,
            "orphan_count": len(orphan_rows),
            "orphan_children": orphan_rows,
        }

    def fn_check_coop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("terms", "receipts", "claims") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        terms_val = d.get("terms")
        receipts_val = d.get("receipts")
        claims_val = d.get("claims")
        if not isinstance(terms_val, list) or not isinstance(receipts_val, list) or not isinstance(claims_val, list):
            return u.inv(tid, "invalid_input")
        if len(terms_val) > 200 or len(receipts_val) > 2000 or len(claims_val) > 2000:
            return u.inv(tid, "invalid_input")
        rate_map = {}
        for item in terms_val:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            vendor = u.str_id(item.get("vendor"))
            bps = u.int_in(item.get("mdf_bps"), 0, 10000)
            if vendor is None or bps is None or vendor in rate_map:
                return u.inv(tid, "invalid_input")
            rate_map[vendor] = bps
        eligible_spend = {v: 0 for v in rate_map}
        seen_receipts = set()
        for item in receipts_val:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            po_id = u.str_id(item.get("po_id"))
            vendor = u.str_id(item.get("vendor"))
            category = u.str_id(item.get("category"), 32)
            total_cents = u.int_in(item.get("total_cents"), 0, 1000000000000)
            if po_id is None or vendor is None or category not in ("eligible", "excluded") or total_cents is None:
                return u.inv(tid, "invalid_input")
            if po_id in seen_receipts or vendor not in rate_map:
                return u.inv(tid, "invalid_input")
            seen_receipts.add(po_id)
            if category == "eligible":
                eligible_spend[vendor] += total_cents
        claim_sum = {v: 0 for v in rate_map}
        seen_claims = set()
        rejected_count = 0
        for item in claims_val:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            claim_id = u.str_id(item.get("claim_id"))
            vendor = u.str_id(item.get("vendor"))
            claimed_cents = u.int_in(item.get("claimed_cents"), 0, 1000000000000)
            proof_ok = item.get("proof_ok")
            if claim_id is None or vendor is None or claimed_cents is None or type(proof_ok) is not bool:
                return u.inv(tid, "invalid_input")
            if claim_id in seen_claims or vendor not in rate_map:
                return u.inv(tid, "invalid_input")
            seen_claims.add(claim_id)
            if proof_ok:
                claim_sum[vendor] += claimed_cents
            else:
                rejected_count += 1
        vendor_rows = []
        accrued_total = 0
        applied_total = 0
        remaining_total = 0
        for vendor in sorted(rate_map):
            bps = rate_map[vendor]
            accrued = u.div_he(eligible_spend[vendor] * bps, 10000)
            valid_claim = claim_sum[vendor]
            applied = applied = accrued if accrued < valid_claim else valid_claim
            remaining = accrued - applied
            excess = valid_claim - applied
            accrued_total += accrued
            applied_total += applied
            remaining_total += remaining
            vendor_rows.append({
                "vendor": vendor,
                "mdf_bps": bps,
                "eligible_spend_cents": eligible_spend[vendor],
                "accrued_cents": accrued,
                "valid_claim_cents": valid_claim,
                "applied_claim_cents": applied,
                "remaining_balance_cents": remaining,
                "excess_claim_cents": excess,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "vendors": vendor_rows,
            "rejected_claim_count": rejected_count,
            "total_accrued_cents": accrued_total,
            "total_applied_cents": applied_total,
            "total_remaining_cents": remaining_total,
        }

    def fn_check_defect(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("po_costs", "rmas") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        costs_val = d.get("po_costs")
        rmas_val = d.get("rmas")
        if not isinstance(costs_val, list) or not isinstance(rmas_val, list):
            return u.inv(tid, "invalid_input")
        if len(costs_val) > 1000 or len(rmas_val) > 5000:
            return u.inv(tid, "invalid_input")
        cost_map = {}
        for item in costs_val:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            sku = u.str_id(item.get("sku"))
            unit_cost = u.int_in(item.get("unit_cost_cents"), 0, 1000000000)
            freight = u.int_in(item.get("inbound_freight_per_unit_cents"), 0, 1000000000)
            if sku is None or unit_cost is None or freight is None or sku in cost_map:
                return u.inv(tid, "invalid_input")
            cost_map[sku] = (unit_cost, freight)
        units_by_sku = {k: 0 for k in cost_map}
        seen_rma = set()
        verified_rma_count = 0
        rejected_rma_count = 0
        for item in rmas_val:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            rma_id = u.str_id(item.get("rma_id"))
            sku = u.str_id(item.get("sku"))
            qty = u.int_in(item.get("qty"), 1, 1000000)
            verified = item.get("verified")
            if rma_id is None or sku is None or qty is None or type(verified) is not bool:
                return u.inv(tid, "invalid_input")
            if rma_id in seen_rma or sku not in cost_map:
                return u.inv(tid, "invalid_input")
            seen_rma.add(rma_id)
            if verified:
                units_by_sku[sku] += qty
                verified_rma_count += 1
            else:
                rejected_rma_count += 1
        out_items = []
        total_verified_units = 0
        total_claim_cents = 0
        for sku in sorted(cost_map):
            qty = units_by_sku[sku]
            if qty == 0:
                continue
            unit_cost, freight = cost_map[sku]
            credit_per_unit = unit_cost + freight
            claim_cents = qty * credit_per_unit
            total_verified_units += qty
            total_claim_cents += claim_cents
            out_items.append({
                "sku": sku,
                "verified_units": qty,
                "unit_cost_cents": unit_cost,
                "inbound_freight_per_unit_cents": freight,
                "credit_per_unit_cents": credit_per_unit,
                "claim_cents": claim_cents,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "items": out_items,
            "verified_rma_count": verified_rma_count,
            "rejected_rma_count": rejected_rma_count,
            "total_verified_units": total_verified_units,
            "total_claim_cents": total_claim_cents,
        }

    CHECK_FNS = {
        "cx-sub-box-cutoff-bill-calc": fn_check_subbox,
        "cx-supplier-otif-scorecard": fn_check_otif,
        "cx-variant-matrix-gap-audit": fn_check_variant,
        "cx-vendor-coop-ad-accrual-tie": fn_check_coop,
        "cx-vendor-defective-claim-tie": fn_check_defect,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_order(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"id", "source", "currency", "shipping_cents", "discount_cents", "items"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        need = []
        if "id" not in d:
            need.append("id")
        if "source" not in d:
            need.append("source")
        if "items" not in d:
            need.append("items")
        if need:
            return u.need(tid, need)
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
        total_lines = 0
        for row in items:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_item")
            keys = list(row.keys())
            for key in keys:
                if not isinstance(key, str) or key not in ("sku", "qty", "price_cents"):
                    return u.inv(tid, "bad_item_field")
            if "sku" not in row or "qty" not in row or "price_cents" not in row:
                return u.inv(tid, "bad_item")
            sku = u.str_id(row["sku"])
            qty = u.int_in(row["qty"], 1, 999)
            price = u.int_in(row["price_cents"], 0, 10000000)
            if sku is None or qty is None or price is None:
                return u.inv(tid, "bad_item")
            total_lines += qty * price
        grand = total_lines + ship - disc
        if grand < 0:
            return u.inv(tid, "bad_total")
        return {"task_id": tid, "status": "valid", "order_id": oid, "source": source, "currency": currency,
                "line_count": len(items), "subtotal_cents": total_lines, "shipping_cents": ship,
                "discount_cents": disc, "total_cents": grand}

    def fn_check_attr(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"sku", "copy"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        miss = []
        if "sku" not in d:
            miss.append("sku")
        if "copy" not in d:
            miss.append("copy")
        if miss:
            return u.need(tid, miss)
        sku = u.str_id(d["sku"])
        if sku is None:
            return u.inv(tid, "bad_sku")
        copy = d["copy"]
        if not isinstance(copy, str) or len(copy) == 0 or len(copy) > 2000:
            return u.inv(tid, "bad_copy")
        low = copy.lower()
        words = set(re.findall(r"[a-z0-9-]+", low))
        mats = []
        for v in ("cotton", "wool", "leather", "steel", "aluminum", "plastic", "glass", "bamboo", "silk", "nylon", "polyester", "rubber", "ceramic", "wood"):
            if v in words:
                mats.append(v)
        cols = []
        for v in ("black", "white", "red", "blue", "green", "yellow", "gray", "grey", "brown", "pink", "purple", "orange", "silver", "gold", "beige", "navy"):
            if v in words:
                cols.append(v)
        comp = []
        for v in ("ios", "android", "windows", "macos", "linux", "usb-c", "bluetooth", "wifi"):
            if v in words:
                comp.append(v)
        mv = re.search(r"(?<![a-z0-9])(\d{1,3})\s*v(?![a-z])", low)
        md = re.search(r"(\d{1,4})\s*mm\s*x\s*(\d{1,4})\s*mm", low)
        voltage = int(mv.group(1)) if mv else None
        width = int(md.group(1)) if md else None
        height = int(md.group(2)) if md else None
        return {"task_id": tid, "status": "valid", "sku": sku, "materials": mats, "colors": cols,
                "compatibility": comp, "voltage_v": voltage, "width_mm": width, "height_mm": height}

    def fn_check_promo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"campaign", "rule_type", "percent", "discount_cents", "min_cart_cents", "excluded_skus", "cart_items"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        miss = []
        if "campaign" not in d:
            miss.append("campaign")
        if "rule_type" not in d:
            miss.append("rule_type")
        if "cart_items" not in d:
            miss.append("cart_items")
        if miss:
            return u.need(tid, miss)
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
        ex_set = set()
        for ex in excluded:
            val = u.str_id(ex)
            if val is None:
                return u.inv(tid, "bad_excluded")
            ex_set.add(val)
        items = d["cart_items"]
        if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
            return u.inv(tid, "bad_items")
        sub = 0
        elig = 0
        eligible_rows = []
        for row in items:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_item")
            for key in row:
                if not isinstance(key, str) or key not in ("sku", "qty", "price_cents"):
                    return u.inv(tid, "bad_item_field")
            if "sku" not in row or "qty" not in row or "price_cents" not in row:
                return u.inv(tid, "bad_item")
            sku = u.str_id(row["sku"])
            qty = u.int_in(row["qty"], 1, 999)
            price = u.int_in(row["price_cents"], 0, 10000000)
            if sku is None or qty is None or price is None:
                return u.inv(tid, "bad_item")
            amount = qty * price
            sub += amount
            if sku not in ex_set:
                elig += amount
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
            discount = u.div_he(elig * pct, 100) if elig >= min_cart else 0
        else:
            if fixed is None:
                return u.inv(tid, "bad_discount")
            discount = (fixed if fixed < elig else elig) if elig >= min_cart else 0
        if discount > sub:
            return u.inv(tid, "bad_discount")
        return {"task_id": tid, "status": "valid", "campaign": campaign, "rule_type": rule_type,
                "cart_count": len(items), "subtotal_cents": sub, "eligible_subtotal_cents": elig,
                "discount_cents": discount, "total_cents": sub - discount,
                "excluded_count": len(ex_set), "verified": True}

    def fn_check_review(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"batch_id", "reviews", "reviews_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        need = []
        if "batch_id" not in d:
            need.append("batch_id")
        has_json = "reviews" in d
        has_csv = "reviews_csv" in d
        if not has_json and not has_csv:
            need.append("reviews")
        if need:
            return u.need(tid, need)
        if has_json and has_csv:
            return u.inv(tid, "bad_shape")
        batch_id = u.str_id(d["batch_id"])
        if batch_id is None:
            return u.inv(tid, "bad_batch_id")
        parsed = []
        if has_csv:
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
                parsed.append((rid, text, rating, verified))
        else:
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
                parsed.append((rid, text, rating, verified))
        ids = set()
        out = []
        tally = {"positive": 0, "negative": 0, "neutral": 0}
        for rid, text, rating, verified in parsed:
            if rid in ids:
                return u.inv(tid, "dup_id")
            ids.add(rid)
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
            elif rating <= 2:
                polarity = "negative"
            else:
                polarity = "neutral"
            tally[polarity] += 1
            out.append({"review_id": rid, "aspects": aspects, "polarity": polarity, "verified": verified})
        return {"task_id": tid, "status": "valid", "batch_id": batch_id, "review_count": len(out),
                "positive_count": tally["positive"], "negative_count": tally["negative"],
                "neutral_count": tally["neutral"], "reviews": out}

    def fn_check_rma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"rma_id", "order_date", "request_date", "category", "price_cents", "reason"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_field")
        need = []
        for f in ("rma_id", "order_date", "request_date", "category", "price_cents", "reason"):
            if f not in d:
                need.append(f)
        if need:
            return u.need(tid, need)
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
        window = {"apparel": 30, "footwear": 30, "electronics": 15, "beauty": 14, "furniture": 30, "final_sale": 0}[category]
        eligible = category != "final_sale" and days <= window
        fee = 0
        refund = 0
        if not eligible:
            route = "deny"
        else:
            pct = 0
            if reason not in ("damaged", "defective", "wrong_item"):
                if category == "electronics":
                    pct = 10
                elif category == "furniture":
                    pct = 15
            fee = u.div_he(price * pct, 100)
            refund = price - fee
            if reason in ("damaged", "defective", "wrong_item") or fee == 0:
                route = "auto_approve"
            else:
                route = "manual_review"
        return {"task_id": tid, "status": "valid", "rma_id": rma_id, "order_date": d["order_date"],
                "request_date": d["request_date"], "days_since_order": days, "window_days": window,
                "category": category, "reason": reason, "eligible": eligible,
                "restocking_fee_cents": fee, "refund_cents": refund, "route": route}

    CHECK_FNS = {
        "order-webhook-normalize": fn_check_order,
        "product-attr-extract": fn_check_attr,
        "promo-rule-matrix": fn_check_promo,
        "review-aspect-tagger": fn_check_review,
        "rma-eligibility-route": fn_check_rma,
    }
    return CHECK_FNS


def _init_b2():
    def chk_bond_ytw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        need = ("settle", "maturity", "coupon_bp", "price_bp", "calls")
        missing = [k for k in need if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if any(k not in need for k in d):
            return u.inv(tid, "bad_shape")
        st = u.parse_date(d["settle"])
        mt = u.parse_date(d["maturity"])
        if st is None or mt is None:
            return u.inv(tid, "bad_date")
        if mt <= st:
            return u.inv(tid, "bad_order")
        cpn = u.int_in(d["coupon_bp"], 0, 5000)
        prc = u.int_in(d["price_bp"], 100, 200000)
        if cpn is None or prc is None:
            return u.inv(tid, "bad_int")
        call_list = d["calls"]
        if type(call_list) is not list or len(call_list) > 20:
            return u.inv(tid, "bad_list")
        call_yields, call_dates = [], []
        for item in call_list:
            if type(item) is not list or len(item) != 2:
                return u.inv(tid, "bad_pair")
            dt = u.parse_date(item[0])
            if dt is None:
                return u.inv(tid, "bad_date")
            cp = u.int_in(item[1], 100, 200000)
            if cp is None:
                return u.inv(tid, "bad_int")
            if dt <= st or dt >= mt:
                return u.inv(tid, "bad_order")
            dcount = (dt - st).days
            call_yields.append(cpn + u.div_he((cp - prc) * 365 * 10000, prc * dcount))
            call_dates.append(dt)
        ytm = cpn + u.div_he((10000 - prc) * 365 * 10000, prc * (mt - st).days)
        worst = ytm
        wdate = mt
        idx = 0
        while idx < len(call_yields):
            y = call_yields[idx]
            dt = call_dates[idx]
            if y < worst or (y == worst and dt < wdate):
                worst, wdate = y, dt
            idx += 1
        return {"task_id": tid, "status": "valid", "ytm_bp": ytm, "ytc_bp": call_yields, "worst_bp": worst, "workout_date": wdate.isoformat()}

    def chk_ccc_days(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        need = ("revenue", "cogs", "ar_beg", "ar_end", "inv_beg", "inv_end", "ap_beg", "ap_end", "days", "basis")
        missing = [k for k in need if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if any(k not in need for k in d):
            return u.inv(tid, "bad_shape")
        rev = u.int_in(d["revenue"], 1, 10**12)
        cogs = u.int_in(d["cogs"], 1, 10**12)
        if rev is None or cogs is None:
            return u.inv(tid, "bad_int")
        bals = {}
        for k in ("ar_beg", "ar_end", "inv_beg", "inv_end", "ap_beg", "ap_end"):
            bals[k] = u.int_in(d[k], 0, 10**12)
            if bals[k] is None:
                return u.inv(tid, "bad_int")
        ndays = u.int_in(d["days"], 1, 366)
        if ndays is None:
            return u.inv(tid, "bad_int")
        mode = d["basis"]
        if type(mode) is not str or mode not in ("avg", "ending"):
            return u.inv(tid, "bad_enum")
        if mode == "avg":
            ar_base = u.div_he(bals["ar_beg"] + bals["ar_end"], 2)
            inv_base = u.div_he(bals["inv_beg"] + bals["inv_end"], 2)
            ap_base = u.div_he(bals["ap_beg"] + bals["ap_end"], 2)
        else:
            ar_base, inv_base, ap_base = bals["ar_end"], bals["inv_end"], bals["ap_end"]
        dso_bp = u.div_he(ar_base * ndays * 100, rev)
        dio_bp = u.div_he(inv_base * ndays * 100, cogs)
        dpo_bp = u.div_he(ap_base * ndays * 100, cogs)
        return {"task_id": tid, "status": "valid", "dso_bp": dso_bp, "dio_bp": dio_bp, "dpo_bp": dpo_bp, "ccc_bp": dso_bp + dio_bp - dpo_bp}

    def chk_cp_roll(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        need = ("par", "disc_bp", "deal_bp", "back_bp", "days", "roll")
        missing = [k for k in need if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if any(k not in need for k in d):
            return u.inv(tid, "bad_shape")
        p = u.int_in(d["par"], 1, 10**12)
        dbp = u.int_in(d["disc_bp"], 0, 5000)
        fbp = u.int_in(d["deal_bp"], 0, 5000)
        bbp = u.int_in(d["back_bp"], 0, 5000)
        nd = u.int_in(d["days"], 1, 360)
        if p is None or dbp is None or fbp is None or bbp is None or nd is None:
            return u.inv(tid, "bad_int")
        rl = d["roll"]
        if type(rl) is not list or len(rl) > 50:
            return u.inv(tid, "bad_list")
        pairs = []
        for it in rl:
            if type(it) is not list or len(it) != 2:
                return u.inv(tid, "bad_pair")
            rd = u.int_in(it[0], 1, 360)
            rp = u.int_in(it[1], 1, 10**12)
            if rd is None or rp is None:
                return u.inv(tid, "bad_int")
            pairs.append((rd, rp))
        disc_amt = u.div_he(p * dbp * nd, 360 * 10000)
        deal_fee = u.div_he(p * fbp * nd, 360 * 10000)
        back_fee = u.div_he(p * bbp * nd, 360 * 10000)
        net = p - disc_amt - deal_fee - back_fee
        if net <= 0:
            return u.inv(tid, "bad_range")
        cost_bp = u.div_he((p - net) * 360 * 10000, net * nd)
        buckets = {}
        for rd, rp in pairs:
            buckets[rd] = buckets.get(rd, 0) + rp
        buckets[nd] = buckets.get(nd, 0) + p
        total = 0
        pday = 0
        pmax = -1
        for day in sorted(buckets):
            amount = buckets[day]
            total += amount
            if amount > pmax:
                pmax = amount
                pday = day
        share = u.div_he(pmax * 10000, total)
        return {"task_id": tid, "status": "valid", "disc_amt": disc_amt, "deal_fee": deal_fee, "back_fee": back_fee, "net_proceeds": net, "cost_bp": cost_bp, "peak_day": pday, "peak_share_bp": share}

    def chk_covenant_ratio(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        need = ("ebitda", "capex", "tax", "sen_debt", "tot_debt", "cash", "intr", "prin", "max_slev", "max_nlev", "min_dscr", "min_fccr")
        missing = [k for k in need if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if any(k not in need for k in d):
            return u.inv(tid, "bad_shape")
        ebit = u.int_in(d["ebitda"], 1, 10**12)
        if ebit is None:
            return u.inv(tid, "bad_int")
        ent = {}
        for k in ("capex", "tax", "sen_debt", "tot_debt", "cash", "intr", "prin"):
            ent[k] = u.int_in(d[k], 0, 10**12)
            if ent[k] is None:
                return u.inv(tid, "bad_int")
        lim = {}
        for k in ("max_slev", "max_nlev", "min_dscr", "min_fccr"):
            lim[k] = u.int_in(d[k], 0, 10**7)
            if lim[k] is None:
                return u.inv(tid, "bad_int")
        service = ent["intr"] + ent["prin"]
        if service <= 0:
            return u.inv(tid, "zero_den")
        sratio = u.div_he(ent["sen_debt"] * 10000, ebit)
        nratio = u.div_he((ent["tot_debt"] - ent["cash"]) * 10000, ebit)
        dcr = u.div_he(ebit * 10000, service)
        fcr = u.div_he((ebit - ent["capex"] - ent["tax"]) * 10000, service)
        s_head = lim["max_slev"] - sratio
        n_head = lim["max_nlev"] - nratio
        d_head = dcr - lim["min_dscr"]
        f_head = fcr - lim["min_fccr"]
        passed = s_head >= 0 and n_head >= 0 and d_head >= 0 and f_head >= 0
        return {"task_id": tid, "status": "valid", "senior_lev_bp": sratio, "net_lev_bp": nratio, "dscr_bp": dcr, "fccr_bp": fcr, "senior_head_bp": s_head, "net_head_bp": n_head, "dscr_head_bp": d_head, "fccr_head_bp": f_head, "pass": passed}

    def chk_crr_option(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        need = ("spot", "strike", "steps", "up_bp", "down_bp", "rate_bp", "kind")
        missing = [k for k in need if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if any(k not in need for k in d):
            return u.inv(tid, "bad_shape")
        s0 = u.int_in(d["spot"], 1, 10**9)
        k0 = u.int_in(d["strike"], 0, 10**9)
        n = u.int_in(d["steps"], 1, 10)
        a = u.int_in(d["up_bp"], 2, 30000)
        b = u.int_in(d["down_bp"], 1, 29999)
        rf = u.int_in(d["rate_bp"], -5000, 20000)
        if s0 is None or k0 is None or n is None or a is None or b is None or rf is None:
            return u.inv(tid, "bad_int")
        typ = d["kind"]
        if type(typ) is not str or typ not in ("call", "put"):
            return u.inv(tid, "bad_enum")
        if a <= b:
            return u.inv(tid, "bad_factor")
        qden = a - b
        qnum = 10000 + rf - b
        if qnum < 0 or qnum > qden or 10000 + rf <= 0:
            return u.inv(tid, "bad_factor")
        layer = []
        for j in range(n + 1):
            sx = u.div_he(s0 * (a ** j) * (b ** (n - j)), 10000 ** n)
            pay = sx - k0 if typ == "call" else k0 - sx
            layer.append(pay if pay > 0 else 0)
        exercised = False
        for i in range(n - 1, -1, -1):
            up_layer = []
            for j in range(i + 1):
                numer = (qnum * layer[j + 1] + (qden - qnum) * layer[j]) * 10000
                cont = u.div_he(numer, qden * (10000 + rf))
                sx = u.div_he(s0 * (a ** j) * (b ** (i - j)), 10000 ** i)
                pay = sx - k0 if typ == "call" else k0 - sx
                if pay < 0:
                    pay = 0
                if pay > cont:
                    up_layer.append(pay)
                    exercised = True
                else:
                    up_layer.append(cont)
            layer = up_layer
        immediate = s0 - k0 if typ == "call" else k0 - s0
        if immediate < 0:
            immediate = 0
        return {"task_id": tid, "status": "valid", "price": layer[0], "intrinsic0": immediate, "early_exercise": exercised, "steps": n}

    CHECK_FNS = {
        "fin-tres-callable-bond-ytc-ytw": chk_bond_ytw,
        "fin-tres-ccc-dso-dio-dpo-tieout": chk_ccc_days,
        "fin-tres-commercial-paper-roll": chk_cp_roll,
        "fin-tres-covenant-dscr-fccr-lev": chk_covenant_ratio,
        "fin-tres-crr-binomial-american": chk_crr_option,
    }





    return CHECK_FNS


def _init_b3():
    def chk_aaa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"member_id", "aaa01", "aaa03", "aaa04"}
        if any((not isinstance(k, str)) or (k not in allowed) for k in d.keys()):
            return u.inv(tid, "unknown_field")
        req = ("member_id", "aaa01", "aaa03", "aaa04")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        member = u.str_id(d["member_id"])
        if member is None:
            return u.inv(tid, "bad_member_id")
        flag = d["aaa01"]
        if not isinstance(flag, str) or flag not in ("Y", "N"):
            return u.inv(tid, "bad_aaa01")
        codes = d["aaa03"]
        if not isinstance(codes, list) or len(codes) == 0:
            return u.inv(tid, "bad_aaa03")
        allowed_codes = ("42", "72", "73", "75", "76", "77", "78", "79", "80")
        for c in codes:
            if not isinstance(c, str) or c not in allowed_codes:
                return u.inv(tid, "bad_aaa03")
        uniq = sorted(set(codes))
        action = d["aaa04"]
        if not isinstance(action, str) or action not in ("C", "N", "R", "P", "S"):
            return u.inv(tid, "bad_aaa04")
        queue = "reject_review" if flag == "N" else "none"
        return {"task_id": tid, "status": "valid", "member_id": member, "valid_flag": flag,
                "reject_codes": uniq, "follow_up_action": action, "queue": queue}

    def chk_accum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"member_id", "ded_total_cents", "ded_rem_cents", "oop_rem_cents", "patient_resp_cents"}
        if any((not isinstance(k, str)) or (k not in allowed) for k in d.keys()):
            return u.inv(tid, "unknown_field")
        req = ("member_id", "ded_total_cents", "ded_rem_cents", "oop_rem_cents", "patient_resp_cents")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        member = u.str_id(d["member_id"])
        if member is None:
            return u.inv(tid, "bad_member_id")
        total = u.int_in(d["ded_total_cents"], 0, 1000000000000)
        rem = u.int_in(d["ded_rem_cents"], 0, 1000000000000)
        oop = u.int_in(d["oop_rem_cents"], 0, 1000000000000)
        resp = u.int_in(d["patient_resp_cents"], 0, 1000000000000)
        if None in (total, rem, oop, resp):
            return u.inv(tid, "bad_int")
        if rem > total:
            return u.inv(tid, "remaining_exceeds_total")
        ytd = total - rem
        capped = min(resp, oop)
        return {"task_id": tid, "status": "valid", "member_id": member, "ytd_met_cents": ytd,
                "oop_cap_cents": oop, "capped_patient_resp_cents": capped, "was_capped": resp > oop}

    def chk_roster(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"records", "records_csv"}
        if any((not isinstance(k, str)) or (k not in allowed) for k in d.keys()):
            return u.inv(tid, "unknown_field")
        if "records_csv" not in d and "records" not in d:
            return u.need(tid, ["records"])
        matrix = []
        if "records_csv" in d:
            csv_text = d["records_csv"]
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(csv_text, ("mrn", "mem", "pa", "ca", "pp", "cp", "pd", "cd"), max_rows=50)
            if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 8:
                    return u.inv(tid, "bad_csv")
                cells = list(row)
                if not all(isinstance(x, str) for x in cells):
                    return u.inv(tid, "bad_csv")
                matrix.append(cells)
        else:
            items = d["records"]
            if not isinstance(items, list) or not (1 <= len(items) <= 50):
                return u.inv(tid, "bad_records")
            for item in items:
                if not isinstance(item, dict) or set(item.keys()) != {"mrn", "mem", "pa", "ca", "pp", "cp", "pd", "cd"}:
                    return u.inv(tid, "bad_records")
                if any(not isinstance(k, str) for k in item.keys()):
                    return u.inv(tid, "bad_records")
                row = [item["mrn"], item["mem"], item["pa"], item["ca"], item["pp"], item["cp"], item["pd"], item["cd"]]
                if isinstance(row[2], bool):
                    row[2] = "true" if row[2] else "false"
                if isinstance(row[3], bool):
                    row[3] = "true" if row[3] else "false"
                if isinstance(row[6], int) and not isinstance(row[6], bool):
                    row[6] = str(row[6])
                if isinstance(row[7], int) and not isinstance(row[7], bool):
                    row[7] = str(row[7])
                if any(not isinstance(x, str) for x in row):
                    return u.inv(tid, "bad_records")
                matrix.append(row)
        mrns = set()
        mems = set()
        result = []
        for row in matrix:
            mrn = u.str_id(row[0])
            mem = u.str_id(row[1])
            pp = u.str_id(row[4])
            cp = u.str_id(row[5])
            pa = u.csv_bool(row[2])
            ca = u.csv_bool(row[3])
            pd = u.csv_int(row[6], 0, 1000000000000)
            cd = u.csv_int(row[7], 0, 1000000000000)
            if mrn is None or mem is None or pp is None or cp is None or pa is None or ca is None or pd is None or cd is None:
                return u.inv(tid, "bad_row")
            if mrn in mrns or mem in mems:
                return u.inv(tid, "duplicate_mrn")
            mrns.add(mrn)
            mems.add(mem)
            result.append({"mrn": mrn, "member_id": mem, "newly_termed": bool(pa and not ca),
                           "plan_changed": pp != cp, "deductible_reset": cd < pd})
        result.sort(key=lambda x: (x["mrn"], x["member_id"]))
        return {"task_id": tid, "status": "valid", "rows": result, "row_count": len(result)}

    def chk_dual(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"member_id", "a_eff", "a_term", "b_eff", "b_term", "dos"}
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("member_id", "a_eff", "a_term", "b_eff", "b_term", "dos")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        member = u.str_id(d["member_id"])
        if member is None:
            return u.inv(tid, "bad_member_id")
        eff_a = u.parse_date(d["a_eff"]) if isinstance(d["a_eff"], str) else None
        eff_b = u.parse_date(d["b_eff"]) if isinstance(d["b_eff"], str) else None
        dos = u.parse_date(d["dos"]) if isinstance(d["dos"], str) else None
        if eff_a is None or eff_b is None or dos is None:
            return u.inv(tid, "bad_date")
        term_a = None
        term_b = None
        if isinstance(d["a_term"], str):
            if d["a_term"] != "":
                term_a = u.parse_date(d["a_term"])
                if term_a is None:
                    return u.inv(tid, "bad_date")
        else:
            return u.inv(tid, "bad_date")
        if isinstance(d["b_term"], str):
            if d["b_term"] != "":
                term_b = u.parse_date(d["b_term"])
                if term_b is None:
                    return u.inv(tid, "bad_date")
        else:
            return u.inv(tid, "bad_date")
        if (term_a is not None and term_a < eff_a) or (term_b is not None and term_b < eff_b):
            return u.inv(tid, "bad_interval")
        a_on = not (dos < eff_a) and (term_a is None or not (dos > term_a))
        b_on = not (dos < eff_b) and (term_b is None or not (dos > term_b))
        overlap = not ((term_a is not None and term_a < eff_b) or (term_b is not None and term_b < eff_a))
        switch = (term_a is not None and term_a < eff_b) or (term_b is not None and term_b < eff_a)
        return {"task_id": tid, "status": "valid", "member_id": member, "a_on_dos": a_on,
                "b_on_dos": b_on, "gap_on_dos": not a_on and not b_on,
                "cob_overlap_on_dos": a_on and b_on, "intervals_overlap": overlap, "plan_switch": switch}

    def chk_eb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"member_id", "segments"}
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("member_id", "segments")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        member = u.str_id(d["member_id"])
        if member is None:
            return u.inv(tid, "bad_member_id")
        segs = d["segments"]
        if not isinstance(segs, list) or not (1 <= len(segs) <= 50):
            return u.inv(tid, "bad_segments")
        keys = {"eb01", "eb03", "eb06", "eb07", "eb08", "eb12"}
        matrix = []
        for seg in segs:
            if not isinstance(seg, dict) or set(seg.keys()) != keys or any(not isinstance(k, str) for k in seg.keys()):
                return u.inv(tid, "bad_segment")
            if any(not isinstance(seg[k], str) for k in keys):
                return u.inv(tid, "bad_segment")
            if seg["eb01"] not in ("1", "6"):
                return u.inv(tid, "bad_eb01")
            if seg["eb03"] not in ("30", "33", "35", "88", "98"):
                return u.inv(tid, "bad_stc")
            if seg["eb06"] not in ("22", "23", "24", "25", "26", "27", "28", "29"):
                return u.inv(tid, "bad_eb06")
            if seg["eb12"] not in ("Y", "N", "W"):
                return u.inv(tid, "bad_eb12")
            def parse_scaled(text, max_whole, cap):
                if text == "":
                    return True, None
                if text.count(".") > 1:
                    return False, None
                bits = text.split(".")
                whole = bits[0]
                frac = bits[1] if len(bits) == 2 else ""
                if len(bits) == 2 and not (1 <= len(frac) <= 2):
                    return False, None
                if not whole or len(whole) > max_whole or not all("0" <= c <= "9" for c in whole):
                    return False, None
                if not all("0" <= c <= "9" for c in frac):
                    return False, None
                val = int(whole) * 100 + (int((frac + "00")[:2]) if frac else 0)
                if cap is not None and val > cap:
                    return False, None
                return True, val
            ok, cents = parse_scaled(seg["eb07"], 12, None)
            if not ok:
                return u.inv(tid, "bad_money")
            ok, pct = parse_scaled(seg["eb08"], 3, 10000)
            if not ok:
                return u.inv(tid, "bad_percent")
            matrix.append({"eb01": seg["eb01"], "active": seg["eb01"] == "1", "stc": seg["eb03"],
                           "time_qualifier": seg["eb06"], "amount_cents": cents, "percent_bp": pct,
                           "network": seg["eb12"]})
        matrix.sort(key=lambda r: (r["stc"], r["time_qualifier"], r["network"], r["eb01"],
                                   -1 if r["amount_cents"] is None else r["amount_cents"],
                                   -1 if r["percent_bp"] is None else r["percent_bp"]))
        return {"task_id": tid, "status": "valid", "member_id": member, "benefits": matrix, "segment_count": len(matrix)}

    CHECK_FNS = {
        "med-x12-271-aaa-reject-parse": chk_aaa,
        "med-x12-271-accumulator-net-calc": chk_accum,
        "med-x12-271-batch-roster-diff": chk_roster,
        "med-x12-271-dual-coverage-overlap": chk_dual,
        "med-x12-271-eb-benefit-extract": chk_eb,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Subscription box skip/pause/swap events + cutoff window to next-cycle bill CSV": "cx-sub-box-cutoff-bill-calc",
  "Inbound PO promise-dates & warehouse receiving CSV to vendor OTIF % scorecard": "cx-supplier-otif-scorecard",
  "Parent-child apparel CSV to missing Size x Color matrix combinations & orphans": "cx-variant-matrix-gap-audit",
  "Wholesale purchase receipts + co-op MDF % terms to claimable ad-fund balance": "cx-vendor-coop-ad-accrual-tie",
  "Defective customer RMA log + wholesale PO cost to supplier credit-memo claim": "cx-vendor-defective-claim-tie",
  "Bond clean price + multi-call schedule to YTC, YTM & Yield-to-Worst": "fin-tres-callable-bond-ytc-ytw",
  "AR, Inventory, AP, Revenue & COGS balances to DSO, DIO, DPO & CCC days": "fin-tres-ccc-dso-dio-dpo-tieout",
  "CP tranches (par, discount bps, dealer bps & days) to effective cost": "fin-tres-commercial-paper-roll",
  "Quarterly EBITDA, capex, cash tax, debt & P&I to DSCR/FCCR covenant": "fin-tres-covenant-dscr-fccr-lev",
  "Multi-step CRR binomial lattice params to American option & exercise": "fin-tres-crr-binomial-american",
  "X12 271 AAA segment rejection & follow-up action-code parser": "med-x12-271-aaa-reject-parse",
  "X12 271 calendar-year total vs remaining deductible & OOP-max math": "med-x12-271-accumulator-net-calc",
  "Scheduled clinic patient batch 271 responses to delta change alert CSV": "med-x12-271-batch-roster-diff",
  "Dual-plan 271 responses to active effective-date overlap & gap audit": "med-x12-271-dual-coverage-overlap",
  "X12 271 EB segments to structured deductible, copay, coinsurance & OOP JSON": "med-x12-271-eb-benefit-extract",
  "Shopify/Woo/Stripe order webhook JSON to canonical order schema": "order-webhook-normalize",
  "Unstructured vendor copy to faceted attribute filter JSON": "product-attr-extract",
  "Plain-English discount campaign to test-verified promo rule JSON": "promo-rule-matrix",
  "Customer product reviews batch to aspect/defect taxonomy CSV": "review-aspect-tagger",
  "Return/RMA request + order date to policy-verified routing JSON": "rma-eligibility-route"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
