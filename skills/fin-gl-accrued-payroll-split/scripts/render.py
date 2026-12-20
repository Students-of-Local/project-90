#!/usr/bin/env python3
"""Deterministic renderer for fin-gl-accrued-payroll-split."""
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
    def fn_render_accrued_payroll_split(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            d = {}
        req = ("start_date", "end_date", "cutoff_date", "gross_cents", "fica_cents", "match_cents")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        sd = u.parse_date(d["start_date"]) if isinstance(d["start_date"], str) else None
        ed = u.parse_date(d["end_date"]) if isinstance(d["end_date"], str) else None
        cd = u.parse_date(d["cutoff_date"]) if isinstance(d["cutoff_date"], str) else None
        if sd is None or ed is None or cd is None:
            return u.inv(tid, "bad_date")
        if ed < sd or cd < sd or cd > ed or (ed - sd).days > 400:
            return u.inv(tid, "date_order")
        g = u.int_in(d["gross_cents"], 0, 10 ** 15)
        f = u.int_in(d["fica_cents"], 0, 10 ** 15)
        m = u.int_in(d["match_cents"], 0, 10 ** 15)
        if g is None or f is None or m is None:
            return u.inv(tid, "bad_field")
        one = datetime.timedelta(days=1)
        cur = sd
        total = 0
        acc = 0
        while cur <= ed:
            if cur.weekday() < 5:
                total += 1
                if cur > cd:
                    acc += 1
            cur += one
        if total == 0:
            return u.inv(tid, "no_business_days")
        ga = u.div_he(g * acc, total)
        fa = u.div_he(f * acc, total)
        ma = u.div_he(m * acc, total)
        return {
            "task_id": tid,
            "status": "valid",
            "total_business_days": total,
            "accrued_business_days": acc,
            "gross_accrual_cents": ga,
            "fica_accrual_cents": fa,
            "match_accrual_cents": ma,
            "reversal_cents": ga + fa + ma,
        }

    def fn_render_pto_rollforward(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("employee_id", "begin_hours", "earned_hours", "used_hours", "expired_hours", "hourly_rate_cents", "fica_rate_bps", "cap_hours")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        emp = u.str_id(d["employee_id"]) if isinstance(d["employee_id"], str) else None
        if emp is None:
            return u.inv(tid, "bad_field")
        b = u.int_in(d["begin_hours"], 0, 10 ** 7)
        e = u.int_in(d["earned_hours"], 0, 10 ** 7)
        us = u.int_in(d["used_hours"], 0, 10 ** 7)
        ex = u.int_in(d["expired_hours"], 0, 10 ** 7)
        rate = u.int_in(d["hourly_rate_cents"], 0, 10 ** 9)
        bps = u.int_in(d["fica_rate_bps"], 0, 10000)
        cap = u.int_in(d["cap_hours"], 0, 10 ** 7)
        if b is None or e is None or us is None or ex is None or rate is None or bps is None or cap is None:
            return u.inv(tid, "bad_field")
        available = b + e
        capped = available if available <= cap else cap
        ending = capped - us - ex
        if ending < 0:
            return u.inv(tid, "negative_pto")
        liability = ending * rate
        burden = u.div_he(liability * bps, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "employee_id": emp,
            "ending_hours": ending,
            "liability_cents": liability,
            "fica_burden_cents": burden,
            "total_liability_cents": liability + burden,
        }

    def fn_render_adyen_interchange(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        header = ("gross_cents", "interchange_cents", "scheme_cents", "markup_cents", "fx_cents")
        rowkeys = ("gross_cents", "interchange_cents", "scheme_cents", "markup_cents", "fx_cents")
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
        gross = inter = scheme = markup = fx = 0
        for row in rows:
            vals = []
            if isinstance(row, dict):
                for k in rowkeys:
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
            gross += vals[0]
            inter += vals[1]
            scheme += vals[2]
            markup += vals[3]
            fx += vals[4]
        total_fees = inter + scheme + markup + fx
        if gross <= 0:
            return u.inv(tid, "bad_row")
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": gross,
            "interchange_cents": inter,
            "scheme_cents": scheme,
            "markup_cents": markup,
            "fx_cents": fx,
            "total_fees_cents": total_fees,
            "net_cents": gross - total_fees,
            "effective_bps": u.div_he(total_fees * 10000, gross),
        }

    def fn_render_amazon_fba(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("principal_cents", "promo_cents", "fba_fee_cents", "referral_fee_cents", "ads_cents", "reserve_hold_cents", "reserve_release_cents")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        vals = []
        for k in req:
            v = u.int_in(d[k], 0, 10 ** 15)
            if v is None:
                return u.inv(tid, "bad_field")
            vals.append(v)
        principal, promo, fba, referral, ads, hold, release = vals
        fees = fba + referral + ads
        reserve_net = hold - release
        net = principal + promo - fees - reserve_net
        return {
            "task_id": tid,
            "status": "valid",
            "principal_cents": principal,
            "promo_cents": promo,
            "fees_cents": fees,
            "reserve_net_cents": reserve_net,
            "net_deposit_cents": net,
        }

    def fn_render_appstore_payout(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        header = ("gross_minor", "fee_bps", "vat_bps", "fx_num", "fx_den")
        rowkeys = ("gross_minor", "fee_bps", "vat_bps", "fx_num", "fx_den")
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
        gross_usd = fee_tot = vat_tot = net_tot = 0
        bounds = ((0, 10 ** 15), (0, 10000), (0, 10000), (1, 10 ** 12), (1, 10 ** 12))
        for row in rows:
            vals = []
            if isinstance(row, dict):
                for i, k in enumerate(rowkeys):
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
            g = u.div_he(vals[0] * vals[3], vals[4])
            fee = u.div_he(g * vals[1], 10000)
            vat = u.div_he(g * vals[2], 10000)
            gross_usd += g
            fee_tot += fee
            vat_tot += vat
            net_tot += g - fee - vat
        return {
            "task_id": tid,
            "status": "valid",
            "gross_usd_cents": gross_usd,
            "store_fee_cents": fee_tot,
            "vat_cents": vat_tot,
            "net_wire_cents": net_tot,
        }

    RENDER_FNS = {
        "fin-gl-accrued-payroll-split": fn_render_accrued_payroll_split,
        "fin-gl-accrued-pto-rollforward": fn_render_pto_rollforward,
        "fin-gl-adyen-interchange-icpp": fn_render_adyen_interchange,
        "fin-gl-amazon-fba-settlement-je": fn_render_amazon_fba,
        "fin-gl-appstore-play-payout-tie": fn_render_appstore_payout,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_braintree(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("gross_cents", "refunds_cents", "chargebacks_cents", "fees_cents", "ach_cents")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        vals = []
        for k in req:
            v = u.int_in(d[k], 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "bad_amount")
            vals.append(v)
        gross, refunds, chargebacks, fees, ach = vals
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

    def fn_render_camt053(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("iban", "opbd_cents", "crdt_cents", "dbit_cents", "clbd_cents", "ntry_cents")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        iban = u.str_id(d["iban"], 34)
        if iban is None:
            return u.inv(tid, "bad_iban")
        vals = []
        for k in req[1:]:
            v = u.int_in(d[k], 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "bad_amount")
            vals.append(v)
        opbd, crdt, dbit, clbd, ntry = vals
        proof = opbd + crdt - dbit
        if proof != clbd:
            return u.inv(tid, "clbd_mismatch")
        if ntry != crdt:
            return u.inv(tid, "ntry_mismatch")
        return {
            "task_id": tid, "status": "valid", "iban": iban,
            "proof_cents": proof, "clbd_cents": clbd, "ntry_cents": ntry, "ties": True,
        }

    def fn_render_close_dag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("tasks_days", "edges", "deadline_day")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        tasks_raw = d["tasks_days"]
        edges_raw = d["edges"]
        if not isinstance(tasks_raw, str):
            return u.inv(tid, "bad_tasks")
        if not isinstance(edges_raw, str):
            return u.inv(tid, "bad_edges")
        deadline = u.int_in(d["deadline_day"], 0, 100000)
        if deadline is None:
            return u.inv(tid, "bad_deadline")
        if not tasks_raw:
            return u.inv(tid, "bad_tasks")
        durs = {}
        for part in tasks_raw.split(","):
            pieces = part.split(":")
            if len(pieces) != 2:
                return u.inv(tid, "bad_tasks")
            name, ds = pieces
            if not name or not all((c.isalnum() or c in "_-") for c in name):
                return u.inv(tid, "bad_tasks")
            if not ds.isdigit():
                return u.inv(tid, "bad_tasks")
            dur = int(ds)
            if dur <= 0 or dur > 100000:
                return u.inv(tid, "bad_tasks")
            if name in durs:
                return u.inv(tid, "bad_tasks")
            durs[name] = dur
        succ = {n: [] for n in durs}
        pred = {n: [] for n in durs}
        seen = set()
        if edges_raw:
            for part in edges_raw.split(","):
                pieces = part.split(">")
                if len(pieces) != 2:
                    return u.inv(tid, "bad_edges")
                a, b = pieces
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
        slack = deadline - critical
        return {
            "task_id": tid, "status": "valid",
            "critical_days": critical, "slack_days": slack,
            "overdue": critical > deadline, "task_count": len(durs),
        }

    def fn_render_cogs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("opening_cents", "purchases_cents", "freight_cents", "book_end_cents", "physical_cents")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        vals = []
        for k in req:
            v = u.int_in(d[k], 0, 1000000000000000)
            if v is None:
                return u.inv(tid, "bad_amount")
            vals.append(v)
        opening, purchases, freight, book_end, physical = vals
        if physical > book_end:
            return u.inv(tid, "overcount")
        book_cogs = opening + purchases + freight - book_end
        if book_cogs < 0:
            return u.inv(tid, "negative_book_cogs")
        shrink = book_end - physical
        cogs = book_cogs + shrink
        return {
            "task_id": tid, "status": "valid",
            "book_cogs_cents": book_cogs, "shrink_cents": shrink,
            "cogs_cents": cogs, "physical_cents": physical,
        }

    def fn_render_corp_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("stmt_count", "approved_count", "personal_count",
               "stmt_cents", "approved_cents", "personal_cents")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        counts = []
        for k in req[:3]:
            v = u.int_in(d[k], 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_count")
            counts.append(v)
        cents = []
        for k in req[3:]:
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

    RENDER_FNS = {
        "fin-gl-braintree-amex-optblue": fn_render_braintree,
        "fin-gl-camt053-xml-recon": fn_render_camt053,
        "fin-gl-close-checklist-dag-path": fn_render_close_dag,
        "fin-gl-cogs-inventory-shrink-je": fn_render_cogs,
        "fin-gl-corp-card-amex-stmt-tie": fn_render_corp_card,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_crypto(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("open_units", "close_units") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if (d.get("txns") is None) and (d.get("txns_csv") is None):
            return u.need(tid, ["txns"])
        op = u.int_in(d.get("open_units"), 0, 10**15)
        cl = u.int_in(d.get("close_units"), 0, 10**15)
        if op is None or cl is None:
            return u.inv(tid, "bad_int")
        rows = []
        if d.get("txns_csv") is not None:
            raw = d.get("txns_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("kind", "units", "fee", "spot", "ok"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_csv")
                kind = r[0]
                if not isinstance(kind, str) or kind not in ("deposit", "withdraw"):
                    return u.inv(tid, "bad_csv")
                units = u.csv_int(r[1], 0, 10**15)
                fee = u.csv_int(r[2], 0, 10**15)
                spot = u.csv_int(r[3], 0, 10**15)
                ok = u.csv_bool(r[4])
                if units is None or fee is None or spot is None or ok is None:
                    return u.inv(tid, "bad_csv")
                if not ok:
                    return u.inv(tid, "unsettled")
                rows.append((kind, units, fee, spot))
        else:
            txns = d.get("txns")
            if not isinstance(txns, list):
                return u.inv(tid, "bad_txns")
            for item in txns:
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
                if not ok:
                    return u.inv(tid, "unsettled")
                rows.append((kind, units, fee, spot))
        bal = op
        gas_units = 0
        gas_cents = 0
        for kind, units, fee, spot in rows:
            if kind == "deposit":
                bal += units
            else:
                bal -= units
            bal -= fee
            gas_units += fee
            gas_cents += u.div_he(fee * spot, 1000000)
        if bal != cl:
            return u.inv(tid, "unreconciled")
        return {
            "task_id": tid,
            "status": "valid",
            "closing_units": cl,
            "net_units": bal - op,
            "total_gas_units": gas_units,
            "gas_expense_cents": gas_cents,
            "reconciled": True,
        }

    def fn_render_dta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("book", "tax", "rate_bps", "va") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        book = u.int_in(d.get("book"), -10**15, 10**15)
        tax = u.int_in(d.get("tax"), -10**15, 10**15)
        rate = u.int_in(d.get("rate_bps"), 0, 10000)
        va = u.int_in(d.get("va"), 0, 10**15)
        if book is None or tax is None or rate is None or va is None:
            return u.inv(tid, "bad_int")
        diff = book - tax
        deductible = -diff if diff < 0 else 0
        taxable = diff if diff > 0 else 0
        dta = u.div_he(deductible * rate, 10000)
        dtl = u.div_he(taxable * rate, 10000)
        if va > dta:
            return u.inv(tid, "va_exceeds_dta")
        net_dta = dta - va
        return {
            "task_id": tid,
            "status": "valid",
            "dta_cents": dta,
            "dtl_cents": dtl,
            "va_cents": va,
            "net_dta_cents": net_dta,
            "net_position_cents": net_dta - dtl,
        }

    def fn_render_equity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cs0", "apic0", "tsy0", "aoci0", "re0", "cs", "apic", "sbc", "buy", "div", "oci", "ni", "close")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        v = {}
        for k in req:
            n = u.int_in(d.get(k), -10**15, 10**15)
            if n is None:
                return u.inv(tid, "bad_int")
            v[k] = n
        c_cs = v["cs0"] + v["cs"]
        c_apic = v["apic0"] + v["apic"] + v["sbc"]
        c_tsy = v["tsy0"] - v["buy"]
        c_aoci = v["aoci0"] + v["oci"]
        c_re = v["re0"] + v["ni"] - v["div"]
        total = c_cs + c_apic + c_tsy + c_aoci + c_re
        if total != v["close"]:
            return u.inv(tid, "unreconciled")
        return {
            "task_id": tid,
            "status": "valid",
            "closing_common_stock_cents": c_cs,
            "closing_apic_cents": c_apic,
            "closing_treasury_cents": c_tsy,
            "closing_aoci_cents": c_aoci,
            "closing_retained_earnings_cents": c_re,
            "closing_total_equity_cents": total,
            "tied": True,
        }

    def fn_render_escrow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("bank", "transit", "checks", "book", "clients") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        bank = u.int_in(d.get("bank"), 0, 10**15)
        transit = u.int_in(d.get("transit"), 0, 10**15)
        checks = u.int_in(d.get("checks"), 0, 10**15)
        book = u.int_in(d.get("book"), 0, 10**15)
        if bank is None or transit is None or checks is None or book is None:
            return u.inv(tid, "bad_int")
        clients = d.get("clients")
        if not isinstance(clients, list) or len(clients) > 1000:
            return u.inv(tid, "bad_clients")
        seen = set()
        total = 0
        for row in clients:
            if not isinstance(row, (list, tuple)) or len(row) != 2:
                return u.inv(tid, "bad_clients")
            cid = u.str_id(row[0], cap=80)
            bal = u.int_in(row[1], -10**15, 10**15)
            if cid is None:
                return u.inv(tid, "bad_client_id")
            if bal is None:
                return u.inv(tid, "bad_int")
            if bal < 0:
                return u.inv(tid, "negative_client")
            if cid in seen:
                return u.inv(tid, "duplicate_client")
            seen.add(cid)
            total += bal
        adjusted = bank + transit - checks
        if adjusted != book or book != total:
            return u.inv(tid, "three_way_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "adjusted_bank_cents": adjusted,
            "book_cash_cents": book,
            "client_total_cents": total,
            "client_count": len(clients),
            "tie": True,
        }

    def fn_render_espp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("start", "end", "s0", "s1", "shares", "periods") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sd = u.parse_date(d.get("start"))
        ed = u.parse_date(d.get("end"))
        if sd is None or ed is None:
            return u.inv(tid, "bad_date")
        if ed < sd:
            return u.inv(tid, "bad_dates")
        s0 = u.int_in(d.get("s0"), 0, 10**15)
        s1 = u.int_in(d.get("s1"), 0, 10**15)
        shares = u.int_in(d.get("shares"), 0, 10**12)
        periods = u.int_in(d.get("periods"), 1, 120)
        if s0 is None or s1 is None or shares is None or periods is None:
            return u.inv(tid, "bad_int")
        days = (ed - sd).days + 1
        discount = u.div_he(s0 * 1500, 10000)
        up = s1 - s0 if s1 > s0 else 0
        down = s0 - s1 if s0 > s1 else 0
        call = u.div_he(up * 8500, 10000)
        put = u.div_he(down * 1500, 10000)
        per = discount + call + put
        total = per * shares
        period_exp = u.div_he(total, periods)
        final_exp = total - period_exp * (periods - 1)
        return {
            "task_id": tid,
            "status": "valid",
            "discount_cents": discount,
            "call_cents": call,
            "put_cents": put,
            "comp_per_share_cents": per,
            "total_comp_cents": total,
            "offering_days": days,
            "period_expense_cents": period_exp,
            "final_period_expense_cents": final_exp,
        }

    RENDER_FNS = {
        "fin-gl-crypto-custody-gas-recon": fn_render_crypto,
        "fin-gl-dta-dtl-basis-rollfwd": fn_render_dta,
        "fin-gl-equity-statement-asc505": fn_render_equity,
        "fin-gl-escrow-three-way-trust": fn_render_escrow,
        "fin-gl-espp-lookback-asc718": fn_render_espp,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_fa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sale_cents", "cost_cents", "accum_dep_cents", "buyer_dep_cents", "seller_dep_cents")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_input")
        sale = u.int_in(d["sale_cents"], 0, 10**12)
        cost = u.int_in(d["cost_cents"], 0, 10**12)
        acc = u.int_in(d["accum_dep_cents"], 0, 10**12)
        bdep = u.int_in(d["buyer_dep_cents"], 0, 10**12)
        sdep = u.int_in(d["seller_dep_cents"], 0, 10**12)
        if None in (sale, cost, acc, bdep, sdep) or acc > cost:
            return u.inv(tid, "bad_input")
        gain = sale - (cost - acc)
        delta = bdep - sdep
        net = gain - delta
        total = abs(gain) + abs(delta)
        return {"task_id": tid, "status": "valid", "gain_cents": gain, "dep_delta_cents": delta,
                "net_asset_reduction_cents": net, "total_debit_cents": total, "total_credit_cents": total}

    def fn_render_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sales_cents", "gm_bps", "unsold_bps")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_input")
        sales = u.int_in(d["sales_cents"], 0, 10**12)
        gm = u.int_in(d["gm_bps"], 0, 10000)
        unsold = u.int_in(d["unsold_bps"], 0, 10000)
        if None in (sales, gm, unsold):
            return u.inv(tid, "bad_input")
        ending = u.div_he(sales * unsold, 10000)
        profit = u.div_he(ending * gm, 10000)
        return {"task_id": tid, "status": "valid", "ending_unsold_inventory_cents": ending,
                "unrealized_gross_profit_cents": profit, "elimination_debit_cents": profit,
                "elimination_credit_cents": profit, "inventory_reduction_cents": profit}

    def fn_render_sw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("prelim_hours", "app_hours", "post_hours", "rate_cents", "life_months", "amort_months")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_input")
        prelim = u.int_in(d["prelim_hours"], 0, 10**7)
        app = u.int_in(d["app_hours"], 0, 10**7)
        post = u.int_in(d["post_hours"], 0, 10**7)
        rate = u.int_in(d["rate_cents"], 0, 10**10)
        life = u.int_in(d["life_months"], 1, 600)
        amort_m = u.int_in(d["amort_months"], 0, 600)
        if None in (prelim, app, post, rate, life, amort_m) or amort_m > life:
            return u.inv(tid, "bad_input")
        expensed = (prelim + post) * rate
        capitalized = app * rate
        amort = u.div_he(capitalized * amort_m, life)
        return {"task_id": tid, "status": "valid", "capitalized_cost_cents": capitalized,
                "expensed_cost_cents": expensed, "amortization_cents": amort,
                "ending_net_cents": capitalized - amort}

    def fn_render_lcm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("units", "unit_cost", "unit_sell", "unit_disp", "prior_wd")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_input")
        units = u.int_in(d["units"], 0, 10**8)
        ucost = u.int_in(d["unit_cost"], 0, 10**12)
        usell = u.int_in(d["unit_sell"], 0, 10**12)
        udisp = u.int_in(d["unit_disp"], 0, 10**12)
        prior = u.int_in(d["prior_wd"], 0, 10**12)
        if None in (units, ucost, usell, udisp, prior) or udisp > usell:
            return u.inv(tid, "bad_input")
        cost_total = units * ucost
        nrv_total = units * (usell - udisp)
        if prior > cost_total:
            return u.inv(tid, "bad_input")
        required = cost_total - nrv_total if nrv_total < cost_total else 0
        ending_wd = prior if prior > required else required
        additional = ending_wd - prior
        return {"task_id": tid, "status": "valid", "cost_cents": cost_total, "nrv_cents": nrv_total,
                "carrying_cents": cost_total - ending_wd, "required_writedown_cents": required,
                "ending_writedown_cents": ending_wd, "additional_writedown_cents": additional,
                "journal_debit_cents": additional, "journal_credit_cents": additional}

    def fn_render_lifo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("open_fifo", "open_lifo", "close_fifo", "close_lifo", "tax_bps", "liq_layer_cost", "replacement_cost")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_input")
        of = u.int_in(d["open_fifo"], 0, 10**12)
        ol = u.int_in(d["open_lifo"], 0, 10**12)
        cf = u.int_in(d["close_fifo"], 0, 10**12)
        cl = u.int_in(d["close_lifo"], 0, 10**12)
        tax = u.int_in(d["tax_bps"], 0, 10000)
        llc = u.int_in(d["liq_layer_cost"], 0, 10**12)
        repl = u.int_in(d["replacement_cost"], 0, 10**12)
        if None in (of, ol, cf, cl, tax, llc, repl):
            return u.inv(tid, "bad_input")
        if of < ol or cf < cl or repl < llc:
            return u.inv(tid, "bad_input")
        open_res = of - ol
        close_res = cf - cl
        change = close_res - open_res
        inc = change if change > 0 else 0
        dec = -change if change < 0 else 0
        dist = repl - llc
        liq_tax = u.div_he(dist * tax, 10000)
        return {"task_id": tid, "status": "valid", "opening_reserve_cents": open_res,
                "closing_reserve_cents": close_res, "reserve_change_cents": change,
                "reserve_increase_cents": inc, "reserve_decrease_cents": dec,
                "liquidation_pretax_distortion_cents": dist, "liquidation_tax_effect_cents": liq_tax,
                "liquidation_after_tax_cents": dist - liq_tax}

    RENDER_FNS = {
        "fin-gl-interco-fa-gain-elim": fn_render_fa,
        "fin-gl-interco-inv-profit-elim": fn_render_inv,
        "fin-gl-internal-sw-cap-350-40": fn_render_sw,
        "fin-gl-lcm-nrv-writedown-330": fn_render_lcm,
        "fin-gl-lifo-reserve-conformity": fn_render_lifo,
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
