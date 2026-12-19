#!/usr/bin/env python3
"""Deterministic renderer for fin-ar-retro-volume-rebate-ar."""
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
  "fin-ar-retro-volume-rebate-ar": "fin-ar-retro-volume-rebate-ar",
  "fin-ar-royalty-audit-underpay": "fin-ar-royalty-audit-underpay",
  "fin-ar-saas-burst-seat-overage": "fin-ar-saas-burst-seat-overage",
  "fin-ar-split-payer-invoice-gen": "fin-ar-split-payer-invoice-gen",
  "fin-ar-sub-pause-end-date-shift": "fin-ar-sub-pause-end-date-shift",
  "fin-fa-mineral-depletion-calc": "fin-fa-mineral-depletion-calc",
  "fin-fa-nonmonetary-swap-845": "fin-fa-nonmonetary-swap-845",
  "fin-fa-partial-year-conv-diff": "fin-fa-partial-year-conv-diff",
  "fin-fa-plant-turnaround-maint": "fin-fa-plant-turnaround-maint",
  "fin-fa-rotable-spare-parts-pool": "fin-fa-rotable-spare-parts-pool",
  "fin-fa-sec179-bonus-cap-yr1": "fin-fa-sec179-bonus-cap-yr1",
  "fin-fa-sec280f-luxury-auto-cap": "fin-fa-sec280f-luxury-auto-cap",
  "fin-fa-syd-and-ddb-switch-sl": "fin-fa-syd-and-ddb-switch-sl",
  "fin-fa-tangible-prop-2500-safe": "fin-fa-tangible-prop-2500-safe",
  "fin-fa-units-of-production-dep": "fin-fa-units-of-production-dep",
  "fin-lease-ifrs16-low-value-it": "fin-lease-ifrs16-low-value-it",
  "fin-lease-ifrs16-vs-asc842-diff": "fin-lease-ifrs16-vs-asc842-diff",
  "fin-lease-lessor-direct-fin": "fin-lease-lessor-direct-fin",
  "fin-lease-lessor-operating-rev": "fin-lease-lessor-operating-rev",
  "fin-lease-lessor-sales-type": "fin-lease-lessor-sales-type"
}
REQ_FIELDS = {
  "fin-ar-retro-volume-rebate-ar": [
    "customer_id",
    "purchase_cents",
    "threshold_cents",
    "low_rate_bps",
    "high_rate_bps",
    "provisional_credit_cents"
  ],
  "fin-ar-royalty-audit-underpay": [
    "licensee_id",
    "reported_units",
    "pos_units",
    "price_cents",
    "royalty_bps",
    "periods",
    "rate_bps",
    "fee_trigger_cents"
  ],
  "fin-ar-saas-burst-seat-overage": [
    "account_id",
    "contracted_seats",
    "burst_days",
    "daily_seats",
    "rate_cents"
  ],
  "fin-ar-split-payer-invoice-gen": [
    "invoice_id",
    "total_cents",
    "payer_names",
    "payer_pcts"
  ],
  "fin-ar-sub-pause-end-date-shift": [
    "subscription_id",
    "end_date",
    "pause_start",
    "pause_end",
    "unamortized_cents",
    "remaining_months"
  ],
  "fin-fa-mineral-depletion-calc": [
    "cost_basis_cents",
    "total_units",
    "units_extracted",
    "gross_revenue_cents",
    "pct_rate_bps",
    "taxable_income_cents",
    "cap_bps"
  ],
  "fin-fa-nonmonetary-swap-845": [
    "old_cost_cents",
    "accum_dep_cents",
    "old_fv_cents",
    "boot_paid_cents",
    "boot_received_cents",
    "has_commercial_substance"
  ],
  "fin-fa-partial-year-conv-diff": [
    "cost_cents",
    "salvage_cents",
    "useful_life_months",
    "in_service_date",
    "period_start_date",
    "period_end_date",
    "policy"
  ],
  "fin-fa-plant-turnaround-maint": [
    "overhaul_cost_cents",
    "cycle_months",
    "months_elapsed",
    "prior_amortized_cents",
    "policy"
  ],
  "fin-fa-rotable-spare-parts-pool": [
    "part_type",
    "has_serial",
    "unit_cost_cents",
    "quantity",
    "useful_life_months",
    "months_used"
  ],
  "fin-fa-sec179-bonus-cap-yr1": [
    "capex",
    "taxable_income",
    "elected",
    "bonus_pct",
    "macrs_pct"
  ],
  "fin-fa-sec280f-luxury-auto-cap": [
    "cost",
    "business_pct",
    "gvwr",
    "use_year"
  ],
  "fin-fa-syd-and-ddb-switch-sl": [
    "cost",
    "salvage",
    "life"
  ],
  "fin-fa-tangible-prop-2500-safe": [
    "amount",
    "afs",
    "routine",
    "betterment",
    "adaptation",
    "restoration"
  ],
  "fin-fa-units-of-production-dep": [
    "cost",
    "salvage",
    "rated_units",
    "prior_usage",
    "period_usage"
  ],
  "fin-lease-ifrs16-low-value-it": [
    "assets_csv"
  ],
  "fin-lease-ifrs16-vs-asc842-diff": [
    "payment_cents",
    "years",
    "rate_bp"
  ],
  "fin-lease-lessor-direct-fin": [
    "payment_cents",
    "years",
    "carrying_cents",
    "rvg_cents",
    "rate_bp"
  ],
  "fin-lease-lessor-operating-rev": [
    "rent_cents",
    "esc_bp",
    "free_months",
    "months",
    "idc_cents",
    "asset_cost_cents",
    "salvage_cents",
    "useful_months"
  ],
  "fin-lease-lessor-sales-type": [
    "payment_cents",
    "years",
    "rate_bp",
    "ugr_cents",
    "carrying_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-ar-retro-volume-rebate-ar": [
    "customer_id",
    "high_rate_bps",
    "low_rate_bps",
    "provisional_credit_cents",
    "purchase_cents",
    "threshold_cents"
  ],
  "fin-ar-royalty-audit-underpay": [
    "fee_trigger_cents",
    "licensee_id",
    "periods",
    "pos_units",
    "price_cents",
    "rate_bps",
    "reported_units",
    "royalty_bps"
  ],
  "fin-ar-saas-burst-seat-overage": [
    "account_id",
    "burst_days",
    "contracted_seats",
    "daily_seats",
    "rate_cents"
  ],
  "fin-ar-split-payer-invoice-gen": [
    "invoice_id",
    "payer_names",
    "payer_pcts",
    "total_cents"
  ],
  "fin-ar-sub-pause-end-date-shift": [
    "end_date",
    "pause_end",
    "pause_start",
    "remaining_months",
    "subscription_id",
    "unamortized_cents"
  ],
  "fin-fa-mineral-depletion-calc": [
    "cap_bps",
    "cost_basis_cents",
    "gross_revenue_cents",
    "pct_rate_bps",
    "taxable_income_cents",
    "total_units",
    "units_extracted"
  ],
  "fin-fa-nonmonetary-swap-845": [
    "accum_dep_cents",
    "boot_paid_cents",
    "boot_received_cents",
    "has_commercial_substance",
    "old_cost_cents",
    "old_fv_cents"
  ],
  "fin-fa-partial-year-conv-diff": [
    "cost_cents",
    "in_service_date",
    "period_end_date",
    "period_start_date",
    "policy",
    "salvage_cents",
    "useful_life_months"
  ],
  "fin-fa-plant-turnaround-maint": [
    "cycle_months",
    "months_elapsed",
    "overhaul_cost_cents",
    "policy",
    "prior_amortized_cents"
  ],
  "fin-fa-rotable-spare-parts-pool": [
    "has_serial",
    "months_used",
    "part_type",
    "quantity",
    "unit_cost_cents",
    "useful_life_months"
  ],
  "fin-fa-sec179-bonus-cap-yr1": [
    "bonus_pct",
    "capex",
    "elected",
    "macrs_pct",
    "taxable_income"
  ],
  "fin-fa-sec280f-luxury-auto-cap": [
    "business_pct",
    "cost",
    "gvwr",
    "use_year"
  ],
  "fin-fa-syd-and-ddb-switch-sl": [
    "cost",
    "life",
    "salvage"
  ],
  "fin-fa-tangible-prop-2500-safe": [
    "adaptation",
    "afs",
    "amount",
    "betterment",
    "restoration",
    "routine"
  ],
  "fin-fa-units-of-production-dep": [
    "cost",
    "period_usage",
    "prior_usage",
    "rated_units",
    "salvage"
  ],
  "fin-lease-ifrs16-low-value-it": [
    "assets_csv"
  ],
  "fin-lease-ifrs16-vs-asc842-diff": [
    "payment_cents",
    "rate_bp",
    "years"
  ],
  "fin-lease-lessor-direct-fin": [
    "carrying_cents",
    "payment_cents",
    "rate_bp",
    "rvg_cents",
    "years"
  ],
  "fin-lease-lessor-operating-rev": [
    "asset_cost_cents",
    "esc_bp",
    "free_months",
    "idc_cents",
    "months",
    "rent_cents",
    "salvage_cents",
    "useful_months"
  ],
  "fin-lease-lessor-sales-type": [
    "carrying_cents",
    "payment_cents",
    "rate_bp",
    "ugr_cents",
    "years"
  ]
}.items()}
CSV_MODES = {}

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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_retro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("customer_id", "purchase_cents", "threshold_cents",
               "low_rate_bps", "high_rate_bps", "provisional_credit_cents")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        cid = u.str_id(d["customer_id"])
        if cid is None:
            return u.inv(tid, "bad_customer_id")
        purchase = u.int_in(d["purchase_cents"], 0, 1000000000000000)
        if purchase is None:
            return u.inv(tid, "bad_purchase_cents")
        threshold = u.int_in(d["threshold_cents"], 0, 1000000000000000)
        if threshold is None:
            return u.inv(tid, "bad_threshold_cents")
        low = u.int_in(d["low_rate_bps"], 0, 10000)
        if low is None:
            return u.inv(tid, "bad_low_rate_bps")
        high = u.int_in(d["high_rate_bps"], 0, 10000)
        if high is None:
            return u.inv(tid, "bad_high_rate_bps")
        prov = u.int_in(d["provisional_credit_cents"], 0, 1000000000000000)
        if prov is None:
            return u.inv(tid, "bad_provisional_credit_cents")
        rate = high if purchase >= threshold else low
        earned = u.div_he(purchase * rate, 10000)
        return {"task_id": tid, "status": "valid", "customer_id": cid,
                "earned_rebate_cents": earned, "true_up_cents": earned - prov}

    def fn_render_royalty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("licensee_id", "reported_units", "pos_units", "price_cents",
               "royalty_bps", "periods", "rate_bps", "fee_trigger_cents")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        lid = u.str_id(d["licensee_id"])
        if lid is None:
            return u.inv(tid, "bad_licensee_id")
        rep = u.int_in(d["reported_units"], 0, 1000000000)
        if rep is None:
            return u.inv(tid, "bad_reported_units")
        pos = u.int_in(d["pos_units"], 0, 1000000000)
        if pos is None:
            return u.inv(tid, "bad_pos_units")
        price = u.int_in(d["price_cents"], 0, 1000000000)
        if price is None:
            return u.inv(tid, "bad_price_cents")
        roy = u.int_in(d["royalty_bps"], 0, 10000)
        if roy is None:
            return u.inv(tid, "bad_royalty_bps")
        periods = u.int_in(d["periods"], 0, 120)
        if periods is None:
            return u.inv(tid, "bad_periods")
        rate = u.int_in(d["rate_bps"], 0, 10000)
        if rate is None:
            return u.inv(tid, "bad_rate_bps")
        trig = u.int_in(d["fee_trigger_cents"], 0, 1000000000000000)
        if trig is None:
            return u.inv(tid, "bad_fee_trigger_cents")
        under = pos - rep
        if under < 0:
            under = 0
        royalty = u.div_he(under * price * roy, 10000)
        bal = royalty
        for _ in range(periods):
            bal = u.div_he(bal * (10000 + rate), 10000)
        return {"task_id": tid, "status": "valid", "licensee_id": lid,
                "underreported_units": under, "royalty_delta_cents": royalty,
                "interest_cents": bal - royalty, "total_due_cents": bal,
                "audit_fee_shift": bal >= trig}

    def fn_render_burst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("account_id", "contracted_seats", "burst_days", "daily_seats", "rate_cents")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d["account_id"])
        if aid is None:
            return u.inv(tid, "bad_account_id")
        contracted = u.int_in(d["contracted_seats"], 0, 1000000)
        if contracted is None:
            return u.inv(tid, "bad_contracted_seats")
        burst = u.int_in(d["burst_days"], 0, 1000)
        if burst is None:
            return u.inv(tid, "bad_burst_days")
        days = d["daily_seats"]
        if not isinstance(days, (list, tuple)) or not (1 <= len(days) <= 400):
            return u.inv(tid, "bad_daily_seats")
        vals = []
        for x in days:
            iv = u.int_in(x, 0, 1000000)
            if iv is None:
                return u.inv(tid, "bad_daily_seats")
            vals.append(iv)
        rate = u.int_in(d["rate_cents"], 0, 1000000000)
        if rate is None:
            return u.inv(tid, "bad_rate_cents")
        ex = []
        for v in vals:
            ex.append(v - contracted if v > contracted else 0)
        ex.sort(reverse=True)
        if burst >= len(ex):
            ex = []
        elif burst > 0:
            ex = ex[burst:]
        if not ex:
            peak = 0
            p95 = 0
        else:
            peak = ex[0]
            asc = sorted(ex)
            m = len(asc)
            idx = (95 * m + 99) // 100 - 1
            if idx < 0:
                idx = 0
            if idx >= m:
                idx = m - 1
            p95 = asc[idx]
        return {"task_id": tid, "status": "valid", "account_id": aid,
                "peak_excess_seats": peak, "p95_excess_seats": p95,
                "billable_excess_seats": p95, "overage_cents": p95 * rate}

    def fn_render_split(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("invoice_id", "total_cents", "payer_names", "payer_pcts")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        iid = u.str_id(d["invoice_id"])
        if iid is None:
            return u.inv(tid, "bad_invoice_id")
        total = u.int_in(d["total_cents"], 0, 1000000000000000)
        if total is None:
            return u.inv(tid, "bad_total_cents")
        names = d["payer_names"]
        if not isinstance(names, (list, tuple)) or not (2 <= len(names) <= 20):
            return u.inv(tid, "bad_payer_names")
        clean_names = []
        for x in names:
            nx = u.str_id(x)
            if nx is None:
                return u.inv(tid, "bad_payer_names")
            clean_names.append(nx)
        pcts = d["payer_pcts"]
        if not isinstance(pcts, (list, tuple)) or not (2 <= len(pcts) <= 20):
            return u.inv(tid, "bad_payer_pcts")
        clean_pcts = []
        for x in pcts:
            px = u.int_in(x, 0, 10000)
            if px is None:
                return u.inv(tid, "bad_payer_pcts")
            clean_pcts.append(px)
        if len(clean_pcts) != len(clean_names):
            return u.inv(tid, "bad_payer_pcts")
        if sum(clean_pcts) != 10000:
            return u.inv(tid, "pct_sum")
        base = [(total * p) // 10000 for p in clean_pcts]
        frac = [(total * p) % 10000 for p in clean_pcts]
        left = total - sum(base)
        order = sorted(range(len(clean_pcts)), key=lambda i: (-frac[i], i))
        winners = order[:left]
        allocs = []
        for i in range(len(clean_names)):
            amt = base[i] + (1 if i in winners else 0)
            allocs.append({"payer": clean_names[i], "amount_cents": amt})
        return {"task_id": tid, "status": "valid", "invoice_id": iid,
                "allocations": allocs, "allocated_total_cents": total}

    def fn_render_pause(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("subscription_id", "end_date", "pause_start", "pause_end",
               "unamortized_cents", "remaining_months")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d["subscription_id"])
        if sid is None:
            return u.inv(tid, "bad_subscription_id")
        end = u.parse_date(d["end_date"])
        if end is None:
            return u.inv(tid, "bad_end_date")
        pstart = u.parse_date(d["pause_start"])
        if pstart is None:
            return u.inv(tid, "bad_pause_start")
        pend = u.parse_date(d["pause_end"])
        if pend is None:
            return u.inv(tid, "bad_pause_end")
        unam = u.int_in(d["unamortized_cents"], 0, 1000000000000000)
        if unam is None:
            return u.inv(tid, "bad_unamortized_cents")
        rem = u.int_in(d["remaining_months"], 1, 120)
        if rem is None:
            return u.inv(tid, "bad_remaining_months")
        if pend < pstart:
            return u.inv(tid, "bad_pause_range")
        paused = (pend - pstart).days
        shifted = end + datetime.timedelta(days=paused)
        total_months = rem + paused // 30
        monthly = u.div_he(unam, total_months)
        final = unam - monthly * (total_months - 1)
        return {"task_id": tid, "status": "valid", "subscription_id": sid,
                "paused_days": paused, "shifted_end_date": shifted.isoformat(),
                "total_months": total_months, "monthly_cents": monthly,
                "final_month_cents": final}

    RENDER_FNS = {
        "fin-ar-retro-volume-rebate-ar": fn_render_retro,
        "fin-ar-royalty-audit-underpay": fn_render_royalty,
        "fin-ar-saas-burst-seat-overage": fn_render_burst,
        "fin-ar-split-payer-invoice-gen": fn_render_split,
        "fin-ar-sub-pause-end-date-shift": fn_render_pause,
    }
    return RENDER_FNS


def _init_b1():
    def r_min(tid, d, u):
        spec = (("cost_basis_cents", 0, 10**15), ("total_units", 1, 10**12), ("units_extracted", 0, 10**12), ("gross_revenue_cents", 0, 10**15), ("pct_rate_bps", 0, 10000), ("taxable_income_cents", 0, 10**15), ("cap_bps", 0, 10000))
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k, _, _ in spec if k not in d]
        if miss:
            return u.need(tid, miss)
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_input")
            v[k] = x
        if v["units_extracted"] > v["total_units"]:
            return u.inv(tid, "invalid_input")
        cd = u.div_he(v["cost_basis_cents"] * v["units_extracted"], v["total_units"])
        pd = u.div_he(v["gross_revenue_cents"] * v["pct_rate_bps"], 10000)
        cap = u.div_he(v["taxable_income_cents"] * v["cap_bps"], 10000)
        pa = pd if pd < cap else cap
        exp = cd if cd >= pa else pa
        if exp > v["cost_basis_cents"]:
            exp = v["cost_basis_cents"]
        return {"task_id": tid, "status": "valid", "cost_depletion_cents": cd, "percentage_depletion_cents": pd, "percentage_cap_cents": cap, "percentage_allowed_cents": pa, "depletion_expense_cents": exp}

    def r_swap(tid, d, u):
        spec = (("old_cost_cents", 0, 10**15), ("accum_dep_cents", 0, 10**15), ("old_fv_cents", 0, 10**15), ("boot_paid_cents", 0, 10**15), ("boot_received_cents", 0, 10**15))
        req = ("old_cost_cents", "accum_dep_cents", "old_fv_cents", "boot_paid_cents", "boot_received_cents", "has_commercial_substance")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_input")
            v[k] = x
        cs = d["has_commercial_substance"]
        if type(cs) is not bool:
            return u.inv(tid, "invalid_input")
        if v["accum_dep_cents"] > v["old_cost_cents"] or (v["boot_paid_cents"] > 0 and v["boot_received_cents"] > 0):
            return u.inv(tid, "invalid_input")
        book = v["old_cost_cents"] - v["accum_dep_cents"]
        realized = v["old_fv_cents"] - book
        if realized <= 0:
            rec = realized
        elif cs:
            rec = realized
        elif v["boot_received_cents"] > 0 and v["old_fv_cents"] > 0:
            rec = u.div_he(realized * v["boot_received_cents"], v["old_fv_cents"])
            if rec > realized:
                rec = realized
        else:
            rec = 0
        basis = book + v["boot_paid_cents"] - v["boot_received_cents"] + rec
        if basis < 0:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "realized_gain_cents": realized, "recognized_gain_cents": rec, "deferred_gain_cents": realized - rec, "new_basis_cents": basis}

    def r_part(tid, d, u):
        import datetime
        req = ("cost_cents", "salvage_cents", "useful_life_months", "in_service_date", "period_start_date", "period_end_date", "policy")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        cost = u.int_in(d["cost_cents"], 0, 10**15)
        salv = u.int_in(d["salvage_cents"], 0, 10**15)
        life = u.int_in(d["useful_life_months"], 1, 600)
        if cost is None or salv is None or life is None or salv > cost:
            return u.inv(tid, "invalid_input")
        ins = u.parse_date(d["in_service_date"])
        pstart = u.parse_date(d["period_start_date"])
        pend = u.parse_date(d["period_end_date"])
        pol = d["policy"]
        if ins is None or pstart is None or pend is None or pend < pstart:
            return u.inv(tid, "invalid_input")
        if not isinstance(pol, str) or pol not in ("mid_month", "half_year", "exact_day"):
            return u.inv(tid, "invalid_input")
        basis = cost - salv
        def cum(asof):
            if asof < ins:
                return 0
            if pol == "mid_month":
                mi = (asof.year - ins.year) * 12 + (asof.month - ins.month)
                h = 1 + 2 * mi
                lh = life * 2
                if h > lh:
                    h = lh
                return u.div_he(basis * h, lh)
            if pol == "half_year":
                m = 6 + 12 * (asof.year - ins.year)
                if m > life:
                    m = life
                return u.div_he(basis * m, life)
            days = (asof - ins).days + 1
            if days < 0:
                days = 0
            ld = life * 30
            if days > ld:
                days = ld
            return u.div_he(basis * days, ld)
        ce = cum(pend)
        prev = pstart - datetime.timedelta(days=1)
        cs = cum(prev)
        return {"task_id": tid, "status": "valid", "depreciable_basis_cents": basis, "period_depreciation_cents": ce - cs, "cumulative_depreciation_cents": ce, "net_book_value_cents": cost - ce}

    def r_turn(tid, d, u):
        spec = (("overhaul_cost_cents", 0, 10**15), ("cycle_months", 1, 600), ("months_elapsed", 0, 10**6), ("prior_amortized_cents", 0, 10**15))
        req = ("overhaul_cost_cents", "cycle_months", "months_elapsed", "prior_amortized_cents", "policy")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_input")
            v[k] = x
        pol = d["policy"]
        if not isinstance(pol, str) or pol not in ("deferral", "direct_exp"):
            return u.inv(tid, "invalid_input")
        if v["prior_amortized_cents"] > v["overhaul_cost_cents"]:
            return u.inv(tid, "invalid_input")
        cost = v["overhaul_cost_cents"]
        if pol == "direct_exp":
            if v["prior_amortized_cents"] != 0:
                return u.inv(tid, "invalid_input")
            exp, cum, bal = cost, cost, 0
        else:
            m = v["months_elapsed"]
            if m > v["cycle_months"]:
                m = v["cycle_months"]
            target = u.div_he(cost * m, v["cycle_months"])
            if target > cost:
                target = cost
            if v["prior_amortized_cents"] > target:
                return u.inv(tid, "invalid_input")
            exp = target - v["prior_amortized_cents"]
            cum = target
            bal = cost - target
        return {"task_id": tid, "status": "valid", "amortization_expense_cents": exp, "cumulative_amortized_cents": cum, "deferred_balance_cents": bal}

    def r_rot(tid, d, u):
        spec = (("unit_cost_cents", 0, 10**12), ("quantity", 1, 100000), ("useful_life_months", 1, 600), ("months_used", 0, 10**6))
        req = ("part_type", "has_serial", "unit_cost_cents", "quantity", "useful_life_months", "months_used")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        v = {}
        for k, lo, hi in spec:
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "invalid_input")
            v[k] = x
        pt = d["part_type"]
        hs = d["has_serial"]
        if not isinstance(pt, str) or pt not in ("rotable_serial", "consumable") or type(hs) is not bool:
            return u.inv(tid, "invalid_input")
        total = v["unit_cost_cents"] * v["quantity"]
        if pt == "rotable_serial":
            if not hs:
                return u.inv(tid, "invalid_input")
            m = v["months_used"]
            if m > v["useful_life_months"]:
                m = v["useful_life_months"]
            dep = u.div_he(total * m, v["useful_life_months"])
            if dep > total:
                dep = total
            return {"task_id": tid, "status": "valid", "capitalized_cost_cents": total, "inventory_cogs_cents": 0, "depreciation_expense_cents": dep, "net_book_value_cents": total - dep}
        return {"task_id": tid, "status": "valid", "capitalized_cost_cents": 0, "inventory_cogs_cents": total, "depreciation_expense_cents": 0, "net_book_value_cents": 0}

    RENDER_FNS = {
        "fin-fa-mineral-depletion-calc": r_min,
        "fin-fa-nonmonetary-swap-845": r_swap,
        "fin-fa-partial-year-conv-diff": r_part,
        "fin-fa-plant-turnaround-maint": r_turn,
        "fin-fa-rotable-spare-parts-pool": r_rot,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_sec179(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("capex", "taxable_income", "elected", "bonus_pct", "macrs_pct")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        capex = u.int_in(d["capex"], 0, 10**12)
        if capex is None:
            return u.inv(tid, "bad_capex")
        income = u.int_in(d["taxable_income"], -10**12, 10**12)
        if income is None:
            return u.inv(tid, "bad_taxable_income")
        elected = u.int_in(d["elected"], 0, 10**12)
        if elected is None:
            return u.inv(tid, "bad_elected")
        bonus_pct = u.int_in(d["bonus_pct"], 0, 100)
        if bonus_pct is None:
            return u.inv(tid, "bad_bonus_pct")
        macrs_pct = u.int_in(d["macrs_pct"], 0, 100)
        if macrs_pct is None:
            return u.inv(tid, "bad_macrs_pct")
        phaseout = max(0, capex - 3130000)
        cap_after = max(0, 1250000 - phaseout)
        sec179 = min(elected, capex, cap_after, max(0, income))
        remaining = capex - sec179
        bonus = u.div_he(remaining * bonus_pct, 100)
        after_bonus = remaining - bonus
        macrs = u.div_he(after_bonus * macrs_pct, 100)
        total = sec179 + bonus + macrs
        return {
            "task_id": tid,
            "status": "valid",
            "sec179_cap_after_phaseout": cap_after,
            "phaseout_reduction": phaseout,
            "sec179_deduction": sec179,
            "bonus_depreciation": bonus,
            "regular_macrs": macrs,
            "year1_depreciation": total,
        }

    def fn_render_280f(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cost", "business_pct", "gvwr", "use_year")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cost = u.int_in(d["cost"], 0, 10**12)
        if cost is None:
            return u.inv(tid, "bad_cost")
        pct = u.int_in(d["business_pct"], 0, 100)
        if pct is None:
            return u.inv(tid, "bad_business_pct")
        gvwr = u.int_in(d["gvwr"], 0, 100000)
        if gvwr is None:
            return u.inv(tid, "bad_gvwr")
        year = u.int_in(d["use_year"], 1, 20)
        if year is None:
            return u.inv(tid, "bad_use_year")
        caps = (0, 20200, 19800, 11900, 7160)
        cap = caps[year] if year <= 4 else 7160
        subject = gvwr <= 6000
        basis = u.div_he(cost * pct, 100)
        if subject:
            scaled = u.div_he(cap * pct, 100)
            dep = min(basis, scaled)
            stat = cap
            eligible = False
        else:
            scaled = 0
            dep = basis
            stat = 0
            eligible = True
        return {
            "task_id": tid,
            "status": "valid",
            "subject_to_280f": subject,
            "statutory_cap": stat,
            "scaled_cap": scaled,
            "business_basis": basis,
            "depreciation": dep,
            "sec179_bonus_eligible": eligible,
        }

    def fn_render_syd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cost", "salvage", "life")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cost = u.int_in(d["cost"], 0, 10**12)
        if cost is None:
            return u.inv(tid, "bad_cost")
        salvage = u.int_in(d["salvage"], 0, 10**12)
        if salvage is None:
            return u.inv(tid, "bad_salvage")
        life = u.int_in(d["life"], 1, 60)
        if life is None:
            return u.inv(tid, "bad_life")
        if salvage > cost:
            return u.inv(tid, "bad_salvage")
        dep = cost - salvage
        total_weight = life * (life + 1) // 2
        syd = []
        prev = 0
        for i in range(1, life + 1):
            cum_weight = i * (2 * life - i + 1) // 2
            cum_dep = u.div_he(dep * cum_weight, total_weight)
            syd.append(cum_dep - prev)
            prev = cum_dep
        ddb_list = []
        accum = 0
        switched = False
        switch_year = 0
        for yr in range(1, life + 1):
            book = cost - accum
            max_dep = book - salvage
            rem = life - yr + 1
            if yr == life:
                charge = max_dep
            elif switched:
                charge = u.div_he(max_dep, rem)
            else:
                cand = u.div_he(book * 2, life)
                if cand > max_dep:
                    cand = max_dep
                sl = u.div_he(max_dep, rem)
                if sl > cand:
                    switched = True
                    switch_year = yr
                    charge = sl
                else:
                    charge = cand
            ddb_list.append(charge)
            accum += charge
        return {
            "task_id": tid,
            "status": "valid",
            "depreciable_cost": dep,
            "syd_schedule": syd,
            "ddb_sl_schedule": ddb_list,
            "syd_total": prev,
            "ddb_sl_total": accum,
            "switch_year": switch_year,
        }

    def fn_render_tpr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("amount", "afs", "routine", "betterment", "adaptation", "restoration")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        amount = u.int_in(d["amount"], 0, 10**12)
        if amount is None:
            return u.inv(tid, "bad_amount")
        afs = u.int_in(d["afs"], 0, 1)
        routine = u.int_in(d["routine"], 0, 1)
        betterment = u.int_in(d["betterment"], 0, 1)
        adaptation = u.int_in(d["adaptation"], 0, 1)
        restoration = u.int_in(d["restoration"], 0, 1)
        if afs is None or routine is None or betterment is None or adaptation is None or restoration is None:
            return u.inv(tid, "bad_flag")
        threshold = 5000 if afs == 1 else 2500
        bar = betterment == 1 or adaptation == 1 or restoration == 1
        if bar:
            cap = True
        elif amount <= threshold:
            cap = False
        elif routine == 1:
            cap = False
        else:
            cap = True
        return {
            "task_id": tid,
            "status": "valid",
            "threshold": threshold,
            "bar_capitalization": bar,
            "capitalized": cap,
            "treatment": "capitalize" if cap else "expense",
        }

    def fn_render_uop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cost", "salvage", "rated_units", "prior_usage", "period_usage")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cost = u.int_in(d["cost"], 0, 10**12)
        if cost is None:
            return u.inv(tid, "bad_cost")
        salvage = u.int_in(d["salvage"], 0, 10**12)
        if salvage is None:
            return u.inv(tid, "bad_salvage")
        rated = u.int_in(d["rated_units"], 1, 10**12)
        if rated is None:
            return u.inv(tid, "bad_rated_units")
        prior_usage = u.int_in(d["prior_usage"], 0, 10**12)
        if prior_usage is None:
            return u.inv(tid, "bad_prior_usage")
        period_usage = u.int_in(d["period_usage"], 0, 10**12)
        if period_usage is None:
            return u.inv(tid, "bad_period_usage")
        if salvage > cost:
            return u.inv(tid, "bad_salvage")
        dep_base = cost - salvage
        prior_dep = u.div_he(dep_base * prior_usage, rated)
        if prior_dep > dep_base:
            prior_dep = dep_base
        allowed = dep_base - prior_dep
        raw = u.div_he(dep_base * period_usage, rated)
        dep = raw if raw < allowed else allowed
        if dep < 0:
            dep = 0
        ending = cost - prior_dep - dep
        return {
            "task_id": tid,
            "status": "valid",
            "depreciable_cost": dep_base,
            "prior_depreciation": prior_dep,
            "computed_depreciation": raw,
            "period_depreciation": dep,
            "ending_nbv": ending,
        }

    RENDER_FNS = {
        "fin-fa-sec179-bonus-cap-yr1": fn_render_sec179,
        "fin-fa-sec280f-luxury-auto-cap": fn_render_280f,
        "fin-fa-syd-and-ddb-switch-sl": fn_render_syd,
        "fin-fa-tangible-prop-2500-safe": fn_render_tpr,
        "fin-fa-units-of-production-dep": fn_render_uop,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_low_value(tid, d, u):
        req = ("assets_csv",)
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        allowed = set(req)
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        raw = d["assets_csv"]
        if not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("asset_id", "new_value_cents", "annual_rent_cents"), max_rows=50)
        if rows is None or len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "invalid_input")
        assets = []
        low_n = 0
        cap_n = 0
        low_rent = 0
        cap_rent = 0
        for row in rows:
            if not isinstance(row, list) or len(row) != 3:
                return u.inv(tid, "invalid_input")
            aid = u.str_id(row[0], cap=40)
            nv = u.csv_int(row[1], 0, 10 ** 12)
            rent = u.csv_int(row[2], 0, 10 ** 12)
            if aid is None or nv is None or rent is None:
                return u.inv(tid, "invalid_input")
            if nv <= 500000:
                cls = "low_value_straight_line"
                low_n += 1
                low_rent += rent
                exp = rent
            else:
                cls = "capitalized_ifrs16"
                cap_n += 1
                cap_rent += rent
                exp = 0
            assets.append({"new_value_cents": nv, "classification": cls, "straight_line_annual_expense_cents": exp})
        return {
            "task_id": tid,
            "status": "valid",
            "cap_cents": 500000,
            "asset_count": len(assets),
            "low_value_count": low_n,
            "capitalized_count": cap_n,
            "low_value_annual_rent_cents": low_rent,
            "capitalized_annual_rent_cents": cap_rent,
            "all_low_value_exempt": cap_n == 0,
            "assets": assets,
        }

    def fn_render_ifrs_vs_asc(tid, d, u):
        req = ("payment_cents", "years", "rate_bp")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        allowed = set(req)
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        p = u.int_in(d["payment_cents"], 1, 10 ** 12)
        n = u.int_in(d["years"], 1, 30)
        rb = u.int_in(d["rate_bp"], 0, 5000)
        if p is None or n is None or rb is None:
            return u.inv(tid, "invalid_input")
        rate = 10000 + rb
        num = 0
        for t in range(1, n + 1):
            num += p * (10000 ** t) * (rate ** (n - t))
        den = rate ** n
        base = u.div_he(num, den)
        opts = [base]
        for k in range(1, 121):
            opts.append(base - k)
            opts.append(base + k)
        chosen = None
        for cand in opts:
            if cand <= 0:
                continue
            liability = cand
            for _ in range(n):
                liability = liability + u.div_he(liability * rb, 10000) - p
            if liability == 0:
                chosen = cand
                break
        if chosen is None:
            best = None
            for cand in opts:
                if cand <= 0:
                    continue
                liability = cand
                for _ in range(n):
                    liability = liability + u.div_he(liability * rb, 10000) - p
                key = abs(liability)
                if best is None or key < best[0]:
                    best = (key, cand)
            chosen = best[1]
        sched = []
        liab = chosen
        liab_asc = chosen
        rou_ifrs = chosen
        rou_asc = chosen
        dep_i = u.div_he(chosen, n)
        t_i_ebitda = 0
        t_i_ebit = 0
        t_i_int = 0
        t_i_dep = 0
        t_a_ebitda = 0
        t_a_ebit = 0
        for yr in range(1, n + 1):
            interest = u.div_he(liab * rb, 10000)
            close_liab = liab + interest - p
            dep = rou_ifrs if yr == n else dep_i
            rou_ifrs -= dep
            a_interest = u.div_he(liab_asc * rb, 10000)
            liab_asc = liab_asc + a_interest - p
            amort = p - a_interest
            rou_asc -= amort
            row = {
                "year": yr,
                "ifrs_ebitda_cents": 0,
                "ifrs_ebit_cents": -dep,
                "ifrs_interest_cents": interest,
                "ifrs_depreciation_cents": dep,
                "ifrs_rou_closing_cents": rou_ifrs,
                "asc_ebitda_cents": -p,
                "asc_ebit_cents": -p,
                "asc_interest_cents": 0,
                "asc_depreciation_cents": 0,
                "asc_rou_amortization_cents": amort,
                "asc_rou_closing_cents": rou_asc,
                "ebitda_difference_cents": p,
                "ebit_difference_cents": p - dep,
                "interest_difference_cents": interest,
                "depreciation_difference_cents": dep,
                "rou_difference_cents": rou_ifrs - rou_asc,
            }
            sched.append(row)
            t_i_ebit += -dep
            t_i_int += interest
            t_i_dep += dep
            t_a_ebitda += -p
            t_a_ebit += -p
            liab = close_liab
        return {
            "task_id": tid,
            "status": "valid",
            "initial_liability_cents": chosen,
            "initial_rou_cents": chosen,
            "total_ifrs_ebitda_cents": t_i_ebitda,
            "total_ifrs_ebit_cents": t_i_ebit,
            "total_ifrs_interest_cents": t_i_int,
            "total_ifrs_depreciation_cents": t_i_dep,
            "total_asc_ebitda_cents": t_a_ebitda,
            "total_asc_ebit_cents": t_a_ebit,
            "total_asc_interest_cents": 0,
            "total_asc_depreciation_cents": 0,
            "total_ebitda_difference_cents": t_i_ebitda - t_a_ebitda,
            "total_ebit_difference_cents": t_i_ebit - t_a_ebit,
            "total_interest_difference_cents": t_i_int,
            "total_depreciation_difference_cents": t_i_dep,
            "ending_ifrs_liability_cents": liab,
            "ending_asc_liability_cents": liab_asc,
            "ending_rou_difference_cents": rou_ifrs - rou_asc,
            "schedule": sched,
        }

    def fn_render_lessor_direct(tid, d, u):
        req = ("payment_cents", "years", "carrying_cents", "rvg_cents", "rate_bp")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        allowed = set(req)
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        p = u.int_in(d["payment_cents"], 1, 10 ** 12)
        n = u.int_in(d["years"], 1, 30)
        c = u.int_in(d["carrying_cents"], 1, 10 ** 12)
        rvg = u.int_in(d["rvg_cents"], 1, 10 ** 12)
        rb = u.int_in(d["rate_bp"], 0, 5000)
        if p is None or n is None or c is None or rvg is None or rb is None:
            return u.inv(tid, "invalid_input")
        if c > p * n + rvg:
            return u.inv(tid, "invalid_input")
        r0 = 10000 + rb
        num0 = rvg * (10000 ** n)
        for t in range(1, n + 1):
            num0 += p * (10000 ** t) * (r0 ** (n - t))
        pv0 = u.div_he(num0, r0 ** n)
        lo = 0
        hi = 100000
        while lo < hi:
            mid = (lo + hi) // 2
            rr = 10000 + mid
            nn = rvg * (10000 ** n)
            for t in range(1, n + 1):
                nn += p * (10000 ** t) * (rr ** (n - t))
            if nn > c * (rr ** n):
                lo = mid + 1
            else:
                hi = mid
        cands = [lo]
        if lo > 0:
            cands.append(lo - 1)
        if lo < 100000:
            cands.append(lo + 1)
        best = None
        for bp in sorted(cands):
            rr = 10000 + bp
            nn = rvg * (10000 ** n)
            for t in range(1, n + 1):
                nn += p * (10000 ** t) * (rr ** (n - t))
            den = rr ** n
            diff = abs(nn - c * den)
            if best is None or diff * best[2] < best[1] * den:
                best = (bp, diff, den)
        mod_bp = best[0]
        sched = []
        opening = c
        total_interest = 0
        for t in range(1, n + 1):
            residual = rvg if t == n else 0
            if t < n:
                interest = u.div_he(opening * mod_bp, 10000)
            else:
                interest = p + residual - opening
            closing = opening + interest - p - residual
            total_interest += interest
            sched.append({
                "year": t,
                "opening_net_investment_cents": opening,
                "interest_income_cents": interest,
                "lease_payment_cents": p,
                "residual_realized_cents": residual,
                "closing_net_investment_cents": closing,
            })
            opening = closing
        return {
            "task_id": tid,
            "status": "valid",
            "classification": "direct_financing_deferred_profit",
            "initial_pv_at_original_rate_cents": pv0,
            "deferred_selling_profit_cents": pv0 - c,
            "initial_net_investment_cents": c,
            "modified_implicit_rate_bp": mod_bp,
            "gross_investment_cents": p * n + rvg,
            "total_finance_income_cents": total_interest,
            "ending_net_investment_cents": opening,
            "schedule": sched,
        }

    def fn_render_lessor_operating(tid, d, u):
        req = ("rent_cents", "esc_bp", "free_months", "months", "idc_cents", "asset_cost_cents", "salvage_cents", "useful_months")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        allowed = set(req)
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        rent = u.int_in(d["rent_cents"], 1, 10 ** 12)
        esc = u.int_in(d["esc_bp"], 0, 5000)
        free = u.int_in(d["free_months"], 0, 120)
        months = u.int_in(d["months"], 1, 120)
        idc = u.int_in(d["idc_cents"], 0, 10 ** 12)
        cost = u.int_in(d["asset_cost_cents"], 1, 10 ** 12)
        salvage = u.int_in(d["salvage_cents"], 0, 10 ** 12)
        useful = u.int_in(d["useful_months"], 1, 360)
        if rent is None or esc is None or free is None or months is None or idc is None or cost is None or salvage is None or useful is None:
            return u.inv(tid, "invalid_input")
        if free > months or salvage > cost:
            return u.inv(tid, "invalid_input")
        cash = []
        cur = rent
        total_rent = 0
        for m in range(1, months + 1):
            if m > 1 and (m - 1) % 12 == 0:
                cur = u.div_he(cur * (10000 + esc), 10000)
            amt = 0 if m <= free else cur
            total_rent += amt
            cash.append(amt)
        sl_month = u.div_he(total_rent, months)
        idc_month = u.div_he(idc, months)
        dep_month = u.div_he(cost - salvage, useful)
        rem_dep = cost - salvage
        nbv = cost
        deferred = 0
        sum_sl = 0
        sum_idc = 0
        sum_dep = 0
        sched = []
        for m in range(1, months + 1):
            sl_inc = total_rent - sl_month * (months - 1) if m == months else sl_month
            idc_am = idc - idc_month * (months - 1) if m == months else idc_month
            if m <= useful:
                dep = rem_dep if m == useful else dep_month
            else:
                dep = 0
            rem_dep -= dep
            nbv -= dep
            deferred += cash[m - 1] - sl_inc
            net_inc = sl_inc - idc_am - dep
            sum_sl += sl_inc
            sum_idc += idc_am
            sum_dep += dep
            sched.append({
                "month": m,
                "cash_rent_cents": cash[m - 1],
                "straight_line_income_cents": sl_inc,
                "idc_amortization_cents": idc_am,
                "depreciation_cents": dep,
                "net_income_cents": net_inc,
                "deferred_rent_balance_cents": deferred,
                "asset_nbv_closing_cents": nbv,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "classification": "operating_lease_straight_line",
            "total_contract_rent_cents": total_rent,
            "straight_line_monthly_income_cents": sl_month,
            "total_straight_line_income_cents": sum_sl,
            "idc_amortization_total_cents": sum_idc,
            "asset_depreciation_over_lease_cents": sum_dep,
            "total_expenses_cents": sum_idc + sum_dep,
            "net_lease_income_cents": sum_sl - sum_idc - sum_dep,
            "ending_deferred_rent_balance_cents": deferred,
            "ending_asset_nbv_cents": nbv,
            "schedule": sched,
        }

    def fn_render_lessor_sales(tid, d, u):
        req = ("payment_cents", "years", "rate_bp", "ugr_cents", "carrying_cents")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        allowed = set(req)
        if any(not isinstance(k, str) or k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        p = u.int_in(d["payment_cents"], 1, 10 ** 12)
        n = u.int_in(d["years"], 1, 30)
        rb = u.int_in(d["rate_bp"], 0, 5000)
        ugr = u.int_in(d["ugr_cents"], 0, 10 ** 12)
        c = u.int_in(d["carrying_cents"], 1, 10 ** 12)
        if p is None or n is None or rb is None or ugr is None or c is None:
            return u.inv(tid, "invalid_input")
        rate = 10000 + rb
        pay_num = 0
        for t in range(1, n + 1):
            pay_num += p * (10000 ** t) * (rate ** (n - t))
        den = rate ** n
        pv_pay = u.div_he(pay_num, den)
        pv_ugr = u.div_he(ugr * (10000 ** n), den)
        net_inv = pv_pay + pv_ugr
        sched = []
        opening = net_inv
        total_fin = 0
        for t in range(1, n + 1):
            resid = ugr if t == n else 0
            if t < n:
                fin = u.div_he(opening * rb, 10000)
            else:
                fin = p + resid - opening
            closing = opening + fin - p - resid
            total_fin += fin
            sched.append({
                "year": t,
                "opening_net_investment_cents": opening,
                "finance_income_cents": fin,
                "lease_payment_cents": p,
                "residual_realized_cents": resid,
                "closing_net_investment_cents": closing,
            })
            opening = closing
        return {
            "task_id": tid,
            "status": "valid",
            "classification": "sales_type_lease",
            "effective_interest_rate_bp": rb,
            "present_value_payments_cents": pv_pay,
            "present_value_unguaranteed_residual_cents": pv_ugr,
            "initial_net_investment_cents": net_inv,
            "day1_selling_profit_cents": net_inv - c,
            "gross_lease_receipts_cents": p * n + ugr,
            "total_finance_income_cents": total_fin,
            "ending_net_investment_cents": opening,
            "schedule": sched,
        }

    RENDER_FNS = {
        "fin-lease-ifrs16-low-value-it": fn_render_low_value,
        "fin-lease-ifrs16-vs-asc842-diff": fn_render_ifrs_vs_asc,
        "fin-lease-lessor-direct-fin": fn_render_lessor_direct,
        "fin-lease-lessor-operating-rev": fn_render_lessor_operating,
        "fin-lease-lessor-sales-type": fn_render_lessor_sales,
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
