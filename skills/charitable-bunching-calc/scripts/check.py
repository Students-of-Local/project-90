#!/usr/bin/env python3
"""Clean-room independent verifier for charitable-bunching-calc."""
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
  "charitable-bunching-calc": "charitable-bunching-calc",
  "dividend-drip-reconcile": "dividend-drip-reconcile",
  "emergency-fund-runway": "emergency-fund-runway",
  "espp-rsu-vest-tax-sheet": "espp-rsu-vest-tax-sheet",
  "fin-pf-0pct-bt-card-payoff-opt": "fin-pf-0pct-bt-card-payoff-opt",
  "fin-pf-rental-prop-cash-on-cash": "fin-pf-rental-prop-cash-on-cash",
  "fin-pf-roommate-sqft-rent-split": "fin-pf-roommate-sqft-rent-split",
  "fin-pf-roth-ladder-5yr-bridge-sim": "fin-pf-roth-ladder-5yr-bridge-sim",
  "fin-pf-second-earner-net-hourly": "fin-pf-second-earner-net-hourly",
  "fin-pf-series-i-bond-redempt-val": "fin-pf-series-i-bond-redempt-val",
  "fin-pf-student-loan-avalanche-tax": "fin-pf-student-loan-avalanche-tax",
  "fin-pf-subscription-hike-audit": "fin-pf-subscription-hike-audit",
  "fin-pf-term-life-dime-gap-calc": "fin-pf-term-life-dime-gap-calc",
  "fin-pf-variable-income-smooth": "fin-pf-variable-income-smooth",
  "fin-tax-0pct-gain-harvest-lots": "fin-tax-0pct-gain-harvest-lots",
  "fin-tax-709-gift-5yr-529-split": "fin-tax-709-gift-5yr-529-split",
  "fin-tax-7203-scorp-stock-debt": "fin-tax-7203-scorp-stock-debt",
  "fin-tax-72t-sepp-notice-2022-6": "fin-tax-72t-sepp-notice-2022-6",
  "fin-tax-8283-noncash-charity": "fin-tax-8283-noncash-charity",
  "fin-tax-8582-passive-loss-limit": "fin-tax-8582-passive-loss-limit"
}
REQ_FIELDS = {
  "charitable-bunching-calc": [
    "filing_status",
    "annual_giving_cents"
  ],
  "dividend-drip-reconcile": [
    "starting_shares",
    "starting_cost_cents"
  ],
  "emergency-fund-runway": [
    "liquid_savings_cents"
  ],
  "espp-rsu-vest-tax-sheet": [
    "withhold_rate_bp"
  ],
  "fin-pf-0pct-bt-card-payoff-opt": [
    "balance_cents",
    "apr_bp",
    "transfer_fee_bp",
    "promo_months"
  ],
  "fin-pf-rental-prop-cash-on-cash": [
    "p",
    "ln",
    "gr",
    "vb",
    "mb",
    "cb",
    "ti",
    "r",
    "t",
    "tx",
    "lb",
    "sb",
    "ab",
    "gb"
  ],
  "fin-pf-roommate-sqft-rent-split": [
    "rent",
    "util",
    "cbp",
    "bon",
    "rooms"
  ],
  "fin-pf-roth-ladder-5yr-bridge-sim": [
    "yrs",
    "tx",
    "ira",
    "rb",
    "spend",
    "conv",
    "g"
  ],
  "fin-pf-second-earner-net-hourly": [
    "gross",
    "spouse",
    "state_bp",
    "closs",
    "daycare",
    "commute",
    "hours"
  ],
  "fin-pf-series-i-bond-redempt-val": [
    "amt",
    "issue",
    "redeem",
    "fixed",
    "cpi"
  ],
  "fin-pf-student-loan-avalanche-tax": [
    "loans",
    "tax_bps",
    "cap_cents",
    "used_cents"
  ],
  "fin-pf-subscription-hike-audit": [
    "charges"
  ],
  "fin-pf-term-life-dime-gap-calc": [
    "debts_cents",
    "income_cents",
    "years",
    "mortgage_cents",
    "college_cents",
    "assets_cents",
    "employer_cents"
  ],
  "fin-pf-variable-income-smooth": [
    "income",
    "bills_cents"
  ],
  "fin-tax-0pct-gain-harvest-lots": [
    "ord_cents",
    "threshold_cents",
    "already_cents",
    "lots"
  ],
  "fin-tax-709-gift-5yr-529-split": [
    "year",
    "gift_per_donee",
    "donees",
    "gift_split",
    "k529_per_donee",
    "k529_election"
  ],
  "fin-tax-7203-scorp-stock-debt": [
    "stock_begin",
    "debt_begin",
    "debt_face",
    "income",
    "distributions",
    "nondeductible",
    "losses"
  ],
  "fin-tax-72t-sepp-notice-2022-6": [
    "age",
    "balance",
    "afr_bps"
  ],
  "fin-tax-8283-noncash-charity": [
    "items",
    "qualified_appraisal"
  ],
  "fin-tax-8582-passive-loss-limit": [
    "magi",
    "items"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "charitable-bunching-calc": [
    "annual_giving_cents",
    "filing_status",
    "other_itemized_cents"
  ],
  "dividend-drip-reconcile": [
    "events",
    "events_csv",
    "starting_cost_cents",
    "starting_shares"
  ],
  "emergency-fund-runway": [
    "expenses",
    "expenses_csv",
    "liquid_savings_cents"
  ],
  "espp-rsu-vest-tax-sheet": [
    "schedule",
    "schedule_csv",
    "withhold_rate_bp"
  ],
  "fin-pf-0pct-bt-card-payoff-opt": [
    "apr_bp",
    "balance_cents",
    "promo_months",
    "transfer_fee_bp"
  ],
  "fin-pf-rental-prop-cash-on-cash": [
    "ab",
    "cb",
    "gb",
    "gr",
    "lb",
    "ln",
    "mb",
    "p",
    "r",
    "sb",
    "t",
    "ti",
    "tx",
    "vb"
  ],
  "fin-pf-roommate-sqft-rent-split": [
    "bon",
    "cbp",
    "rent",
    "rooms",
    "util"
  ],
  "fin-pf-roth-ladder-5yr-bridge-sim": [
    "conv",
    "g",
    "ira",
    "rb",
    "spend",
    "tx",
    "yrs"
  ],
  "fin-pf-second-earner-net-hourly": [
    "closs",
    "commute",
    "daycare",
    "gross",
    "hours",
    "spouse",
    "state_bp"
  ],
  "fin-pf-series-i-bond-redempt-val": [
    "amt",
    "cpi",
    "fixed",
    "issue",
    "redeem"
  ],
  "fin-pf-student-loan-avalanche-tax": [
    "cap_cents",
    "loans",
    "tax_bps",
    "used_cents"
  ],
  "fin-pf-subscription-hike-audit": [
    "charges"
  ],
  "fin-pf-term-life-dime-gap-calc": [
    "assets_cents",
    "college_cents",
    "debts_cents",
    "employer_cents",
    "income_cents",
    "mortgage_cents",
    "years"
  ],
  "fin-pf-variable-income-smooth": [
    "bills_cents",
    "income"
  ],
  "fin-tax-0pct-gain-harvest-lots": [
    "already_cents",
    "lots",
    "ord_cents",
    "threshold_cents"
  ],
  "fin-tax-709-gift-5yr-529-split": [
    "donees",
    "gift_per_donee",
    "gift_split",
    "k529_election",
    "k529_per_donee",
    "year"
  ],
  "fin-tax-7203-scorp-stock-debt": [
    "debt_begin",
    "debt_face",
    "distributions",
    "income",
    "losses",
    "nondeductible",
    "stock_begin"
  ],
  "fin-tax-72t-sepp-notice-2022-6": [
    "afr_bps",
    "age",
    "balance"
  ],
  "fin-tax-8283-noncash-charity": [
    "items",
    "qualified_appraisal"
  ],
  "fin-tax-8582-passive-loss-limit": [
    "items",
    "magi"
  ]
}.items()}
CSV_MODES = {
  "dividend-drip-reconcile": [
    "events",
    "events_csv"
  ],
  "emergency-fund-runway": [
    "expenses",
    "expenses_csv"
  ],
  "espp-rsu-vest-tax-sheet": [
    "schedule",
    "schedule_csv"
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
    def fn_check_charitable(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need_fields = ["filing_status", "annual_giving_cents"]
        missing = [k for k in need_fields if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        fs = d.get("filing_status")
        if not isinstance(fs, str):
            return u.inv(tid, "bad_filing_status")
        if fs == "single":
            std = 1460000
        elif fs == "mfj":
            std = 2920000
        elif fs == "hoh":
            std = 2190000
        else:
            return u.inv(tid, "bad_filing_status")
        g = u.int_in(d.get("annual_giving_cents"), 0, 10 ** 12)
        if g is None:
            return u.inv(tid, "bad_annual_giving")
        o_raw = d.get("other_itemized_cents")
        if o_raw is None:
            o = 0
        else:
            o = u.int_in(o_raw, 0, 10 ** 12)
            if o is None:
                return u.inv(tid, "bad_other_itemized")
        annual_each = g + o
        annual = 0
        annual += max(std, annual_each)
        annual += max(std, annual_each)
        bunched = max(std, 2 * g + o) + max(std, o)
        delta = bunched - annual
        return {
            "task_id": tid,
            "status": "valid",
            "standard_deduction_cents": std,
            "annual_deduction_cents": annual,
            "bunched_deduction_cents": bunched,
            "delta_cents": delta,
            "worth_bunching": delta > 0,
        }

    def fn_check_dividend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("starting_shares", "starting_cost_cents"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        start_shares = u.int_in(d.get("starting_shares"), 0, 10 ** 9)
        if start_shares is None:
            return u.inv(tid, "bad_starting_shares")
        start_cost = u.int_in(d.get("starting_cost_cents"), 0, 10 ** 12)
        if start_cost is None:
            return u.inv(tid, "bad_starting_cost")
        has_json = "events" in d and d["events"] is not None
        has_csv = "events_csv" in d and d["events_csv"] is not None
        if not has_json and not has_csv:
            return u.need(tid, ["events", "events_csv"])
        rows_norm = []
        if has_csv and not has_json:
            raw = d.get("events_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(
                raw, ("kind", "cash_cents", "shares", "price_cents"), max_rows=50
            )
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                kind = row[0]
                if not isinstance(kind, str) or kind not in ("qualified", "ordinary"):
                    return u.inv(tid, "bad_kind")
                cash = u.csv_int(row[1], 0, 10 ** 12)
                shares = u.csv_int(row[2], 1, 10 ** 9)
                price = u.csv_int(row[3], 1, 10 ** 12)
                if cash is None or shares is None or price is None:
                    return u.inv(tid, "bad_row")
                rows_norm.append((kind, cash, shares, price))
        else:
            ev = d.get("events")
            if not isinstance(ev, list):
                return u.inv(tid, "bad_events")
            for row in ev:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                kind = row.get("kind")
                if not isinstance(kind, str) or kind not in ("qualified", "ordinary"):
                    return u.inv(tid, "bad_kind")
                cash = u.int_in(row.get("cash_cents"), 0, 10 ** 12)
                shares = u.int_in(row.get("shares"), 1, 10 ** 9)
                price = u.int_in(row.get("price_cents"), 1, 10 ** 12)
                if cash is None or shares is None or price is None:
                    return u.inv(tid, "bad_row_int")
                rows_norm.append((kind, cash, shares, price))
        qual = 0
        ordi = 0
        total_shares = 0
        total_cash = 0
        for kind, cash, shares, price in rows_norm:
            if abs(cash - shares * price) > 1:
                return u.inv(tid, "drip_mismatch")
            total_shares += shares
            total_cash += cash
            if kind == "qualified":
                qual += cash
            else:
                ordi += cash
        ending_shares = start_shares + total_shares
        ending_cost = start_cost + total_cash
        avg = u.div_he(ending_cost, ending_shares) if ending_shares > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "qualified_cents": qual,
            "ordinary_cents": ordi,
            "total_shares_bought": total_shares,
            "ending_shares": ending_shares,
            "ending_cost_cents": ending_cost,
            "avg_cost_cents_per_share": avg,
        }

    def fn_check_emergency(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "liquid_savings_cents" not in d or d["liquid_savings_cents"] is None:
            return u.need(tid, ["liquid_savings_cents"])
        liquid = u.int_in(d.get("liquid_savings_cents"), 0, 10 ** 12)
        if liquid is None:
            return u.inv(tid, "bad_liquid_savings")
        has_json = "expenses" in d and d["expenses"] is not None
        has_csv = "expenses_csv" in d and d["expenses_csv"] is not None
        if not has_json and not has_csv:
            return u.need(tid, ["expenses", "expenses_csv"])
        rows_norm = []
        if has_csv and not has_json:
            raw = d.get("expenses_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(
                raw, ("name", "amount_cents", "essential"), max_rows=50
            )
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_row")
                name = row[0]
                if not isinstance(name, str):
                    return u.inv(tid, "bad_row")
                amount = u.csv_int(row[1], 0, 10 ** 12)
                if amount is None:
                    return u.inv(tid, "bad_row")
                essential = u.csv_bool(row[2])
                if essential is None:
                    return u.inv(tid, "bad_bool")
                rows_norm.append((amount, essential))
        else:
            ev = d.get("expenses")
            if not isinstance(ev, list):
                return u.inv(tid, "bad_expenses")
            for row in ev:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                name = row.get("name")
                if not isinstance(name, str):
                    return u.inv(tid, "bad_row")
                amount = u.int_in(row.get("amount_cents"), 0, 10 ** 12)
                if amount is None:
                    return u.inv(tid, "bad_row_int")
                essential = row.get("essential")
                if not isinstance(essential, bool):
                    return u.inv(tid, "bad_bool")
                rows_norm.append((amount, essential))
        essential_total = 0
        discretionary_total = 0
        for amount, essential in rows_norm:
            if essential:
                essential_total += amount
            else:
                discretionary_total += amount
        total = essential_total + discretionary_total
        if essential_total <= 0:
            return u.inv(tid, "no_essential")
        runway = u.div_he(liquid * 100, essential_total)
        six_target = essential_total * 6
        gap = six_target - liquid
        if gap < 0:
            gap = 0
        return {
            "task_id": tid,
            "status": "valid",
            "essential_monthly_cents": essential_total,
            "discretionary_monthly_cents": discretionary_total,
            "total_monthly_cents": total,
            "runway_months_hundredths": runway,
            "six_month_target_cents": six_target,
            "six_month_gap_cents": gap,
            "fully_funded": liquid >= six_target,
        }

    def fn_check_espp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "withhold_rate_bp" not in d or d["withhold_rate_bp"] is None:
            return u.need(tid, ["withhold_rate_bp"])
        rate = u.int_in(d.get("withhold_rate_bp"), 0, 10000)
        if rate is None:
            return u.inv(tid, "bad_rate")
        has_json = "schedule" in d and d["schedule"] is not None
        has_csv = "schedule_csv" in d and d["schedule_csv"] is not None
        if not has_json and not has_csv:
            return u.need(tid, ["schedule", "schedule_csv"])
        rows_norm = []
        if has_csv and not has_json:
            raw = d.get("schedule_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(
                raw, ("kind", "shares", "fmv_cents", "price_cents"), max_rows=50
            )
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                kind = row[0]
                if not isinstance(kind, str) or kind not in ("rsu_vest", "espp_purchase"):
                    return u.inv(tid, "bad_kind")
                shares = u.csv_int(row[1], 1, 10 ** 9)
                fmv = u.csv_int(row[2], 1, 10 ** 12)
                price = u.csv_int(row[3], 0, 10 ** 12)
                if shares is None or fmv is None or price is None:
                    return u.inv(tid, "bad_row")
                rows_norm.append((kind, shares, fmv, price))
        else:
            ev = d.get("schedule")
            if not isinstance(ev, list):
                return u.inv(tid, "bad_schedule")
            for row in ev:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                kind = row.get("kind")
                if not isinstance(kind, str) or kind not in ("rsu_vest", "espp_purchase"):
                    return u.inv(tid, "bad_kind")
                shares = u.int_in(row.get("shares"), 1, 10 ** 9)
                fmv = u.int_in(row.get("fmv_cents"), 1, 10 ** 12)
                price = u.int_in(row.get("price_cents"), 0, 10 ** 12)
                if shares is None or fmv is None or price is None:
                    return u.inv(tid, "bad_row_int")
                rows_norm.append((kind, shares, fmv, price))
        income_total = 0
        wh_cents_total = 0
        wh_shares_total = 0
        net_total = 0
        basis_total = 0
        for kind, shares, fmv, price in rows_norm:
            if kind == "rsu_vest":
                income = shares * fmv
            else:
                if price > fmv:
                    return u.inv(tid, "price_exceeds_fmv")
                income = shares * (fmv - price)
            wh_cents = u.div_he(income * rate, 10000)
            wh_shares = u.div_he(wh_cents, fmv)
            income_total += income
            wh_cents_total += wh_cents
            wh_shares_total += wh_shares
            net_total += shares - wh_shares
            basis_total += shares * fmv
        return {
            "task_id": tid,
            "status": "valid",
            "total_taxable_income_cents": income_total,
            "withholding_cents": wh_cents_total,
            "withheld_shares": wh_shares_total,
            "net_shares": net_total,
            "adjusted_basis_cents": basis_total,
        }

    def fn_check_bt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("balance_cents", "apr_bp", "transfer_fee_bp", "promo_months") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        bal = u.int_in(d["balance_cents"], 1, 10 ** 12)
        if bal is None:
            return u.inv(tid, "bad_balance")
        apr_val = u.int_in(d["apr_bp"], 0, 10000)
        if apr_val is None:
            return u.inv(tid, "bad_apr")
        fee_rate = u.int_in(d["transfer_fee_bp"], 0, 2000)
        if fee_rate is None:
            return u.inv(tid, "bad_fee")
        term = u.int_in(d["promo_months"], 1, 60)
        if term is None:
            return u.inv(tid, "bad_promo_months")
        xfee = u.div_he(bal * fee_rate, 10000)
        new_bal = bal + xfee
        pay_mo = -(-new_bal // term)
        interest_saved = u.div_he(bal * apr_val * term, 120000)
        net = interest_saved - xfee
        return {
            "task_id": tid,
            "status": "valid",
            "transfer_fee_cents": xfee,
            "promo_balance_cents": new_bal,
            "required_monthly_payment_cents": pay_mo,
            "apr_interest_cents": interest_saved,
            "net_savings_cents": net,
            "worth_transfer": net > 0,
        }

    CHECK_FNS = {
        "charitable-bunching-calc": fn_check_charitable,
        "dividend-drip-reconcile": fn_check_dividend,
        "emergency-fund-runway": fn_check_emergency,
        "espp-rsu-vest-tax-sheet": fn_check_espp,
        "fin-pf-0pct-bt-card-payoff-opt": fn_check_bt,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_t1(tid, d, u):
        bounds = (
            ("p", 1, 1000000000), ("ln", 0, 1000000000), ("gr", 0, 10000000),
            ("vb", 0, 10000), ("mb", 0, 10000), ("cb", 0, 10000),
            ("ti", 0, 1000000), ("r", 0, 5000), ("t", 1, 50),
            ("tx", 0, 8000), ("lb", 0, 10000), ("sb", 0, 5000),
            ("ab", -2000, 3000), ("gb", -2000, 3000),
        )
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k, _, _ in bounds if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != len(bounds):
            return u.inv(tid, "bad_input")
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "bad_input")
            v[k] = val
        if v["ln"] >= v["p"]:
            return u.inv(tid, "bad_input")

        def signed_bp(amt, bp):
            if amt >= 0:
                return u.div_he(amt * bp, 10000) if bp >= 0 else -u.div_he(amt * (-bp), 10000)
            return -u.div_he((-amt) * bp, 10000) if bp >= 0 else u.div_he((-amt) * (-bp), 10000)

        equity = v["p"] - v["ln"]
        land_val = u.div_he(v["p"] * v["lb"], 10000)
        annual_dep = u.div_he((v["p"] - land_val) * 2, 55)
        loan_bal = v["ln"]
        gross_ann = v["gr"] * 12
        ti_yr = v["ti"] * 12
        cfs = [-equity]
        yr1_cfo = 0
        for yr in range(1, 11):
            eff_rent = u.div_he(gross_ann * (10000 - v["vb"]), 10000)
            mgmt_fee = u.div_he(eff_rent * v["mb"], 10000)
            capex_res = u.div_he(eff_rent * v["cb"], 10000)
            if yr <= v["t"]:
                prin_pay = loan_bal if yr == v["t"] else min(loan_bal, u.div_he(v["ln"], v["t"]))
                int_pay = u.div_he(loan_bal * v["r"], 10000)
                loan_bal -= prin_pay
            else:
                prin_pay, int_pay = 0, 0
            noi_less_int = eff_rent - mgmt_fee - capex_res - ti_yr - int_pay
            tax_amt = signed_bp(noi_less_int - annual_dep, v["tx"])
            net_cf = noi_less_int - prin_pay - tax_amt
            if yr == 1:
                yr1_cfo = net_cf
            cfs.append(net_cf)
            gross_ann += signed_bp(gross_ann, v["gb"])
        prop_val = v["p"]
        for _ in range(10):
            prop_val += signed_bp(prop_val, v["ab"])
        net_exit = prop_val - u.div_he(prop_val * v["sb"], 10000) - loan_bal
        cfs[-1] += net_exit
        coc = u.div_he(yr1_cfo * 10000, equity) if yr1_cfo >= 0 else -u.div_he((-yr1_cfo) * 10000, equity)
        left, right = -9000, 100000
        while left < right:
            rate = (left + right + 1) >> 1
            step_den = 10000 + rate
            factor = 10 ** 12
            acc = 0
            for cf in cfs:
                acc += cf * factor
                factor = u.div_he(factor * 10000, step_den)
            if acc >= 0:
                left = rate
            else:
                right = rate - 1
        return {
            "task_id": tid,
            "status": "valid",
            "coc_bp": coc,
            "irr_bp": left,
            "cfo_y1": yr1_cfo,
            "exit_net": net_exit,
            "loan_end": loan_bal,
        }

    def fn_check_t2(tid, d, u):
        schema = ("rent", "util", "cbp", "bon", "rooms")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in schema if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != len(schema):
            return u.inv(tid, "bad_input")
        rent_c = u.int_in(d["rent"], 0, 1000000000)
        util_c = u.int_in(d["util"], 0, 1000000000)
        common_bp = u.int_in(d["cbp"], 0, 10000)
        bonus = u.int_in(d["bon"], 0, 100000)
        rm_list = d["rooms"]
        if any(x is None for x in (rent_c, util_c, common_bp, bonus)) or type(rm_list) is not list or not (1 <= len(rm_list) <= 12):
            return u.inv(tid, "bad_input")
        wts = []
        for rm in rm_list:
            if type(rm) is not dict or set(rm.keys()) != {"sq", "en"}:
                return u.inv(tid, "bad_input")
            sq = u.int_in(rm["sq"], 1, 100000)
            en = u.int_in(rm["en"], 0, 1)
            if sq is None or en is None:
                return u.inv(tid, "bad_input")
            wts.append(sq * 1000 + bonus * en)
        cnt = len(wts)
        common_pool = u.div_he(rent_c * common_bp, 10000)
        priv_pool = rent_c - common_pool
        wt_sum = sum(wts)
        c_q, c_r = divmod(common_pool, cnt)
        u_q, u_r = divmod(util_c, cnt)
        p_floors = [(priv_pool * w) // wt_sum for w in wts]
        p_r = priv_pool - sum(p_floors)
        out_shares = [
            c_q + int(idx < c_r) + p_floors[idx] + int(idx < p_r) + u_q + int(idx < u_r)
            for idx in range(cnt)
        ]
        return {"task_id": tid, "status": "valid", "shares": out_shares, "sum_cents": rent_c + util_c}

    def fn_check_t3(tid, d, u):
        bounds = (
            ("yrs", 1, 40), ("tx", 0, 10 ** 12), ("ira", 0, 10 ** 12),
            ("rb", 0, 10 ** 12), ("spend", 0, 10 ** 12), ("conv", 0, 10 ** 12),
            ("g", 0, 3000),
        )
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k, _, _ in bounds if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != len(bounds):
            return u.inv(tid, "bad_input")
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "bad_input")
            v[k] = val
        tx_bal, ira_bal, roth_basis = v["tx"], v["ira"], v["rb"]
        ladder = []
        gap_total = 0
        for yr in range(1, v["yrs"] + 1):
            cvt = min(v["conv"], ira_bal)
            ira_bal -= cvt
            ladder.append([yr, cvt])
            rem_need = v["spend"]
            take_tx = min(tx_bal, rem_need)
            tx_bal -= take_tx
            rem_need -= take_tx
            take_rb = min(roth_basis, rem_need)
            roth_basis -= take_rb
            rem_need -= take_rb
            for rung in ladder:
                if rem_need == 0:
                    break
                if yr - rung[0] >= 5 and rung[1] > 0:
                    take_c = min(rung[1], rem_need)
                    rung[1] -= take_c
                    rem_need -= take_c
            gap_total += rem_need
            if v["g"] > 0:
                if tx_bal > 0:
                    tx_bal += u.div_he(tx_bal * v["g"], 10000)
                if ira_bal > 0:
                    ira_bal += u.div_he(ira_bal * v["g"], 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_end": tx_bal,
            "trad_end": ira_bal,
            "basis_end": roth_basis,
            "conv_end": sum(r[1] for r in ladder),
            "shortfall": gap_total,
        }

    def fn_check_t4(tid, d, u):
        bounds = (
            ("gross", 0, 10 ** 9), ("spouse", 0, 10 ** 9), ("state_bp", 0, 3000),
            ("closs", 0, 10 ** 8), ("daycare", 0, 10 ** 8), ("commute", 0, 10 ** 8),
            ("hours", 1, 10000),
        )
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k, _, _ in bounds if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != len(bounds):
            return u.inv(tid, "bad_input")
        v = {}
        for k, lo_b, hi_b in bounds:
            val = u.int_in(d[k], lo_b, hi_b)
            if val is None:
                return u.inv(tid, "bad_input")
            v[k] = val
        brackets = (
            (0, 23200, 1000), (23200, 94300, 1200), (94300, 201050, 2200),
            (201050, 383900, 2400), (383900, 487450, 3200), (487450, 731200, 3500),
            (731200, 10 ** 12, 3700),
        )

        def fed_liability(income):
            acc = 0
            for lo_edge, hi_edge, bp in brackets:
                if income <= lo_edge:
                    break
                slice_amt = min(income, hi_edge) - lo_edge
                acc += u.div_he(slice_amt * bp, 10000)
            return acc

        fed_delta = fed_liability(v["spouse"] + v["gross"]) - fed_liability(v["spouse"])
        st_tax = u.div_he(v["gross"] * v["state_bp"], 10000)
        fica_tax = u.div_he(v["gross"] * 765, 10000)
        net_inc = v["gross"] - fed_delta - st_tax - fica_tax - v["closs"] - v["daycare"] - v["commute"]
        hourly = u.div_he(net_inc * 100, v["hours"]) if net_inc >= 0 else -u.div_he((-net_inc) * 100, v["hours"])
        return {
            "task_id": tid,
            "status": "valid",
            "fed_inc": fed_delta,
            "state_tax": st_tax,
            "fica": fica_tax,
            "net": net_inc,
            "hourly_cents": hourly,
        }

    def fn_check_t5(tid, d, u):
        schema = ("amt", "issue", "redeem", "fixed", "cpi")
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in schema if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != len(schema):
            return u.inv(tid, "bad_input")
        face = u.int_in(d["amt"], 25, 10 ** 9)
        iss_dt = u.parse_date(d["issue"])
        red_dt = u.parse_date(d["redeem"])
        fix_bp = u.int_in(d["fixed"], 0, 5000)
        raw_cpi = d["cpi"]
        if (
            face is None
            or face % 25 != 0
            or iss_dt is None
            or red_dt is None
            or red_dt <= iss_dt
            or fix_bp is None
            or type(raw_cpi) is not list
            or not (1 <= len(raw_cpi) <= 100)
        ):
            return u.inv(tid, "bad_input")
        cpi_rates = []
        for entry in raw_cpi:
            r_v = u.int_in(entry, 0, 5000)
            if r_v is None:
                return u.inv(tid, "bad_input")
            cpi_rates.append(r_v)
        elapsed_m = (red_dt.year - iss_dt.year) * 12 + (red_dt.month - iss_dt.month) - int(red_dt.day < iss_dt.day)
        if not (1 <= elapsed_m <= 600):
            return u.inv(tid, "bad_input")
        full_periods, rem_m = divmod(elapsed_m, 6)
        needed_cpi = full_periods + int(rem_m > 0)
        if len(cpi_rates) < needed_cpi:
            return u.inv(tid, "bad_input")
        per25 = 2500
        for idx in range(full_periods):
            comp_bp = fix_bp + 2 * cpi_rates[idx]
            per25 += u.div_he(per25 * comp_bp, 20000)
        if rem_m > 0:
            active_comp = fix_bp + 2 * cpi_rates[full_periods]
            per25 += u.div_he(per25 * active_comp * rem_m, 120000)
        else:
            active_comp = fix_bp + 2 * cpi_rates[full_periods - 1] if full_periods > 0 else fix_bp
        pen_per25 = 0
        if elapsed_m < 60:
            pen_per25 = u.div_he(per25 * active_comp * 3, 120000)
            per25 -= pen_per25
        return {
            "task_id": tid,
            "status": "valid",
            "value_cents": per25 * (face // 25),
            "per25_cents": per25,
            "penalty_per25": pen_per25,
        }

    CHECK_FNS = {
        "fin-pf-rental-prop-cash-on-cash": fn_check_t1,
        "fin-pf-roommate-sqft-rent-split": fn_check_t2,
        "fin-pf-roth-ladder-5yr-bridge-sim": fn_check_t3,
        "fin-pf-second-earner-net-hourly": fn_check_t4,
        "fin-pf-series-i-bond-redempt-val": fn_check_t5,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_student_loan_avalanche_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("loans", "tax_bps", "cap_cents", "used_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_field")
        loans = d["loans"]
        if not isinstance(loans, list) or len(loans) < 1 or len(loans) > 12:
            return u.inv(tid, "bad_value")
        tax_bps = u.int_in(d["tax_bps"], 0, 10000)
        cap_cents = u.int_in(d["cap_cents"], 0, 10000000000)
        used_cents = u.int_in(d["used_cents"], 0, 10000000000)
        if tax_bps is None or cap_cents is None or used_cents is None:
            return u.inv(tid, "bad_type")
        rows = []
        ids = set()
        fields = ("id", "bal", "bps", "kind", "grace")
        for item in loans:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_type")
            missing = [k for k in fields if k not in item or item[k] is None]
            if missing:
                return u.need(tid, missing)
            for k in item:
                if k not in fields:
                    return u.inv(tid, "bad_field")
            ident = u.str_id(item["id"], 24)
            balance = u.int_in(item["bal"], 0, 1000000000000)
            rate = u.int_in(item["bps"], 0, 5000)
            grace = u.int_in(item["grace"], 0, 120)
            kind = item["kind"]
            if not isinstance(kind, str) or kind not in ("sub", "unsub", "private"):
                return u.inv(tid, "bad_value")
            if ident is None or balance is None or rate is None or grace is None:
                return u.inv(tid, "bad_type")
            if ident in ids:
                return u.inv(tid, "bad_value")
            ids.add(ident)
            principal = balance
            if kind == "unsub":
                principal = balance + u.div_he(balance * rate * grace, 120000)
            annual = u.div_he(principal * rate, 10000)
            rows.append([ident, kind, principal, rate, annual, 0])
        available = cap_cents - used_cents
        if available < 0:
            available = 0
        shield_total = 0
        order_idx = [i for i in range(len(rows)) if rows[i][1] == "sub" or rows[i][1] == "unsub"]
        order_idx.sort(key=lambda i: (-rows[i][3], -rows[i][4], rows[i][0]))
        for i in order_idx:
            annual = rows[i][4]
            ded = annual if annual < available else available
            if ded < 0:
                ded = 0
            shield = u.div_he(ded * tax_bps, 10000)
            rows[i][5] = shield
            shield_total += shield
            available -= ded
        ranks = []
        for ident, kind, principal, rate, annual, shield in rows:
            eff = u.div_he((annual - shield) * 10000, principal) if principal > 0 else 0
            ranks.append((eff, rate, ident))
        ranks.sort(key=lambda x: (-x[0], -x[1], x[2]))
        order = [x[2] for x in ranks]
        total_after = sum(r[4] - r[5] for r in rows)
        return {"task_id": tid, "status": "valid", "order": order, "tax_shield_cents": shield_total, "after_tax_interest_cents": total_after}

    def fn_check_subscription_hike_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("charges",)
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_field")
        charges = d["charges"]
        if not isinstance(charges, list) or len(charges) < 1 or len(charges) > 60:
            return u.inv(tid, "bad_value")
        rows = []
        fields = ("m", "mer", "c")
        for item in charges:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_type")
            missing = [k for k in fields if k not in item or item[k] is None]
            if missing:
                return u.need(tid, missing)
            for k in item:
                if k not in fields:
                    return u.inv(tid, "bad_field")
            m = item["m"]
            if not isinstance(m, str) or len(m) != 7 or m[4] != "-" or not all("0" <= ch <= "9" for ch in m[:4] + m[5:]) or m[5:] < "01" or m[5:] > "12":
                return u.inv(tid, "bad_value")
            mer = u.str_id(item["mer"], 40)
            cents = u.int_in(item["c"], 0, 10000000000)
            if mer is None or cents is None:
                return u.inv(tid, "bad_type")
            name = mer.strip().lower()
            if not name:
                return u.inv(tid, "bad_value")
            rows.append((name, m, cents))
        rows.sort(key=lambda x: (x[0], x[1], x[2]))
        groups = {}
        for name, m, cents in rows:
            if name not in groups:
                groups[name] = []
            groups[name].append((m, cents))
        flagged = []
        step_count = 0
        dup_count = 0
        burn = 0
        for name in sorted(groups):
            entries = groups[name]
            month_max = {}
            month_vals = {}
            for m, cents in entries:
                if m not in month_max or cents > month_max[m]:
                    month_max[m] = cents
                if m not in month_vals:
                    month_vals[m] = []
                month_vals[m].append(cents)
            dup_found = False
            for m in sorted(month_vals):
                vals = month_vals[m]
                if len(vals) > 1:
                    dup_found = True
                    dup_count += len(vals) - 1
                    vals.sort()
                    burn += sum(vals[1:]) * 12
            months = sorted(month_max)
            step_found = False
            for j in range(1, len(months)):
                prev = month_max[months[j - 1]]
                cur = month_max[months[j]]
                if (prev == 0 and cur > 0) or (prev > 0 and (cur - prev) * 100 > prev * 5):
                    step_count += 1
                    step_found = True
                    burn += (cur - prev) * 12
            if step_found or dup_found:
                flagged.append(name)
        return {"task_id": tid, "status": "valid", "flagged": flagged, "step_up_count": step_count, "duplicate_count": dup_count, "annualized_burn_cents": burn}

    def fn_check_term_life_dime_gap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("debts_cents", "income_cents", "years", "mortgage_cents", "college_cents", "assets_cents", "employer_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_field")
        debts = u.int_in(d["debts_cents"], 0, 10000000000000)
        income = u.int_in(d["income_cents"], 0, 1000000000000)
        years = u.int_in(d["years"], 0, 50)
        mortgage = u.int_in(d["mortgage_cents"], 0, 10000000000000)
        college = u.int_in(d["college_cents"], 0, 10000000000000)
        assets = u.int_in(d["assets_cents"], 0, 100000000000000)
        employer = u.int_in(d["employer_cents"], 0, 100000000000000)
        if debts is None or income is None or years is None or mortgage is None or college is None or assets is None or employer is None:
            return u.inv(tid, "bad_type")
        total_need = debts + income * years + mortgage + college
        remaining = total_need - assets - employer
        if remaining < 0:
            remaining = 0
        return {"task_id": tid, "status": "valid", "need_cents": total_need, "gap_cents": remaining}

    def fn_check_variable_income_smooth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("income", "bills_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_field")
        income = d["income"]
        if not isinstance(income, list) or len(income) != 12:
            return u.inv(tid, "bad_value")
        vals = []
        for v in income:
            n = u.int_in(v, 0, 1000000000000)
            if n is None:
                return u.inv(tid, "bad_type")
            vals.append(n)
        bills = u.int_in(d["bills_cents"], 0, 1000000000000)
        if bills is None:
            return u.inv(tid, "bad_type")
        mean = u.div_he(sum(vals), 12)
        owner = mean - bills
        if owner < 0:
            owner = 0
        monthly_target = owner + bills
        worst = 0
        for i in range(10):
            window = vals[i] + vals[i + 1] + vals[i + 2]
            gap = 3 * monthly_target - window
            if gap > worst:
                worst = gap
        return {"task_id": tid, "status": "valid", "owner_draw_cents": owner, "buffer_cents": worst}

    def fn_check_gain_harvest_lots(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ord_cents", "threshold_cents", "already_cents", "lots")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "bad_field")
        ord_cents = u.int_in(d["ord_cents"], 0, 10000000000000)
        threshold = u.int_in(d["threshold_cents"], 0, 10000000000000)
        already = u.int_in(d["already_cents"], 0, 10000000000000)
        lots = d["lots"]
        if not isinstance(lots, list) or len(lots) < 1 or len(lots) > 12:
            return u.inv(tid, "bad_value")
        if ord_cents is None or threshold is None or already is None:
            return u.inv(tid, "bad_type")
        parsed = []
        seen = set()
        fields = ("id", "gain", "lt")
        for item in lots:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_type")
            missing = [k for k in fields if k not in item or item[k] is None]
            if missing:
                return u.need(tid, missing)
            for k in item:
                if k not in fields:
                    return u.inv(tid, "bad_field")
            lid = u.str_id(item["id"], 24)
            gain = u.int_in(item["gain"], 0, 1000000000000)
            lt = item["lt"]
            if not isinstance(lt, bool):
                return u.inv(tid, "bad_type")
            if lid is None or gain is None:
                return u.inv(tid, "bad_type")
            if lid in seen:
                return u.inv(tid, "bad_value")
            seen.add(lid)
            if lt and gain > 0:
                parsed.append((lid, gain))
        headroom = threshold - ord_cents - already
        if headroom < 0:
            headroom = 0
        states = {0: (0, ())}
        for lid, gain in parsed:
            snapshot = list(states.items())
            for total, pair in snapshot:
                nxt = total + gain
                if nxt > headroom:
                    continue
                count = pair[0] + 1
                ids_tuple = tuple(sorted(pair[1] + (lid,)))
                if nxt not in states:
                    states[nxt] = (count, ids_tuple)
                else:
                    old_count, old_ids = states[nxt]
                    if count < old_count or (count == old_count and ids_tuple < old_ids):
                        states[nxt] = (count, ids_tuple)
        best_gain = 0
        for total in states:
            if total > best_gain:
                best_gain = total
        selected = list(states[best_gain][1])
        return {"task_id": tid, "status": "valid", "selected": selected, "harvested_gain_cents": best_gain}

    CHECK_FNS = {
        "fin-pf-student-loan-avalanche-tax": fn_check_student_loan_avalanche_tax,
        "fin-pf-subscription-hike-audit": fn_check_subscription_hike_audit,
        "fin-pf-term-life-dime-gap-calc": fn_check_term_life_dime_gap,
        "fin-pf-variable-income-smooth": fn_check_variable_income_smooth,
        "fin-tax-0pct-gain-harvest-lots": fn_check_gain_harvest_lots,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_gift(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("year", "gift_per_donee", "donees", "gift_split", "k529_per_donee", "k529_election")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        def flag(x):
            if type(x) is bool:
                return x
            if type(x) is str and x in ("true", "false"):
                return x == "true"
            return None
        yr = u.int_in(d["year"], 2023, 2026)
        gift = u.int_in(d["gift_per_donee"], 0, 10**12)
        cnt = u.int_in(d["donees"], 1, 100)
        sp = flag(d["gift_split"])
        k5 = u.int_in(d["k529_per_donee"], 0, 10**12)
        el = flag(d["k529_election"])
        if yr is None or gift is None or cnt is None or sp is None or k5 is None or el is None:
            return u.inv(tid, "bad_field")
        ae = {2023: 17000, 2024: 18000, 2025: 19000, 2026: 19000}[yr]
        n_donors = 2 if sp else 1
        base = ae * n_donors
        gx = max(0, gift - base)
        kx = max(0, k5 - (base * 5 if el else base))
        lifetime = (gx + kx) * cnt
        return {
            "task_id": tid, "status": "valid", "year": yr, "annual_exclusion": ae,
            "donors": n_donors, "gift_exemption": gx * cnt,
            "k529_exemption": kx * cnt, "lifetime_exemption_used": lifetime,
            "form_709_required": lifetime > 0 or el,
        }

    def fn_check_basis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("stock_begin", "debt_begin", "debt_face", "income", "distributions", "nondeductible", "losses")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        vals = {}
        for f in req:
            v = u.int_in(d[f], 0, 10**12)
            if v is None:
                return u.inv(tid, "bad_field")
            vals[f] = v
        if vals["debt_begin"] > vals["debt_face"]:
            return u.inv(tid, "bad_field")
        stock = vals["stock_begin"]
        debt = vals["debt_begin"]
        room = vals["debt_face"] - debt
        rest = min(vals["income"], room)
        debt += rest
        stock += vals["income"] - rest
        take = min(vals["distributions"], stock)
        stock -= take
        gain = vals["distributions"] - take
        nd_left = vals["nondeductible"]
        s_nd = min(nd_left, stock)
        stock -= s_nd
        nd_left -= s_nd
        d_nd = min(nd_left, debt)
        debt -= d_nd
        nd_left -= d_nd
        loss_left = vals["losses"]
        s_l = min(loss_left, stock)
        stock -= s_l
        loss_left -= s_l
        d_l = min(loss_left, debt)
        debt -= d_l
        loss_left -= d_l
        return {
            "task_id": tid, "status": "valid", "restoration": rest,
            "stock_end": stock, "debt_end": debt, "distribution_gain": gain,
            "loss_allowed": vals["losses"] - loss_left, "suspended_loss": loss_left,
            "nondeductible_disallowed": nd_left,
        }

    def fn_check_sepp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("age", "balance", "afr_bps")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        age = u.int_in(d["age"], 40, 90)
        bal = u.int_in(d["balance"], 1, 10**12)
        afr = u.int_in(d["afr_bps"], 0, 2000)
        if age is None or bal is None or afr is None:
            return u.inv(tid, "bad_field")
        years = 100 - age
        r = max(500, (afr * 6) // 5)
        grow = (10000 + r) ** years
        base = 10000 ** years
        denom = grow - base
        return {
            "task_id": tid, "status": "valid", "life_expectancy_years": years,
            "applied_rate_bps": r, "rmd_payout": u.div_he(bal, years),
            "amort_payout": u.div_he(bal * r * grow, 10000 * denom),
            "annuit_payout": u.div_he(bal * r * grow, denom * (10000 + r)),
        }

    def fn_check_charity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("items", "qualified_appraisal")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        def flag(x):
            if type(x) is bool:
                return x
            if type(x) is str and x in ("true", "false"):
                return x == "true"
            return None
        rows = d["items"]
        appr = flag(d["qualified_appraisal"])
        if appr is None or not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_field")
        buckets = {}
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_field")
            if not all(k in row for k in ("cls", "fmv", "basis", "lt", "pub")):
                return u.inv(tid, "bad_field")
            c = u.int_in(row["cls"], 1, 10)
            f = u.int_in(row["fmv"], 0, 10**12)
            b = u.int_in(row["basis"], 0, 10**12)
            l = flag(row["lt"])
            p = flag(row["pub"])
            if c is None or f is None or b is None or l is None or p is None:
                return u.inv(tid, "bad_field")
            ded = f if l else min(f, b)
            if c in buckets:
                t = buckets[c]
                if t[3] != l or t[4] != p:
                    return u.inv(tid, "bad_field")
                t[0] += f
                t[1] += b
                t[2] += ded
            else:
                buckets[c] = [f, b, ded, l, p]
        total_fmv = 0
        total_ded = 0
        sec_b = False
        sec_a_possible = False
        for t in buckets.values():
            total_fmv += t[0]
            total_ded += t[2]
            if t[2] > 5000 and not t[4]:
                sec_b = True
            if t[4] or t[2] <= 5000:
                sec_a_possible = True
        form = total_ded > 500
        return {
            "task_id": tid, "status": "valid", "class_count": len(buckets),
            "total_fmv": total_fmv, "total_deduction": total_ded,
            "form_8283_required": form, "section_a_required": form and sec_a_possible,
            "section_b_required": sec_b, "appraisal_ok": (not sec_b) or appr,
        }

    def fn_check_passive(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("magi", "items")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        def flag(x):
            if type(x) is bool:
                return x
            if type(x) is str and x in ("true", "false"):
                return x == "true"
            return None
        magi = u.int_in(d["magi"], 0, 10**12)
        rows = d["items"]
        if magi is None or not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_field")
        acts = []
        ids = set()
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_field")
            if not all(k in row for k in ("aid", "loss", "active")):
                return u.inv(tid, "bad_field")
            aid = u.int_in(row["aid"], 1, 10)
            loss = u.int_in(row["loss"], 0, 10**12)
            active = flag(row["active"])
            if aid is None or loss is None or active is None or aid in ids:
                return u.inv(tid, "bad_field")
            ids.add(aid)
            acts.append((aid, loss, active))
        if magi <= 100000:
            cap = 25000
        elif magi >= 150000:
            cap = 0
        else:
            cap = 25000 - u.div_he(magi - 100000, 2)
        rent = [(aid, loss) for aid, loss, active in acts if active and loss > 0]
        rent_total = sum(loss for _, loss in rent)
        used_special = min(cap, rent_total)
        shares = {}
        if used_special == rent_total:
            for aid, loss in rent:
                shares[aid] = loss
        elif used_special > 0:
            spent = 0
            order = []
            for aid, loss in rent:
                q, rem = divmod(used_special * loss, rent_total)
                shares[aid] = q
                spent += q
                order.append((-rem, aid))
            order.sort()
            for idx in range(used_special - spent):
                shares[order[idx][1]] += 1
        out = []
        allowed_sum = 0
        susp_sum = 0
        for aid, loss, active in sorted(acts, key=lambda x: x[0]):
            allowed = shares.get(aid, 0)
            susp = loss - allowed
            allowed_sum += allowed
            susp_sum += susp
            out.append({"aid": aid, "allowed": allowed, "suspended": susp})
        return {
            "task_id": tid, "status": "valid", "allowance": cap,
            "special_used": used_special, "total_allowed": allowed_sum,
            "total_suspended": susp_sum, "activities": out,
        }

    CHECK_FNS = {
        "fin-tax-709-gift-5yr-529-split": fn_check_gift,
        "fin-tax-7203-scorp-stock-debt": fn_check_basis,
        "fin-tax-72t-sepp-notice-2022-6": fn_check_sepp,
        "fin-tax-8283-noncash-charity": fn_check_charity,
        "fin-tax-8582-passive-loss-limit": fn_check_passive,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Itemized deductions + multi-year giving plan to standard-vs-itemized delta": "charitable-bunching-calc",
  "Brokerage DRIP CSV to reinvested shares, average cost & qualified-div sum": "dividend-drip-reconcile",
  "Essential monthly expenses CSV + liquid savings to exact runway months": "emergency-fund-runway",
  "RSU vest / ESPP purchase schedule CSV to shares-withheld & cost-basis CSV": "espp-rsu-vest-tax-sheet",
  "High-APR card balances vs 0% BT card (3%/5% fee, 12-18m) to net savings": "fin-pf-0pct-bt-card-payoff-opt",
  "Rental gross rent, vacancy %, PITI, PM, CapEx & tax shield to CoC & IRR": "fin-pf-rental-prop-cash-on-cash",
  "Total rent, utilities & bedroom sqft/ensuite weights to roommate shares": "fin-pf-roommate-sqft-rent-split",
  "Early-retiree Trad IRA, taxable brokerage & Roth basis to 5-yr ladder": "fin-pf-roth-ladder-5yr-bridge-sim",
  "Second-earner gross salary, stacked joint tax, FICA & daycare to net $/hr": "fin-pf-second-earner-net-hourly",
  "Series I Bond issue date, fixed rate + CPI table to TreasuryDirect value": "fin-pf-series-i-bond-redempt-val",
  "Multiple student loan tranches (sub/unsub/private) + $2,500 tax cap opt": "fin-pf-student-loan-avalanche-tax",
  "24-month bank/card recurring merchant charges to stealth price-hike log": "fin-pf-subscription-hike-audit",
  "Debts, income replacement yrs, mortgage, college & assets to DIME gap": "fin-pf-term-life-dime-gap-calc",
  "12-month freelance/commission income + baseline bills to hill-valley buf": "fin-pf-variable-income-smooth",
  "Ordinary taxable income + LTCG tax lots + 0%/15% threshold to harvest": "fin-tax-0pct-gain-harvest-lots",
  "Annual gifts per donee + spouse split + 529 5-yr election to Form 709": "fin-tax-709-gift-5yr-529-split",
  "S-Corp K-1 (1120-S) + direct shareholder loans to Form 7203 basis roll": "fin-tax-7203-scorp-stock-debt",
  "Early IRA balance + age + mid-term AFR to 72(t) SEPP payout verification": "fin-tax-72t-sepp-notice-2022-6",
  "Donated goods & appreciated stock log to Form 8283 Sec A/B & appraisal": "fin-tax-8283-noncash-charity",
  "Schedule E/K-1 passive losses + MAGI ($100k-$150k) to Form 8582 $25k cap": "fin-tax-8582-passive-loss-limit"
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
