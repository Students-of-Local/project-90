#!/usr/bin/env python3
"""Clean-room independent verifier for fin-ar-retro-volume-rebate-ar."""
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
    def fn_check_retro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("customer_id", "purchase_cents", "threshold_cents",
               "low_rate_bps", "high_rate_bps", "provisional_credit_cents")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        cid = u.str_id(d["customer_id"])
        if cid is None:
            return u.inv(tid, "bad_customer_id")
        p = u.int_in(d["purchase_cents"], 0, 1000000000000000)
        if p is None:
            return u.inv(tid, "bad_purchase_cents")
        t = u.int_in(d["threshold_cents"], 0, 1000000000000000)
        if t is None:
            return u.inv(tid, "bad_threshold_cents")
        lo = u.int_in(d["low_rate_bps"], 0, 10000)
        if lo is None:
            return u.inv(tid, "bad_low_rate_bps")
        hi = u.int_in(d["high_rate_bps"], 0, 10000)
        if hi is None:
            return u.inv(tid, "bad_high_rate_bps")
        pr = u.int_in(d["provisional_credit_cents"], 0, 1000000000000000)
        if pr is None:
            return u.inv(tid, "bad_provisional_credit_cents")
        chosen = hi if p >= t else lo
        reb = u.div_he(p * chosen, 10000)
        return {"task_id": tid, "status": "valid", "customer_id": cid,
                "earned_rebate_cents": reb, "true_up_cents": reb - pr}

    def fn_check_royalty(tid, d, u):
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
        under = max(0, pos - rep)
        base_roy = u.div_he(under * price * roy, 10000)
        bal = base_roy
        i = 0
        while i < periods:
            bal = u.div_he(bal * (10000 + rate), 10000)
            i += 1
        return {"task_id": tid, "status": "valid", "licensee_id": lid,
                "underreported_units": under, "royalty_delta_cents": base_roy,
                "interest_cents": bal - base_roy, "total_due_cents": bal,
                "audit_fee_shift": bal >= trig}

    def fn_check_burst(tid, d, u):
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
        ex = [max(0, v - contracted) for v in vals]
        ex.sort(reverse=True)
        rem = ex[burst:] if burst < len(ex) else []
        if rem:
            peak = rem[0]
            asc = sorted(rem)
            m = len(asc)
            rank = (95 * m + 99) // 100
            p95 = asc[max(0, min(m - 1, rank - 1))]
        else:
            peak = 0
            p95 = 0
        return {"task_id": tid, "status": "valid", "account_id": aid,
                "peak_excess_seats": peak, "p95_excess_seats": p95,
                "billable_excess_seats": p95, "overage_cents": p95 * rate}

    def fn_check_split(tid, d, u):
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
        q = []
        r = []
        for p in clean_pcts:
            prod = total * p
            q.append(prod // 10000)
            r.append(prod % 10000)
        left = total - sum(q)
        ranked = sorted(range(len(clean_pcts)), key=lambda i: (-r[i], i))
        win = ranked[:left]
        allocs = []
        for i in range(len(clean_names)):
            amt = q[i] + (1 if i in win else 0)
            allocs.append({"payer": clean_names[i], "amount_cents": amt})
        return {"task_id": tid, "status": "valid", "invoice_id": iid,
                "allocations": allocs, "allocated_total_cents": total}

    def fn_check_pause(tid, d, u):
        import datetime as dt_mod
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        needed = (
            "subscription_id",
            "end_date",
            "pause_start",
            "pause_end",
            "unamortized_cents",
            "remaining_months",
        )
        absent = [field for field in needed if field not in d]
        if absent:
            return u.need(tid, absent)
        sub_id = u.str_id(d["subscription_id"])
        if sub_id is None:
            return u.inv(tid, "bad_subscription_id")
        end_dt = u.parse_date(d["end_date"])
        if end_dt is None:
            return u.inv(tid, "bad_end_date")
        start_dt = u.parse_date(d["pause_start"])
        if start_dt is None:
            return u.inv(tid, "bad_pause_start")
        stop_dt = u.parse_date(d["pause_end"])
        if stop_dt is None:
            return u.inv(tid, "bad_pause_end")
        balance = u.int_in(d["unamortized_cents"], 0, 10 ** 15)
        if balance is None:
            return u.inv(tid, "bad_unamortized_cents")
        rem_mo = u.int_in(d["remaining_months"], 1, 120)
        if rem_mo is None:
            return u.inv(tid, "bad_remaining_months")
        delta_days = stop_dt.toordinal() - start_dt.toordinal()
        if delta_days < 0:
            return u.inv(tid, "bad_pause_range")
        new_end_dt = dt_mod.date.fromordinal(end_dt.toordinal() + delta_days)
        span_months = rem_mo + (delta_days // 30)
        per_month = u.div_he(balance, span_months)
        last_month = balance - (span_months - 1) * per_month
        return {
            "task_id": tid,
            "status": "valid",
            "subscription_id": sub_id,
            "paused_days": delta_days,
            "shifted_end_date": new_end_dt.isoformat(),
            "total_months": span_months,
            "monthly_cents": per_month,
            "final_month_cents": last_month,
        }

    CHECK_FNS = {
        "fin-ar-retro-volume-rebate-ar": fn_check_retro,
        "fin-ar-royalty-audit-underpay": fn_check_royalty,
        "fin-ar-saas-burst-seat-overage": fn_check_burst,
        "fin-ar-split-payer-invoice-gen": fn_check_split,
        "fin-ar-sub-pause-end-date-shift": fn_check_pause,
    }
    return CHECK_FNS


def _init_b1():
    def c_min(tid, d, u):
        fields = (("cost_basis_cents", 0, 10**15), ("total_units", 1, 10**12), ("units_extracted", 0, 10**12), ("gross_revenue_cents", 0, 10**15), ("pct_rate_bps", 0, 10000), ("taxable_income_cents", 0, 10**15), ("cap_bps", 0, 10000))
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [f[0] for f in fields if f[0] not in d]
        if missing:
            return u.need(tid, missing)
        got = {}
        for name, lo, hi in fields:
            val = u.int_in(d[name], lo, hi)
            if val is None:
                return u.inv(tid, "invalid_input")
            got[name] = val
        if got["units_extracted"] > got["total_units"]:
            return u.inv(tid, "invalid_input")
        cost_dep = u.div_he(got["cost_basis_cents"] * got["units_extracted"], got["total_units"])
        pct_dep = u.div_he(got["gross_revenue_cents"] * got["pct_rate_bps"], 10000)
        cap = u.div_he(got["taxable_income_cents"] * got["cap_bps"], 10000)
        allowed = min(pct_dep, cap)
        expense = max(cost_dep, allowed)
        if expense > got["cost_basis_cents"]:
            expense = got["cost_basis_cents"]
        return {"task_id": tid, "status": "valid", "cost_depletion_cents": cost_dep, "percentage_depletion_cents": pct_dep, "percentage_cap_cents": cap, "percentage_allowed_cents": allowed, "depletion_expense_cents": expense}

    def c_swap(tid, d, u):
        ints = (("old_cost_cents", 0, 10**15), ("accum_dep_cents", 0, 10**15), ("old_fv_cents", 0, 10**15), ("boot_paid_cents", 0, 10**15), ("boot_received_cents", 0, 10**15))
        names = ("old_cost_cents", "accum_dep_cents", "old_fv_cents", "boot_paid_cents", "boot_received_cents", "has_commercial_substance")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [n for n in names if n not in d]
        if missing:
            return u.need(tid, missing)
        vals = {}
        for n, lo, hi in ints:
            q = u.int_in(d[n], lo, hi)
            if q is None:
                return u.inv(tid, "invalid_input")
            vals[n] = q
        substance = d["has_commercial_substance"]
        if type(substance) is not bool:
            return u.inv(tid, "invalid_input")
        if vals["accum_dep_cents"] > vals["old_cost_cents"]:
            return u.inv(tid, "invalid_input")
        if vals["boot_paid_cents"] > 0 and vals["boot_received_cents"] > 0:
            return u.inv(tid, "invalid_input")
        book = vals["old_cost_cents"] - vals["accum_dep_cents"]
        gain = vals["old_fv_cents"] - book
        if gain <= 0 or substance:
            recog = gain
        elif vals["boot_received_cents"] > 0 and vals["old_fv_cents"] > 0:
            recog = min(gain, u.div_he(gain * vals["boot_received_cents"], vals["old_fv_cents"]))
        else:
            recog = 0
        nb = book + vals["boot_paid_cents"] - vals["boot_received_cents"] + recog
        if nb < 0:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "realized_gain_cents": gain, "recognized_gain_cents": recog, "deferred_gain_cents": gain - recog, "new_basis_cents": nb}

    def c_part(tid, d, u):
        import datetime
        names = ("cost_cents", "salvage_cents", "useful_life_months", "in_service_date", "period_start_date", "period_end_date", "policy")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [n for n in names if n not in d]
        if missing:
            return u.need(tid, missing)
        cost = u.int_in(d["cost_cents"], 0, 10**15)
        salv = u.int_in(d["salvage_cents"], 0, 10**15)
        life = u.int_in(d["useful_life_months"], 1, 600)
        if cost is None or salv is None or life is None or salv > cost:
            return u.inv(tid, "invalid_input")
        ins = u.parse_date(d["in_service_date"])
        ps = u.parse_date(d["period_start_date"])
        pe = u.parse_date(d["period_end_date"])
        policy = d["policy"]
        if ins is None or ps is None or pe is None or pe < ps:
            return u.inv(tid, "invalid_input")
        if not isinstance(policy, str) or policy not in ("mid_month", "half_year", "exact_day"):
            return u.inv(tid, "invalid_input")
        base = cost - salv
        def accum(dt):
            if dt < ins:
                return 0
            if policy == "mid_month":
                mo = (dt.year - ins.year) * 12 + (dt.month - ins.month)
                units = 1 + 2 * mo
                total = life * 2
                if units > total:
                    units = total
                return u.div_he(base * units, total)
            if policy == "half_year":
                mo = 6 + 12 * (dt.year - ins.year)
                if mo > life:
                    mo = life
                return u.div_he(base * mo, life)
            days = (dt - ins).days + 1
            if days < 0:
                days = 0
            total = life * 30
            if days > total:
                days = total
            return u.div_he(base * days, total)
        end_cum = accum(pe)
        start_cum = accum(ps - datetime.timedelta(days=1))
        return {"task_id": tid, "status": "valid", "depreciable_basis_cents": base, "period_depreciation_cents": end_cum - start_cum, "cumulative_depreciation_cents": end_cum, "net_book_value_cents": cost - end_cum}

    def c_turn(tid, d, u):
        ints = (("overhaul_cost_cents", 0, 10**15), ("cycle_months", 1, 600), ("months_elapsed", 0, 10**6), ("prior_amortized_cents", 0, 10**15))
        names = ("overhaul_cost_cents", "cycle_months", "months_elapsed", "prior_amortized_cents", "policy")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [n for n in names if n not in d]
        if missing:
            return u.need(tid, missing)
        vals = {}
        for n, lo, hi in ints:
            q = u.int_in(d[n], lo, hi)
            if q is None:
                return u.inv(tid, "invalid_input")
            vals[n] = q
        policy = d["policy"]
        if not isinstance(policy, str) or policy not in ("deferral", "direct_exp"):
            return u.inv(tid, "invalid_input")
        cost = vals["overhaul_cost_cents"]
        prior = vals["prior_amortized_cents"]
        if prior > cost:
            return u.inv(tid, "invalid_input")
        if policy == "direct_exp":
            if prior != 0:
                return u.inv(tid, "invalid_input")
            return {"task_id": tid, "status": "valid", "amortization_expense_cents": cost, "cumulative_amortized_cents": cost, "deferred_balance_cents": 0}
        m = min(vals["months_elapsed"], vals["cycle_months"])
        target = min(cost, u.div_he(cost * m, vals["cycle_months"]))
        if prior > target:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "amortization_expense_cents": target - prior, "cumulative_amortized_cents": target, "deferred_balance_cents": cost - target}

    def c_rot(tid, d, u):
        ints = (("unit_cost_cents", 0, 10**12), ("quantity", 1, 100000), ("useful_life_months", 1, 600), ("months_used", 0, 10**6))
        names = ("part_type", "has_serial", "unit_cost_cents", "quantity", "useful_life_months", "months_used")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [n for n in names if n not in d]
        if missing:
            return u.need(tid, missing)
        vals = {}
        for n, lo, hi in ints:
            q = u.int_in(d[n], lo, hi)
            if q is None:
                return u.inv(tid, "invalid_input")
            vals[n] = q
        pt = d["part_type"]
        hs = d["has_serial"]
        if not isinstance(pt, str) or pt not in ("rotable_serial", "consumable") or type(hs) is not bool:
            return u.inv(tid, "invalid_input")
        total = vals["unit_cost_cents"] * vals["quantity"]
        if pt == "rotable_serial":
            if not hs:
                return u.inv(tid, "invalid_input")
            m = min(vals["months_used"], vals["useful_life_months"])
            dep = min(total, u.div_he(total * m, vals["useful_life_months"]))
            return {"task_id": tid, "status": "valid", "capitalized_cost_cents": total, "inventory_cogs_cents": 0, "depreciation_expense_cents": dep, "net_book_value_cents": total - dep}
        return {"task_id": tid, "status": "valid", "capitalized_cost_cents": 0, "inventory_cogs_cents": total, "depreciation_expense_cents": 0, "net_book_value_cents": 0}

    CHECK_FNS = {
        "fin-fa-mineral-depletion-calc": c_min,
        "fin-fa-nonmonetary-swap-845": c_swap,
        "fin-fa-partial-year-conv-diff": c_part,
        "fin-fa-plant-turnaround-maint": c_turn,
        "fin-fa-rotable-spare-parts-pool": c_rot,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_sec179(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("capex", "taxable_income", "elected", "bonus_pct", "macrs_pct")
        missing = [k for k in required if k not in d or d[k] is None]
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
        reduction = max(0, capex - 3130000)
        cap_now = max(0, 1250000 - reduction)
        deduction = min(elected, capex, cap_now, max(0, income))
        rest = capex - deduction
        bonus = u.div_he(rest * bonus_pct, 100)
        macrs = u.div_he((rest - bonus) * macrs_pct, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "sec179_cap_after_phaseout": cap_now,
            "phaseout_reduction": reduction,
            "sec179_deduction": deduction,
            "bonus_depreciation": bonus,
            "regular_macrs": macrs,
            "year1_depreciation": deduction + bonus + macrs,
        }

    def fn_check_280f(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("cost", "business_pct", "gvwr", "use_year")
        missing = [k for k in required if k not in d or d[k] is None]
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
        basis = u.div_he(cost * pct, 100)
        if gvwr <= 6000:
            scaled = u.div_he(cap * pct, 100)
            dep = min(basis, scaled)
            stat = cap
            eligible = False
            subject = True
        else:
            scaled = 0
            dep = basis
            stat = 0
            eligible = True
            subject = False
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

    def fn_check_syd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("cost", "salvage", "life")
        missing = [k for k in required if k not in d or d[k] is None]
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

    def fn_check_tpr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("amount", "afs", "routine", "betterment", "adaptation", "restoration")
        missing = [k for k in required if k not in d or d[k] is None]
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

    def fn_check_uop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("cost", "salvage", "rated_units", "prior_usage", "period_usage")
        missing = [k for k in required if k not in d or d[k] is None]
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
        return {
            "task_id": tid,
            "status": "valid",
            "depreciable_cost": dep_base,
            "prior_depreciation": prior_dep,
            "computed_depreciation": raw,
            "period_depreciation": dep,
            "ending_nbv": cost - prior_dep - dep,
        }

    CHECK_FNS = {
        "fin-fa-sec179-bonus-cap-yr1": fn_check_sec179,
        "fin-fa-sec280f-luxury-auto-cap": fn_check_280f,
        "fin-fa-syd-and-ddb-switch-sl": fn_check_syd,
        "fin-fa-tangible-prop-2500-safe": fn_check_tpr,
        "fin-fa-units-of-production-dep": fn_check_uop,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_low_value(tid, d, u):
        req = ("assets_csv",)
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = []
        for key in req:
            if key not in d or d[key] is None or d[key] == "":
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        if any((not isinstance(k, str)) or k != "assets_csv" for k in d):
            return u.inv(tid, "invalid_input")
        text = d["assets_csv"]
        if not isinstance(text, str):
            return u.inv(tid, "invalid_input")
        parsed = u.parse_csv(text, ("asset_id", "new_value_cents", "annual_rent_cents"), max_rows=50)
        if parsed is None or not parsed or len(parsed) > 50:
            return u.inv(tid, "invalid_input")
        out_rows = []
        lc = 0
        cc = 0
        lr = 0
        cr = 0
        for r in parsed:
            if not isinstance(r, list) or len(r) != 3:
                return u.inv(tid, "invalid_input")
            if u.str_id(r[0], cap=40) is None:
                return u.inv(tid, "invalid_input")
            val = u.csv_int(r[1], 0, 10 ** 12)
            rent = u.csv_int(r[2], 0, 10 ** 12)
            if val is None or rent is None:
                return u.inv(tid, "invalid_input")
            if val <= 500000:
                kind = "low_value_straight_line"
                lc += 1
                lr += rent
                amount = rent
            else:
                kind = "capitalized_ifrs16"
                cc += 1
                cr += rent
                amount = 0
            out_rows.append({"new_value_cents": val, "classification": kind, "straight_line_annual_expense_cents": amount})
        return {
            "task_id": tid,
            "status": "valid",
            "cap_cents": 500000,
            "asset_count": len(out_rows),
            "low_value_count": lc,
            "capitalized_count": cc,
            "low_value_annual_rent_cents": lr,
            "capitalized_annual_rent_cents": cr,
            "all_low_value_exempt": cc == 0,
            "assets": out_rows,
        }

    def fn_check_ifrs_vs_asc(tid, d, u):
        req = ("payment_cents", "years", "rate_bp")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        if any((not isinstance(k, str)) or k not in ("payment_cents", "years", "rate_bp") for k in d):
            return u.inv(tid, "invalid_input")
        pay = u.int_in(d["payment_cents"], 1, 10 ** 12)
        yrs = u.int_in(d["years"], 1, 30)
        bp = u.int_in(d["rate_bp"], 0, 5000)
        if pay is None or yrs is None or bp is None:
            return u.inv(tid, "invalid_input")
        factor = 10000 + bp
        numerator = 0
        for idx in range(1, yrs + 1):
            numerator += pay * (10000 ** idx) * (factor ** (yrs - idx))
        exact = u.div_he(numerator, factor ** yrs)
        candidates = []
        for delta in range(0, 121):
            if delta == 0:
                candidates.append(exact)
            else:
                candidates.extend([exact - delta, exact + delta])
        initial = None
        for cand in candidates:
            if cand <= 0:
                continue
            bal = cand
            for _ in range(yrs):
                bal = bal + u.div_he(bal * bp, 10000) - pay
            if bal == 0:
                initial = cand
                break
        if initial is None:
            fallback = None
            for cand in candidates:
                if cand <= 0:
                    continue
                bal = cand
                for _ in range(yrs):
                    bal = bal + u.div_he(bal * bp, 10000) - pay
                err = abs(bal)
                if fallback is None or err < fallback[0]:
                    fallback = (err, cand)
            initial = fallback[1]
        rows = []
        ifrs_liab = initial
        asc_liab = initial
        ifrs_rou = initial
        asc_rou = initial
        per_dep = u.div_he(initial, yrs)
        sum_ie = 0
        sum_ii = 0
        sum_id = 0
        sum_ae = 0
        sum_ai = 0
        for yr in range(1, yrs + 1):
            int_i = u.div_he(ifrs_liab * bp, 10000)
            next_ifrs_liab = ifrs_liab + int_i - pay
            dep = ifrs_rou if yr == yrs else per_dep
            ifrs_rou = ifrs_rou - dep
            int_a = u.div_he(asc_liab * bp, 10000)
            asc_liab = asc_liab + int_a - pay
            rou_amort = pay - int_a
            asc_rou = asc_rou - rou_amort
            rows.append({
                "year": yr,
                "ifrs_ebitda_cents": 0,
                "ifrs_ebit_cents": -dep,
                "ifrs_interest_cents": int_i,
                "ifrs_depreciation_cents": dep,
                "ifrs_rou_closing_cents": ifrs_rou,
                "asc_ebitda_cents": -pay,
                "asc_ebit_cents": -pay,
                "asc_interest_cents": 0,
                "asc_depreciation_cents": 0,
                "asc_rou_amortization_cents": rou_amort,
                "asc_rou_closing_cents": asc_rou,
                "ebitda_difference_cents": pay,
                "ebit_difference_cents": pay - dep,
                "interest_difference_cents": int_i,
                "depreciation_difference_cents": dep,
                "rou_difference_cents": ifrs_rou - asc_rou,
            })
            sum_ie += -dep
            sum_ii += int_i
            sum_id += dep
            sum_ae += -pay
            ifrs_liab = next_ifrs_liab
        return {
            "task_id": tid,
            "status": "valid",
            "initial_liability_cents": initial,
            "initial_rou_cents": initial,
            "total_ifrs_ebitda_cents": 0,
            "total_ifrs_ebit_cents": sum_ie,
            "total_ifrs_interest_cents": sum_ii,
            "total_ifrs_depreciation_cents": sum_id,
            "total_asc_ebitda_cents": sum_ae,
            "total_asc_ebit_cents": sum_ae,
            "total_asc_interest_cents": 0,
            "total_asc_depreciation_cents": 0,
            "total_ebitda_difference_cents": 0 - sum_ae,
            "total_ebit_difference_cents": sum_ie - sum_ae,
            "total_interest_difference_cents": sum_ii,
            "total_depreciation_difference_cents": sum_id,
            "ending_ifrs_liability_cents": ifrs_liab,
            "ending_asc_liability_cents": asc_liab,
            "ending_rou_difference_cents": ifrs_rou - asc_rou,
            "schedule": rows,
        }

    def fn_check_lessor_direct(tid, d, u):
        req = ("payment_cents", "years", "carrying_cents", "rvg_cents", "rate_bp")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        if any((not isinstance(k, str)) or k not in ("payment_cents", "years", "carrying_cents", "rvg_cents", "rate_bp") for k in d):
            return u.inv(tid, "invalid_input")
        pay = u.int_in(d["payment_cents"], 1, 10 ** 12)
        yrs = u.int_in(d["years"], 1, 30)
        carry = u.int_in(d["carrying_cents"], 1, 10 ** 12)
        rvg = u.int_in(d["rvg_cents"], 1, 10 ** 12)
        bp0 = u.int_in(d["rate_bp"], 0, 5000)
        if pay is None or yrs is None or carry is None or rvg is None or bp0 is None:
            return u.inv(tid, "invalid_input")
        if carry > pay * yrs + rvg:
            return u.inv(tid, "invalid_input")
        rate0 = 10000 + bp0
        n0 = rvg * (10000 ** yrs)
        for idx in range(1, yrs + 1):
            n0 += pay * (10000 ** idx) * (rate0 ** (yrs - idx))
        pv0 = u.div_he(n0, rate0 ** yrs)
        low = 0
        high = 100000
        while low < high:
            mid = (low + high) // 2
            rate = 10000 + mid
            num = rvg * (10000 ** yrs)
            for idx in range(1, yrs + 1):
                num += pay * (10000 ** idx) * (rate ** (yrs - idx))
            if num > carry * (rate ** yrs):
                low = mid + 1
            else:
                high = mid
        choices = [low]
        if low > 0:
            choices.append(low - 1)
        if low < 100000:
            choices.append(low + 1)
        winner = None
        for rate_bp in sorted(choices):
            rate = 10000 + rate_bp
            num = rvg * (10000 ** yrs)
            for idx in range(1, yrs + 1):
                num += pay * (10000 ** idx) * (rate ** (yrs - idx))
            den = rate ** yrs
            gap = abs(num - carry * den)
            if winner is None or gap * winner[2] < winner[1] * den:
                winner = (rate_bp, gap, den)
        mod = winner[0]
        rows = []
        net_inv = carry
        finance_total = 0
        for idx in range(1, yrs + 1):
            resid = rvg if idx == yrs else 0
            fin_income = u.div_he(net_inv * mod, 10000) if idx < yrs else pay + resid - net_inv
            closing = net_inv + fin_income - pay - resid
            finance_total += fin_income
            rows.append({
                "year": idx,
                "opening_net_investment_cents": net_inv,
                "interest_income_cents": fin_income,
                "lease_payment_cents": pay,
                "residual_realized_cents": resid,
                "closing_net_investment_cents": closing,
            })
            net_inv = closing
        return {
            "task_id": tid,
            "status": "valid",
            "classification": "direct_financing_deferred_profit",
            "initial_pv_at_original_rate_cents": pv0,
            "deferred_selling_profit_cents": pv0 - carry,
            "initial_net_investment_cents": carry,
            "modified_implicit_rate_bp": mod,
            "gross_investment_cents": pay * yrs + rvg,
            "total_finance_income_cents": finance_total,
            "ending_net_investment_cents": net_inv,
            "schedule": rows,
        }

    def fn_check_lessor_operating(tid, d, u):
        req = ("rent_cents", "esc_bp", "free_months", "months", "idc_cents", "asset_cost_cents", "salvage_cents", "useful_months")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        if any((not isinstance(k, str)) or k not in set(req) for k in d):
            return u.inv(tid, "invalid_input")
        r0 = u.int_in(d["rent_cents"], 1, 10 ** 12)
        esc_bp = u.int_in(d["esc_bp"], 0, 5000)
        free_m = u.int_in(d["free_months"], 0, 120)
        term = u.int_in(d["months"], 1, 120)
        idc0 = u.int_in(d["idc_cents"], 0, 10 ** 12)
        cost0 = u.int_in(d["asset_cost_cents"], 1, 10 ** 12)
        salv = u.int_in(d["salvage_cents"], 0, 10 ** 12)
        life = u.int_in(d["useful_months"], 1, 360)
        if r0 is None or esc_bp is None or free_m is None or term is None or idc0 is None or cost0 is None or salv is None or life is None:
            return u.inv(tid, "invalid_input")
        if free_m > term or salv > cost0:
            return u.inv(tid, "invalid_input")
        rents = []
        level = r0
        contract_total = 0
        for month in range(1, term + 1):
            if month > 1 and (month - 1) % 12 == 0:
                level = u.div_he(level * (10000 + esc_bp), 10000)
            got = 0 if month <= free_m else level
            contract_total += got
            rents.append(got)
        sl_base = u.div_he(contract_total, term)
        idc_base = u.div_he(idc0, term)
        dep_base = u.div_he(cost0 - salv, life)
        dep_left = cost0 - salv
        nbv = cost0
        defer_bal = 0
        sl_total = 0
        idc_total = 0
        dep_total = 0
        rows = []
        for month in range(1, term + 1):
            sl_amt = contract_total - sl_base * (term - 1) if month == term else sl_base
            idc_amt = idc0 - idc_base * (term - 1) if month == term else idc_base
            if month <= life:
                dep_amt = dep_left if month == life else dep_base
            else:
                dep_amt = 0
            dep_left = dep_left - dep_amt
            nbv = nbv - dep_amt
            defer_bal = defer_bal + rents[month - 1] - sl_amt
            net_amt = sl_amt - idc_amt - dep_amt
            sl_total += sl_amt
            idc_total += idc_amt
            dep_total += dep_amt
            rows.append({
                "month": month,
                "cash_rent_cents": rents[month - 1],
                "straight_line_income_cents": sl_amt,
                "idc_amortization_cents": idc_amt,
                "depreciation_cents": dep_amt,
                "net_income_cents": net_amt,
                "deferred_rent_balance_cents": defer_bal,
                "asset_nbv_closing_cents": nbv,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "classification": "operating_lease_straight_line",
            "total_contract_rent_cents": contract_total,
            "straight_line_monthly_income_cents": sl_base,
            "total_straight_line_income_cents": sl_total,
            "idc_amortization_total_cents": idc_total,
            "asset_depreciation_over_lease_cents": dep_total,
            "total_expenses_cents": idc_total + dep_total,
            "net_lease_income_cents": sl_total - idc_total - dep_total,
            "ending_deferred_rent_balance_cents": defer_bal,
            "ending_asset_nbv_cents": nbv,
            "schedule": rows,
        }

    def fn_check_lessor_sales(tid, d, u):
        req = ("payment_cents", "years", "rate_bp", "ugr_cents", "carrying_cents")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        if any((not isinstance(k, str)) or k not in ("payment_cents", "years", "rate_bp", "ugr_cents", "carrying_cents") for k in d):
            return u.inv(tid, "invalid_input")
        pay = u.int_in(d["payment_cents"], 1, 10 ** 12)
        yrs = u.int_in(d["years"], 1, 30)
        bp = u.int_in(d["rate_bp"], 0, 5000)
        ugr = u.int_in(d["ugr_cents"], 0, 10 ** 12)
        carry = u.int_in(d["carrying_cents"], 1, 10 ** 12)
        if pay is None or yrs is None or bp is None or ugr is None or carry is None:
            return u.inv(tid, "invalid_input")
        factor = 10000 + bp
        pay_n = 0
        for idx in range(1, yrs + 1):
            pay_n += pay * (10000 ** idx) * (factor ** (yrs - idx))
        denom = factor ** yrs
        pv_pay = u.div_he(pay_n, denom)
        pv_res = u.div_he(ugr * (10000 ** yrs), denom)
        net = pv_pay + pv_res
        rows = []
        bal = net
        fin_sum = 0
        for idx in range(1, yrs + 1):
            residual = ugr if idx == yrs else 0
            income = u.div_he(bal * bp, 10000) if idx < yrs else pay + residual - bal
            end = bal + income - pay - residual
            fin_sum += income
            rows.append({
                "year": idx,
                "opening_net_investment_cents": bal,
                "finance_income_cents": income,
                "lease_payment_cents": pay,
                "residual_realized_cents": residual,
                "closing_net_investment_cents": end,
            })
            bal = end
        return {
            "task_id": tid,
            "status": "valid",
            "classification": "sales_type_lease",
            "effective_interest_rate_bp": bp,
            "present_value_payments_cents": pv_pay,
            "present_value_unguaranteed_residual_cents": pv_res,
            "initial_net_investment_cents": net,
            "day1_selling_profit_cents": net - carry,
            "gross_lease_receipts_cents": pay * yrs + ugr,
            "total_finance_income_cents": fin_sum,
            "ending_net_investment_cents": bal,
            "schedule": rows,
        }

    CHECK_FNS = {
        "fin-lease-ifrs16-low-value-it": fn_check_low_value,
        "fin-lease-ifrs16-vs-asc842-diff": fn_check_ifrs_vs_asc,
        "fin-lease-lessor-direct-fin": fn_check_lessor_direct,
        "fin-lease-lessor-operating-rev": fn_check_lessor_operating,
        "fin-lease-lessor-sales-type": fn_check_lessor_sales,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Quarterly customer purchases + retro volume tiers to credit-memo true-up": "fin-ar-retro-volume-rebate-ar",
  "Licensee reported sales vs audit POS unit table to underpaid royalty + int": "fin-ar-royalty-audit-underpay",
  "Daily active seat telemetry + contracted base + burst cap to overage invoice": "fin-ar-saas-burst-seat-overage",
  "Shared project invoice + co-payer percentage matrix to cent-exact split bills": "fin-ar-split-payer-invoice-gen",
  "Subscription pause/resume timestamps + billed end date to shifted rev sched": "fin-ar-sub-pause-end-date-shift",
  "Mineral/timber reserve cost basis, extracted units & gross rev to depletion": "fin-fa-mineral-depletion-calc",
  "Non-monetary equipment exchange (+/- commercial substance + boot) to JE": "fin-fa-nonmonetary-swap-845",
  "Monthly capex additions under mid-month, half-year & exact-day rules": "fin-fa-partial-year-conv-diff",
  "Refinery/vessel dry-dock turnaround costs under deferral vs direct-exp": "fin-fa-plant-turnaround-maint",
  "Aviation/industrial rotable spare parts vs consumables to FA vs inventory": "fin-fa-rotable-spare-parts-pool",
  "Qualified capex additions + Sec 179 phaseout + bonus % to Yr-1 tax dep": "fin-fa-sec179-bonus-cap-yr1",
  "Business vehicle cost, business-use % & GVWR >6000 lbs to Sec 280F cap": "fin-fa-sec280f-luxury-auto-cap",
  "Asset cost, salvage & useful life to SYD & DDB-with-optimal-SL-switch": "fin-fa-syd-and-ddb-switch-sl",
  "Repair/improvement invoices vs IRS Tangible Prop Regs ($2,500/BAR) test": "fin-fa-tangible-prop-2500-safe",
  "Machine cost, salvage, rated hours/miles & monthly usage log to UOP dep": "fin-fa-units-of-production-dep",
  "IT laptop/tablet fleet leases + unit new-value vs $5k cap to IFRS 16": "fin-lease-ifrs16-low-value-it",
  "Lessee contract under IFRS 16 vs US GAAP ASC 842 operating lease bridge": "fin-lease-ifrs16-vs-asc842-diff",
  "Lessor direct-financing lease + deferred selling profit to net inv sched": "fin-lease-lessor-direct-fin",
  "Lessor operating lease escalations + IDC + asset dep to rental income": "fin-lease-lessor-operating-rev",
  "Lessor equipment lease + unguaranteed residual + carrying cost to profit": "fin-lease-lessor-sales-type"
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
    if len(st) <= 30 and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.split("\n")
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
    body = lines[2:] if len(lines) >= 2 else []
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
        return ["FIX: bad JSON."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: bad JSON."]
    if type(out) is not dict:
        return ["FIX: bad JSON."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if wf_bad not in VERIFIERS:
                return [f"FIX: unknown workflow '{wf_bad}'. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return [f"FIX: wrong workflow '{tid}'; match the Subject line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        return ["FIX: extracted fields disagree with the request memo. Check every field name, integer, boolean, list, and string value."]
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
