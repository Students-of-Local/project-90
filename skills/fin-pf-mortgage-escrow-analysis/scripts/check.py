#!/usr/bin/env python3
"""Clean-room independent verifier for fin-pf-mortgage-escrow-analysis."""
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

KEY_TO_TASK = {
  "fin-pf-mortgage-escrow-analysis": "fin-pf-mortgage-escrow-analysis",
  "fin-pf-mortgage-pmi-80-78-ltv": "fin-pf-mortgage-pmi-80-78-ltv",
  "fin-pf-mortgage-points-21-buydown": "fin-pf-mortgage-points-21-buydown",
  "fin-pf-mortgage-refi-breakeven": "fin-pf-mortgage-refi-breakeven",
  "fin-pf-nua-employer-stock-tax": "fin-pf-nua-employer-stock-tax",
  "fin-pf-options-wheel-cost-basis": "fin-pf-options-wheel-cost-basis",
  "fin-pf-partner-proportional-split": "fin-pf-partner-proportional-split",
  "fin-pf-pension-lump-vs-annuity": "fin-pf-pension-lump-vs-annuity",
  "fin-pf-pslf-save-ibr-vs-payoff": "fin-pf-pslf-save-ibr-vs-payoff",
  "fin-pf-relocation-col-tax-net": "fin-pf-relocation-col-tax-net",
  "fin-pf-sinking-fund-monthly-xfer": "fin-pf-sinking-fund-monthly-xfer",
  "fin-pf-solar-srec-loan-cashflow": "fin-pf-solar-srec-loan-cashflow",
  "fin-pf-ss-claim-age-62-to-70": "fin-pf-ss-claim-age-62-to-70",
  "fin-pf-step-up-basis-estate-1014": "fin-pf-step-up-basis-estate-1014",
  "fin-pf-str-airbnb-seasonal-model": "fin-pf-str-airbnb-seasonal-model",
  "fin-tax-1099misc-line-routing": "fin-tax-1099misc-line-routing",
  "fin-tax-1099q-529-earnings-tax": "fin-tax-1099q-529-earnings-tax",
  "fin-tax-2210-annualized-ai-calc": "fin-tax-2210-annualized-ai-calc",
  "fin-tax-2441-depcare-fsa-coord": "fin-tax-2441-depcare-fsa-coord",
  "fin-tax-2555-feie-presence-330": "fin-tax-2555-feie-presence-330"
}
REQ_FIELDS = {
  "fin-pf-mortgage-escrow-analysis": [
    "tax_annual_cents",
    "insurance_annual_cents",
    "tax_month",
    "insurance_month",
    "start_balance_cents",
    "deposit_cents"
  ],
  "fin-pf-mortgage-pmi-80-78-ltv": [
    "home_value_cents",
    "loan_amount_cents",
    "annual_rate_bps",
    "term_months"
  ],
  "fin-pf-mortgage-points-21-buydown": [
    "loan_amount_cents",
    "par_rate_bps",
    "term_months",
    "points",
    "seller_credit_cents"
  ],
  "fin-pf-mortgage-refi-breakeven": [
    "current_balance_cents",
    "current_rate_bps",
    "current_remaining_months",
    "new_rate_bps",
    "new_term_months",
    "closing_costs_cents"
  ],
  "fin-pf-nua-employer-stock-tax": [
    "basis_cents",
    "fmv_cents",
    "ordinary_rate_bps",
    "ltcg_rate_bps"
  ],
  "fin-pf-options-wheel-cost-basis": [
    "strike_cents",
    "put_premium_cents",
    "call_premium_cents",
    "fees_cents",
    "contracts",
    "days"
  ],
  "fin-pf-partner-proportional-split": [
    "income_a_cents",
    "income_b_cents",
    "bills"
  ],
  "fin-pf-pension-lump-vs-annuity": [
    "lump_cents",
    "monthly_cents",
    "start_age",
    "first_death_age",
    "end_age",
    "cola_bps",
    "survivor_pct"
  ],
  "fin-pf-pslf-save-ibr-vs-payoff": [
    "balance_cents",
    "agi_cents",
    "family_size",
    "qualifying_payments",
    "rate_bps",
    "plan"
  ],
  "fin-pf-relocation-col-tax-net": [
    "c_sal",
    "t_sal",
    "c_tax",
    "t_tax",
    "c_sales",
    "t_sales",
    "c_rent",
    "t_rent",
    "c_comm",
    "t_comm",
    "c_child",
    "t_child",
    "spend"
  ],
  "fin-pf-sinking-fund-monthly-xfer": [
    "bill",
    "due",
    "bal",
    "xfer"
  ],
  "fin-pf-solar-srec-loan-cashflow": [
    "cost",
    "fee_bp",
    "apr_bp",
    "term",
    "util",
    "esc_bp",
    "srec"
  ],
  "fin-pf-ss-claim-age-62-to-70": [
    "pia",
    "fra",
    "claim",
    "disc_bp",
    "horizon"
  ],
  "fin-pf-step-up-basis-estate-1014": [
    "cost",
    "hi",
    "lo",
    "own"
  ],
  "fin-pf-str-airbnb-seasonal-model": [
    "adr",
    "occ",
    "amp",
    "plat_bp",
    "mgmt_bp",
    "ins",
    "piti",
    "clean",
    "stay",
    "tax_bp",
    "cash"
  ],
  "fin-tax-1099misc-line-routing": [
    "box1_rents",
    "box2_royalties",
    "box3_prizes",
    "box6_medical",
    "box10_attorney"
  ],
  "fin-tax-1099q-529-earnings-tax": [
    "gross_distribution",
    "earnings",
    "qualified_expenses",
    "waiver"
  ],
  "fin-tax-2210-annualized-ai-calc": [
    "ytd_3mo",
    "ytd_5mo",
    "ytd_8mo",
    "ytd_12mo"
  ],
  "fin-tax-2441-depcare-fsa-coord": [
    "qualifying_persons",
    "childcare_spend",
    "dcfsa",
    "agi",
    "provider_tin"
  ],
  "fin-tax-2555-feie-presence-330": [
    "foreign_days",
    "window_days",
    "annual_cap",
    "foreign_salary",
    "housing_expense",
    "other_income"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-pf-mortgage-escrow-analysis": [
    "deposit_cents",
    "insurance_annual_cents",
    "insurance_month",
    "start_balance_cents",
    "tax_annual_cents",
    "tax_month"
  ],
  "fin-pf-mortgage-pmi-80-78-ltv": [
    "annual_rate_bps",
    "extra_monthly_cents",
    "home_value_cents",
    "loan_amount_cents",
    "term_months"
  ],
  "fin-pf-mortgage-points-21-buydown": [
    "loan_amount_cents",
    "par_rate_bps",
    "points",
    "seller_credit_cents",
    "term_months"
  ],
  "fin-pf-mortgage-refi-breakeven": [
    "closing_costs_cents",
    "current_balance_cents",
    "current_rate_bps",
    "current_remaining_months",
    "new_rate_bps",
    "new_term_months"
  ],
  "fin-pf-nua-employer-stock-tax": [
    "basis_cents",
    "fmv_cents",
    "ltcg_rate_bps",
    "ordinary_rate_bps"
  ],
  "fin-pf-options-wheel-cost-basis": [
    "call_premium_cents",
    "contracts",
    "days",
    "fees_cents",
    "put_premium_cents",
    "strike_cents"
  ],
  "fin-pf-partner-proportional-split": [
    "bills",
    "bills_csv",
    "income_a_cents",
    "income_b_cents"
  ],
  "fin-pf-pension-lump-vs-annuity": [
    "cola_bps",
    "end_age",
    "first_death_age",
    "lump_cents",
    "monthly_cents",
    "start_age",
    "survivor_pct"
  ],
  "fin-pf-pslf-save-ibr-vs-payoff": [
    "agi_cents",
    "balance_cents",
    "family_size",
    "plan",
    "qualifying_payments",
    "rate_bps"
  ],
  "fin-pf-relocation-col-tax-net": [
    "c_child",
    "c_comm",
    "c_rent",
    "c_sal",
    "c_sales",
    "c_tax",
    "spend",
    "t_child",
    "t_comm",
    "t_rent",
    "t_sal",
    "t_sales",
    "t_tax"
  ],
  "fin-pf-sinking-fund-monthly-xfer": [
    "bal",
    "bill",
    "due",
    "xfer"
  ],
  "fin-pf-solar-srec-loan-cashflow": [
    "apr_bp",
    "cost",
    "esc_bp",
    "fee_bp",
    "srec",
    "term",
    "util"
  ],
  "fin-pf-ss-claim-age-62-to-70": [
    "claim",
    "disc_bp",
    "fra",
    "horizon",
    "pia"
  ],
  "fin-pf-step-up-basis-estate-1014": [
    "cost",
    "hi",
    "lo",
    "own"
  ],
  "fin-pf-str-airbnb-seasonal-model": [
    "adr",
    "amp",
    "cash",
    "clean",
    "ins",
    "mgmt_bp",
    "occ",
    "piti",
    "plat_bp",
    "stay",
    "tax_bp"
  ],
  "fin-tax-1099misc-line-routing": [
    "box10_attorney",
    "box1_rents",
    "box2_royalties",
    "box3_prizes",
    "box6_medical"
  ],
  "fin-tax-1099q-529-earnings-tax": [
    "earnings",
    "gross_distribution",
    "qualified_expenses",
    "waiver"
  ],
  "fin-tax-2210-annualized-ai-calc": [
    "ytd_12mo",
    "ytd_3mo",
    "ytd_5mo",
    "ytd_8mo"
  ],
  "fin-tax-2441-depcare-fsa-coord": [
    "agi",
    "childcare_spend",
    "dcfsa",
    "provider_tin",
    "qualifying_persons"
  ],
  "fin-tax-2555-feie-presence-330": [
    "annual_cap",
    "foreign_days",
    "foreign_salary",
    "housing_expense",
    "other_income",
    "window_days"
  ]
}.items()}
CSV_MODES = {
  "fin-pf-partner-proportional-split": [
    "bills",
    "bills_csv"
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_escrow(tid, d, u):
        req = ("tax_annual_cents", "insurance_annual_cents", "tax_month",
               "insurance_month", "start_balance_cents", "deposit_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        v = {}
        for k, lo, hi in (
            ("tax_annual_cents", 0, 10 ** 12), ("insurance_annual_cents", 0, 10 ** 12),
            ("tax_month", 1, 12), ("insurance_month", 1, 12),
            ("start_balance_cents", 0, 10 ** 12), ("deposit_cents", 0, 10 ** 12),
        ):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "bad_field")
            v[k] = z
        total = v["tax_annual_cents"] + v["insurance_annual_cents"]
        cushion = u.div_he(total * 2, 12)
        required = u.div_he(total + cushion, 12)
        bal = v["start_balance_cents"]
        low = bal
        tm = v["tax_month"]
        im = v["insurance_month"]
        for month in range(1, 13):
            bal = bal + v["deposit_cents"]
            if month == tm:
                bal = bal - v["tax_annual_cents"]
            if month == im:
                bal = bal - v["insurance_annual_cents"]
            low = bal if bal < low else low
        diff = cushion - bal
        short = diff if diff > 0 else 0
        sur = -diff if diff < 0 else 0
        return {
            "task_id": tid, "status": "valid",
            "annual_disbursements_cents": total,
            "cushion_limit_cents": cushion,
            "required_monthly_deposit_cents": required,
            "ending_balance_cents": bal,
            "minimum_balance_cents": low,
            "shortage_cents": short,
            "surplus_cents": sur,
            "cushion_compliant": (bal >= 0 and bal <= cushion),
        }

    def fn_check_pmi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("home_value_cents", "loan_amount_cents", "annual_rate_bps", "term_months")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        raw_extra = d.get("extra_monthly_cents", 0)
        if raw_extra is None:
            raw_extra = 0
        v = {}
        for k, lo, hi in (
            ("home_value_cents", 1, 10 ** 12), ("loan_amount_cents", 1, 10 ** 12),
            ("annual_rate_bps", 0, 20000), ("term_months", 1, 600),
            ("extra_monthly_cents", 0, 10 ** 12),
        ):
            src = raw_extra if k == "extra_monthly_cents" else d[k]
            z = u.int_in(src, lo, hi)
            if z is None:
                return u.inv(tid, "bad_field")
            v[k] = z

        def pmt(P, r, n):
            low, high = 0, P + u.div_he(P * r * n, 120000) + 1
            while low < high:
                mid = (low + high) // 2
                b = P
                for _ in range(n):
                    b = b + u.div_he(b * r, 120000) - mid
                    if b <= 0:
                        b = 0
                        break
                if b <= 0:
                    high = mid
                else:
                    low = mid + 1
            return low

        def first_month(P, p, target, r, n):
            if P <= target:
                return 0
            b = P
            for m in range(1, n + 1):
                b = b + u.div_he(b * r, 120000) - p
                if b < 0:
                    b = 0
                if b <= target:
                    return m
            return 0

        s = pmt(v["loan_amount_cents"], v["annual_rate_bps"], v["term_months"])
        acc = s + v["extra_monthly_cents"]
        t80 = u.div_he(v["home_value_cents"] * 80, 100)
        t78 = u.div_he(v["home_value_cents"] * 78, 100)
        m80 = first_month(v["loan_amount_cents"], acc, t80, v["annual_rate_bps"], v["term_months"])
        m78 = first_month(v["loan_amount_cents"], s, t78, v["annual_rate_bps"], v["term_months"])
        return {
            "task_id": tid, "status": "valid",
            "scheduled_payment_cents": s,
            "accelerated_payment_cents": acc,
            "target_80_cents": t80,
            "target_78_cents": t78,
            "month_80_ltv": m80,
            "month_78_ltv": m78,
        }

    def fn_check_points(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("loan_amount_cents", "par_rate_bps", "term_months", "points", "seller_credit_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        v = {}
        for k, lo, hi in (
            ("loan_amount_cents", 1, 10 ** 12), ("par_rate_bps", 200, 20000),
            ("term_months", 1, 600), ("points", 0, 20),
            ("seller_credit_cents", 0, 10 ** 12),
        ):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "bad_field")
            v[k] = z
        perm = v["par_rate_bps"] - v["points"] * 25
        if perm < 0:
            return u.inv(tid, "bad_rate")

        def monthly(P, r, n):
            low, high = 0, P + u.div_he(P * r * n, 120000) + 1
            while low < high:
                mid = (low + high) // 2
                b = P
                for _ in range(n):
                    b = b + u.div_he(b * r, 120000) - mid
                    if b <= 0:
                        b = 0
                        break
                if b <= 0:
                    high = mid
                else:
                    low = mid + 1
            return low

        loan, par, term = v["loan_amount_cents"], v["par_rate_bps"], v["term_months"]
        base = monthly(loan, par, term)
        perm_pay = monthly(loan, perm, term)
        y1_pay = monthly(loan, par - 200, term)
        y2_pay = monthly(loan, par - 100, term)
        save_perm = base - perm_pay
        sub1 = base - y1_pay
        sub2 = base - y2_pay
        cost_points = u.div_he(loan * v["points"], 100)
        months1 = 12 if term >= 12 else term
        months2 = 12 if term >= 24 else (term - 12 if term > 12 else 0)
        cost_buy = months1 * sub1 + months2 * sub2
        end_buy = months1 + months2
        be_points = 0
        if cost_points > 0 and save_perm > 0:
            be_points = (cost_points + save_perm - 1) // save_perm
        be_buy = end_buy if cost_buy > 0 else 0
        tie_month = 0
        if cost_points > 0 and save_perm > 0 and be_buy > 0:
            tie_month = be_points if be_points >= be_buy else be_buy
            if tie_month > term:
                tie_month = 0
        excess = v["seller_credit_cents"] - cost_buy
        return {
            "task_id": tid, "status": "valid",
            "permanent_rate_bps": perm,
            "points_cost_cents": cost_points,
            "points_monthly_savings_cents": save_perm,
            "points_breakeven_month": be_points,
            "buydown_cost_cents": cost_buy,
            "buydown_year1_savings_cents": sub1,
            "buydown_year2_savings_cents": sub2,
            "buydown_breakeven_month": be_buy,
            "seller_credit_excess_cents": excess,
            "credit_covers_buydown": (excess >= 0),
            "tie_month": tie_month,
        }

    def fn_check_refi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("current_balance_cents", "current_rate_bps", "current_remaining_months",
               "new_rate_bps", "new_term_months", "closing_costs_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        v = {}
        for k, lo, hi in (
            ("current_balance_cents", 1, 10 ** 12), ("current_rate_bps", 0, 20000),
            ("current_remaining_months", 1, 600), ("new_rate_bps", 0, 20000),
            ("new_term_months", 1, 600), ("closing_costs_cents", 0, 10 ** 12),
        ):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "bad_field")
            v[k] = z

        def pmt(P, r, n):
            low, high = 0, P + u.div_he(P * r * n, 120000) + 1
            while low < high:
                mid = (low + high) // 2
                b = P
                for _ in range(n):
                    b = b + u.div_he(b * r, 120000) - mid
                    if b <= 0:
                        b = 0
                        break
                if b <= 0:
                    high = mid
                else:
                    low = mid + 1
            return low

        cb, cr, cm = v["current_balance_cents"], v["current_rate_bps"], v["current_remaining_months"]
        nr, nm, cc = v["new_rate_bps"], v["new_term_months"], v["closing_costs_cents"]
        new_principal = cb + cc
        pc = pmt(cb, cr, cm)
        pn = pmt(new_principal, nr, nm)
        bc, bn = cb, new_principal
        paid_c = paid_n = 0
        be = 0
        for m in range(1, max(cm, nm) + 1):
            if bc > 0:
                d_c = bc + u.div_he(bc * cr, 120000)
                pay_c = pc if pc < d_c else d_c
                bc = d_c - pay_c
                paid_c += pay_c
            if bn > 0:
                d_n = bn + u.div_he(bn * nr, 120000)
                pay_n = pn if pn < d_n else d_n
                bn = d_n - pay_n
                paid_n += pay_n
            if be == 0 and (bc - bn) - (paid_n - paid_c) >= 0:
                be = m
        return {
            "task_id": tid, "status": "valid",
            "new_loan_principal_cents": new_principal,
            "current_monthly_payment_cents": pc,
            "new_monthly_payment_cents": pn,
            "monthly_payment_change_cents": pc - pn,
            "breakeven_month": be,
        }

    def fn_check_nua(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("basis_cents", "fmv_cents", "ordinary_rate_bps", "ltcg_rate_bps")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        v = {}
        for k, lo, hi in (
            ("basis_cents", 0, 10 ** 12), ("fmv_cents", 0, 10 ** 12),
            ("ordinary_rate_bps", 0, 10000), ("ltcg_rate_bps", 0, 10000),
        ):
            z = u.int_in(d[k], lo, hi)
            if z is None:
                return u.inv(tid, "bad_field")
            v[k] = z
        if v["fmv_cents"] < v["basis_cents"]:
            return u.inv(tid, "fmv_below_basis")
        spread = v["fmv_cents"] - v["basis_cents"]
        tax_basis = u.div_he(v["basis_cents"] * v["ordinary_rate_bps"], 10000)
        tax_spread = u.div_he(spread * v["ltcg_rate_bps"], 10000)
        total_nua = tax_basis + tax_spread
        roll_tax = u.div_he(v["fmv_cents"] * v["ordinary_rate_bps"], 10000)
        saved = roll_tax - total_nua
        return {
            "task_id": tid, "status": "valid",
            "nua_spread_cents": spread,
            "nua_ordinary_tax_cents": tax_basis,
            "nua_ltcg_tax_cents": tax_spread,
            "nua_total_tax_cents": total_nua,
            "rollover_ordinary_tax_cents": roll_tax,
            "nua_savings_cents": saved,
            "nua_advantage": (saved > 0),
        }

    CHECK_FNS = {
        "fin-pf-mortgage-escrow-analysis": fn_check_escrow,
        "fin-pf-mortgage-pmi-80-78-ltv": fn_check_pmi,
        "fin-pf-mortgage-points-21-buydown": fn_check_points,
        "fin-pf-mortgage-refi-breakeven": fn_check_refi,
        "fin-pf-nua-employer-stock-tax": fn_check_nua,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_wheel(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        strike_c = u.int_in(d.get("strike_cents"), 1, 10_000_000)
        put_c = u.int_in(d.get("put_premium_cents"), 0, 10_000_000)
        call_c = u.int_in(d.get("call_premium_cents"), 0, 10_000_000)
        fee_c = u.int_in(d.get("fees_cents"), 0, 10_000_000)
        ncon = u.int_in(d.get("contracts"), 1, 1000)
        hours = u.int_in(d.get("days"), 1, 3650)
        if any(x is None for x in (strike_c, put_c, call_c, fee_c, ncon, hours)):
            return u.inv(tid, "bad_value")
        sh = 100 * ncon
        prem = sh * (put_c + call_c) - fee_c
        basis = sh * strike_c - prem
        per = u.div_he(basis, sh)
        yld = u.div_he(10000 * 365 * prem, sh * strike_c * hours)
        return {"task_id": tid, "status": "valid", "shares": sh, "gross_premium_cents": sh * (put_c + call_c),
                "net_premium_cents": prem, "total_basis_cents": basis,
                "basis_per_share_cents": per, "break_even_cents": per, "annualized_yield_bps": yld}

    def fn_check_split(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        j = "bills" in d
        c = "bills_csv" in d
        if j and c:
            return u.inv(tid, "bad_shape")
        if not j and not c:
            return u.need(tid, ["bills"])
        ia = u.int_in(d.get("income_a_cents"), 1, 10_000_000_000)
        ib = u.int_in(d.get("income_b_cents"), 1, 10_000_000_000)
        if ia is None or ib is None:
            return u.inv(tid, "bad_value")
        tot = 0
        cnt = 0
        if c:
            rr = u.parse_csv(d.get("bills_csv"), ("label", "amount_cents", "shared"), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad_csv")
            for row in rr:
                if u.str_id(row[0], 40) is None:
                    return u.inv(tid, "bad_csv")
                v = u.csv_int(row[1], 0, 100_000_000)
                f = u.csv_bool(row[2])
                if v is None or f is None:
                    return u.inv(tid, "bad_csv")
                if f:
                    tot += v
                    cnt += 1
        else:
            rr = d.get("bills")
            if type(rr) is not list or len(rr) == 0 or len(rr) > 50:
                return u.inv(tid, "bad_value")
            for row in rr:
                if type(row) is not list or len(row) != 3:
                    return u.inv(tid, "bad_value")
                if u.str_id(row[0], 40) is None:
                    return u.inv(tid, "bad_value")
                v = u.int_in(row[1], 0, 100_000_000)
                if v is None or type(row[2]) is not bool:
                    return u.inv(tid, "bad_value")
                if row[2]:
                    tot += v
                    cnt += 1
        if cnt == 0:
            return u.inv(tid, "bad_value")
        denom = ia + ib
        prop_a = u.div_he(tot * ia, denom)
        even_a = u.div_he(tot, 2)
        delta = prop_a - even_a
        if delta > 0:
            st, dr = delta, "a_to_b"
        elif delta < 0:
            st, dr = -delta, "b_to_a"
        else:
            st, dr = 0, "none"
        return {"task_id": tid, "status": "valid", "total_shared_cents": tot,
                "proportional_a_cents": prop_a, "proportional_b_cents": tot - prop_a,
                "even_a_cents": even_a, "even_b_cents": tot - even_a,
                "settlement_cents": st, "direction": dr,
                "income_a_share_bps": u.div_he(ia * 10000, denom)}

    def fn_check_pension(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        L = u.int_in(d.get("lump_cents"), 100_000, 100_000_000_000)
        M = u.int_in(d.get("monthly_cents"), 1_000, 10_000_000)
        sa = u.int_in(d.get("start_age"), 50, 90)
        fd = u.int_in(d.get("first_death_age"), 50, 110)
        ea = u.int_in(d.get("end_age"), 55, 110)
        cb = u.int_in(d.get("cola_bps"), 0, 1000)
        sp = u.int_in(d.get("survivor_pct"), 0, 100)
        if any(v is None for v in (L, M, sa, fd, ea, cb, sp)):
            return u.inv(tid, "bad_value")
        if not (sa < ea and sa <= fd <= ea):
            return u.inv(tid, "bad_value")
        ny = ea - sa
        flows = []
        acc = 0
        cur = M
        for yr in range(ny):
            full = max(0, min(12, (fd - sa) * 12 - yr * 12))
            c = cur * full + u.div_he(cur * sp, 100) * (12 - full)
            flows.append(c)
            acc += c
            cur = u.div_he(cur * (10000 + cb), 10000)
        if acc <= 0:
            return u.inv(tid, "bad_value")
        N = len(flows)
        def ok(bps):
            dd = 10000 + bps
            hh = 0
            pp = 1
            for c in flows:
                hh = hh * dd + c * pp
                pp *= 10000
            return 10000 * hh >= L * pow(dd, N)
        low, high = -9999, 200000
        if not ok(low) or ok(high):
            return u.inv(tid, "bad_range")
        while high - low > 1:
            mid = (low + high) // 2
            if ok(mid):
                low = mid
            else:
                high = mid
        return {"task_id": tid, "status": "valid", "months_total": ny * 12,
                "nominal_pension_cents": acc, "first_year_cents": flows[0],
                "last_year_cents": flows[-1], "irr_bps": low, "lump_cents": L}

    def fn_check_pslf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        B = u.int_in(d.get("balance_cents"), 1000, 100_000_000_000)
        A = u.int_in(d.get("agi_cents"), 0, 10_000_000_000)
        F = u.int_in(d.get("family_size"), 1, 12)
        Q = u.int_in(d.get("qualifying_payments"), 0, 120)
        R = u.int_in(d.get("rate_bps"), 0, 3000)
        P = d.get("plan")
        if any(v is None for v in (B, A, F, Q, R)):
            return u.inv(tid, "bad_value")
        if type(P) is not str or P not in ("save", "ibr"):
            return u.inv(tid, "bad_value")
        fpl = 1_565_000 + 550_000 * (F - 1)
        pf, pi = (225, 5) if P == "save" else (150, 15)
        threshold = u.div_he(fpl * pf, 100)
        disc = A - threshold if A > threshold else 0
        pmt = u.div_he(disc * pi, 1200)
        n = 120 - Q
        if pmt <= 0 or n <= 0:
            pv = 0
        else:
            den = 120000 + R
            h = 0
            np = 1
            for _ in range(n):
                h = h * den + pmt * np
                np *= 120000
            pv = u.div_he(120000 * h, pow(den, n))
        rec = "tie"
        if B > pv:
            rec = "pslf"
        elif pv > B:
            rec = "payoff"
        return {"task_id": tid, "status": "valid", "fpl_cents": fpl,
                "income_threshold_cents": threshold, "discretionary_annual_cents": disc,
                "monthly_payment_cents": pmt, "months_remaining": n,
                "pslf_total_paid_cents": pmt * n, "pslf_pv_cents": pv,
                "payoff_cents": B, "pv_savings_cents": B - pv, "recommendation": rec}

    def fn_check_relo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cs = u.int_in(d.get("c_sal"), 1_000_000, 10_000_000_000)
        ts = u.int_in(d.get("t_sal"), 1_000_000, 10_000_000_000)
        ct = u.int_in(d.get("c_tax"), 0, 8000)
        tt = u.int_in(d.get("t_tax"), 0, 8000)
        csa = u.int_in(d.get("c_sales"), 0, 3000)
        tsa = u.int_in(d.get("t_sales"), 0, 3000)
        cr = u.int_in(d.get("c_rent"), 0, 5_000_000_000)
        tr = u.int_in(d.get("t_rent"), 0, 5_000_000_000)
        cc = u.int_in(d.get("c_comm"), 0, 5_000_000_000)
        tc = u.int_in(d.get("t_comm"), 0, 5_000_000_000)
        ck = u.int_in(d.get("c_child"), 0, 5_000_000_000)
        tk = u.int_in(d.get("t_child"), 0, 5_000_000_000)
        sp = u.int_in(d.get("spend"), 0, 5_000_000_000)
        if any(v is None for v in (cs, ts, ct, tt, csa, tsa, cr, tr, cc, tc, ck, tk, sp)):
            return u.inv(tid, "bad_value")
        cns = cs - u.div_he(cs * ct, 10000)
        tns = ts - u.div_he(ts * tt, 10000)
        cst = u.div_he(sp * csa, 10000)
        tst = u.div_he(sp * tsa, 10000)
        cn = cns - cst - cr - cc - ck
        tn = tns - tst - tr - tc - tk
        delta = tn - cn
        better = "tie"
        if delta > 0:
            better = "target"
        elif delta < 0:
            better = "current"
        return {"task_id": tid, "status": "valid", "current_net_salary_cents": cns,
                "target_net_salary_cents": tns, "current_sales_tax_cents": cst,
                "target_sales_tax_cents": tst, "current_net_cents": cn,
                "target_net_cents": tn, "delta_cents": delta, "better": better}

    CHECK_FNS = {
        "fin-pf-options-wheel-cost-basis": fn_check_wheel,
        "fin-pf-partner-proportional-split": fn_check_split,
        "fin-pf-pension-lump-vs-annuity": fn_check_pension,
        "fin-pf-pslf-save-ibr-vs-payoff": fn_check_pslf,
        "fin-pf-relocation-col-tax-net": fn_check_relo,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_sinking(tid, d, u):
        b = u.int_in(d.get("bill"), 1, 1000000000)
        m = u.int_in(d.get("due"), 1, 12)
        s = u.int_in(d.get("bal"), 0, 1000000000)
        x = u.int_in(d.get("xfer"), 0, 1000000000)
        if b is None or m is None or s is None or x is None:
            return u.inv(tid, "bad_v")
        need = b - s
        level = 0 if need <= 0 else (need + m - 1) // m
        low = s + x * m - b
        short = -low if low < 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "required_monthly": level,
            "min_balance": low,
            "shortfall": short,
            "monthly_ok": x >= level,
        }

    def fn_check_solar(tid, d, u):
        c = u.int_in(d.get("cost"), 1000, 1000000000)
        fb = u.int_in(d.get("fee_bp"), 0, 2000)
        ab = u.int_in(d.get("apr_bp"), 0, 3000)
        tm = u.int_in(d.get("term"), 24, 360)
        ut0 = u.int_in(d.get("util"), 0, 10000000)
        eb = u.int_in(d.get("esc_bp"), 0, 1500)
        sr = u.int_in(d.get("srec"), 0, 10000000)
        if c is None or fb is None or ab is None or tm is None or ut0 is None or eb is None or sr is None:
            return u.inv(tid, "bad_v")

        def payment(amount, months):
            low, high = 0, amount + u.div_he(amount * ab * months, 120000) + 1
            while low < high:
                p = (low + high) // 2
                rem = amount
                for _ in range(months):
                    rem = rem + u.div_he(rem * ab, 120000) - p
                    if rem <= 0:
                        break
                if rem <= 0:
                    high = p
                else:
                    low = p + 1
            return low

        prin = c + u.div_he(c * fb, 10000)
        credit = u.div_he(c * 30, 100)
        p1 = payment(prin, tm)
        left = prin
        for _ in range(18):
            left = left + u.div_he(left * ab, 120000) - p1
            if left < 0:
                left = 0
        left_after = left - credit
        if left_after < 0:
            left_after = 0
        p2 = payment(left_after, tm - 18)
        save = 0
        cur = ut0
        for mo in range(1, 25):
            if mo > 1 and (mo - 1) % 12 == 0:
                cur = u.div_he(cur * (10000 + eb), 10000)
            save += cur + sr
        c_ncf = save - (c - credit)
        l_ncf = save - 18 * p1 - 6 * p2
        return {
            "task_id": tid,
            "status": "valid",
            "pay1": p1,
            "pay2": p2,
            "bal_after_itc": left_after,
            "savings_24": save,
            "cash_ncf": c_ncf,
            "loan_ncf": l_ncf,
            "loan_minus_cash": l_ncf - c_ncf,
        }

    def fn_check_ss(tid, d, u):
        p = u.int_in(d.get("pia"), 1, 100000000)
        f = u.int_in(d.get("fra"), 780, 840)
        c = u.int_in(d.get("claim"), 744, 840)
        r = u.int_in(d.get("disc_bp"), 0, 1500)
        h = u.int_in(d.get("horizon"), 12, 600)
        if p is None or f is None or c is None or r is None or h is None:
            return u.inv(tid, "bad_v")
        if c < f:
            em = f - c
            a = em if em < 36 else 36
            b = em - 36 if em > 36 else 0
            cut = 4 * a + 3 * b
            monthly = u.div_he(p * (720 - cut), 720)
            early_m = em
            late_m = 0
        elif c > f:
            late_m = c - f
            if late_m > 840 - f:
                late_m = 840 - f
            monthly = u.div_he(p * (150 + late_m), 150)
            early_m = 0
        else:
            monthly = p
            early_m = 0
            late_m = 0
        sc = 1000000000
        fct = sc
        total = 0
        for t in range(h):
            if 744 + t >= c:
                total += u.div_he(monthly * fct, sc)
            fct = u.div_he(fct * 120000, 120000 + r)
        return {
            "task_id": tid,
            "status": "valid",
            "benefit": monthly,
            "pv_total": total,
            "early_months": early_m,
            "delayed_months": late_m,
        }

    def fn_check_step(tid, d, u):
        c = u.int_in(d.get("cost"), 0, 1000000000000)
        h = u.int_in(d.get("hi"), 0, 1000000000000)
        l = u.int_in(d.get("lo"), 0, 1000000000000)
        w = u.str_id(d.get("own"), 20)
        if c is None or h is None or l is None or w is None:
            return u.inv(tid, "bad_v")
        if w not in ("community", "joint"):
            return u.inv(tid, "bad_own")
        if h < l:
            return u.inv(tid, "bad_q")
        mid = u.div_he(h + l, 2)
        if w == "community":
            nb = mid
            bp = 10000
            flag = True
        else:
            nb = u.div_he(c, 2) + u.div_he(mid, 2)
            bp = 5000
            flag = False
        return {
            "task_id": tid,
            "status": "valid",
            "fmv": mid,
            "stepped_basis": nb,
            "step_up_amount": nb - c,
            "step_up_pct_bp": bp,
            "is_full": flag,
        }

    def fn_check_str(tid, d, u):
        a0 = u.int_in(d.get("adr"), 100, 10000000)
        o0 = u.int_in(d.get("occ"), 0, 100)
        am = u.int_in(d.get("amp"), 0, 80)
        pb = u.int_in(d.get("plat_bp"), 0, 3000)
        mb = u.int_in(d.get("mgmt_bp"), 0, 3000)
        ins0 = u.int_in(d.get("ins"), 0, 10000000)
        pit0 = u.int_in(d.get("piti"), 0, 10000000)
        cl0 = u.int_in(d.get("clean"), 0, 10000000)
        st = u.int_in(d.get("stay"), 1, 30)
        tb = u.int_in(d.get("tax_bp"), 0, 2000)
        ca = u.int_in(d.get("cash"), 1000, 1000000000000)
        if (a0 is None or o0 is None or am is None or pb is None or mb is None
                or ins0 is None or pit0 is None or cl0 is None or st is None
                or tb is None or ca is None):
            return u.inv(tid, "bad_v")
        days = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        h = am // 2
        rev = 0
        nights = 0
        for i in range(12):
            m = i + 1
            if m in (5, 6, 7, 8):
                delta = am
                om = o0 + h
            elif m in (1, 2, 11, 12):
                delta = -am
                om = o0 - h
            else:
                delta = 0
                om = o0
            if om < 0:
                om = 0
            elif om > 100:
                om = 100
            rate = u.div_he(a0 * (100 + delta), 100)
            nn = u.div_he(om * days[i], 100)
            rev += rate * nn
            nights += nn
        p_fee = u.div_he(rev * pb, 10000)
        m_fee = u.div_he(rev * mb, 10000)
        clean_total = u.div_he(nights, st) * cl0
        ins_yr = ins0 * 12
        pit_yr = pit0 * 12
        net0 = rev - p_fee - m_fee - clean_total - ins_yr - pit_yr
        coc = u.div_he(net0 * 10000, ca)
        tax0 = u.div_he(rev * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_nights": nights,
            "gross_revenue": rev,
            "platform_fee": p_fee,
            "mgmt_fee": m_fee,
            "cleaning_cost": clean_total,
            "annual_insurance": ins_yr,
            "annual_piti": pit_yr,
            "lodging_tax": tax0,
            "net_cash_flow": net0,
            "coc_bp": coc,
        }

    CHECK_FNS = {
        "fin-pf-sinking-fund-monthly-xfer": fn_check_sinking,
        "fin-pf-solar-srec-loan-cashflow": fn_check_solar,
        "fin-pf-ss-claim-age-62-to-70": fn_check_ss,
        "fin-pf-step-up-basis-estate-1014": fn_check_step,
        "fin-pf-str-airbnb-seasonal-model": fn_check_str,
    }
    return CHECK_FNS


def _init_b3():
    def c_1099misc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("box1_rents", "box2_royalties", "box3_prizes", "box6_medical", "box10_attorney")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        a = []
        for k in keys:
            z = u.int_in(d[k], 0, 10**12)
            if z is None:
                return u.inv(tid, "bad_amount")
            a.append(z)
        se = a[0] + a[1]
        s1 = a[2]
        sc = a[3]
        af = a[4]
        return {"task_id": tid, "status": "valid", "schedule_e_total": se, "schedule_1_total": s1,
                "schedule_c_total": sc, "attorney_fees_total": af, "total_reported": se + s1 + sc + af}

    def c_1099q(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("gross_distribution", "earnings", "qualified_expenses", "waiver")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        gross = u.int_in(d["gross_distribution"], 1, 10**15)
        if gross is None:
            return u.inv(tid, "bad_gross")
        earn = u.int_in(d["earnings"], 0, 10**15)
        if earn is None:
            return u.inv(tid, "bad_earnings")
        if earn > gross:
            return u.inv(tid, "earnings_gt_gross")
        qual = u.int_in(d["qualified_expenses"], 0, 10**15)
        if qual is None:
            return u.inv(tid, "bad_qualified")
        w = u.str_id(d["waiver"], 40)
        if w is None or w not in ("none", "scholarship", "military_academy", "death_disability"):
            return u.inv(tid, "bad_waiver")
        qc = qual if qual < gross else gross
        taxable = u.div_he(earn * (gross - qc), gross)
        penalty = 0 if w != "none" else u.div_he(taxable * 10, 100)
        return {"task_id": tid, "status": "valid", "taxable_earnings": taxable,
                "penalty_10pct": penalty, "exception_applied": w != "none"}

    def c_2210(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("ytd_3mo", "ytd_5mo", "ytd_8mo", "ytd_12mo")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        a = []
        for k in keys:
            z = u.int_in(d[k], 0, 10**15)
            if z is None:
                return u.inv(tid, "bad_ytd")
            a.append(z)
        if not (a[0] <= a[1] <= a[2] <= a[3]):
            return u.inv(tid, "nonmonotonic")
        return {"task_id": tid, "status": "valid",
                "annualized_jan_mar": u.div_he(a[0] * 12, 3),
                "annualized_jan_may": u.div_he(a[1] * 12, 5),
                "annualized_jan_aug": u.div_he(a[2] * 12, 8),
                "annualized_jan_dec": u.div_he(a[3] * 12, 12)}

    def c_2441(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("qualifying_persons", "childcare_spend", "dcfsa", "agi", "provider_tin")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        persons = u.int_in(d["qualifying_persons"], 1, 10)
        if persons is None:
            return u.inv(tid, "bad_persons")
        spend = u.int_in(d["childcare_spend"], 0, 10**15)
        if spend is None:
            return u.inv(tid, "bad_spend")
        dcfsa = u.int_in(d["dcfsa"], 0, 10**15)
        if dcfsa is None:
            return u.inv(tid, "bad_dcfsa")
        agi = u.int_in(d["agi"], 0, 10**15)
        if agi is None:
            return u.inv(tid, "bad_agi")
        tin = u.str_id(d["provider_tin"], 20)
        if tin is None or len(tin) != 9 or not tin.isdigit():
            return u.inv(tid, "bad_tin")
        ceiling = 3000 if persons == 1 else 6000
        reduced = ceiling - dcfsa
        if reduced < 0:
            reduced = 0
        eligible = spend if spend < reduced else reduced
        if agi <= 15000:
            rate = 35
        else:
            steps = (agi - 15000 + 1999) // 2000
            rate = 35 - steps
            if rate < 20:
                rate = 20
        credit = u.div_he(eligible * rate, 100)
        return {"task_id": tid, "status": "valid", "expense_ceiling": ceiling,
                "eligible_expenses": eligible, "credit_rate_pct": rate, "credit_amount": credit}

    def c_2555(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("foreign_days", "window_days", "annual_cap", "foreign_salary", "housing_expense", "other_income")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        fd = u.int_in(d["foreign_days"], 0, 366)
        if fd is None:
            return u.inv(tid, "bad_foreign_days")
        wd = u.int_in(d["window_days"], 330, 366)
        if wd is None:
            return u.inv(tid, "bad_window_days")
        if fd > wd:
            return u.inv(tid, "days_exceed_window")
        cap = u.int_in(d["annual_cap"], 1, 10**9)
        if cap is None:
            return u.inv(tid, "bad_cap")
        sal = u.int_in(d["foreign_salary"], 0, 10**15)
        if sal is None:
            return u.inv(tid, "bad_salary")
        hous = u.int_in(d["housing_expense"], 0, 10**15)
        if hous is None:
            return u.inv(tid, "bad_housing")
        oth = u.int_in(d["other_income"], 0, 10**15)
        if oth is None:
            return u.inv(tid, "bad_other")

        def tax_on(x):
            t = 0
            rem = x
            for width, pct in ((12400, 10), (38000, 12), (55300, 22), (96075, 24), (54450, 32), (384375, 35)):
                if rem <= 0:
                    break
                part = width if rem > width else rem
                t += u.div_he(part * pct, 100)
                rem -= part
            if rem > 0:
                t += u.div_he(rem * 37, 100)
            return t

        qualified = fd >= 330
        if qualified:
            prorated = u.div_he(cap * fd, wd)
            excl = sal if sal < prorated else prorated
            hlim = u.div_he(prorated * 30, 100)
            hexcl = hous if hous < hlim else hlim
        else:
            prorated = 0
            excl = 0
            hexcl = 0
        stacked = tax_on(oth + excl + hexcl) - tax_on(excl + hexcl)
        return {"task_id": tid, "status": "valid", "qualified": qualified, "prorated_cap": prorated,
                "excluded_income": excl, "housing_exclusion": hexcl, "stacking_tax": stacked}

    T1 = "fin-tax-1099misc-line-routing"

    T2 = "fin-tax-1099q-529-earnings-tax"

    T3 = "fin-tax-2210-annualized-ai-calc"

    T4 = "fin-tax-2441-depcare-fsa-coord"

    T5 = "fin-tax-2555-feie-presence-330"

    CHECK_FNS = {T1: c_1099misc, T2: c_1099q, T3: c_2210, T4: c_2441, T5: c_2555}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
