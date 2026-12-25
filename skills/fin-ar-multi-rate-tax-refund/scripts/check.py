#!/usr/bin/env python3
"""Clean-room independent verifier for fin-ar-multi-rate-tax-refund."""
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
    def check_tax_refund(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        keys = ("refund_cents", "taxable_cents", "exempt_cents",
                "state_tax_cents", "county_tax_cents", "city_tax_cents")
        out = {}
        for k in keys:
            x = u.int_in(d.get(k), 0, 10**12)
            if x is None:
                return u.inv(tid, "bad_rows")
            out[k] = x
        r = out["refund_cents"]
        taxbase = out["taxable_cents"] + out["exempt_cents"]
        taxsum = out["state_tax_cents"] + out["county_tax_cents"] + out["city_tax_cents"]
        invtotal = taxbase + taxsum
        if invtotal == 0:
            if r != 0:
                return u.inv(tid, "bad_rows")
            return {
                "task_id": tid, "status": "valid",
                "taxable_refund_cents": 0, "exempt_refund_cents": 0,
                "state_credit_cents": 0, "county_credit_cents": 0,
                "city_credit_cents": 0, "total_tax_credit_cents": 0,
                "refund_total_cents": 0,
            }
        if r > invtotal:
            return u.inv(tid, "bad_rows")
        tcred = u.div_he(r * taxsum, invtotal)
        sref = r - tcred
        tref = u.div_he(sref * out["taxable_cents"], taxbase) if taxbase > 0 else 0
        eref = sref - tref
        if taxsum > 0:
            stc = u.div_he(tcred * out["state_tax_cents"], taxsum)
            left = tcred - stc
            rest = out["county_tax_cents"] + out["city_tax_cents"]
            coc = u.div_he(left * out["county_tax_cents"], rest) if rest > 0 else 0
            cic = left - coc
        else:
            stc = coc = cic = 0
        return {
            "task_id": tid, "status": "valid",
            "taxable_refund_cents": tref,
            "exempt_refund_cents": eref,
            "state_credit_cents": stc,
            "county_credit_cents": coc,
            "city_credit_cents": cic,
            "total_tax_credit_cents": tcred,
            "refund_total_cents": r,
        }

    def check_warranty_claim(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        m = u.int_in(d.get("labor_minutes"), 0, 10**9)
        if m is None:
            return u.inv(tid, "bad_rows")
        r = u.int_in(d.get("oem_labor_rate_cents"), 0, 10**9)
        if r is None:
            return u.inv(tid, "bad_rows")
        p = u.int_in(d.get("parts_cost_cents"), 0, 10**12)
        if p is None:
            return u.inv(tid, "bad_rows")
        b = u.int_in(d.get("parts_markup_bps"), 0, 10000)
        if b is None:
            return u.inv(tid, "bad_rows")
        lab = u.div_he(m * r, 60)
        prt = u.div_he(p * (10000 + b), 10000)
        return {
            "task_id": tid, "status": "valid",
            "labor_cents": lab,
            "parts_cents": prt,
            "total_claim_cents": lab + prt,
        }

    def check_overpay_refund(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        hdr = ("customer_id", "credit_cents", "age_days", "cash", "has_open_debit")
        rows_parsed = []
        if "items_csv" in d:
            raw = d.get("items_csv")
            table = u.parse_csv(raw, hdr, 50)
            if table is None:
                return u.inv(tid, "bad_rows")
            for line in table:
                cid = u.str_id(line[0])
                amt = u.csv_int(line[1], 0, 10**12)
                days = u.csv_int(line[2], 0, 100000)
                is_cash = u.csv_bool(line[3])
                has_debit = u.csv_bool(line[4])
                if cid is None or amt is None or days is None or is_cash is None or has_debit is None:
                    return u.inv(tid, "bad_rows")
                rows_parsed.append((cid, amt, days, is_cash, has_debit))
        else:
            items = d.get("items")
            if type(items) is not list or len(items) > 50:
                return u.inv(tid, "bad_rows")
            for item in items:
                if type(item) is not dict or item.keys() != set(hdr):
                    return u.inv(tid, "bad_rows")
                cid = u.str_id(item.get("customer_id"))
                amt = u.int_in(item.get("credit_cents"), 0, 10**12)
                days = u.int_in(item.get("age_days"), 0, 100000)
                is_cash = item.get("cash")
                has_debit = item.get("has_open_debit")
                if cid is None or amt is None or days is None:
                    return u.inv(tid, "bad_rows")
                if type(is_cash) is not bool or type(has_debit) is not bool:
                    return u.inv(tid, "bad_rows")
                rows_parsed.append((cid, amt, days, is_cash, has_debit))
        used = set()
        ans = []
        tot = 0
        for cid, amt, days, is_cash, has_debit in rows_parsed:
            if cid in used:
                return u.inv(tid, "bad_rows")
            used.add(cid)
            if is_cash and not has_debit and days > 30 and amt > 0:
                ans.append({"customer_id": cid, "refund_cents": amt})
                tot += amt
        ans.sort(key=lambda x: x["customer_id"])
        return {
            "task_id": tid, "status": "valid",
            "refund_count": len(ans),
            "total_refund_cents": tot,
            "refunds": ans,
        }

    def check_pct_rent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        bp = u.int_in(d.get("breakpoint_cents"), 0, 10**12)
        bps = u.int_in(d.get("overage_bps"), 0, 10000)
        if bp is None or bps is None:
            return u.inv(tid, "bad_rows")
        hdr = ("tenant_id", "sales_cents")
        sums = {}
        if "sales_csv" in d:
            table = u.parse_csv(d.get("sales_csv"), hdr, 50)
            if table is None:
                return u.inv(tid, "bad_rows")
            for rec in table:
                k = u.str_id(rec[0])
                v = u.csv_int(rec[1], 0, 10**12)
                if k is None or v is None:
                    return u.inv(tid, "bad_rows")
                sums[k] = sums.get(k, 0) + v
        else:
            rows = d.get("sales")
            if type(rows) is not list or len(rows) > 50:
                return u.inv(tid, "bad_rows")
            for rec in rows:
                if type(rec) is not dict or rec.keys() != set(hdr):
                    return u.inv(tid, "bad_rows")
                k = u.str_id(rec.get("tenant_id"))
                v = u.int_in(rec.get("sales_cents"), 0, 10**12)
                if k is None or v is None:
                    return u.inv(tid, "bad_rows")
                sums[k] = sums.get(k, 0) + v
        out = []
        total = 0
        for k in sorted(sums):
            ytd = sums[k]
            over = ytd - bp if ytd > bp else 0
            rent = u.div_he(over * bps, 10000)
            out.append({
                "tenant_id": k,
                "ytd_sales_cents": ytd,
                "excess_cents": over,
                "pct_rent_cents": rent,
            })
            total += rent
        return {
            "task_id": tid, "status": "valid",
            "tenants": out,
            "total_pct_rent_cents": total,
        }

    def check_retainer_draw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_rows")
        ret = u.int_in(d.get("retainer_cents"), 0, 10**12)
        if ret is None:
            return u.inv(tid, "bad_rows")
        rate = u.int_in(d.get("hourly_rate_cents"), 0, 10**9)
        if rate is None:
            return u.inv(tid, "bad_rows")
        entries = d.get("entries")
        if type(entries) is not list or len(entries) > 50:
            return u.inv(tid, "bad_rows")
        left = ret
        drawn = 0
        gross = 0
        for item in entries:
            if type(item) is not dict or item.keys() != {"approved", "kind", "value"}:
                return u.inv(tid, "bad_rows")
            ap = item.get("approved")
            kd = item.get("kind")
            vv = u.int_in(item.get("value"), 0, 10**12)
            if type(ap) is not bool or type(kd) is not str or vv is None:
                return u.inv(tid, "bad_rows")
            if kd != "time" and kd != "expense":
                return u.inv(tid, "bad_rows")
            if ap is False:
                continue
            amt = u.div_he(vv * rate, 60) if kd == "time" else vv
            gross += amt
            take = amt if amt <= left else left
            left -= take
            drawn += take
        return {
            "task_id": tid, "status": "valid",
            "retainer_applied_cents": drawn,
            "overage_cents": gross - drawn,
            "remaining_retainer_cents": left,
            "approved_total_cents": gross,
        }

    CHECK_FNS = {
        "fin-ar-multi-rate-tax-refund": check_tax_refund,
        "fin-ar-oem-warranty-backcharge": check_warranty_claim,
        "fin-ar-overpay-refund-batch": check_overpay_refund,
        "fin-ar-retail-pct-rent-overage": check_pct_rent,
        "fin-ar-retainer-deplete-overage": check_retainer_draw,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_stripe_connect(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        src_j = d.get("payouts")
        src_c = d.get("payouts_csv")
        data = []
        if src_j is not None:
            if not isinstance(src_j, list) or len(src_j) < 1 or len(src_j) > 50:
                return u.inv(tid, "bad_input")
            for row in src_j:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                g = u.int_in(row.get("gross"), 0, 10**12)
                a = u.int_in(row.get("app_fee"), 0, 10**12)
                s = u.int_in(row.get("stripe_fee"), 0, 10**12)
                k = u.int_in(row.get("connected"), 0, 10**12)
                n = u.int_in(row.get("net"), 0, 10**12)
                if g is None or a is None or s is None or k is None or n is None:
                    return u.inv(tid, "bad_input")
                data.append((g, a, s, k, n))
        elif src_c is not None:
            if not isinstance(src_c, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src_c, ("gross", "app_fee", "stripe_fee", "connected", "net"), max_rows=50, min_rows=1)
            if parsed is None or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                g = u.csv_int(row[0], 0, 10**12)
                a = u.csv_int(row[1], 0, 10**12)
                s = u.csv_int(row[2], 0, 10**12)
                k = u.csv_int(row[3], 0, 10**12)
                n = u.csv_int(row[4], 0, 10**12)
                if g is None or a is None or s is None or k is None or n is None:
                    return u.inv(tid, "bad_input")
                data.append((g, a, s, k, n))
        else:
            return u.need(tid, ["payouts"])
        keys = ("total_gross", "total_app_fee", "total_stripe_fee", "total_connected", "total_net")
        tot = [0, 0, 0, 0, 0]
        for row in data:
            if row[0] != row[1] + row[2] + row[3] + row[4]:
                return u.inv(tid, "bad_input")
            for i in range(5):
                tot[i] += row[i]
        out = {"task_id": tid, "status": "valid"}
        for i in range(5):
            out[keys[i]] = tot[i]
        return out

    def fn_check_stripe_dispute(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("opening_reserve") is None:
            missing.append("opening_reserve")
        if d.get("closing_reserve") is None:
            missing.append("closing_reserve")
        if d.get("events") is None and d.get("events_csv") is None:
            missing.append("events")
        if missing:
            return u.need(tid, missing)
        o = u.int_in(d.get("opening_reserve"), 0, 10**15)
        c = u.int_in(d.get("closing_reserve"), 0, 10**15)
        if o is None or c is None:
            return u.inv(tid, "bad_input")
        evs = []
        j = d.get("events")
        if j is not None:
            if not isinstance(j, list) or len(j) < 1 or len(j) > 100:
                return u.inv(tid, "bad_input")
            for e in j:
                if not isinstance(e, dict):
                    return u.inv(tid, "bad_input")
                k = e.get("kind")
                a = u.int_in(e.get("amount"), 0, 10**12)
                if not isinstance(k, str) or not (k == "opened" or k == "won") or a is None:
                    return u.inv(tid, "bad_input")
                evs.append((k, a))
        else:
            raw = d.get("events_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("kind", "amount"), max_rows=100, min_rows=1)
            if parsed is None or len(parsed) < 1 or len(parsed) > 100:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_input")
                k = r[0]
                a = u.csv_int(r[1], 0, 10**12)
                if not isinstance(k, str) or not (k == "opened" or k == "won") or a is None:
                    return u.inv(tid, "bad_input")
                evs.append((k, a))
        opened = sum(a for k, a in evs if k == "opened")
        won = sum(a for k, a in evs if k == "won")
        fees = 1500 * sum(1 for k, a in evs if k == "opened")
        expected = o + opened + fees - won
        if expected != c:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "opening_reserve": o, "closing_reserve": c,
                "opened_total": opened, "won_total": won, "dispute_fees": fees, "net_change": expected - o}

    def fn_check_sublease(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("fair_value", "carrying_value", "rou", "sublease_pv"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        fv = u.int_in(d.get("fair_value"), 1, 10**15)
        cv = u.int_in(d.get("carrying_value"), 0, 10**15)
        rou = u.int_in(d.get("rou"), 0, 10**15)
        pv = u.int_in(d.get("sublease_pv"), 0, 10**15)
        if fv is None or cv is None or rou is None or pv is None:
            return u.inv(tid, "bad_input")
        if pv * 10 < fv * 9:
            cls = "operating"
        elif pv >= cv:
            cls = "sales_type"
        else:
            cls = "direct_financing"
        net_inv = 0 if cls == "operating" else pv
        derec = 0 if cls == "operating" else rou
        gain = pv - cv if cls == "sales_type" else 0
        return {"task_id": tid, "status": "valid", "classification": cls,
                "rou_derecognized": derec, "net_investment": net_inv, "gain_loss": gain}

    def fn_check_coa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("rows", "pre_net_income", "post_net_income"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        rows = d.get("rows")
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 100:
            return u.inv(tid, "bad_input")
        pre = u.int_in(d.get("pre_net_income"), -10**15, 10**15)
        post = u.int_in(d.get("post_net_income"), -10**15, 10**15)
        if pre is None or post is None:
            return u.inv(tid, "bad_input")
        code_set = set()
        parent_set = set()
        total_d = total_c = 0
        for r in rows:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            code = u.str_id(r.get("code"), 80)
            parent = u.str_id(r.get("parent"), 80)
            deb = u.int_in(r.get("debit"), 0, 10**15)
            cre = u.int_in(r.get("credit"), 0, 10**15)
            if not isinstance(code, str) or not isinstance(parent, str) or not code or not parent:
                return u.inv(tid, "bad_input")
            if deb is None or cre is None:
                return u.inv(tid, "bad_input")
            if code in code_set or parent in parent_set:
                return u.inv(tid, "bad_input")
            code_set.add(code)
            parent_set.add(parent)
            total_d += deb
            total_c += cre
        if total_d != total_c or pre != post:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "accounts_mapped": len(rows),
                "total_debit": total_d, "total_credit": total_c,
                "pre_net_income": pre, "post_net_income": post}

    def fn_check_suspense(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("as_of", "accounts", "items"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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
            if not isinstance(name, str) or not name or bal is None:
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
            if not isinstance(iid, str) or not iid or dt is None or deb is None or cre is None:
                return u.inv(tid, "bad_input")
            if not isinstance(cleared, bool):
                return u.inv(tid, "bad_input")
            if cleared is False and (as_of - dt).days > 30:
                stale.add(iid)
        nz = sorted(nonzero)
        st = sorted(stale)
        return {"task_id": tid, "status": "valid", "nonzero_accounts": nz,
                "stale_items": st, "nonzero_count": len(nz), "stale_count": len(st)}

    CHECK_FNS = {
        "fin-gl-stripe-connect-dest-je": fn_check_stripe_connect,
        "fin-gl-stripe-dispute-reserve": fn_check_stripe_dispute,
        "fin-gl-sublease-net-inv-asc842": fn_check_sublease,
        "fin-gl-subsidiary-coa-mapping": fn_check_coa,
        "fin-gl-suspense-clearing-audit": fn_check_suspense,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_vat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("taxable_supplies", "exempt_supplies", "residual_input_vat", "de_minimis_cap")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in req:
            x = u.int_in(d.get(k), 0, 10**12)
            if x is None:
                return u.inv(tid, "bad_input")
            vals.append(x)
        t, e, r, cap = vals
        den = t + e
        if den == 0:
            return u.inv(tid, "bad_input")
        pct = -((-t * 100) // den)
        small = r <= cap and e * 2 <= den
        rec = r if small else u.div_he(r * pct, 100)
        return {"task_id": tid, "status": "valid", "recoverable_pct": pct,
                "de_minimis_applies": small, "reclaimable_vat": rec,
                "unrecoverable_vat": r - rec}

    def fn_check_w2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("q1", "q2", "q3", "q4", "w1", "w2", "w3", "w4", "w5", "w6", "sh", "gtl", "hsa")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        q1 = u.int_in(d.get("q1"), 0, 10**12)
        q2 = u.int_in(d.get("q2"), 0, 10**12)
        q3 = u.int_in(d.get("q3"), 0, 10**12)
        q4 = u.int_in(d.get("q4"), 0, 10**12)
        w1 = u.int_in(d.get("w1"), 0, 10**12)
        w2 = u.int_in(d.get("w2"), 0, 10**12)
        w3 = u.int_in(d.get("w3"), 0, 10**12)
        w4 = u.int_in(d.get("w4"), 0, 10**12)
        w5 = u.int_in(d.get("w5"), 0, 10**12)
        w6 = u.int_in(d.get("w6"), 0, 10**12)
        sh = u.int_in(d.get("sh"), 0, 10**12)
        gtl = u.int_in(d.get("gtl"), 0, 10**12)
        hsa = u.int_in(d.get("hsa"), 0, 10**12)
        if None in (q1, q2, q3, q4, w1, w2, w3, w4, w5, w6, sh, gtl, hsa):
            return u.inv(tid, "bad_input")
        total = q1 + q2 + q3 + q4
        box1_exp = total + sh + gtl - hsa
        fica_exp = total + gtl - hsa
        ss_exp = u.div_he(w3 * 62, 1000)
        med_exp = u.div_he(w5 * 145, 10000)
        diffs = (w1 - box1_exp, w3 - fica_exp, w5 - fica_exp, w4 - ss_exp, w6 - med_exp)
        return {"task_id": tid, "status": "valid", "total_941": total,
                "box1_diff": diffs[0], "fica_wage_diff": diffs[1],
                "medicare_wage_diff": diffs[2], "box2_withheld": w2,
                "ss_tax_diff": diffs[3], "medicare_tax_diff": diffs[4],
                "tied_out": all(x == 0 for x in diffs)}

    def fn_check_w4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("wages", "periods", "pre_tax", "step2", "step3", "step4")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        wages = u.int_in(d.get("wages"), 0, 10**12)
        periods = u.int_in(d.get("periods"), 1, 60)
        pre_tax = u.int_in(d.get("pre_tax"), 0, 10**12)
        step3 = u.int_in(d.get("step3"), 0, 10**12)
        step4 = u.int_in(d.get("step4"), 0, 10**12)
        flag = d.get("step2")
        if None in (wages, periods, pre_tax, step3, step4) or type(flag) is not bool:
            return u.inv(tid, "bad_input")
        if periods not in (1, 2, 4, 12, 24, 26, 52) or pre_tax > wages:
            return u.inv(tid, "bad_input")
        annual = (wages - pre_tax) * periods
        taxable = annual - (750000 if flag else 1500000)
        if taxable < 0:
            taxable = 0
        bases = (1192500, 4847500, 10335000, 19730000, 25052500, 62635000)
        cuts = tuple(x // 2 for x in bases) if flag else bases
        pcts = (10, 12, 22, 24, 32, 35)
        tax = 0
        low = 0
        for idx in range(6):
            if taxable <= low:
                break
            high = cuts[idx]
            amt = min(taxable, high) - low
            if amt > 0:
                tax += u.div_he(amt * pcts[idx], 100)
            low = high
        if taxable > cuts[5]:
            tax += u.div_he((taxable - cuts[5]) * 37, 100)
        if step3 >= tax:
            tax = 0
        else:
            tax -= step3
        per = u.div_he(tax, periods) + step4
        return {"task_id": tid, "status": "valid", "annual_wages": annual,
                "taxable_wages": taxable, "annual_tax": tax,
                "withholding_per_period": per, "periods": periods}

    def fn_check_wa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("wages", "exempt", "letter_date", "pay_date")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        wages = u.int_in(d.get("wages"), 0, 10**12)
        exempt = d.get("exempt")
        ld = u.parse_date(d.get("letter_date"))
        pd = u.parse_date(d.get("pay_date"))
        if wages is None or type(exempt) is not bool or ld is None or pd is None:
            return u.inv(tid, "bad_input")
        ok = exempt and ld <= pd
        return {"task_id": tid, "status": "valid",
                "withholding": 0 if ok else u.div_he(wages * 58, 10000),
                "exempt_applied": ok, "rate_bps": 58}

    def fn_check_abc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("control", "usual_course", "independent_trade")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        c0 = d.get("control")
        c1 = d.get("usual_course")
        c2 = d.get("independent_trade")
        if not (type(c0) is bool and type(c1) is bool and type(c2) is bool):
            return u.inv(tid, "bad_input")
        a = c0 is False
        b = c1 is False
        c = c2 is True
        fails = int(not a) + int(not b) + int(not c)
        return {"task_id": tid, "status": "valid", "prong_a": a, "prong_b": b,
                "prong_c": c, "fail_count": fails, "misclassified": fails > 0}

    CHECK_FNS = {
        "fin-tax-vat-partial-exemption": fn_check_vat,
        "fin-tax-w2-w3-4q-941-recon": fn_check_w2,
        "fin-tax-w4-pub15t-withholding": fn_check_w4,
        "fin-tax-wa-cares-ltc-exempt": fn_check_wa,
        "fin-tax-worker-abc-20factor": fn_check_abc,
    }
    return CHECK_FNS


def _init_b3():
    def fn_payroll_check(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        names = ("j_gross", "j_fica", "j_futa", "j_suta", "j_ded", "j_net")
        vals = []
        miss = []
        for name in names:
            if name in d and d.get(name) is not None:
                got = u.int_in(d.get(name), -10**12, 10**12)
                if got is None:
                    return u.inv(tid, "bad_input")
                vals.append(got)
            else:
                miss.append(name)
        rows = None
        mode = None
        if "rows" in d:
            raw = d.get("rows")
            if raw is None:
                miss.append("rows")
            elif type(raw) is not list:
                return u.inv(tid, "bad_input")
            else:
                rows = raw
                mode = "j"
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if raw is None:
                miss.append("rows")
            elif type(raw) is not str:
                return u.inv(tid, "bad_input")
            else:
                parsed = u.parse_csv(raw, ("gross", "fica", "futa", "suta", "ded", "net"), 50)
                if parsed is None:
                    return u.inv(tid, "bad_input")
                rows = parsed
                mode = "c"
        else:
            miss.append("rows")
        if miss:
            return u.need(tid, miss)
        if len(rows) > 50:
            return u.inv(tid, "bad_input")
        totals = [0, 0, 0, 0, 0, 0]
        for row in rows:
            if type(row) not in (list, tuple) or len(row) != 6:
                return u.inv(tid, "bad_input")
            for idx in range(6):
                if mode == "j":
                    got = u.int_in(row[idx], 0, 10**12)
                else:
                    cell = row[idx]
                    if type(cell) is not str:
                        return u.inv(tid, "bad_input")
                    got = u.csv_int(cell, 0, 10**12)
                if got is None:
                    return u.inv(tid, "bad_input")
                totals[idx] += got
        ok = True
        for idx in range(6):
            if totals[idx] != vals[idx]:
                ok = False
        return {"task_id": tid, "status": "valid", "gross": totals[0], "fica": totals[1],
                "futa": totals[2], "suta": totals[3], "deductions": totals[4],
                "net": totals[5], "tied": ok}

    def fn_sales_check(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        rows = None
        mode = None
        if "rows" in d:
            raw = d.get("rows")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not list:
                return u.inv(tid, "bad_input")
            rows = raw
            mode = "j"
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("state", "sales", "txns", "tax"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            rows = parsed
            mode = "c"
        else:
            return u.need(tid, ["rows"])
        if len(rows) > 50:
            return u.inv(tid, "bad_input")
        totals = {}
        for row in rows:
            if type(row) not in (list, tuple) or len(row) != 4:
                return u.inv(tid, "bad_input")
            st = row[0]
            if type(st) is not str or len(st) != 2 or not ("A" <= st[0] <= "Z" and "A" <= st[1] <= "Z"):
                return u.inv(tid, "bad_input")
            trip = []
            for idx in (1, 2, 3):
                if mode == "j":
                    got = u.int_in(row[idx], 0, 10**15)
                else:
                    cell = row[idx]
                    if type(cell) is not str:
                        return u.inv(tid, "bad_input")
                    got = u.csv_int(cell, 0, 10**15)
                if got is None:
                    return u.inv(tid, "bad_input")
                trip.append(got)
            if st not in totals:
                totals[st] = [0, 0, 0]
            for k in range(3):
                totals[st][k] += trip[k]
        states = {}
        nexus = []
        for st in sorted(totals):
            t = totals[st]
            hit = t[0] >= 10000000 or t[1] >= 200
            states[st] = {"sales": t[0], "txns": t[1], "tax": t[2], "nexus": hit}
            if hit:
                nexus.append(st)
        return {"task_id": tid, "status": "valid", "states": states, "nexus_states": nexus}

    def fn_stripe_check(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        rows = None
        mode = None
        if "rows" in d:
            raw = d.get("rows")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not list:
                return u.inv(tid, "bad_input")
            rows = raw
            mode = "j"
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("gross", "fees", "refunds", "disputes", "net"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            rows = parsed
            mode = "c"
        else:
            return u.need(tid, ["rows"])
        if len(rows) > 50:
            return u.inv(tid, "bad_input")
        totals = [0, 0, 0, 0, 0]
        for row in rows:
            if type(row) not in (list, tuple) or len(row) != 5:
                return u.inv(tid, "bad_input")
            for idx in range(5):
                if mode == "j":
                    got = u.int_in(row[idx], 0, 10**12)
                else:
                    cell = row[idx]
                    if type(cell) is not str:
                        return u.inv(tid, "bad_input")
                    got = u.csv_int(cell, 0, 10**12)
                if got is None:
                    return u.inv(tid, "bad_input")
                totals[idx] += got
        expected = totals[0] - totals[1] - totals[2] - totals[3]
        return {"task_id": tid, "status": "valid", "gross": totals[0],
                "fees": totals[1], "refunds": totals[2], "disputes": totals[3],
                "net": totals[4], "expected_net": expected,
                "reconciled": expected == totals[4]}

    def fn_tb_check(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        rows = None
        mode = None
        if "rows" in d:
            raw = d.get("rows")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not list:
                return u.inv(tid, "bad_input")
            rows = raw
            mode = "j"
        elif "rows_csv" in d:
            raw = d.get("rows_csv")
            if raw is None:
                return u.need(tid, ["rows"])
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("account", "type", "debit", "credit"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            rows = parsed
            mode = "c"
        else:
            return u.need(tid, ["rows"])
        if len(rows) > 50:
            return u.inv(tid, "bad_input")
        total_db = 0
        total_cr = 0
        bs_db = 0
        bs_cr = 0
        is_db = 0
        is_cr = 0
        bad = []
        types = ("asset", "liability", "equity", "revenue", "expense")
        for row in rows:
            if type(row) not in (list, tuple) or len(row) != 4:
                return u.inv(tid, "bad_input")
            acct = row[0]
            if type(acct) is not str or len(acct) < 1 or len(acct) > 64:
                return u.inv(tid, "bad_input")
            typ = row[1]
            if type(typ) is not str or typ not in types:
                return u.inv(tid, "bad_input")
            pair = []
            for idx in (2, 3):
                if mode == "j":
                    got = u.int_in(row[idx], 0, 10**12)
                else:
                    cell = row[idx]
                    if type(cell) is not str:
                        return u.inv(tid, "bad_input")
                    got = u.csv_int(cell, 0, 10**12)
                if got is None:
                    return u.inv(tid, "bad_input")
                pair.append(got)
            db, cr = pair[0], pair[1]
            total_db += db
            total_cr += cr
            if typ in ("asset", "liability", "equity"):
                bs_db += db
                bs_cr += cr
            else:
                is_db += db
                is_cr += cr
            if typ in ("asset", "expense"):
                if cr > db:
                    bad.append(acct)
            else:
                if db > cr:
                    bad.append(acct)
        return {"task_id": tid, "status": "valid", "total_debit": total_db,
                "total_credit": total_cr, "balanced": total_db == total_cr,
                "groups": {"balance_sheet": {"debit": bs_db, "credit": bs_cr},
                           "income_statement": {"debit": is_db, "credit": is_cr}},
                "anomalies": sorted(bad)}

    CHECK_FNS = {
        "payroll-register-verify": fn_payroll_check,
        "sales-tax-nexus-rollup": fn_sales_check,
        "stripe-payout-reconcile": fn_stripe_check,
        "trial-balance-check": fn_tb_check,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Partial invoice refund + state/county/city tax components to exact tax credit": "fin-ar-multi-rate-tax-refund",
  "Warranty repair labor/parts log + OEM recovery rules to supplier AR claim": "fin-ar-oem-warranty-backcharge",
  "Aged customer credit balances (>30d) to verified AP refund disbursement CSV": "fin-ar-overpay-refund-batch",
  "Retail tenant monthly sales CSV vs natural/artificial breakpoint to % rent": "fin-ar-retail-pct-rent-overage",
  "Client upfront retainer balances + approved time/expense log to overage AR": "fin-ar-retainer-deplete-overage",
  "Stripe Connect destination-charge CSV to platform fee & transfer journal": "fin-gl-stripe-connect-dest-je",
  "Stripe dispute & balance-tx CSV to chargeback reserve & won-fee reversal JE": "fin-gl-stripe-dispute-reserve",
  "Head-lease ROU vs sublease PV receipts to intermediate-lessor schedule": "fin-gl-sublease-net-inv-asc842",
  "Acquired entity CoA trial balance + crosswalk map to parent GAAP TB rollup": "fin-gl-subsidiary-coa-mapping",
  "GL suspense & ask-my-accountant ledgers to non-zero & >30d stale flags": "fin-gl-suspense-clearing-audit",
  "Taxable vs exempt revenues + residual input VAT pool to pro-rata reclaim": "fin-tax-vat-partial-exemption",
  "4 quarters of Form 941 vs annual W-2/W-3 Box 1/2/3/4/5/6 exact tie-out": "fin-tax-w2-w3-4q-941-recon",
  "Employee 2020+ W-4 Steps 2-4 + pre-tax deductions + pay freq to Pub 15-T": "fin-tax-w4-pub15t-withholding",
  "Washington employee payroll + verified ESD exemption letters to WA Cares": "fin-tax-wa-cares-ltc-exempt",
  "1099 contractor engagement facts (control/tools/exclusivity) to ABC audit": "fin-tax-worker-abc-20factor",
  "Payroll run CSV to gross/employer-tax/net journal & tie-out": "payroll-register-verify",
  "State-by-state order CSV to economic-nexus threshold & tax rollup": "sales-tax-nexus-rollup",
  "Stripe/Square payout CSV to gross/fee/refund/net journal summary": "stripe-payout-reconcile",
  "GL account balances CSV to balanced Trial Balance & anomaly report": "trial-balance-check"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
