#!/usr/bin/env python3
"""Clean-room independent verifier for fin-gl-accrued-payroll-split."""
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
  "fin-gl-accrued-payroll-split": "fin-gl-accrued-payroll-split",
  "fin-gl-accrued-pto-rollforward": "fin-gl-accrued-pto-rollforward",
  "fin-gl-adyen-interchange-icpp": "fin-gl-adyen-interchange-icpp",
  "fin-gl-amazon-fba-settlement-je": "fin-gl-amazon-fba-settlement-je",
  "fin-gl-appstore-play-payout-tie": "fin-gl-appstore-play-payout-tie",
  "fin-gl-braintree-amex-optblue": "fin-gl-braintree-amex-optblue",
  "fin-gl-camt053-xml-recon": "fin-gl-camt053-xml-recon",
  "fin-gl-close-checklist-dag-path": "fin-gl-close-checklist-dag-path",
  "fin-gl-cogs-inventory-shrink-je": "fin-gl-cogs-inventory-shrink-je",
  "fin-gl-corp-card-amex-stmt-tie": "fin-gl-corp-card-amex-stmt-tie",
  "fin-gl-crypto-custody-gas-recon": "fin-gl-crypto-custody-gas-recon",
  "fin-gl-dta-dtl-basis-rollfwd": "fin-gl-dta-dtl-basis-rollfwd",
  "fin-gl-equity-statement-asc505": "fin-gl-equity-statement-asc505",
  "fin-gl-escrow-three-way-trust": "fin-gl-escrow-three-way-trust",
  "fin-gl-espp-lookback-asc718": "fin-gl-espp-lookback-asc718",
  "fin-gl-interco-fa-gain-elim": "fin-gl-interco-fa-gain-elim",
  "fin-gl-interco-inv-profit-elim": "fin-gl-interco-inv-profit-elim",
  "fin-gl-internal-sw-cap-350-40": "fin-gl-internal-sw-cap-350-40",
  "fin-gl-lcm-nrv-writedown-330": "fin-gl-lcm-nrv-writedown-330",
  "fin-gl-lifo-reserve-conformity": "fin-gl-lifo-reserve-conformity"
}
REQ_FIELDS = {
  "fin-gl-accrued-payroll-split": [
    "start_date",
    "end_date",
    "cutoff_date",
    "gross_cents",
    "fica_cents",
    "match_cents"
  ],
  "fin-gl-accrued-pto-rollforward": [
    "employee_id",
    "begin_hours",
    "earned_hours",
    "used_hours",
    "expired_hours",
    "hourly_rate_cents",
    "fica_rate_bps",
    "cap_hours"
  ],
  "fin-gl-adyen-interchange-icpp": [
    "settlement_csv"
  ],
  "fin-gl-amazon-fba-settlement-je": [
    "principal_cents",
    "promo_cents",
    "fba_fee_cents",
    "referral_fee_cents",
    "ads_cents",
    "reserve_hold_cents",
    "reserve_release_cents"
  ],
  "fin-gl-appstore-play-payout-tie": [
    "payout_csv"
  ],
  "fin-gl-braintree-amex-optblue": [
    "gross_cents",
    "refunds_cents",
    "chargebacks_cents",
    "fees_cents",
    "ach_cents"
  ],
  "fin-gl-camt053-xml-recon": [
    "iban",
    "opbd_cents",
    "crdt_cents",
    "dbit_cents",
    "clbd_cents",
    "ntry_cents"
  ],
  "fin-gl-close-checklist-dag-path": [
    "tasks_days",
    "edges",
    "deadline_day"
  ],
  "fin-gl-cogs-inventory-shrink-je": [
    "opening_cents",
    "purchases_cents",
    "freight_cents",
    "book_end_cents",
    "physical_cents"
  ],
  "fin-gl-corp-card-amex-stmt-tie": [
    "stmt_count",
    "approved_count",
    "personal_count",
    "stmt_cents",
    "approved_cents",
    "personal_cents"
  ],
  "fin-gl-crypto-custody-gas-recon": [
    "open_units",
    "close_units",
    "txns"
  ],
  "fin-gl-dta-dtl-basis-rollfwd": [
    "book",
    "tax",
    "rate_bps",
    "va"
  ],
  "fin-gl-equity-statement-asc505": [
    "cs0",
    "apic0",
    "tsy0",
    "aoci0",
    "re0",
    "cs",
    "apic",
    "sbc",
    "buy",
    "div",
    "oci",
    "ni",
    "close"
  ],
  "fin-gl-escrow-three-way-trust": [
    "bank",
    "transit",
    "checks",
    "book",
    "clients"
  ],
  "fin-gl-espp-lookback-asc718": [
    "start",
    "end",
    "s0",
    "s1",
    "shares",
    "periods"
  ],
  "fin-gl-interco-fa-gain-elim": [
    "sale_cents",
    "cost_cents",
    "accum_dep_cents",
    "buyer_dep_cents",
    "seller_dep_cents"
  ],
  "fin-gl-interco-inv-profit-elim": [
    "sales_cents",
    "gm_bps",
    "unsold_bps"
  ],
  "fin-gl-internal-sw-cap-350-40": [
    "prelim_hours",
    "app_hours",
    "post_hours",
    "rate_cents",
    "life_months",
    "amort_months"
  ],
  "fin-gl-lcm-nrv-writedown-330": [
    "units",
    "unit_cost",
    "unit_sell",
    "unit_disp",
    "prior_wd"
  ],
  "fin-gl-lifo-reserve-conformity": [
    "open_fifo",
    "open_lifo",
    "close_fifo",
    "close_lifo",
    "tax_bps",
    "liq_layer_cost",
    "replacement_cost"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-gl-accrued-payroll-split": [
    "cutoff_date",
    "end_date",
    "fica_cents",
    "gross_cents",
    "match_cents",
    "start_date"
  ],
  "fin-gl-accrued-pto-rollforward": [
    "begin_hours",
    "cap_hours",
    "earned_hours",
    "employee_id",
    "expired_hours",
    "fica_rate_bps",
    "hourly_rate_cents",
    "used_hours"
  ],
  "fin-gl-adyen-interchange-icpp": [
    "rows",
    "settlement_csv"
  ],
  "fin-gl-amazon-fba-settlement-je": [
    "ads_cents",
    "fba_fee_cents",
    "principal_cents",
    "promo_cents",
    "referral_fee_cents",
    "reserve_hold_cents",
    "reserve_release_cents"
  ],
  "fin-gl-appstore-play-payout-tie": [
    "payout_csv",
    "rows"
  ],
  "fin-gl-braintree-amex-optblue": [
    "ach_cents",
    "chargebacks_cents",
    "fees_cents",
    "gross_cents",
    "refunds_cents"
  ],
  "fin-gl-camt053-xml-recon": [
    "clbd_cents",
    "crdt_cents",
    "dbit_cents",
    "iban",
    "ntry_cents",
    "opbd_cents"
  ],
  "fin-gl-close-checklist-dag-path": [
    "deadline_day",
    "edges",
    "tasks_days"
  ],
  "fin-gl-cogs-inventory-shrink-je": [
    "book_end_cents",
    "freight_cents",
    "opening_cents",
    "physical_cents",
    "purchases_cents"
  ],
  "fin-gl-corp-card-amex-stmt-tie": [
    "approved_cents",
    "approved_count",
    "personal_cents",
    "personal_count",
    "stmt_cents",
    "stmt_count"
  ],
  "fin-gl-crypto-custody-gas-recon": [
    "close_units",
    "open_units",
    "txns",
    "txns_csv"
  ],
  "fin-gl-dta-dtl-basis-rollfwd": [
    "book",
    "rate_bps",
    "tax",
    "va"
  ],
  "fin-gl-equity-statement-asc505": [
    "aoci0",
    "apic",
    "apic0",
    "buy",
    "close",
    "cs",
    "cs0",
    "div",
    "ni",
    "oci",
    "re0",
    "sbc",
    "tsy0"
  ],
  "fin-gl-escrow-three-way-trust": [
    "bank",
    "book",
    "checks",
    "clients",
    "transit"
  ],
  "fin-gl-espp-lookback-asc718": [
    "end",
    "periods",
    "s0",
    "s1",
    "shares",
    "start"
  ],
  "fin-gl-interco-fa-gain-elim": [
    "accum_dep_cents",
    "buyer_dep_cents",
    "cost_cents",
    "sale_cents",
    "seller_dep_cents"
  ],
  "fin-gl-interco-inv-profit-elim": [
    "gm_bps",
    "sales_cents",
    "unsold_bps"
  ],
  "fin-gl-internal-sw-cap-350-40": [
    "amort_months",
    "app_hours",
    "life_months",
    "post_hours",
    "prelim_hours",
    "rate_cents"
  ],
  "fin-gl-lcm-nrv-writedown-330": [
    "prior_wd",
    "unit_cost",
    "unit_disp",
    "unit_sell",
    "units"
  ],
  "fin-gl-lifo-reserve-conformity": [
    "close_fifo",
    "close_lifo",
    "liq_layer_cost",
    "open_fifo",
    "open_lifo",
    "replacement_cost",
    "tax_bps"
  ]
}.items()}
CSV_MODES = {
  "fin-gl-adyen-interchange-icpp": [
    "rows",
    "settlement_csv"
  ],
  "fin-gl-appstore-play-payout-tie": [
    "rows",
    "payout_csv"
  ],
  "fin-gl-crypto-custody-gas-recon": [
    "txns",
    "txns_csv"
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
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_accrued_payroll_split(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            d = {}
        req = ("start_date", "end_date", "cutoff_date", "gross_cents", "fica_cents", "match_cents")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        start = u.parse_date(d["start_date"]) if isinstance(d["start_date"], str) else None
        end = u.parse_date(d["end_date"]) if isinstance(d["end_date"], str) else None
        cut = u.parse_date(d["cutoff_date"]) if isinstance(d["cutoff_date"], str) else None
        if start is None or end is None or cut is None:
            return u.inv(tid, "bad_date")
        if end < start or cut < start or cut > end or (end - start).days > 400:
            return u.inv(tid, "date_order")
        gross = u.int_in(d["gross_cents"], 0, 10 ** 15)
        fica = u.int_in(d["fica_cents"], 0, 10 ** 15)
        match = u.int_in(d["match_cents"], 0, 10 ** 15)
        if gross is None or fica is None or match is None:
            return u.inv(tid, "bad_field")
        step = datetime.timedelta(days=1)
        day = start
        total = 0
        accrued = 0
        while day <= end:
            if day.weekday() < 5:
                total += 1
                if day > cut:
                    accrued += 1
            day += step
        if total == 0:
            return u.inv(tid, "no_business_days")
        gross_acc = u.div_he(gross * accrued, total)
        fica_acc = u.div_he(fica * accrued, total)
        match_acc = u.div_he(match * accrued, total)
        return {
            "task_id": tid,
            "status": "valid",
            "total_business_days": total,
            "accrued_business_days": accrued,
            "gross_accrual_cents": gross_acc,
            "fica_accrual_cents": fica_acc,
            "match_accrual_cents": match_acc,
            "reversal_cents": gross_acc + fica_acc + match_acc,
        }

    def fn_check_pto_rollforward(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("employee_id", "begin_hours", "earned_hours", "used_hours", "expired_hours", "hourly_rate_cents", "fica_rate_bps", "cap_hours")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        emp = u.str_id(d["employee_id"]) if isinstance(d["employee_id"], str) else None
        if emp is None:
            return u.inv(tid, "bad_field")
        begin = u.int_in(d["begin_hours"], 0, 10 ** 7)
        earned = u.int_in(d["earned_hours"], 0, 10 ** 7)
        used = u.int_in(d["used_hours"], 0, 10 ** 7)
        expired = u.int_in(d["expired_hours"], 0, 10 ** 7)
        rate = u.int_in(d["hourly_rate_cents"], 0, 10 ** 9)
        rate_bps = u.int_in(d["fica_rate_bps"], 0, 10000)
        cap = u.int_in(d["cap_hours"], 0, 10 ** 7)
        if begin is None or earned is None or used is None or expired is None or rate is None or rate_bps is None or cap is None:
            return u.inv(tid, "bad_field")
        before_cap = begin + earned
        after_cap = before_cap if before_cap < cap else cap
        end_hours = after_cap - used - expired
        if end_hours < 0:
            return u.inv(tid, "negative_pto")
        wage_liab = end_hours * rate
        fica = u.div_he(wage_liab * rate_bps, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "employee_id": emp,
            "ending_hours": end_hours,
            "liability_cents": wage_liab,
            "fica_burden_cents": fica,
            "total_liability_cents": wage_liab + fica,
        }

    def fn_check_adyen_interchange(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        header = ("gross_cents", "interchange_cents", "scheme_cents", "markup_cents", "fx_cents")
        keys = ("gross_cents", "interchange_cents", "scheme_cents", "markup_cents", "fx_cents")
        if "rows" in d and d["rows"] is not None:
            rows = d["rows"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_row")
        elif "settlement_csv" in d and d["settlement_csv"] is not None:
            raw = d["settlement_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, header, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            return u.need(tid, ["rows", "settlement_csv"])
        if len(rows) == 0:
            return u.inv(tid, "empty_rows")
        if len(rows) > 50:
            return u.inv(tid, "bad_row")
        totals = [0, 0, 0, 0, 0]
        for row in rows:
            vals = []
            if isinstance(row, dict):
                for k in keys:
                    if k not in row:
                        return u.inv(tid, "bad_row")
                    v = u.int_in(row[k], 0, 10 ** 14)
                    if v is None:
                        return u.inv(tid, "bad_row")
                    vals.append(v)
            elif isinstance(row, (list, tuple)):
                if len(row) != 5:
                    return u.inv(tid, "bad_row")
                for cell in row:
                    if not isinstance(cell, str):
                        return u.inv(tid, "bad_row")
                    v = u.csv_int(cell, 0, 10 ** 14)
                    if v is None:
                        return u.inv(tid, "bad_row")
                    vals.append(v)
            else:
                return u.inv(tid, "bad_row")
            for i in range(5):
                totals[i] += vals[i]
        gross = totals[0]
        fees = totals[1] + totals[2] + totals[3] + totals[4]
        if gross <= 0:
            return u.inv(tid, "bad_row")
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": gross,
            "interchange_cents": totals[1],
            "scheme_cents": totals[2],
            "markup_cents": totals[3],
            "fx_cents": totals[4],
            "total_fees_cents": fees,
            "net_cents": gross - fees,
            "effective_bps": u.div_he(fees * 10000, gross),
        }

    def fn_check_amazon_fba(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("principal_cents", "promo_cents", "fba_fee_cents", "referral_fee_cents", "ads_cents", "reserve_hold_cents", "reserve_release_cents")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        nums = []
        for k in req:
            x = u.int_in(d[k], 0, 10 ** 15)
            if x is None:
                return u.inv(tid, "bad_field")
            nums.append(x)
        principal = nums[0]
        promo = nums[1]
        fees = nums[2] + nums[3] + nums[4]
        reserve_net = nums[5] - nums[6]
        return {
            "task_id": tid,
            "status": "valid",
            "principal_cents": principal,
            "promo_cents": promo,
            "fees_cents": fees,
            "reserve_net_cents": reserve_net,
            "net_deposit_cents": principal + promo - fees - reserve_net,
        }

    def fn_check_appstore_payout(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        header = ("gross_minor", "fee_bps", "vat_bps", "fx_num", "fx_den")
        keys = ("gross_minor", "fee_bps", "vat_bps", "fx_num", "fx_den")
        if "rows" in d and d["rows"] is not None:
            rows = d["rows"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_row")
        elif "payout_csv" in d and d["payout_csv"] is not None:
            raw = d["payout_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, header, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            return u.need(tid, ["payout_csv", "rows"])
        if len(rows) == 0:
            return u.inv(tid, "empty_rows")
        if len(rows) > 50:
            return u.inv(tid, "bad_row")
        gross_total = fee_total = vat_total = wire_total = 0
        bounds = ((0, 10 ** 15), (0, 10000), (0, 10000), (1, 10 ** 12), (1, 10 ** 12))
        for row in rows:
            vals = []
            if isinstance(row, dict):
                for i, k in enumerate(keys):
                    if k not in row:
                        return u.inv(tid, "bad_row")
                    v = u.int_in(row[k], bounds[i][0], bounds[i][1])
                    if v is None:
                        return u.inv(tid, "bad_row")
                    vals.append(v)
            elif isinstance(row, (list, tuple)):
                if len(row) != 5:
                    return u.inv(tid, "bad_row")
                for i, cell in enumerate(row):
                    if not isinstance(cell, str):
                        return u.inv(tid, "bad_row")
                    v = u.csv_int(cell, bounds[i][0], bounds[i][1])
                    if v is None:
                        return u.inv(tid, "bad_row")
                    vals.append(v)
            else:
                return u.inv(tid, "bad_row")
            usd = u.div_he(vals[0] * vals[3], vals[4])
            fee = u.div_he(usd * vals[1], 10000)
            vat = u.div_he(usd * vals[2], 10000)
            gross_total += usd
            fee_total += fee
            vat_total += vat
            wire_total += usd - fee - vat
        return {
            "task_id": tid,
            "status": "valid",
            "gross_usd_cents": gross_total,
            "store_fee_cents": fee_total,
            "vat_cents": vat_total,
            "net_wire_cents": wire_total,
        }

    CHECK_FNS = {
        "fin-gl-accrued-payroll-split": fn_check_accrued_payroll_split,
        "fin-gl-accrued-pto-rollforward": fn_check_pto_rollforward,
        "fin-gl-adyen-interchange-icpp": fn_check_adyen_interchange,
        "fin-gl-amazon-fba-settlement-je": fn_check_amazon_fba,
        "fin-gl-appstore-play-payout-tie": fn_check_appstore_payout,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_braintree(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("gross_cents", "refunds_cents", "chargebacks_cents", "fees_cents", "ach_cents")
        miss = sorted([k for k in keys if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        parsed = []
        for k in keys:
            v = u.int_in(d[k], 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "bad_amount")
            parsed.append(v)
        gross = parsed[0]
        refunds = parsed[1]
        chargebacks = parsed[2]
        fees = parsed[3]
        ach = parsed[4]
        net = gross - refunds - chargebacks - fees
        if net < 0:
            return u.inv(tid, "negative_net")
        if net != ach:
            return u.inv(tid, "tie_mismatch")
        return {
            "task_id": tid, "status": "valid",
            "gross_cents": gross, "fees_cents": fees,
            "net_cents": net, "ach_cents": ach, "ties": True,
        }

    def fn_check_camt053(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("iban", "opbd_cents", "crdt_cents", "dbit_cents", "clbd_cents", "ntry_cents")
        miss = sorted([k for k in keys if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        iban = u.str_id(d["iban"], 34)
        if iban is None:
            return u.inv(tid, "bad_iban")
        parsed = []
        for k in keys[1:]:
            v = u.int_in(d[k], 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "bad_amount")
            parsed.append(v)
        opbd = parsed[0]
        crdt = parsed[1]
        dbit = parsed[2]
        clbd = parsed[3]
        ntry = parsed[4]
        proof = opbd + crdt - dbit
        if proof != clbd:
            return u.inv(tid, "clbd_mismatch")
        if ntry != crdt:
            return u.inv(tid, "ntry_mismatch")
        return {
            "task_id": tid, "status": "valid", "iban": iban,
            "proof_cents": proof, "clbd_cents": clbd, "ntry_cents": ntry, "ties": True,
        }

    def fn_check_close_dag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("tasks_days", "edges", "deadline_day")
        miss = sorted([k for k in keys if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        tr = d["tasks_days"]
        er = d["edges"]
        if not isinstance(tr, str):
            return u.inv(tid, "bad_tasks")
        if not isinstance(er, str):
            return u.inv(tid, "bad_edges")
        deadline = u.int_in(d["deadline_day"], 0, 100000)
        if deadline is None:
            return u.inv(tid, "bad_deadline")
        if not tr:
            return u.inv(tid, "bad_tasks")
        durs = {}
        for part in tr.split(","):
            pieces = part.split(":")
            if len(pieces) != 2:
                return u.inv(tid, "bad_tasks")
            name = pieces[0]
            ds = pieces[1]
            if not name or not all((c.isalnum() or c in "_-") for c in name):
                return u.inv(tid, "bad_tasks")
            if not ds.isdigit():
                return u.inv(tid, "bad_tasks")
            dur = int(ds)
            if dur <= 0 or dur > 100000 or name in durs:
                return u.inv(tid, "bad_tasks")
            durs[name] = dur
        succ = {n: [] for n in durs}
        pred = {n: [] for n in durs}
        seen = set()
        if er:
            for part in er.split(","):
                pieces = part.split(">")
                if len(pieces) != 2:
                    return u.inv(tid, "bad_edges")
                a = pieces[0]
                b = pieces[1]
                if a not in durs or b not in durs or a == b:
                    return u.inv(tid, "bad_edges")
                key = a + ">" + b
                if key in seen:
                    return u.inv(tid, "bad_edges")
                seen.add(key)
                succ[a].append(b)
                pred[b].append(a)
        indeg = {n: len(pred[n]) for n in durs}
        queue = []
        for n in durs:
            if indeg[n] == 0:
                queue.append(n)
        finish = {}
        processed = 0
        while queue:
            n = queue.pop(0)
            processed += 1
            base = 0
            for p in pred[n]:
                if finish[p] > base:
                    base = finish[p]
            finish[n] = base + durs[n]
            for m in succ[n]:
                indeg[m] -= 1
                if indeg[m] == 0:
                    queue.append(m)
        if processed != len(durs):
            return u.inv(tid, "cycle")
        critical = 0
        for n in durs:
            if finish[n] > critical:
                critical = finish[n]
        return {
            "task_id": tid, "status": "valid",
            "critical_days": critical, "slack_days": deadline - critical,
            "overdue": critical > deadline, "task_count": len(durs),
        }

    def fn_check_cogs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("opening_cents", "purchases_cents", "freight_cents", "book_end_cents", "physical_cents")
        miss = sorted([k for k in keys if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        parsed = []
        for k in keys:
            v = u.int_in(d[k], 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "bad_amount")
            parsed.append(v)
        opening = parsed[0]
        purchases = parsed[1]
        freight = parsed[2]
        book_end = parsed[3]
        physical = parsed[4]
        if physical > book_end:
            return u.inv(tid, "overcount")
        book_cogs = opening + purchases + freight - book_end
        if book_cogs < 0:
            return u.inv(tid, "negative_book_cogs")
        shrink = book_end - physical
        return {
            "task_id": tid, "status": "valid",
            "book_cogs_cents": book_cogs, "shrink_cents": shrink,
            "cogs_cents": book_cogs + shrink, "physical_cents": physical,
        }

    def fn_check_corp_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("stmt_count", "approved_count", "personal_count",
                "stmt_cents", "approved_cents", "personal_cents")
        miss = sorted([k for k in keys if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        counts = []
        for k in keys[:3]:
            v = u.int_in(d[k], 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_count")
            counts.append(v)
        cents = []
        for k in keys[3:]:
            v = u.int_in(d[k], 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "bad_amount")
            cents.append(v)
        sc, ac, pc = counts
        sa, aa, pa = cents
        if ac + pc > sc or aa + pa > sa:
            return u.inv(tid, "match_exceeds_statement")
        return {
            "task_id": tid, "status": "valid",
            "unsubmitted_count": sc - ac - pc,
            "unsubmitted_cents": sa - aa - pa,
            "stmt_count": sc, "stmt_cents": sa,
        }

    CHECK_FNS = {
        "fin-gl-braintree-amex-optblue": fn_check_braintree,
        "fin-gl-camt053-xml-recon": fn_check_camt053,
        "fin-gl-close-checklist-dag-path": fn_check_close_dag,
        "fin-gl-cogs-inventory-shrink-je": fn_check_cogs,
        "fin-gl-corp-card-amex-stmt-tie": fn_check_corp_card,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_crypto(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = [f for f in ("open_units", "close_units") if f not in d or d[f] is None]
        if need:
            return u.need(tid, need)
        if d.get("txns") is None and d.get("txns_csv") is None:
            return u.need(tid, ["txns"])
        open_u = u.int_in(d.get("open_units"), 0, 10**15)
        close_u = u.int_in(d.get("close_units"), 0, 10**15)
        if open_u is None or close_u is None:
            return u.inv(tid, "bad_int")
        parsed_rows = []
        raw = d.get("txns_csv")
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("kind", "units", "fee", "spot", "ok"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                if not isinstance(row[0], str) or row[0] not in ("deposit", "withdraw"):
                    return u.inv(tid, "bad_csv")
                units = u.csv_int(row[1], 0, 10**15)
                fee = u.csv_int(row[2], 0, 10**15)
                spot = u.csv_int(row[3], 0, 10**15)
                ok = u.csv_bool(row[4])
                if None in (units, fee, spot, ok):
                    return u.inv(tid, "bad_csv")
                if ok is not True:
                    return u.inv(tid, "unsettled")
                parsed_rows.append([row[0], units, fee, spot])
        else:
            seq = d.get("txns")
            if not isinstance(seq, list):
                return u.inv(tid, "bad_txns")
            for item in seq:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_txns")
                kind = item.get("kind")
                if not isinstance(kind, str) or kind not in ("deposit", "withdraw"):
                    return u.inv(tid, "bad_kind")
                units = u.int_in(item.get("units"), 0, 10**15)
                fee = u.int_in(item.get("fee"), 0, 10**15)
                spot = u.int_in(item.get("spot"), 0, 10**15)
                ok = item.get("ok")
                if not isinstance(ok, bool):
                    return u.inv(tid, "bad_bool")
                if units is None or fee is None or spot is None:
                    return u.inv(tid, "bad_int")
                if ok is not True:
                    return u.inv(tid, "unsettled")
                parsed_rows.append([kind, units, fee, spot])
        balance = open_u
        total_fee = 0
        total_gas = 0
        for kind, units, fee, spot in parsed_rows:
            balance += units if kind == "deposit" else -units
            balance -= fee
            total_fee += fee
            total_gas += u.div_he(fee * spot, 1000000)
        if balance != close_u:
            return u.inv(tid, "unreconciled")
        return {
            "task_id": tid,
            "status": "valid",
            "closing_units": close_u,
            "net_units": balance - open_u,
            "total_gas_units": total_fee,
            "gas_expense_cents": total_gas,
            "reconciled": True,
        }

    def fn_check_dta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("book", "tax", "rate_bps", "va") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        book_v = u.int_in(d.get("book"), -10**15, 10**15)
        tax_v = u.int_in(d.get("tax"), -10**15, 10**15)
        rate_v = u.int_in(d.get("rate_bps"), 0, 10000)
        va_v = u.int_in(d.get("va"), 0, 10**15)
        if book_v is None or tax_v is None or rate_v is None or va_v is None:
            return u.inv(tid, "bad_int")
        delta = book_v - tax_v
        dta = u.div_he((-delta if delta < 0 else 0) * rate_v, 10000)
        dtl = u.div_he((delta if delta > 0 else 0) * rate_v, 10000)
        if va_v > dta:
            return u.inv(tid, "va_exceeds_dta")
        net_dta_v = dta - va_v
        return {
            "task_id": tid,
            "status": "valid",
            "dta_cents": dta,
            "dtl_cents": dtl,
            "va_cents": va_v,
            "net_dta_cents": net_dta_v,
            "net_position_cents": net_dta_v - dtl,
        }

    def fn_check_equity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("cs0", "apic0", "tsy0", "aoci0", "re0", "cs", "apic", "sbc", "buy", "div", "oci", "ni", "close")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        nums = {}
        for f in fields:
            x = u.int_in(d.get(f), -10**15, 10**15)
            if x is None:
                return u.inv(tid, "bad_int")
            nums[f] = x
        cols = [
            nums["cs0"] + nums["cs"],
            nums["apic0"] + nums["apic"] + nums["sbc"],
            nums["tsy0"] - nums["buy"],
            nums["aoci0"] + nums["oci"],
            nums["re0"] + nums["ni"] - nums["div"],
        ]
        total = sum(cols)
        if total != nums["close"]:
            return u.inv(tid, "unreconciled")
        return {
            "task_id": tid,
            "status": "valid",
            "closing_common_stock_cents": cols[0],
            "closing_apic_cents": cols[1],
            "closing_treasury_cents": cols[2],
            "closing_aoci_cents": cols[3],
            "closing_retained_earnings_cents": cols[4],
            "closing_total_equity_cents": total,
            "tied": True,
        }

    def fn_check_escrow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("bank", "transit", "checks", "book", "clients") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        bank_v = u.int_in(d.get("bank"), 0, 10**15)
        transit_v = u.int_in(d.get("transit"), 0, 10**15)
        checks_v = u.int_in(d.get("checks"), 0, 10**15)
        book_v = u.int_in(d.get("book"), 0, 10**15)
        if bank_v is None or transit_v is None or checks_v is None or book_v is None:
            return u.inv(tid, "bad_int")
        rows = d.get("clients")
        if not isinstance(rows, list) or len(rows) > 1000:
            return u.inv(tid, "bad_clients")
        ids = set()
        client_sum = 0
        for pair in rows:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                return u.inv(tid, "bad_clients")
            cid = u.str_id(pair[0], cap=80)
            amt = u.int_in(pair[1], -10**15, 10**15)
            if cid is None:
                return u.inv(tid, "bad_client_id")
            if amt is None:
                return u.inv(tid, "bad_int")
            if amt < 0:
                return u.inv(tid, "negative_client")
            if cid in ids:
                return u.inv(tid, "duplicate_client")
            ids.add(cid)
            client_sum += amt
        adj = bank_v + transit_v - checks_v
        if adj != book_v or book_v != client_sum:
            return u.inv(tid, "three_way_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "adjusted_bank_cents": adj,
            "book_cash_cents": book_v,
            "client_total_cents": client_sum,
            "client_count": len(rows),
            "tie": True,
        }

    def fn_check_espp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("start", "end", "s0", "s1", "shares", "periods") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        start_d = u.parse_date(d.get("start"))
        end_d = u.parse_date(d.get("end"))
        if start_d is None or end_d is None:
            return u.inv(tid, "bad_date")
        if end_d < start_d:
            return u.inv(tid, "bad_dates")
        s0_v = u.int_in(d.get("s0"), 0, 10**15)
        s1_v = u.int_in(d.get("s1"), 0, 10**15)
        sh = u.int_in(d.get("shares"), 0, 10**12)
        per_n = u.int_in(d.get("periods"), 1, 120)
        if s0_v is None or s1_v is None or sh is None or per_n is None:
            return u.inv(tid, "bad_int")
        days_v = (end_d - start_d).days + 1
        disc = u.div_he(1500 * s0_v, 10000)
        if s1_v > s0_v:
            call_v = u.div_he(8500 * (s1_v - s0_v), 10000)
            put_v = 0
        else:
            call_v = 0
            put_v = u.div_he(1500 * (s0_v - s1_v), 10000)
        ps = disc + call_v + put_v
        total_v = ps * sh
        each = u.div_he(total_v, per_n)
        last = total_v - each * (per_n - 1)
        return {
            "task_id": tid,
            "status": "valid",
            "discount_cents": disc,
            "call_cents": call_v,
            "put_cents": put_v,
            "comp_per_share_cents": ps,
            "total_comp_cents": total_v,
            "offering_days": days_v,
            "period_expense_cents": each,
            "final_period_expense_cents": last,
        }

    CHECK_FNS = {
        "fin-gl-crypto-custody-gas-recon": fn_check_crypto,
        "fin-gl-dta-dtl-basis-rollfwd": fn_check_dta,
        "fin-gl-equity-statement-asc505": fn_check_equity,
        "fin-gl-escrow-three-way-trust": fn_check_escrow,
        "fin-gl-espp-lookback-asc718": fn_check_espp,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_fa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("sale_cents", "cost_cents", "accum_dep_cents", "buyer_dep_cents", "seller_dep_cents")
        miss = [k for k in keys if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        if len(d) != len(keys):
            return u.inv(tid, "bad_input")
        for k in keys:
            if k not in d:
                return u.inv(tid, "bad_input")
        sale = u.int_in(d.get("sale_cents"), 0, 10**12)
        cost = u.int_in(d.get("cost_cents"), 0, 10**12)
        acc = u.int_in(d.get("accum_dep_cents"), 0, 10**12)
        bdep = u.int_in(d.get("buyer_dep_cents"), 0, 10**12)
        sdep = u.int_in(d.get("seller_dep_cents"), 0, 10**12)
        if sale is None or cost is None or acc is None or bdep is None or sdep is None:
            return u.inv(tid, "bad_input")
        if acc > cost:
            return u.inv(tid, "bad_input")
        nbv = cost - acc
        gain = sale - nbv
        dep_delta = bdep - sdep
        net_reduction = gain - dep_delta
        debits = 0
        debits += gain if gain > 0 else -gain
        debits += dep_delta if dep_delta > 0 else -dep_delta
        return {"task_id": tid, "status": "valid", "gain_cents": gain, "dep_delta_cents": dep_delta,
                "net_asset_reduction_cents": net_reduction, "total_debit_cents": debits, "total_credit_cents": debits}

    def fn_check_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("sales_cents", "gm_bps", "unsold_bps")
        miss = [k for k in keys if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        if len(d) != len(keys):
            return u.inv(tid, "bad_input")
        sales = u.int_in(d.get("sales_cents"), 0, 10**12)
        gm = u.int_in(d.get("gm_bps"), 0, 10000)
        unsold = u.int_in(d.get("unsold_bps"), 0, 10000)
        if sales is None or gm is None or unsold is None:
            return u.inv(tid, "bad_input")
        inv_at_transfer = u.div_he(unsold * sales, 10000)
        unrealized = u.div_he(gm * inv_at_transfer, 10000)
        return {"task_id": tid, "status": "valid", "ending_unsold_inventory_cents": inv_at_transfer,
                "unrealized_gross_profit_cents": unrealized, "elimination_debit_cents": unrealized,
                "elimination_credit_cents": unrealized, "inventory_reduction_cents": unrealized}

    def fn_check_sw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("prelim_hours", "app_hours", "post_hours", "rate_cents", "life_months", "amort_months")
        miss = [k for k in keys if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        if len(d) != len(keys):
            return u.inv(tid, "bad_input")
        prelim = u.int_in(d.get("prelim_hours"), 0, 10**7)
        app = u.int_in(d.get("app_hours"), 0, 10**7)
        post = u.int_in(d.get("post_hours"), 0, 10**7)
        rate = u.int_in(d.get("rate_cents"), 0, 10**10)
        life = u.int_in(d.get("life_months"), 1, 600)
        am = u.int_in(d.get("amort_months"), 0, 600)
        if prelim is None or app is None or post is None or rate is None or life is None or am is None:
            return u.inv(tid, "bad_input")
        if am > life:
            return u.inv(tid, "bad_input")
        cap = app * rate
        exp = rate * (prelim + post)
        amort = u.div_he(am * cap, life)
        return {"task_id": tid, "status": "valid", "capitalized_cost_cents": cap,
                "expensed_cost_cents": exp, "amortization_cents": amort,
                "ending_net_cents": cap - amort}

    def fn_check_lcm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("units", "unit_cost", "unit_sell", "unit_disp", "prior_wd")
        miss = [k for k in keys if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        if len(d) != len(keys):
            return u.inv(tid, "bad_input")
        units = u.int_in(d.get("units"), 0, 10**8)
        ucost = u.int_in(d.get("unit_cost"), 0, 10**12)
        usell = u.int_in(d.get("unit_sell"), 0, 10**12)
        udisp = u.int_in(d.get("unit_disp"), 0, 10**12)
        prior = u.int_in(d.get("prior_wd"), 0, 10**12)
        if units is None or ucost is None or usell is None or udisp is None or prior is None:
            return u.inv(tid, "bad_input")
        if udisp > usell:
            return u.inv(tid, "bad_input")
        total_cost = units * ucost
        if prior > total_cost:
            return u.inv(tid, "bad_input")
        total_nrv = units * (usell - udisp)
        req = total_cost - total_nrv
        if req < 0:
            req = 0
        end_wd = req if req > prior else prior
        add = end_wd - prior
        return {"task_id": tid, "status": "valid", "cost_cents": total_cost, "nrv_cents": total_nrv,
                "carrying_cents": total_cost - end_wd, "required_writedown_cents": req,
                "ending_writedown_cents": end_wd, "additional_writedown_cents": add,
                "journal_debit_cents": add, "journal_credit_cents": add}

    def fn_check_lifo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("open_fifo", "open_lifo", "close_fifo", "close_lifo", "tax_bps", "liq_layer_cost", "replacement_cost")
        miss = [k for k in keys if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        if len(d) != len(keys):
            return u.inv(tid, "bad_input")
        of = u.int_in(d.get("open_fifo"), 0, 10**12)
        ol = u.int_in(d.get("open_lifo"), 0, 10**12)
        cf = u.int_in(d.get("close_fifo"), 0, 10**12)
        cl = u.int_in(d.get("close_lifo"), 0, 10**12)
        tax = u.int_in(d.get("tax_bps"), 0, 10000)
        llc = u.int_in(d.get("liq_layer_cost"), 0, 10**12)
        repl = u.int_in(d.get("replacement_cost"), 0, 10**12)
        if of is None or ol is None or cf is None or cl is None or tax is None or llc is None or repl is None:
            return u.inv(tid, "bad_input")
        if of < ol or cf < cl or repl < llc:
            return u.inv(tid, "bad_input")
        ores = of - ol
        cres = cf - cl
        chg = cres - ores
        inc = chg if chg > 0 else 0
        dec = 0 - chg if chg < 0 else 0
        dist = repl - llc
        ltax = u.div_he(tax * dist, 10000)
        return {"task_id": tid, "status": "valid", "opening_reserve_cents": ores,
                "closing_reserve_cents": cres, "reserve_change_cents": chg,
                "reserve_increase_cents": inc, "reserve_decrease_cents": dec,
                "liquidation_pretax_distortion_cents": dist, "liquidation_tax_effect_cents": ltax,
                "liquidation_after_tax_cents": dist - ltax}

    CHECK_FNS = {
        "fin-gl-interco-fa-gain-elim": fn_check_fa,
        "fin-gl-interco-inv-profit-elim": fn_check_inv,
        "fin-gl-internal-sw-cap-350-40": fn_check_sw,
        "fin-gl-lcm-nrv-writedown-330": fn_check_lcm,
        "fin-gl-lifo-reserve-conformity": fn_check_lifo,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Biweekly payroll straddling month-end to workday accrual & Day-1 reversal": "fin-gl-accrued-payroll-split",
  "Employee PTO hour balances + pay rates + cap/forfeiture rules to PTO JE": "fin-gl-accrued-pto-rollforward",
  "Adyen settlement detail CSV (IC++, scheme fees, markup) to fee-audit JE": "fin-gl-adyen-interchange-icpp",
  "Amazon Seller Central settlement flat file to FBA/ad/reserve/payout JE": "fin-gl-amazon-fba-settlement-je",
  "Apple App Store & Google Play monthly financial CSV to gross/store-fee JE": "fin-gl-appstore-play-payout-tie",
  "Braintree & Amex OptBlue batch files to gross/discount/net bank tie-out": "fin-gl-braintree-amex-optblue",
  "ISO 20022 camt.053 XML bank statement to OPBD/CLBD & Ntry ledger tie-out": "fin-gl-camt053-xml-recon",
  "Month-end close task list + durations + dependencies to critical path JSON": "fin-gl-close-checklist-dag-path",
  "Opening inventory + purchases + freight - physical count to COGS/shrink JE": "fin-gl-cogs-inventory-shrink-je",
  "Corporate card monthly statement vs approved T&E batches to personal/open": "fin-gl-corp-card-amex-stmt-tie",
  "On-chain UTXO/ERC-20 txns + exchange CSV to corporate custody & gas JE": "fin-gl-crypto-custody-gas-recon",
  "Book-vs-tax temporary basis diffs (FA/NOL/accruals) to ending DTA/DTL sched": "fin-gl-dta-dtl-basis-rollfwd",
  "Common stock, APIC, treasury, AOCI & RE events to Statement of Equity tie": "fin-gl-equity-statement-asc505",
  "Escrow bank statement + trust ledger + client trial balance to 3-way tie": "fin-gl-escrow-three-way-trust",
  "ESPP 15% discount + 6m/24m lookback inputs to ASC 718 comp expense sched": "fin-gl-espp-lookback-asc718",
  "Intercompany fixed-asset sale gain + dep delta to consolidated basis JE": "fin-gl-interco-fa-gain-elim",
  "Upstream/downstream IC inventory sales + ending unsold % to profit elim": "fin-gl-interco-inv-profit-elim",
  "Eng sprint logs (prelim/app-dev/post-impl) to ASC 350-40 capitalized SW": "fin-gl-internal-sw-cap-350-40",
  "SKU inventory cost vs selling price minus disposal cost to ASC 330 NRV JE": "fin-gl-lcm-nrv-writedown-330",
  "FIFO vs LIFO valuation layers to LIFO reserve delta & liquidation impact": "fin-gl-lifo-reserve-conformity"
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
                return ["FIX: unknown workflow slug. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow slug; match the opening Subject/Ticket/Memo/Work Request title line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed bullet key, or wrong JSON type.{cnt_hint} Copy ONLY the exact bullet keys from the memo; never invent keys from the title."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY bullet from the memo verbatim."]
        return [f"FIX: extracted payload disagrees with the memo bullets.{cnt_hint} Copy every bullet key and value verbatim without inventing, dropping, renaming, or reformatting."]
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
