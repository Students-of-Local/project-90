#!/usr/bin/env python3
"""Deterministic renderer for charitable-bunching-calc."""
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
    def fn_render_charitable(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("filing_status", "annual_giving_cents"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        std_map = {"single": 1460000, "mfj": 2920000, "hoh": 2190000}
        fs = d.get("filing_status")
        if not isinstance(fs, str) or fs not in std_map:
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
        std = std_map[fs]
        annual = 2 * max(std, g + o)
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

    def fn_render_dividend(tid, d, u):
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
        if has_json:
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
        else:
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

    def fn_render_emergency(tid, d, u):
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
        if has_json:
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
        else:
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

    def fn_render_espp(tid, d, u):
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
        if has_json:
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
        else:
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

    def fn_render_bt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("balance_cents", "apr_bp", "transfer_fee_bp", "promo_months"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        balance = u.int_in(d.get("balance_cents"), 1, 10 ** 12)
        if balance is None:
            return u.inv(tid, "bad_balance")
        apr = u.int_in(d.get("apr_bp"), 0, 10000)
        if apr is None:
            return u.inv(tid, "bad_apr")
        fee_bp = u.int_in(d.get("transfer_fee_bp"), 0, 2000)
        if fee_bp is None:
            return u.inv(tid, "bad_fee")
        months = u.int_in(d.get("promo_months"), 1, 60)
        if months is None:
            return u.inv(tid, "bad_promo_months")
        fee_cents = u.div_he(balance * fee_bp, 10000)
        promo_balance = balance + fee_cents
        monthly = (promo_balance + months - 1) // months
        apr_interest = u.div_he(balance * apr * months, 120000)
        net_savings = apr_interest - fee_cents
        return {
            "task_id": tid,
            "status": "valid",
            "transfer_fee_cents": fee_cents,
            "promo_balance_cents": promo_balance,
            "required_monthly_payment_cents": monthly,
            "apr_interest_cents": apr_interest,
            "net_savings_cents": net_savings,
            "worth_transfer": net_savings > 0,
        }

    RENDER_FNS = {
        "charitable-bunching-calc": fn_render_charitable,
        "dividend-drip-reconcile": fn_render_dividend,
        "emergency-fund-runway": fn_render_emergency,
        "espp-rsu-vest-tax-sheet": fn_render_espp,
        "fin-pf-0pct-bt-card-payoff-opt": fn_render_bt,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_t1(tid, d, u):
        fields = ("p","ln","gr","vb","mb","cb","ti","r","t","tx","lb","sb","ab","gb")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in fields:
                return u.inv(tid, "bad_input")
        p = u.int_in(d["p"], 1, 1000000000)
        ln = u.int_in(d["ln"], 0, 1000000000)
        gr = u.int_in(d["gr"], 0, 10000000)
        vb = u.int_in(d["vb"], 0, 10000)
        mb = u.int_in(d["mb"], 0, 10000)
        cb = u.int_in(d["cb"], 0, 10000)
        ti = u.int_in(d["ti"], 0, 1000000)
        r = u.int_in(d["r"], 0, 5000)
        t = u.int_in(d["t"], 1, 50)
        tx = u.int_in(d["tx"], 0, 8000)
        lb = u.int_in(d["lb"], 0, 10000)
        sb = u.int_in(d["sb"], 0, 5000)
        ab = u.int_in(d["ab"], -2000, 3000)
        gb = u.int_in(d["gb"], -2000, 3000)
        if None in (p,ln,gr,vb,mb,cb,ti,r,t,tx,lb,sb,ab,gb):
            return u.inv(tid, "bad_input")
        if ln >= p:
            return u.inv(tid, "bad_input")
        down = p - ln
        land = u.div_he(p * lb, 10000)
        dep = u.div_he((p - land) * 2, 55)
        balance = ln
        rent_pot = gr * 12
        flows = [-down]
        cfo_y1 = 0
        for y in range(1, 11):
            collected = u.div_he(rent_pot * (10000 - vb), 10000)
            mgmt = u.div_he(collected * mb, 10000)
            capex = u.div_he(collected * cb, 10000)
            ti_ann = ti * 12
            if y <= t:
                if y == t:
                    prin = balance
                else:
                    prin = u.div_he(ln, t)
                    if prin > balance:
                        prin = balance
                interest = u.div_he(balance * r, 10000)
                balance -= prin
            else:
                prin = 0
                interest = 0
            pre = collected - mgmt - capex - ti_ann - prin - interest
            taxable = collected - mgmt - capex - ti_ann - interest - dep
            if taxable >= 0:
                tax = u.div_he(taxable * tx, 10000)
            else:
                tax = -u.div_he((-taxable) * tx, 10000)
            cfo = pre - tax
            if y == 1:
                cfo_y1 = cfo
            flows.append(cfo)
            if gb >= 0:
                rent_pot += u.div_he(rent_pot * gb, 10000)
            else:
                rent_pot -= u.div_he(rent_pot * (-gb), 10000)
        value = p
        for _ in range(10):
            if ab >= 0:
                value += u.div_he(value * ab, 10000)
            else:
                value -= u.div_he(value * (-ab), 10000)
        sell_cost = u.div_he(value * sb, 10000)
        exit_net = value - sell_cost - balance
        flows[-1] += exit_net
        if cfo_y1 >= 0:
            coc_bp = u.div_he(cfo_y1 * 10000, down)
        else:
            coc_bp = -u.div_he((-cfo_y1) * 10000, down)
        lo = -9000
        hi = 100000
        while lo < hi:
            mid = (lo + hi + 1) // 2
            denom = 10000 + mid
            disc = 1000000000000
            npv = 0
            for cf in flows:
                npv += cf * disc
                disc = u.div_he(disc * 10000, denom)
            if npv >= 0:
                lo = mid
            else:
                hi = mid - 1
        return {"task_id": tid, "status": "valid", "coc_bp": coc_bp, "irr_bp": lo, "cfo_y1": cfo_y1, "exit_net": exit_net, "loan_end": balance}

    def fn_render_t2(tid, d, u):
        fields = ("rent","util","cbp","bon","rooms")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in fields:
                return u.inv(tid, "bad_input")
        rent = u.int_in(d["rent"], 0, 1000000000)
        util = u.int_in(d["util"], 0, 1000000000)
        cbp = u.int_in(d["cbp"], 0, 10000)
        bon = u.int_in(d["bon"], 0, 100000)
        if None in (rent, util, cbp, bon):
            return u.inv(tid, "bad_input")
        rooms = d["rooms"]
        if not isinstance(rooms, list) or len(rooms) < 1 or len(rooms) > 12:
            return u.inv(tid, "bad_input")
        weights = []
        for room in rooms:
            if not isinstance(room, dict):
                return u.inv(tid, "bad_input")
            if len(room) != 2 or "sq" not in room or "en" not in room:
                return u.inv(tid, "bad_input")
            sq = u.int_in(room["sq"], 1, 100000)
            en = u.int_in(room["en"], 0, 1)
            if sq is None or en is None:
                return u.inv(tid, "bad_input")
            weights.append(sq * 1000 + (bon if en == 1 else 0))
        n = len(rooms)
        common = u.div_he(rent * cbp, 10000)
        private = rent - common
        total_w = 0
        for w in weights:
            total_w += w
        cbase = common // n
        crem = common % n
        priv_raw = []
        psum = 0
        for w in weights:
            q = (private * w) // total_w
            priv_raw.append(q)
            psum += q
        prem = private - psum
        ubase = util // n
        urem = util % n
        shares = []
        for i in range(n):
            cs = cbase + (1 if i < crem else 0)
            ps = priv_raw[i] + (1 if i < prem else 0)
            us = ubase + (1 if i < urem else 0)
            shares.append(cs + ps + us)
        return {"task_id": tid, "status": "valid", "shares": shares, "sum_cents": rent + util}

    def fn_render_t3(tid, d, u):
        fields = ("yrs","tx","ira","rb","spend","conv","g")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in fields:
                return u.inv(tid, "bad_input")
        yrs = u.int_in(d["yrs"], 1, 40)
        tx = u.int_in(d["tx"], 0, 1000000000000)
        ira = u.int_in(d["ira"], 0, 1000000000000)
        rb = u.int_in(d["rb"], 0, 1000000000000)
        spend = u.int_in(d["spend"], 0, 1000000000000)
        conv = u.int_in(d["conv"], 0, 1000000000000)
        g = u.int_in(d["g"], 0, 3000)
        if None in (yrs, tx, ira, rb, spend, conv, g):
            return u.inv(tid, "bad_input")
        taxable = tx
        trad = ira
        basis = rb
        buckets = []
        shortfall = 0
        for y in range(1, yrs + 1):
            c = conv if conv < trad else trad
            trad -= c
            buckets.append([y, c])
            need = spend
            d1 = taxable if taxable < need else need
            taxable -= d1
            need -= d1
            d2 = basis if basis < need else need
            basis -= d2
            need -= d2
            for b in buckets:
                if need <= 0:
                    break
                if y - b[0] >= 5 and b[1] > 0:
                    d3 = b[1] if b[1] < need else need
                    b[1] -= d3
                    need -= d3
            if need > 0:
                shortfall += need
            if taxable > 0 and g > 0:
                taxable += u.div_he(taxable * g, 10000)
            if trad > 0 and g > 0:
                trad += u.div_he(trad * g, 10000)
        conv_remaining = 0
        for b in buckets:
            conv_remaining += b[1]
        return {"task_id": tid, "status": "valid", "taxable_end": taxable, "trad_end": trad, "basis_end": basis, "conv_end": conv_remaining, "shortfall": shortfall}

    def fn_render_t4(tid, d, u):
        fields = ("gross","spouse","state_bp","closs","daycare","commute","hours")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in fields:
                return u.inv(tid, "bad_input")
        gross = u.int_in(d["gross"], 0, 1000000000)
        spouse = u.int_in(d["spouse"], 0, 1000000000)
        state_bp = u.int_in(d["state_bp"], 0, 3000)
        closs = u.int_in(d["closs"], 0, 100000000)
        daycare = u.int_in(d["daycare"], 0, 100000000)
        commute = u.int_in(d["commute"], 0, 100000000)
        hours = u.int_in(d["hours"], 1, 10000)
        if None in (gross, spouse, state_bp, closs, daycare, commute, hours):
            return u.inv(tid, "bad_input")
        def tax_on(x):
            total = 0
            prev = 0
            for upper, rate in ((23200,1000),(94300,1200),(201050,2200),(383900,2400),(487450,3200),(731200,3500),(1000000000000,3700)):
                if x <= prev:
                    break
                amt = x - prev if x < upper else upper - prev
                total += u.div_he(amt * rate, 10000)
                prev = upper
            return total
        fed_inc = tax_on(spouse + gross) - tax_on(spouse)
        state_tax = u.div_he(gross * state_bp, 10000)
        fica = u.div_he(gross * 765, 10000)
        net = gross - fed_inc - state_tax - fica - closs - daycare - commute
        if net >= 0:
            hc = u.div_he(net * 100, hours)
        else:
            hc = -u.div_he((-net) * 100, hours)
        return {"task_id": tid, "status": "valid", "fed_inc": fed_inc, "state_tax": state_tax, "fica": fica, "net": net, "hourly_cents": hc}

    def fn_render_t5(tid, d, u):
        fields = ("amt","issue","redeem","fixed","cpi")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in fields:
                return u.inv(tid, "bad_input")
        amt = u.int_in(d["amt"], 25, 1000000000)
        issue = u.parse_date(d["issue"])
        redeem = u.parse_date(d["redeem"])
        fixed = u.int_in(d["fixed"], 0, 5000)
        if amt is None or issue is None or redeem is None or fixed is None:
            return u.inv(tid, "bad_input")
        if amt % 25 != 0:
            return u.inv(tid, "bad_input")
        cpi = d["cpi"]
        if not isinstance(cpi, list) or len(cpi) < 1 or len(cpi) > 100:
            return u.inv(tid, "bad_input")
        vals = []
        for x in cpi:
            v = u.int_in(x, 0, 5000)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        if redeem <= issue:
            return u.inv(tid, "bad_input")
        months = (redeem.year - issue.year) * 12 + (redeem.month - issue.month)
        if redeem.day < issue.day:
            months -= 1
        if months <= 0 or months > 600:
            return u.inv(tid, "bad_input")
        need = months // 6 + (1 if months % 6 else 0)
        if len(vals) < need:
            return u.inv(tid, "bad_input")
        base = 2500
        full = months // 6
        rem = months % 6
        for i in range(full):
            comp = fixed + 2 * vals[i]
            base += u.div_he(base * comp, 20000)
        if rem > 0:
            last_comp = fixed + 2 * vals[full]
            base += u.div_he(base * last_comp * rem, 120000)
        else:
            last_comp = fixed + 2 * vals[full - 1] if full > 0 else fixed
        penalty = 0
        if months < 60:
            penalty = u.div_he(base * last_comp * 3, 120000)
            base -= penalty
        total_cents = base * (amt // 25)
        return {"task_id": tid, "status": "valid", "value_cents": total_cents, "per25_cents": base, "penalty_per25": penalty}

    RENDER_FNS = {
        "fin-pf-rental-prop-cash-on-cash": fn_render_t1,
        "fin-pf-roommate-sqft-rent-split": fn_render_t2,
        "fin-pf-roth-ladder-5yr-bridge-sim": fn_render_t3,
        "fin-pf-second-earner-net-hourly": fn_render_t4,
        "fin-pf-series-i-bond-redempt-val": fn_render_t5,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_student_loan_avalanche_tax(tid, d, u):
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
        parsed = []
        seen = set()
        req2 = ("id", "bal", "bps", "kind", "grace")
        for item in loans:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_type")
            miss2 = [k for k in req2 if k not in item or item[k] is None]
            if miss2:
                return u.need(tid, miss2)
            for k in item:
                if k not in req2:
                    return u.inv(tid, "bad_field")
            lid = u.str_id(item["id"], 24)
            bal = u.int_in(item["bal"], 0, 1000000000000)
            bps = u.int_in(item["bps"], 0, 5000)
            grace = u.int_in(item["grace"], 0, 120)
            kind = item["kind"]
            if not isinstance(kind, str) or kind not in ("sub", "unsub", "private"):
                return u.inv(tid, "bad_value")
            if lid is None or bal is None or bps is None or grace is None:
                return u.inv(tid, "bad_type")
            if lid in seen:
                return u.inv(tid, "bad_value")
            seen.add(lid)
            adj = bal
            if kind == "unsub":
                adj = bal + u.div_he(bal * bps * grace, 120000)
            interest = u.div_he(adj * bps, 10000)
            parsed.append([lid, kind, adj, bps, interest, 0])
        rem = cap_cents - used_cents
        if rem < 0:
            rem = 0
        tax_shield = 0
        elig = [i for i in range(len(parsed)) if parsed[i][1] in ("sub", "unsub")]
        elig.sort(key=lambda i: (-parsed[i][3], -parsed[i][4], parsed[i][0]))
        for i in elig:
            it = parsed[i][4]
            ded = it if it < rem else rem
            if ded < 0:
                ded = 0
            sh = u.div_he(ded * tax_bps, 10000)
            parsed[i][5] = sh
            tax_shield += sh
            rem -= ded
        keyed = []
        for lid, kind, adj, bps, interest, shield in parsed:
            eff = u.div_he((interest - shield) * 10000, adj) if adj > 0 else 0
            keyed.append((eff, bps, lid))
        keyed.sort(key=lambda x: (-x[0], -x[1], x[2]))
        order = [x[2] for x in keyed]
        total_after = sum(p[4] - p[5] for p in parsed)
        return {"task_id": tid, "status": "valid", "order": order, "tax_shield_cents": tax_shield, "after_tax_interest_cents": total_after}

    def fn_render_subscription_hike_audit(tid, d, u):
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
        parsed = []
        req2 = ("m", "mer", "c")
        for item in charges:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_type")
            miss2 = [k for k in req2 if k not in item or item[k] is None]
            if miss2:
                return u.need(tid, miss2)
            for k in item:
                if k not in req2:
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
            parsed.append((name, m, cents))
        parsed.sort(key=lambda x: (x[0], x[1], x[2]))
        groups = {}
        for name, m, cents in parsed:
            if name not in groups:
                groups[name] = []
            groups[name].append((m, cents))
        flagged = []
        step_count = 0
        dup_count = 0
        burn = 0
        for name in sorted(groups):
            entries = groups[name]
            by_month = {}
            counts = {}
            amounts = {}
            for m, cents in entries:
                if m not in by_month or cents > by_month[m]:
                    by_month[m] = cents
                counts[m] = counts.get(m, 0) + 1
                if m not in amounts:
                    amounts[m] = []
                amounts[m].append(cents)
            dup_found = False
            for m in sorted(counts):
                if counts[m] > 1:
                    dup_found = True
                    arr = sorted(amounts[m])
                    dup_count += counts[m] - 1
                    burn += sum(arr[1:]) * 12
            months = sorted(by_month)
            step_found = False
            for j in range(1, len(months)):
                prev = by_month[months[j - 1]]
                cur = by_month[months[j]]
                if (prev == 0 and cur > 0) or (prev > 0 and (cur - prev) * 100 > prev * 5):
                    step_count += 1
                    step_found = True
                    burn += (cur - prev) * 12
            if step_found or dup_found:
                flagged.append(name)
        return {"task_id": tid, "status": "valid", "flagged": flagged, "step_up_count": step_count, "duplicate_count": dup_count, "annualized_burn_cents": burn}

    def fn_render_term_life_dime_gap(tid, d, u):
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
        need = debts + income * years + mortgage + college
        gap = need - assets - employer
        if gap < 0:
            gap = 0
        return {"task_id": tid, "status": "valid", "need_cents": need, "gap_cents": gap}

    def fn_render_variable_income_smooth(tid, d, u):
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
        avg = u.div_he(sum(vals), 12)
        draw = avg - bills
        if draw < 0:
            draw = 0
        need_month = draw + bills
        buffer = 0
        for i in range(10):
            s = vals[i] + vals[i + 1] + vals[i + 2]
            deficit = 3 * need_month - s
            if deficit > buffer:
                buffer = deficit
        return {"task_id": tid, "status": "valid", "owner_draw_cents": draw, "buffer_cents": buffer}

    def fn_render_gain_harvest_lots(tid, d, u):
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
        req2 = ("id", "gain", "lt")
        for item in lots:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_type")
            miss2 = [k for k in req2 if k not in item or item[k] is None]
            if miss2:
                return u.need(tid, miss2)
            for k in item:
                if k not in req2:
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
        dp = {0: (0, ())}
        for lid, gain in parsed:
            items = list(dp.items())
            for s, (cnt, ids) in items:
                ns = s + gain
                if ns > headroom:
                    continue
                cand = (cnt + 1, tuple(sorted(ids + (lid,))))
                if ns not in dp or cand[0] < dp[ns][0] or (cand[0] == dp[ns][0] and cand[1] < dp[ns][1]):
                    dp[ns] = cand
        best = 0
        for s in dp:
            if s > best:
                best = s
        selected = list(dp[best][1])
        return {"task_id": tid, "status": "valid", "selected": selected, "harvested_gain_cents": best}

    RENDER_FNS = {
        "fin-pf-student-loan-avalanche-tax": fn_render_student_loan_avalanche_tax,
        "fin-pf-subscription-hike-audit": fn_render_subscription_hike_audit,
        "fin-pf-term-life-dime-gap-calc": fn_render_term_life_dime_gap,
        "fin-pf-variable-income-smooth": fn_render_variable_income_smooth,
        "fin-tax-0pct-gain-harvest-lots": fn_render_gain_harvest_lots,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_gift(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("year", "gift_per_donee", "donees", "gift_split", "k529_per_donee", "k529_election")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        def pb(v):
            if isinstance(v, bool):
                return v
            if isinstance(v, str) and v in ("true", "false"):
                return v == "true"
            return None
        year = u.int_in(d["year"], 2023, 2026)
        gpd = u.int_in(d["gift_per_donee"], 0, 10**12)
        donees = u.int_in(d["donees"], 1, 100)
        split = pb(d["gift_split"])
        k529 = u.int_in(d["k529_per_donee"], 0, 10**12)
        elect = pb(d["k529_election"])
        if any(x is None for x in (year, gpd, donees, split, k529, elect)):
            return u.inv(tid, "bad_field")
        excl = 17000 if year == 2023 else (18000 if year == 2024 else 19000)
        donors = 2 if split else 1
        cap = excl * donors
        gift_ex = gpd - cap if gpd > cap else 0
        k_cap = cap * 5 if elect else cap
        k_ex = k529 - k_cap if k529 > k_cap else 0
        total = (gift_ex + k_ex) * donees
        return {
            "task_id": tid, "status": "valid", "year": year, "annual_exclusion": excl,
            "donors": donors, "gift_exemption": gift_ex * donees,
            "k529_exemption": k_ex * donees, "lifetime_exemption_used": total,
            "form_709_required": total > 0 or elect,
        }

    def fn_render_basis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("stock_begin", "debt_begin", "debt_face", "income", "distributions", "nondeductible", "losses")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        sb = u.int_in(d["stock_begin"], 0, 10**12)
        db = u.int_in(d["debt_begin"], 0, 10**12)
        df = u.int_in(d["debt_face"], 0, 10**12)
        inc = u.int_in(d["income"], 0, 10**12)
        dist = u.int_in(d["distributions"], 0, 10**12)
        nd = u.int_in(d["nondeductible"], 0, 10**12)
        loss = u.int_in(d["losses"], 0, 10**12)
        if any(x is None for x in (sb, db, df, inc, dist, nd, loss)) or db > df:
            return u.inv(tid, "bad_field")
        room = df - db
        restore = inc if inc < room else room
        debt = db + restore
        stock = sb + inc - restore
        used = dist if dist < stock else stock
        stock -= used
        dist_gain = dist - used
        nd_rem = nd
        nd_stock = nd_rem if nd_rem < stock else stock
        stock -= nd_stock
        nd_rem -= nd_stock
        nd_debt = nd_rem if nd_rem < debt else debt
        debt -= nd_debt
        nd_rem -= nd_debt
        loss_rem = loss
        l_stock = loss_rem if loss_rem < stock else stock
        stock -= l_stock
        loss_rem -= l_stock
        l_debt = loss_rem if loss_rem < debt else debt
        debt -= l_debt
        loss_rem -= l_debt
        return {
            "task_id": tid, "status": "valid", "restoration": restore,
            "stock_end": stock, "debt_end": debt, "distribution_gain": dist_gain,
            "loss_allowed": loss - loss_rem, "suspended_loss": loss_rem,
            "nondeductible_disallowed": nd_rem,
        }

    def fn_render_sepp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("age", "balance", "afr_bps")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        age = u.int_in(d["age"], 40, 90)
        bal = u.int_in(d["balance"], 1, 10**12)
        afr = u.int_in(d["afr_bps"], 0, 2000)
        if any(x is None for x in (age, bal, afr)):
            return u.inv(tid, "bad_field")
        n = 100 - age
        rate = (afr * 6) // 5
        if rate < 500:
            rate = 500
        a = (10000 + rate) ** n
        b = 10000 ** n
        rmd = u.div_he(bal, n)
        amort = u.div_he(bal * rate * a, 10000 * (a - b))
        annuit = u.div_he(bal * rate * a, (a - b) * (10000 + rate))
        return {
            "task_id": tid, "status": "valid", "life_expectancy_years": n,
            "applied_rate_bps": rate, "rmd_payout": rmd,
            "amort_payout": amort, "annuit_payout": annuit,
        }

    def fn_render_charity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("items", "qualified_appraisal")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        def pb(v):
            if isinstance(v, bool):
                return v
            if isinstance(v, str) and v in ("true", "false"):
                return v == "true"
            return None
        items = d["items"]
        qa = pb(d["qualified_appraisal"])
        if qa is None or not isinstance(items, list) or not items or len(items) > 50:
            return u.inv(tid, "bad_field")
        groups = {}
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_field")
            if any(k not in it for k in ("cls", "fmv", "basis", "lt", "pub")):
                return u.inv(tid, "bad_field")
            cls = u.int_in(it["cls"], 1, 10)
            fmv = u.int_in(it["fmv"], 0, 10**12)
            basis = u.int_in(it["basis"], 0, 10**12)
            lt = pb(it["lt"])
            pub = pb(it["pub"])
            if any(x is None for x in (cls, fmv, basis, lt, pub)):
                return u.inv(tid, "bad_field")
            ded = fmv if lt else (fmv if fmv < basis else basis)
            g = groups.get(cls)
            if g is None:
                groups[cls] = [fmv, basis, ded, lt, pub]
            else:
                if g[3] != lt or g[4] != pub:
                    return u.inv(tid, "bad_field")
                g[0] += fmv
                g[1] += basis
                g[2] += ded
        total_fmv = sum(g[0] for g in groups.values())
        total_ded = sum(g[2] for g in groups.values())
        form = total_ded > 500
        sec_b = any(g[2] > 5000 and not g[4] for g in groups.values())
        sec_a = form and any(g[4] or g[2] <= 5000 for g in groups.values())
        return {
            "task_id": tid, "status": "valid", "class_count": len(groups),
            "total_fmv": total_fmv, "total_deduction": total_ded,
            "form_8283_required": form, "section_a_required": sec_a,
            "section_b_required": sec_b, "appraisal_ok": (not sec_b) or qa,
        }

    def fn_render_passive(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("magi", "items")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        def pb(v):
            if isinstance(v, bool):
                return v
            if isinstance(v, str) and v in ("true", "false"):
                return v == "true"
            return None
        magi = u.int_in(d["magi"], 0, 10**12)
        items = d["items"]
        if magi is None or not isinstance(items, list) or not items or len(items) > 50:
            return u.inv(tid, "bad_field")
        parsed = []
        seen = set()
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_field")
            if any(k not in it for k in ("aid", "loss", "active")):
                return u.inv(tid, "bad_field")
            aid = u.int_in(it["aid"], 1, 10)
            loss = u.int_in(it["loss"], 0, 10**12)
            act = pb(it["active"])
            if aid is None or loss is None or act is None or aid in seen:
                return u.inv(tid, "bad_field")
            seen.add(aid)
            parsed.append((aid, loss, act))
        if magi <= 100000:
            allow = 25000
        elif magi >= 150000:
            allow = 0
        else:
            allow = 25000 - u.div_he(magi - 100000, 2)
        active = [(aid, loss) for aid, loss, act in parsed if act and loss > 0]
        active_total = sum(loss for _, loss in active)
        special = allow if allow < active_total else active_total
        alloc = {}
        if special == active_total:
            for aid, loss in active:
                alloc[aid] = loss
        elif special > 0:
            used = 0
            rems = []
            for aid, loss in active:
                q, r = divmod(special * loss, active_total)
                alloc[aid] = q
                used += q
                rems.append((-r, aid))
            rems.sort()
            for i in range(special - used):
                alloc[rems[i][1]] += 1
        out = []
        total_allowed = 0
        total_susp = 0
        for aid, loss, act in sorted(parsed, key=lambda x: x[0]):
            got = alloc.get(aid, 0)
            susp = loss - got
            total_allowed += got
            total_susp += susp
            out.append({"aid": aid, "allowed": got, "suspended": susp})
        return {
            "task_id": tid, "status": "valid", "allowance": allow,
            "special_used": special, "total_allowed": total_allowed,
            "total_suspended": total_susp, "activities": out,
        }

    RENDER_FNS = {
        "fin-tax-709-gift-5yr-529-split": fn_render_gift,
        "fin-tax-7203-scorp-stock-debt": fn_render_basis,
        "fin-tax-72t-sepp-notice-2022-6": fn_render_sepp,
        "fin-tax-8283-noncash-charity": fn_render_charity,
        "fin-tax-8582-passive-loss-limit": fn_render_passive,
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
