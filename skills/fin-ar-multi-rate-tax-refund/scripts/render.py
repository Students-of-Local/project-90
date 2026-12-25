#!/usr/bin/env python3
"""Deterministic renderer for fin-ar-multi-rate-tax-refund."""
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

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50, min_rows: int = 0) -> list[list[str]] | None:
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
    if len(rows) < min_rows + 1 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "fin-ar-multi-rate-tax-refund": "fin-ar-multi-rate-tax-refund",
  "fin-ar-oem-warranty-backcharge": "fin-ar-oem-warranty-backcharge",
  "fin-ar-overpay-refund-batch": "fin-ar-overpay-refund-batch",
  "fin-ar-retail-pct-rent-overage": "fin-ar-retail-pct-rent-overage",
  "fin-ar-retainer-deplete-overage": "fin-ar-retainer-deplete-overage",
  "fin-gl-stripe-connect-dest-je": "fin-gl-stripe-connect-dest-je",
  "fin-gl-stripe-dispute-reserve": "fin-gl-stripe-dispute-reserve",
  "fin-gl-sublease-net-inv-asc842": "fin-gl-sublease-net-inv-asc842",
  "fin-gl-subsidiary-coa-mapping": "fin-gl-subsidiary-coa-mapping",
  "fin-gl-suspense-clearing-audit": "fin-gl-suspense-clearing-audit",
  "fin-tax-vat-partial-exemption": "fin-tax-vat-partial-exemption",
  "fin-tax-w2-w3-4q-941-recon": "fin-tax-w2-w3-4q-941-recon",
  "fin-tax-w4-pub15t-withholding": "fin-tax-w4-pub15t-withholding",
  "fin-tax-wa-cares-ltc-exempt": "fin-tax-wa-cares-ltc-exempt",
  "fin-tax-worker-abc-20factor": "fin-tax-worker-abc-20factor",
  "payroll-register-verify": "payroll-register-verify",
  "sales-tax-nexus-rollup": "sales-tax-nexus-rollup",
  "stripe-payout-reconcile": "stripe-payout-reconcile",
  "trial-balance-check": "trial-balance-check"
}
REQ_FIELDS = {
  "fin-ar-multi-rate-tax-refund": [
    "refund_cents",
    "taxable_cents",
    "exempt_cents",
    "state_tax_cents",
    "county_tax_cents",
    "city_tax_cents"
  ],
  "fin-ar-oem-warranty-backcharge": [
    "labor_minutes",
    "oem_labor_rate_cents",
    "parts_cost_cents",
    "parts_markup_bps"
  ],
  "fin-ar-overpay-refund-batch": [
    "items"
  ],
  "fin-ar-retail-pct-rent-overage": [
    "breakpoint_cents",
    "overage_bps",
    "sales"
  ],
  "fin-ar-retainer-deplete-overage": [
    "retainer_cents",
    "hourly_rate_cents",
    "entries"
  ],
  "fin-gl-stripe-connect-dest-je": [
    "payouts"
  ],
  "fin-gl-stripe-dispute-reserve": [
    "opening_reserve",
    "closing_reserve",
    "events"
  ],
  "fin-gl-sublease-net-inv-asc842": [
    "fair_value",
    "carrying_value",
    "rou",
    "sublease_pv"
  ],
  "fin-gl-subsidiary-coa-mapping": [
    "rows",
    "pre_net_income",
    "post_net_income"
  ],
  "fin-gl-suspense-clearing-audit": [
    "as_of",
    "accounts",
    "items"
  ],
  "fin-tax-vat-partial-exemption": [
    "taxable_supplies",
    "exempt_supplies",
    "residual_input_vat",
    "de_minimis_cap"
  ],
  "fin-tax-w2-w3-4q-941-recon": [
    "q1",
    "q2",
    "q3",
    "q4",
    "w1",
    "w2",
    "w3",
    "w4",
    "w5",
    "w6",
    "sh",
    "gtl",
    "hsa"
  ],
  "fin-tax-w4-pub15t-withholding": [
    "wages",
    "periods",
    "pre_tax",
    "step2",
    "step3",
    "step4"
  ],
  "fin-tax-wa-cares-ltc-exempt": [
    "wages",
    "exempt",
    "letter_date",
    "pay_date"
  ],
  "fin-tax-worker-abc-20factor": [
    "control",
    "usual_course",
    "independent_trade"
  ],
  "payroll-register-verify": [
    "j_gross",
    "j_fica",
    "j_futa",
    "j_suta",
    "j_ded",
    "j_net",
    "rows"
  ],
  "sales-tax-nexus-rollup": [
    "rows"
  ],
  "stripe-payout-reconcile": [
    "rows"
  ],
  "trial-balance-check": [
    "rows"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-ar-multi-rate-tax-refund": [
    "city_tax_cents",
    "county_tax_cents",
    "exempt_cents",
    "refund_cents",
    "state_tax_cents",
    "taxable_cents"
  ],
  "fin-ar-oem-warranty-backcharge": [
    "labor_minutes",
    "oem_labor_rate_cents",
    "parts_cost_cents",
    "parts_markup_bps"
  ],
  "fin-ar-overpay-refund-batch": [
    "items",
    "items_csv"
  ],
  "fin-ar-retail-pct-rent-overage": [
    "breakpoint_cents",
    "overage_bps",
    "sales",
    "sales_csv"
  ],
  "fin-ar-retainer-deplete-overage": [
    "entries",
    "hourly_rate_cents",
    "retainer_cents"
  ],
  "fin-gl-stripe-connect-dest-je": [
    "payouts",
    "payouts_csv"
  ],
  "fin-gl-stripe-dispute-reserve": [
    "closing_reserve",
    "events",
    "events_csv",
    "opening_reserve"
  ],
  "fin-gl-sublease-net-inv-asc842": [
    "carrying_value",
    "fair_value",
    "rou",
    "sublease_pv"
  ],
  "fin-gl-subsidiary-coa-mapping": [
    "post_net_income",
    "pre_net_income",
    "rows"
  ],
  "fin-gl-suspense-clearing-audit": [
    "accounts",
    "as_of",
    "items"
  ],
  "fin-tax-vat-partial-exemption": [
    "de_minimis_cap",
    "exempt_supplies",
    "residual_input_vat",
    "taxable_supplies"
  ],
  "fin-tax-w2-w3-4q-941-recon": [
    "gtl",
    "hsa",
    "q1",
    "q2",
    "q3",
    "q4",
    "sh",
    "w1",
    "w2",
    "w3",
    "w4",
    "w5",
    "w6"
  ],
  "fin-tax-w4-pub15t-withholding": [
    "periods",
    "pre_tax",
    "step2",
    "step3",
    "step4",
    "wages"
  ],
  "fin-tax-wa-cares-ltc-exempt": [
    "exempt",
    "letter_date",
    "pay_date",
    "wages"
  ],
  "fin-tax-worker-abc-20factor": [
    "control",
    "independent_trade",
    "usual_course"
  ],
  "payroll-register-verify": [
    "j_ded",
    "j_fica",
    "j_futa",
    "j_gross",
    "j_net",
    "j_suta",
    "rows",
    "rows_csv"
  ],
  "sales-tax-nexus-rollup": [
    "rows",
    "rows_csv"
  ],
  "stripe-payout-reconcile": [
    "rows",
    "rows_csv"
  ],
  "trial-balance-check": [
    "rows",
    "rows_csv"
  ]
}.items()}
CSV_MODES = {
  "fin-ar-overpay-refund-batch": [
    "items",
    "items_csv"
  ],
  "fin-ar-retail-pct-rent-overage": [
    "sales",
    "sales_csv"
  ],
  "fin-gl-stripe-connect-dest-je": [
    "payouts",
    "payouts_csv"
  ],
  "fin-gl-stripe-dispute-reserve": [
    "events",
    "events_csv"
  ],
  "payroll-register-verify": [
    "rows",
    "rows_csv"
  ],
  "sales-tax-nexus-rollup": [
    "rows",
    "rows_csv"
  ],
  "stripe-payout-reconcile": [
    "rows",
    "rows_csv"
  ],
  "trial-balance-check": [
    "rows",
    "rows_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        canon = cf if cf in req else jf
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(canon)
        elif jf not in payload or payload[jf] is None:
            miss.append(canon)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def render_tax_refund(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        vals = []
        for k in ("refund_cents", "taxable_cents", "exempt_cents",
                  "state_tax_cents", "county_tax_cents", "city_tax_cents"):
            v = u.int_in(d.get(k), 0, 10**12)
            if v is None:
                return u.inv(tid, "bad_rows")
            vals.append(v)
        refund, taxable, exempt, st, co, ci = vals
        gross = taxable + exempt
        tax = st + co + ci
        total = gross + tax
        if total == 0:
            if refund != 0:
                return u.inv(tid, "bad_rows")
            return {
                "task_id": tid, "status": "valid",
                "taxable_refund_cents": 0, "exempt_refund_cents": 0,
                "state_credit_cents": 0, "county_credit_cents": 0,
                "city_credit_cents": 0, "total_tax_credit_cents": 0,
                "refund_total_cents": 0,
            }
        if refund > total:
            return u.inv(tid, "bad_rows")
        tax_credit = u.div_he(refund * tax, total)
        sales_refund = refund - tax_credit
        taxable_refund = u.div_he(sales_refund * taxable, gross) if gross > 0 else 0
        exempt_refund = sales_refund - taxable_refund
        if tax > 0:
            state_credit = u.div_he(tax_credit * st, tax)
            rem = tax_credit - state_credit
            cc = co + ci
            county_credit = u.div_he(rem * co, cc) if cc > 0 else 0
            city_credit = rem - county_credit
        else:
            state_credit = county_credit = city_credit = 0
        return {
            "task_id": tid, "status": "valid",
            "taxable_refund_cents": taxable_refund,
            "exempt_refund_cents": exempt_refund,
            "state_credit_cents": state_credit,
            "county_credit_cents": county_credit,
            "city_credit_cents": city_credit,
            "total_tax_credit_cents": tax_credit,
            "refund_total_cents": refund,
        }

    def render_warranty_claim(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        mins = u.int_in(d.get("labor_minutes"), 0, 10**9)
        rate = u.int_in(d.get("oem_labor_rate_cents"), 0, 10**9)
        cost = u.int_in(d.get("parts_cost_cents"), 0, 10**12)
        bps = u.int_in(d.get("parts_markup_bps"), 0, 10000)
        if mins is None or rate is None or cost is None or bps is None:
            return u.inv(tid, "bad_rows")
        labor = u.div_he(mins * rate, 60)
        parts = u.div_he(cost * (10000 + bps), 10000)
        return {
            "task_id": tid, "status": "valid",
            "labor_cents": labor,
            "parts_cents": parts,
            "total_claim_cents": labor + parts,
        }

    def render_overpay_refund(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        hdr = ("customer_id", "credit_cents", "age_days", "cash", "has_open_debit")
        parsed = []
        if "items_csv" in d:
            rows = u.parse_csv(d.get("items_csv"), hdr, 50)
            if rows is None:
                return u.inv(tid, "bad_rows")
            for row in rows:
                cid = u.str_id(row[0])
                cc = u.csv_int(row[1], 0, 10**12)
                age = u.csv_int(row[2], 0, 100000)
                cash = u.csv_bool(row[3])
                od = u.csv_bool(row[4])
                if cid is None or cc is None or age is None or cash is None or od is None:
                    return u.inv(tid, "bad_rows")
                parsed.append((cid, cc, age, cash, od))
        else:
            items = d.get("items")
            if type(items) is not list or len(items) > 50:
                return u.inv(tid, "bad_rows")
            for row in items:
                if type(row) is not dict or row.keys() != set(hdr):
                    return u.inv(tid, "bad_rows")
                cid = u.str_id(row.get("customer_id"))
                cc = u.int_in(row.get("credit_cents"), 0, 10**12)
                age = u.int_in(row.get("age_days"), 0, 100000)
                cash = row.get("cash")
                od = row.get("has_open_debit")
                if cid is None or cc is None or age is None:
                    return u.inv(tid, "bad_rows")
                if type(cash) is not bool or type(od) is not bool:
                    return u.inv(tid, "bad_rows")
                parsed.append((cid, cc, age, cash, od))
        seen = set()
        refunds = []
        total = 0
        for cid, cc, age, cash, od in parsed:
            if cid in seen:
                return u.inv(tid, "bad_rows")
            seen.add(cid)
            if cash and not od and age > 30 and cc > 0:
                refunds.append({"customer_id": cid, "refund_cents": cc})
                total += cc
        refunds.sort(key=lambda x: x["customer_id"])
        return {
            "task_id": tid, "status": "valid",
            "refund_count": len(refunds),
            "total_refund_cents": total,
            "refunds": refunds,
        }

    def render_pct_rent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        bp = u.int_in(d.get("breakpoint_cents"), 0, 10**12)
        bps = u.int_in(d.get("overage_bps"), 0, 10000)
        if bp is None or bps is None:
            return u.inv(tid, "bad_rows")
        hdr = ("tenant_id", "sales_cents")
        totals = {}
        if "sales_csv" in d:
            rows = u.parse_csv(d.get("sales_csv"), hdr, 50)
            if rows is None:
                return u.inv(tid, "bad_rows")
            for row in rows:
                tidn = u.str_id(row[0])
                sales = u.csv_int(row[1], 0, 10**12)
                if tidn is None or sales is None:
                    return u.inv(tid, "bad_rows")
                totals[tidn] = totals.get(tidn, 0) + sales
        else:
            sales_rows = d.get("sales")
            if type(sales_rows) is not list or len(sales_rows) > 50:
                return u.inv(tid, "bad_rows")
            for row in sales_rows:
                if type(row) is not dict or row.keys() != set(hdr):
                    return u.inv(tid, "bad_rows")
                tidn = u.str_id(row.get("tenant_id"))
                sales = u.int_in(row.get("sales_cents"), 0, 10**12)
                if tidn is None or sales is None:
                    return u.inv(tid, "bad_rows")
                totals[tidn] = totals.get(tidn, 0) + sales
        tenants = []
        grand = 0
        for tidn in sorted(totals):
            ytd = totals[tidn]
            excess = ytd - bp if ytd > bp else 0
            rent = u.div_he(excess * bps, 10000)
            tenants.append({
                "tenant_id": tidn,
                "ytd_sales_cents": ytd,
                "excess_cents": excess,
                "pct_rent_cents": rent,
            })
            grand += rent
        return {
            "task_id": tid, "status": "valid",
            "tenants": tenants,
            "total_pct_rent_cents": grand,
        }

    def render_retainer_draw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        ret = u.int_in(d.get("retainer_cents"), 0, 10**12)
        rate = u.int_in(d.get("hourly_rate_cents"), 0, 10**9)
        entries = d.get("entries")
        if ret is None or rate is None or type(entries) is not list or len(entries) > 50:
            return u.inv(tid, "bad_rows")
        remaining = ret
        applied = 0
        approved_total = 0
        for entry in entries:
            if type(entry) is not dict or entry.keys() != {"approved", "kind", "value"}:
                return u.inv(tid, "bad_rows")
            approved = entry.get("approved")
            kind = entry.get("kind")
            val = u.int_in(entry.get("value"), 0, 10**12)
            if type(approved) is not bool or type(kind) is not str or val is None:
                return u.inv(tid, "bad_rows")
            if kind not in ("time", "expense"):
                return u.inv(tid, "bad_rows")
            if not approved:
                continue
            cost = u.div_he(val * rate, 60) if kind == "time" else val
            approved_total += cost
            if remaining >= cost:
                remaining -= cost
                applied += cost
            else:
                applied += remaining
                remaining = 0
        overage = approved_total - applied
        return {
            "task_id": tid, "status": "valid",
            "retainer_applied_cents": applied,
            "overage_cents": overage,
            "remaining_retainer_cents": remaining,
            "approved_total_cents": approved_total,
        }

    RENDER_FNS = {
        "fin-ar-multi-rate-tax-refund": render_tax_refund,
        "fin-ar-oem-warranty-backcharge": render_warranty_claim,
        "fin-ar-overpay-refund-batch": render_overpay_refund,
        "fin-ar-retail-pct-rent-overage": render_pct_rent,
        "fin-ar-retainer-deplete-overage": render_retainer_draw,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_stripe_connect(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        j = d.get("payouts")
        c = d.get("payouts_csv")
        rows = []
        if j is not None:
            if not isinstance(j, list) or not 1 <= len(j) <= 50:
                return u.inv(tid, "bad_input")
            for r in j:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                v = [u.int_in(r.get(k), 0, 10**12) for k in ("gross", "app_fee", "stripe_fee", "connected", "net")]
                if any(x is None for x in v):
                    return u.inv(tid, "bad_input")
                rows.append(v)
        elif c is not None:
            if not isinstance(c, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(c, ("gross", "app_fee", "stripe_fee", "connected", "net"), max_rows=50, min_rows=1)
            if parsed is None or not 1 <= len(parsed) <= 50:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "bad_input")
                v = [u.csv_int(x, 0, 10**12) for x in r]
                if any(x is None for x in v):
                    return u.inv(tid, "bad_input")
                rows.append(v)
        else:
            return u.need(tid, ["payouts"])
        t = [0, 0, 0, 0, 0]
        for g, a, s, cc, n in rows:
            if g != a + s + cc + n:
                return u.inv(tid, "bad_input")
            t[0] += g
            t[1] += a
            t[2] += s
            t[3] += cc
            t[4] += n
        return {"task_id": tid, "status": "valid", "total_gross": t[0], "total_app_fee": t[1],
                "total_stripe_fee": t[2], "total_connected": t[3], "total_net": t[4]}

    def fn_render_stripe_dispute(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        o_raw = d.get("opening_reserve")
        c_raw = d.get("closing_reserve")
        ev_raw = d.get("events")
        ec_raw = d.get("events_csv")
        if o_raw is None:
            miss.append("opening_reserve")
        if c_raw is None:
            miss.append("closing_reserve")
        if ev_raw is None and ec_raw is None:
            miss.append("events")
        if miss:
            return u.need(tid, miss)
        o = u.int_in(o_raw, 0, 10**15)
        c = u.int_in(c_raw, 0, 10**15)
        if o is None or c is None:
            return u.inv(tid, "bad_input")
        evs = []
        if ev_raw is not None:
            if not isinstance(ev_raw, list) or not 1 <= len(ev_raw) <= 100:
                return u.inv(tid, "bad_input")
            for e in ev_raw:
                if not isinstance(e, dict):
                    return u.inv(tid, "bad_input")
                k = e.get("kind")
                a = u.int_in(e.get("amount"), 0, 10**12)
                if not isinstance(k, str) or k not in ("opened", "won") or a is None:
                    return u.inv(tid, "bad_input")
                evs.append((k, a))
        else:
            if not isinstance(ec_raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(ec_raw, ("kind", "amount"), max_rows=100, min_rows=1)
            if parsed is None or not 1 <= len(parsed) <= 100:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_input")
                k = r[0]
                a = u.csv_int(r[1], 0, 10**12)
                if not isinstance(k, str) or k not in ("opened", "won") or a is None:
                    return u.inv(tid, "bad_input")
                evs.append((k, a))
        opened = won = count = 0
        for k, a in evs:
            if k == "opened":
                opened += a
                count += 1
            else:
                won += a
        fees = 1500 * count
        expected = o + opened + fees - won
        if expected != c:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "opening_reserve": o, "closing_reserve": c,
                "opened_total": opened, "won_total": won, "dispute_fees": fees, "net_change": expected - o}

    def fn_render_sublease(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("fair_value", "carrying_value", "rou", "sublease_pv")
        miss = [k for k in keys if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        fv = u.int_in(d.get("fair_value"), 1, 10**15)
        cv = u.int_in(d.get("carrying_value"), 0, 10**15)
        rou = u.int_in(d.get("rou"), 0, 10**15)
        pv = u.int_in(d.get("sublease_pv"), 0, 10**15)
        if fv is None or cv is None or rou is None or pv is None:
            return u.inv(tid, "bad_input")
        if pv * 10 >= fv * 9:
            cls = "sales_type" if pv >= cv else "direct_financing"
        else:
            cls = "operating"
        financed = cls != "operating"
        return {"task_id": tid, "status": "valid", "classification": cls,
                "rou_derecognized": rou if financed else 0,
                "net_investment": pv if financed else 0,
                "gain_loss": pv - cv if cls == "sales_type" else 0}

    def fn_render_coa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("rows") is None:
            miss.append("rows")
        if d.get("pre_net_income") is None:
            miss.append("pre_net_income")
        if d.get("post_net_income") is None:
            miss.append("post_net_income")
        if miss:
            return u.need(tid, miss)
        rows = d.get("rows")
        if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
            return u.inv(tid, "bad_input")
        pre = u.int_in(d.get("pre_net_income"), -10**15, 10**15)
        post = u.int_in(d.get("post_net_income"), -10**15, 10**15)
        if pre is None or post is None:
            return u.inv(tid, "bad_input")
        codes = []
        parents = []
        td = tc = 0
        for r in rows:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            code = u.str_id(r.get("code"), 80)
            parent = u.str_id(r.get("parent"), 80)
            deb = u.int_in(r.get("debit"), 0, 10**15)
            cre = u.int_in(r.get("credit"), 0, 10**15)
            if code is None or parent is None or deb is None or cre is None or not code or not parent:
                return u.inv(tid, "bad_input")
            codes.append(code)
            parents.append(parent)
            td += deb
            tc += cre
        if len(set(codes)) != len(rows) or len(set(parents)) != len(rows):
            return u.inv(tid, "bad_input")
        if td != tc or pre != post:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "accounts_mapped": len(rows),
                "total_debit": td, "total_credit": tc, "pre_net_income": pre, "post_net_income": post}

    def fn_render_suspense(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("as_of") is None:
            miss.append("as_of")
        if d.get("accounts") is None:
            miss.append("accounts")
        if d.get("items") is None:
            miss.append("items")
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_input")
        accounts = d.get("accounts")
        items = d.get("items")
        if not isinstance(accounts, list) or len(accounts) > 100:
            return u.inv(tid, "bad_input")
        if not isinstance(items, list) or len(items) > 100:
            return u.inv(tid, "bad_input")
        nonzero = set()
        for a in accounts:
            if not isinstance(a, dict):
                return u.inv(tid, "bad_input")
            name = u.str_id(a.get("name"), 80)
            bal = u.int_in(a.get("balance"), -10**15, 10**15)
            if name is None or bal is None or not name:
                return u.inv(tid, "bad_input")
            if bal != 0:
                nonzero.add(name)
        stale = set()
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            iid = u.str_id(it.get("id"), 80)
            dt = u.parse_date(it.get("date"))
            deb = u.int_in(it.get("debit"), 0, 10**15)
            cre = u.int_in(it.get("credit"), 0, 10**15)
            cleared = it.get("cleared")
            if iid is None or dt is None or deb is None or cre is None or not isinstance(cleared, bool) or not iid:
                return u.inv(tid, "bad_input")
            if not cleared and (as_of - dt).days > 30:
                stale.add(iid)
        nz_list = sorted(nonzero)
        st_list = sorted(stale)
        return {"task_id": tid, "status": "valid", "nonzero_accounts": nz_list,
                "stale_items": st_list, "nonzero_count": len(nz_list), "stale_count": len(st_list)}

    RENDER_FNS = {
        "fin-gl-stripe-connect-dest-je": fn_render_stripe_connect,
        "fin-gl-stripe-dispute-reserve": fn_render_stripe_dispute,
        "fin-gl-sublease-net-inv-asc842": fn_render_sublease,
        "fin-gl-subsidiary-coa-mapping": fn_render_coa,
        "fin-gl-suspense-clearing-audit": fn_render_suspense,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_vat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("taxable_supplies", "exempt_supplies", "residual_input_vat", "de_minimis_cap")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        t = u.int_in(d.get("taxable_supplies"), 0, 10**12)
        e = u.int_in(d.get("exempt_supplies"), 0, 10**12)
        r = u.int_in(d.get("residual_input_vat"), 0, 10**12)
        cap = u.int_in(d.get("de_minimis_cap"), 0, 10**12)
        if t is None or e is None or r is None or cap is None:
            return u.inv(tid, "bad_input")
        total = t + e
        if total <= 0:
            return u.inv(tid, "bad_input")
        pct = (t * 100 + total - 1) // total
        de_min = r <= cap and e * 2 <= total
        reclaim = r if de_min else u.div_he(r * pct, 100)
        return {"task_id": tid, "status": "valid", "recoverable_pct": pct,
                "de_minimis_applies": de_min, "reclaimable_vat": reclaim,
                "unrecoverable_vat": r - reclaim}

    def fn_render_w2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("q1", "q2", "q3", "q4", "w1", "w2", "w3", "w4", "w5", "w6", "sh", "gtl", "hsa")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        v = {}
        for k in req:
            x = u.int_in(d.get(k), 0, 10**12)
            if x is None:
                return u.inv(tid, "bad_input")
            v[k] = x
        total = v["q1"] + v["q2"] + v["q3"] + v["q4"]
        box1_exp = total + v["sh"] + v["gtl"] - v["hsa"]
        fica_exp = total + v["gtl"] - v["hsa"]
        ss_exp = u.div_he(v["w3"] * 62, 1000)
        med_exp = u.div_he(v["w5"] * 145, 10000)
        box1_diff = v["w1"] - box1_exp
        fica_diff = v["w3"] - fica_exp
        med_wage_diff = v["w5"] - fica_exp
        ss_diff = v["w4"] - ss_exp
        med_diff = v["w6"] - med_exp
        tied = box1_diff == 0 and fica_diff == 0 and med_wage_diff == 0 and ss_diff == 0 and med_diff == 0
        return {"task_id": tid, "status": "valid", "total_941": total,
                "box1_diff": box1_diff, "fica_wage_diff": fica_diff,
                "medicare_wage_diff": med_wage_diff, "box2_withheld": v["w2"],
                "ss_tax_diff": ss_diff, "medicare_tax_diff": med_diff, "tied_out": tied}

    def fn_render_w4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("wages", "periods", "pre_tax", "step2", "step3", "step4")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        wages = u.int_in(d.get("wages"), 0, 10**12)
        periods = u.int_in(d.get("periods"), 1, 60)
        pre_tax = u.int_in(d.get("pre_tax"), 0, 10**12)
        step3 = u.int_in(d.get("step3"), 0, 10**12)
        step4 = u.int_in(d.get("step4"), 0, 10**12)
        step2 = d.get("step2")
        if wages is None or periods is None or pre_tax is None or step3 is None or step4 is None:
            return u.inv(tid, "bad_input")
        if type(step2) is not bool:
            return u.inv(tid, "bad_input")
        if periods not in (1, 2, 4, 12, 24, 26, 52) or pre_tax > wages:
            return u.inv(tid, "bad_input")
        annual_wages = (wages - pre_tax) * periods
        deduction = 750000 if step2 else 1500000
        taxable = annual_wages - deduction
        if taxable < 0:
            taxable = 0
        limits = [1192500, 4847500, 10335000, 19730000, 25052500, 62635000]
        rates = (10, 12, 22, 24, 32, 35)
        if step2:
            limits = [x // 2 for x in limits]
        tax = 0
        prev = 0
        for i in range(6):
            if taxable > prev:
                top = limits[i]
                slice_amt = (taxable if taxable < top else top) - prev
                if slice_amt > 0:
                    tax += u.div_he(slice_amt * rates[i], 100)
            prev = limits[i]
            if taxable <= prev:
                break
        if taxable > limits[5]:
            tax += u.div_he((taxable - limits[5]) * 37, 100)
        tax -= step3
        if tax < 0:
            tax = 0
        per_period = u.div_he(tax, periods) + step4
        return {"task_id": tid, "status": "valid", "annual_wages": annual_wages,
                "taxable_wages": taxable, "annual_tax": tax,
                "withholding_per_period": per_period, "periods": periods}

    def fn_render_wa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("wages", "exempt", "letter_date", "pay_date")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        wages = u.int_in(d.get("wages"), 0, 10**12)
        exempt = d.get("exempt")
        ld = u.parse_date(d.get("letter_date"))
        pd = u.parse_date(d.get("pay_date"))
        if wages is None or type(exempt) is not bool or ld is None or pd is None:
            return u.inv(tid, "bad_input")
        applied = exempt and ld <= pd
        wh = 0 if applied else u.div_he(wages * 58, 10000)
        return {"task_id": tid, "status": "valid", "withholding": wh,
                "exempt_applied": applied, "rate_bps": 58}

    def fn_render_abc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("control", "usual_course", "independent_trade")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        control = d.get("control")
        usual = d.get("usual_course")
        indep = d.get("independent_trade")
        if type(control) is not bool or type(usual) is not bool or type(indep) is not bool:
            return u.inv(tid, "bad_input")
        a = not control
        b = not usual
        c = indep
        fails = (0 if a else 1) + (0 if b else 1) + (0 if c else 1)
        return {"task_id": tid, "status": "valid", "prong_a": a, "prong_b": b,
                "prong_c": c, "fail_count": fails, "misclassified": fails > 0}

    RENDER_FNS = {
        "fin-tax-vat-partial-exemption": fn_render_vat,
        "fin-tax-w2-w3-4q-941-recon": fn_render_w2,
        "fin-tax-w4-pub15t-withholding": fn_render_w4,
        "fin-tax-wa-cares-ltc-exempt": fn_render_wa,
        "fin-tax-worker-abc-20factor": fn_render_abc,
    }
    return RENDER_FNS


def _init_b3():
    def fn_payroll_render(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        jf = ("j_gross", "j_fica", "j_futa", "j_suta", "j_ded", "j_net")
        jv = []
        missing = []
        for f in jf:
            if f not in d or d.get(f) is None:
                missing.append(f)
            else:
                v = u.int_in(d.get(f), -10**12, 10**12)
                if v is None:
                    return u.inv(tid, "bad_input")
                jv.append(v)
        if "rows" in d:
            raw = d.get("rows")
            if raw is None:
                missing.append("rows")
                rows, mode = None, None
            elif type(raw) is not list:
                return u.inv(tid, "bad_input")
            else:
                rows, mode = raw, "j"
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if raw is None:
                missing.append("rows")
                rows, mode = None, None
            elif type(raw) is not str:
                return u.inv(tid, "bad_input")
            else:
                rows = u.parse_csv(raw, ("gross", "fica", "futa", "suta", "ded", "net"), 50)
                if rows is None:
                    return u.inv(tid, "bad_input")
                mode = "c"
        else:
            missing.append("rows")
            rows, mode = None, None
        if missing:
            return u.need(tid, missing)
        if len(rows) > 50:
            return u.inv(tid, "bad_input")
        s = [0, 0, 0, 0, 0, 0]
        for row in rows:
            if type(row) not in (list, tuple) or len(row) != 6:
                return u.inv(tid, "bad_input")
            for i in range(6):
                if mode == "j":
                    v = u.int_in(row[i], 0, 10**12)
                else:
                    c = row[i]
                    if type(c) is not str:
                        return u.inv(tid, "bad_input")
                    v = u.csv_int(c, 0, 10**12)
                if v is None:
                    return u.inv(tid, "bad_input")
                s[i] += v
        tied = (s[0] == jv[0] and s[1] == jv[1] and s[2] == jv[2] and
                s[3] == jv[3] and s[4] == jv[4] and s[5] == jv[5])
        return {"task_id": tid, "status": "valid", "gross": s[0], "fica": s[1],
                "futa": s[2], "suta": s[3], "deductions": s[4], "net": s[5], "tied": tied}

    def fn_sales_render(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "rows" in d:
            raw = d.get("rows")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not list:
                return u.inv(tid, "bad_input")
            rows, mode = raw, "j"
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("state", "sales", "txns", "tax"), 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            mode = "c"
        else:
            return u.need(tid, ["rows"])
        if len(rows) > 50:
            return u.inv(tid, "bad_input")
        agg = {}
        for row in rows:
            if type(row) not in (list, tuple) or len(row) != 4:
                return u.inv(tid, "bad_input")
            st = row[0]
            if type(st) is not str or len(st) != 2 or not ("A" <= st[0] <= "Z" and "A" <= st[1] <= "Z"):
                return u.inv(tid, "bad_input")
            vals = []
            for i in (1, 2, 3):
                if mode == "j":
                    v = u.int_in(row[i], 0, 10**15)
                else:
                    c = row[i]
                    if type(c) is not str:
                        return u.inv(tid, "bad_input")
                    v = u.csv_int(c, 0, 10**15)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
            if st not in agg:
                agg[st] = [0, 0, 0]
            agg[st][0] += vals[0]
            agg[st][1] += vals[1]
            agg[st][2] += vals[2]
        out = {}
        nexus = []
        for st in sorted(agg):
            a = agg[st]
            hit = a[0] >= 10000000 or a[1] >= 200
            out[st] = {"sales": a[0], "txns": a[1], "tax": a[2], "nexus": hit}
            if hit:
                nexus.append(st)
        return {"task_id": tid, "status": "valid", "states": out, "nexus_states": nexus}

    def fn_stripe_render(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "rows" in d:
            raw = d.get("rows")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not list:
                return u.inv(tid, "bad_input")
            rows, mode = raw, "j"
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("gross", "fees", "refunds", "disputes", "net"), 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            mode = "c"
        else:
            return u.need(tid, ["rows"])
        if len(rows) > 50:
            return u.inv(tid, "bad_input")
        s = [0, 0, 0, 0, 0]
        for row in rows:
            if type(row) not in (list, tuple) or len(row) != 5:
                return u.inv(tid, "bad_input")
            for i in range(5):
                if mode == "j":
                    v = u.int_in(row[i], 0, 10**12)
                else:
                    c = row[i]
                    if type(c) is not str:
                        return u.inv(tid, "bad_input")
                    v = u.csv_int(c, 0, 10**12)
                if v is None:
                    return u.inv(tid, "bad_input")
                s[i] += v
        expected = s[0] - s[1] - s[2] - s[3]
        return {"task_id": tid, "status": "valid", "gross": s[0], "fees": s[1],
                "refunds": s[2], "disputes": s[3], "net": s[4],
                "expected_net": expected, "reconciled": expected == s[4]}

    def fn_tb_render(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "rows" in d:
            raw = d.get("rows")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not list:
                return u.inv(tid, "bad_input")
            rows, mode = raw, "j"
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("account", "type", "debit", "credit"), 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            mode = "c"
        else:
            return u.need(tid, ["rows"])
        if len(rows) > 50:
            return u.inv(tid, "bad_input")
        td = 0
        tc = 0
        bs = {"debit": 0, "credit": 0}
        inc = {"debit": 0, "credit": 0}
        anomalies = []
        good_types = ("asset", "liability", "equity", "revenue", "expense")
        for row in rows:
            if type(row) not in (list, tuple) or len(row) != 4:
                return u.inv(tid, "bad_input")
            acct = row[0]
            if type(acct) is not str or len(acct) < 1 or len(acct) > 64:
                return u.inv(tid, "bad_input")
            typ = row[1]
            if type(typ) is not str or typ not in good_types:
                return u.inv(tid, "bad_input")
            nums = []
            for i in (2, 3):
                if mode == "j":
                    v = u.int_in(row[i], 0, 10**12)
                else:
                    c = row[i]
                    if type(c) is not str:
                        return u.inv(tid, "bad_input")
                    v = u.csv_int(c, 0, 10**12)
                if v is None:
                    return u.inv(tid, "bad_input")
                nums.append(v)
            db, cr = nums[0], nums[1]
            td += db
            tc += cr
            if typ in ("asset", "liability", "equity"):
                bs["debit"] += db
                bs["credit"] += cr
            else:
                inc["debit"] += db
                inc["credit"] += cr
            signed = db - cr
            if typ in ("asset", "expense"):
                if signed < 0:
                    anomalies.append(acct)
            else:
                if signed > 0:
                    anomalies.append(acct)
        return {"task_id": tid, "status": "valid", "total_debit": td,
                "total_credit": tc, "balanced": td == tc,
                "groups": {"balance_sheet": bs, "income_statement": inc},
                "anomalies": sorted(anomalies)}

    RENDER_FNS = {
        "payroll-register-verify": fn_payroll_render,
        "sales-tax-nexus-rollup": fn_sales_render,
        "stripe-payout-reconcile": fn_stripe_render,
        "trial-balance-check": fn_tb_render,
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
