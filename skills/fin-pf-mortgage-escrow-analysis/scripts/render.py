#!/usr/bin/env python3
"""Deterministic renderer for fin-pf-mortgage-escrow-analysis."""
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
    def fn_render_escrow(tid, d, u):
        req = ("tax_annual_cents", "insurance_annual_cents", "tax_month",
               "insurance_month", "start_balance_cents", "deposit_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tax = u.int_in(d["tax_annual_cents"], 0, 10 ** 12)
        ins = u.int_in(d["insurance_annual_cents"], 0, 10 ** 12)
        tm = u.int_in(d["tax_month"], 1, 12)
        im = u.int_in(d["insurance_month"], 1, 12)
        st = u.int_in(d["start_balance_cents"], 0, 10 ** 12)
        dep = u.int_in(d["deposit_cents"], 0, 10 ** 12)
        if None in (tax, ins, tm, im, st, dep):
            return u.inv(tid, "bad_field")
        annual = tax + ins
        cushion = u.div_he(annual * 2, 12)
        required = u.div_he(annual + cushion, 12)
        bal = st
        mn = st
        for m in range(1, 13):
            bal += dep
            if m == tm:
                bal -= tax
            if m == im:
                bal -= ins
            if bal < mn:
                mn = bal
        shortage = cushion - bal
        surplus = 0
        if shortage < 0:
            surplus = -shortage
            shortage = 0
        return {
            "task_id": tid, "status": "valid",
            "annual_disbursements_cents": annual,
            "cushion_limit_cents": cushion,
            "required_monthly_deposit_cents": required,
            "ending_balance_cents": bal,
            "minimum_balance_cents": mn,
            "shortage_cents": shortage,
            "surplus_cents": surplus,
            "cushion_compliant": (0 <= bal <= cushion),
        }

    def fn_render_pmi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("home_value_cents", "loan_amount_cents", "annual_rate_bps", "term_months")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        extra = d.get("extra_monthly_cents", 0)
        if extra is None:
            extra = 0
        hv = u.int_in(d["home_value_cents"], 1, 10 ** 12)
        loan = u.int_in(d["loan_amount_cents"], 1, 10 ** 12)
        rate = u.int_in(d["annual_rate_bps"], 0, 20000)
        term = u.int_in(d["term_months"], 1, 600)
        ex = u.int_in(extra, 0, 10 ** 12)
        if None in (hv, loan, rate, term, ex):
            return u.inv(tid, "bad_field")

        def pay(P, r, n):
            lo = 0
            hi = P + u.div_he(P * r * n, 120000) + 1
            while lo < hi:
                mid = (lo + hi) // 2
                bal = P
                for _ in range(n):
                    bal = bal + u.div_he(bal * r, 120000) - mid
                    if bal <= 0:
                        bal = 0
                        break
                if bal <= 0:
                    hi = mid
                else:
                    lo = mid + 1
            return lo

        def reach(P, p, target, r, n):
            if P <= target:
                return 0
            bal = P
            for m in range(1, n + 1):
                bal = bal + u.div_he(bal * r, 120000) - p
                if bal < 0:
                    bal = 0
                if bal <= target:
                    return m
            return 0

        sched = pay(loan, rate, term)
        t80 = u.div_he(hv * 80, 100)
        t78 = u.div_he(hv * 78, 100)
        m80 = reach(loan, sched + ex, t80, rate, term)
        m78 = reach(loan, sched, t78, rate, term)
        return {
            "task_id": tid, "status": "valid",
            "scheduled_payment_cents": sched,
            "accelerated_payment_cents": sched + ex,
            "target_80_cents": t80,
            "target_78_cents": t78,
            "month_80_ltv": m80,
            "month_78_ltv": m78,
        }

    def fn_render_points(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("loan_amount_cents", "par_rate_bps", "term_months", "points", "seller_credit_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        loan = u.int_in(d["loan_amount_cents"], 1, 10 ** 12)
        par = u.int_in(d["par_rate_bps"], 200, 20000)
        term = u.int_in(d["term_months"], 1, 600)
        pts = u.int_in(d["points"], 0, 20)
        credit = u.int_in(d["seller_credit_cents"], 0, 10 ** 12)
        if None in (loan, par, term, pts, credit):
            return u.inv(tid, "bad_field")
        perm = par - pts * 25
        if perm < 0:
            return u.inv(tid, "bad_rate")

        def pay(P, r, n):
            lo, hi = 0, P + u.div_he(P * r * n, 120000) + 1
            while lo < hi:
                mid = (lo + hi) // 2
                bal = P
                for _ in range(n):
                    bal = bal + u.div_he(bal * r, 120000) - mid
                    if bal <= 0:
                        bal = 0
                        break
                if bal <= 0:
                    hi = mid
                else:
                    lo = mid + 1
            return lo

        p_par = pay(loan, par, term)
        p_perm = pay(loan, perm, term)
        p1 = pay(loan, par - 200, term)
        p2 = pay(loan, par - 100, term)
        s_perm = p_par - p_perm
        s1 = p_par - p1
        s2 = p_par - p2
        pts_cost = u.div_he(loan * pts, 100)
        y1 = min(12, term)
        y2 = min(12, max(0, term - 12))
        buy_cost = y1 * s1 + y2 * s2
        buy_end = y1 + y2
        pts_be = 0
        if pts_cost == 0:
            pts_be = 0
        elif s_perm > 0:
            pts_be = (pts_cost + s_perm - 1) // s_perm
        buy_be = buy_end if buy_cost > 0 else 0
        tie = 0
        if pts_cost > 0 and s_perm > 0 and buy_be > 0:
            tie = pts_be if pts_be >= buy_be else buy_be
            if tie > term:
                tie = 0
        excess = credit - buy_cost
        return {
            "task_id": tid, "status": "valid",
            "permanent_rate_bps": perm,
            "points_cost_cents": pts_cost,
            "points_monthly_savings_cents": s_perm,
            "points_breakeven_month": pts_be,
            "buydown_cost_cents": buy_cost,
            "buydown_year1_savings_cents": s1,
            "buydown_year2_savings_cents": s2,
            "buydown_breakeven_month": buy_be,
            "seller_credit_excess_cents": excess,
            "credit_covers_buydown": (excess >= 0),
            "tie_month": tie,
        }

    def fn_render_refi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("current_balance_cents", "current_rate_bps", "current_remaining_months",
               "new_rate_bps", "new_term_months", "closing_costs_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cb = u.int_in(d["current_balance_cents"], 1, 10 ** 12)
        cr = u.int_in(d["current_rate_bps"], 0, 20000)
        cm = u.int_in(d["current_remaining_months"], 1, 600)
        nr = u.int_in(d["new_rate_bps"], 0, 20000)
        nm = u.int_in(d["new_term_months"], 1, 600)
        cc = u.int_in(d["closing_costs_cents"], 0, 10 ** 12)
        if None in (cb, cr, cm, nr, nm, cc):
            return u.inv(tid, "bad_field")

        def pay(P, r, n):
            lo, hi = 0, P + u.div_he(P * r * n, 120000) + 1
            while lo < hi:
                mid = (lo + hi) // 2
                bal = P
                for _ in range(n):
                    bal = bal + u.div_he(bal * r, 120000) - mid
                    if bal <= 0:
                        bal = 0
                        break
                if bal <= 0:
                    hi = mid
                else:
                    lo = mid + 1
            return lo

        np = cb + cc
        p_cur = pay(cb, cr, cm)
        p_new = pay(np, nr, nm)
        bal_c, bal_n = cb, np
        cum_c = cum_n = 0
        be = 0
        for m in range(1, max(cm, nm) + 1):
            if bal_c > 0:
                due = bal_c + u.div_he(bal_c * cr, 120000)
                pc = p_cur if p_cur < due else due
                bal_c = due - pc
                cum_c += pc
            if bal_n > 0:
                due = bal_n + u.div_he(bal_n * nr, 120000)
                pn = p_new if p_new < due else due
                bal_n = due - pn
                cum_n += pn
            diff = (bal_c - bal_n) - (cum_n - cum_c)
            if diff >= 0 and be == 0:
                be = m
        return {
            "task_id": tid, "status": "valid",
            "new_loan_principal_cents": np,
            "current_monthly_payment_cents": p_cur,
            "new_monthly_payment_cents": p_new,
            "monthly_payment_change_cents": p_cur - p_new,
            "breakeven_month": be,
        }

    def fn_render_nua(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("basis_cents", "fmv_cents", "ordinary_rate_bps", "ltcg_rate_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        basis = u.int_in(d["basis_cents"], 0, 10 ** 12)
        fmv = u.int_in(d["fmv_cents"], 0, 10 ** 12)
        ordr = u.int_in(d["ordinary_rate_bps"], 0, 10000)
        ltcg = u.int_in(d["ltcg_rate_bps"], 0, 10000)
        if None in (basis, fmv, ordr, ltcg):
            return u.inv(tid, "bad_field")
        if fmv < basis:
            return u.inv(tid, "fmv_below_basis")
        spread = fmv - basis
        nua_ord = u.div_he(basis * ordr, 10000)
        nua_cap = u.div_he(spread * ltcg, 10000)
        nua_total = nua_ord + nua_cap
        roll = u.div_he(fmv * ordr, 10000)
        sav = roll - nua_total
        return {
            "task_id": tid, "status": "valid",
            "nua_spread_cents": spread,
            "nua_ordinary_tax_cents": nua_ord,
            "nua_ltcg_tax_cents": nua_cap,
            "nua_total_tax_cents": nua_total,
            "rollover_ordinary_tax_cents": roll,
            "nua_savings_cents": sav,
            "nua_advantage": (sav > 0),
        }

    RENDER_FNS = {
        "fin-pf-mortgage-escrow-analysis": fn_render_escrow,
        "fin-pf-mortgage-pmi-80-78-ltv": fn_render_pmi,
        "fin-pf-mortgage-points-21-buydown": fn_render_points,
        "fin-pf-mortgage-refi-breakeven": fn_render_refi,
        "fin-pf-nua-employer-stock-tax": fn_render_nua,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_wheel(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        strike = u.int_in(d.get("strike_cents"), 1, 10_000_000)
        put = u.int_in(d.get("put_premium_cents"), 0, 10_000_000)
        call = u.int_in(d.get("call_premium_cents"), 0, 10_000_000)
        fees = u.int_in(d.get("fees_cents"), 0, 10_000_000)
        contracts = u.int_in(d.get("contracts"), 1, 1000)
        days = u.int_in(d.get("days"), 1, 3650)
        if any(v is None for v in (strike, put, call, fees, contracts, days)):
            return u.inv(tid, "bad_value")
        shares = contracts * 100
        gross = (put + call) * shares
        net = gross - fees
        basis_total = strike * shares - net
        basis_ps = u.div_he(basis_total, shares)
        apy = u.div_he(net * 10000 * 365, strike * shares * days)
        return {"task_id": tid, "status": "valid", "shares": shares, "gross_premium_cents": gross,
                "net_premium_cents": net, "total_basis_cents": basis_total,
                "basis_per_share_cents": basis_ps, "break_even_cents": basis_ps,
                "annualized_yield_bps": apy}

    def fn_render_split(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        has_j = "bills" in d
        has_c = "bills_csv" in d
        if has_j and has_c:
            return u.inv(tid, "bad_shape")
        if not has_j and not has_c:
            return u.need(tid, ["bills"])
        a = u.int_in(d.get("income_a_cents"), 1, 10_000_000_000)
        b = u.int_in(d.get("income_b_cents"), 1, 10_000_000_000)
        if a is None or b is None:
            return u.inv(tid, "bad_value")
        total = 0
        shared = 0
        if has_c:
            rows = u.parse_csv(d.get("bills_csv"), ("label", "amount_cents", "shared"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                lab = u.str_id(r[0], 40)
                amt = u.csv_int(r[1], 0, 100_000_000)
                flg = u.csv_bool(r[2])
                if lab is None or amt is None or flg is None:
                    return u.inv(tid, "bad_csv")
                if flg:
                    total += amt
                    shared += 1
        else:
            rows = d.get("bills")
            if type(rows) is not list or not rows or len(rows) > 50:
                return u.inv(tid, "bad_value")
            for r in rows:
                if type(r) is not list or len(r) != 3:
                    return u.inv(tid, "bad_value")
                lab = u.str_id(r[0], 40)
                amt = u.int_in(r[1], 0, 100_000_000)
                if lab is None or amt is None or type(r[2]) is not bool:
                    return u.inv(tid, "bad_value")
                if r[2]:
                    total += amt
                    shared += 1
        if shared == 0:
            return u.inv(tid, "bad_value")
        inc = a + b
        pa = u.div_he(total * a, inc)
        pb = total - pa
        ea = u.div_he(total, 2)
        eb = total - ea
        diff = pa - ea
        if diff > 0:
            settle, direction = diff, "a_to_b"
        elif diff < 0:
            settle, direction = -diff, "b_to_a"
        else:
            settle, direction = 0, "none"
        return {"task_id": tid, "status": "valid", "total_shared_cents": total,
                "proportional_a_cents": pa, "proportional_b_cents": pb,
                "even_a_cents": ea, "even_b_cents": eb, "settlement_cents": settle,
                "direction": direction, "income_a_share_bps": u.div_he(a * 10000, inc)}

    def fn_render_pension(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        lump = u.int_in(d.get("lump_cents"), 100_000, 100_000_000_000)
        monthly = u.int_in(d.get("monthly_cents"), 1_000, 10_000_000)
        start = u.int_in(d.get("start_age"), 50, 90)
        first = u.int_in(d.get("first_death_age"), 50, 110)
        end = u.int_in(d.get("end_age"), 55, 110)
        cola = u.int_in(d.get("cola_bps"), 0, 1000)
        surv = u.int_in(d.get("survivor_pct"), 0, 100)
        if any(v is None for v in (lump, monthly, start, first, end, cola, surv)):
            return u.inv(tid, "bad_value")
        if not (start < end and start <= first <= end):
            return u.inv(tid, "bad_value")
        years = end - start
        mpay = monthly
        cfs = []
        total = 0
        for y in range(years):
            fm = (first - start) * 12 - y * 12
            if fm < 0:
                fm = 0
            elif fm > 12:
                fm = 12
            sm = 12 - fm
            cf = mpay * fm + u.div_he(mpay * surv, 100) * sm
            cfs.append(cf)
            total += cf
            mpay = u.div_he(mpay * (10000 + cola), 10000)
        if total <= 0:
            return u.inv(tid, "bad_value")
        n = len(cfs)
        def covers(bps):
            den = 10000 + bps
            h = 0
            npow = 1
            for cf in cfs:
                h = h * den + cf * npow
                npow *= 10000
            return 10000 * h >= lump * pow(den, n)
        lo, hi = -9999, 200000
        if not covers(lo) or covers(hi):
            return u.inv(tid, "bad_range")
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if covers(mid):
                lo = mid
            else:
                hi = mid
        return {"task_id": tid, "status": "valid", "months_total": years * 12,
                "nominal_pension_cents": total, "first_year_cents": cfs[0],
                "last_year_cents": cfs[-1], "irr_bps": lo, "lump_cents": lump}

    def fn_render_pslf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        bal = u.int_in(d.get("balance_cents"), 1000, 100_000_000_000)
        agi = u.int_in(d.get("agi_cents"), 0, 10_000_000_000)
        fam = u.int_in(d.get("family_size"), 1, 12)
        qual = u.int_in(d.get("qualifying_payments"), 0, 120)
        rate = u.int_in(d.get("rate_bps"), 0, 3000)
        plan = d.get("plan")
        if any(v is None for v in (bal, agi, fam, qual, rate)):
            return u.inv(tid, "bad_value")
        if type(plan) is not str or plan not in ("save", "ibr"):
            return u.inv(tid, "bad_value")
        fpl = 1_565_000 + 550_000 * (fam - 1)
        if plan == "save":
            pct_f, pct_i = 225, 5
        else:
            pct_f, pct_i = 150, 15
        thr = u.div_he(fpl * pct_f, 100)
        disc = agi - thr
        if disc < 0:
            disc = 0
        pay = u.div_he(disc * pct_i, 1200)
        months = 120 - qual
        if pay <= 0 or months <= 0:
            pv = 0
        else:
            den = 120000 + rate
            h = 0
            npow = 1
            for _ in range(months):
                h = h * den + pay * npow
                npow *= 120000
            pv = u.div_he(120000 * h, pow(den, months))
        if bal > pv:
            rec = "pslf"
        elif pv > bal:
            rec = "payoff"
        else:
            rec = "tie"
        return {"task_id": tid, "status": "valid", "fpl_cents": fpl,
                "income_threshold_cents": thr, "discretionary_annual_cents": disc,
                "monthly_payment_cents": pay, "months_remaining": months,
                "pslf_total_paid_cents": pay * months, "pslf_pv_cents": pv,
                "payoff_cents": bal, "pv_savings_cents": bal - pv, "recommendation": rec}

    def fn_render_relo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        c_sal = u.int_in(d.get("c_sal"), 1_000_000, 10_000_000_000)
        t_sal = u.int_in(d.get("t_sal"), 1_000_000, 10_000_000_000)
        c_tax = u.int_in(d.get("c_tax"), 0, 8000)
        t_tax = u.int_in(d.get("t_tax"), 0, 8000)
        c_sales = u.int_in(d.get("c_sales"), 0, 3000)
        t_sales = u.int_in(d.get("t_sales"), 0, 3000)
        c_rent = u.int_in(d.get("c_rent"), 0, 5_000_000_000)
        t_rent = u.int_in(d.get("t_rent"), 0, 5_000_000_000)
        c_comm = u.int_in(d.get("c_comm"), 0, 5_000_000_000)
        t_comm = u.int_in(d.get("t_comm"), 0, 5_000_000_000)
        c_child = u.int_in(d.get("c_child"), 0, 5_000_000_000)
        t_child = u.int_in(d.get("t_child"), 0, 5_000_000_000)
        spend = u.int_in(d.get("spend"), 0, 5_000_000_000)
        vals = (c_sal, t_sal, c_tax, t_tax, c_sales, t_sales, c_rent, t_rent, c_comm, t_comm, c_child, t_child, spend)
        if any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        c_net_sal = c_sal - u.div_he(c_sal * c_tax, 10000)
        t_net_sal = t_sal - u.div_he(t_sal * t_tax, 10000)
        c_st = u.div_he(spend * c_sales, 10000)
        t_st = u.div_he(spend * t_sales, 10000)
        c_net = c_net_sal - c_st - c_rent - c_comm - c_child
        t_net = t_net_sal - t_st - t_rent - t_comm - t_child
        delta = t_net - c_net
        if delta > 0:
            better = "target"
        elif delta < 0:
            better = "current"
        else:
            better = "tie"
        return {"task_id": tid, "status": "valid", "current_net_salary_cents": c_net_sal,
                "target_net_salary_cents": t_net_sal, "current_sales_tax_cents": c_st,
                "target_sales_tax_cents": t_st, "current_net_cents": c_net,
                "target_net_cents": t_net, "delta_cents": delta, "better": better}

    RENDER_FNS = {
        "fin-pf-options-wheel-cost-basis": fn_render_wheel,
        "fin-pf-partner-proportional-split": fn_render_split,
        "fin-pf-pension-lump-vs-annuity": fn_render_pension,
        "fin-pf-pslf-save-ibr-vs-payoff": fn_render_pslf,
        "fin-pf-relocation-col-tax-net": fn_render_relo,
    }
    return RENDER_FNS


def _init_b2():
    def fn_sinking(tid, d, u):
        bill = u.int_in(d.get("bill"), 1, 1000000000)
        due = u.int_in(d.get("due"), 1, 12)
        bal = u.int_in(d.get("bal"), 0, 1000000000)
        xfer = u.int_in(d.get("xfer"), 0, 1000000000)
        if bill is None or due is None or bal is None or xfer is None:
            return u.inv(tid, "bad_v")
        gap = bill - bal
        req = 0 if gap <= 0 else (gap + due - 1) // due
        min_bal = bal + xfer * due - bill
        shortfall = -min_bal if min_bal < 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "required_monthly": req,
            "min_balance": min_bal,
            "shortfall": shortfall,
            "monthly_ok": xfer >= req,
        }

    def fn_solar(tid, d, u):
        cost = u.int_in(d.get("cost"), 1000, 1000000000)
        fee_bp = u.int_in(d.get("fee_bp"), 0, 2000)
        apr_bp = u.int_in(d.get("apr_bp"), 0, 3000)
        term = u.int_in(d.get("term"), 24, 360)
        util = u.int_in(d.get("util"), 0, 10000000)
        esc_bp = u.int_in(d.get("esc_bp"), 0, 1500)
        srec = u.int_in(d.get("srec"), 0, 10000000)
        if cost is None or fee_bp is None or apr_bp is None or term is None or util is None or esc_bp is None or srec is None:
            return u.inv(tid, "bad_v")

        def pay(principal, n):
            lo, hi = 0, principal + u.div_he(principal * apr_bp * n, 120000) + 1
            while lo < hi:
                mid = (lo + hi) // 2
                bal = principal
                for _ in range(n):
                    bal = bal + u.div_he(bal * apr_bp, 120000) - mid
                    if bal <= 0:
                        break
                if bal <= 0:
                    hi = mid
                else:
                    lo = mid + 1
            return lo

        principal = cost + u.div_he(cost * fee_bp, 10000)
        itc = u.div_he(cost * 30, 100)
        pay1 = pay(principal, term)
        bal = principal
        for _ in range(18):
            bal = bal + u.div_he(bal * apr_bp, 120000) - pay1
            if bal < 0:
                bal = 0
        bal_after = bal - itc
        if bal_after < 0:
            bal_after = 0
        pay2 = pay(bal_after, term - 18)
        savings = 0
        ut = util
        for mo in range(1, 25):
            if mo > 1 and (mo - 1) % 12 == 0:
                ut = u.div_he(ut * (10000 + esc_bp), 10000)
            savings += ut + srec
        cash_ncf = savings - (cost - itc)
        loan_ncf = savings - 18 * pay1 - 6 * pay2
        return {
            "task_id": tid,
            "status": "valid",
            "pay1": pay1,
            "pay2": pay2,
            "bal_after_itc": bal_after,
            "savings_24": savings,
            "cash_ncf": cash_ncf,
            "loan_ncf": loan_ncf,
            "loan_minus_cash": loan_ncf - cash_ncf,
        }

    def fn_ss(tid, d, u):
        pia = u.int_in(d.get("pia"), 1, 100000000)
        fra = u.int_in(d.get("fra"), 780, 840)
        claim = u.int_in(d.get("claim"), 744, 840)
        disc = u.int_in(d.get("disc_bp"), 0, 1500)
        hor = u.int_in(d.get("horizon"), 12, 600)
        if pia is None or fra is None or claim is None or disc is None or hor is None:
            return u.inv(tid, "bad_v")
        if claim < fra:
            early = fra - claim
            first = early if early < 36 else 36
            extra = early - 36 if early > 36 else 0
            red = 4 * first + 3 * extra
            benefit = u.div_he(pia * (720 - red), 720)
            delayed = 0
        elif claim > fra:
            late = claim - fra
            cap = 840 - fra
            if late > cap:
                late = cap
            benefit = u.div_he(pia * (150 + late), 150)
            early = 0
            delayed = late
        else:
            benefit = pia
            early = 0
            delayed = 0
        scale = 1000000000
        fac = scale
        pv = 0
        for t in range(hor):
            if 744 + t >= claim:
                pv += u.div_he(benefit * fac, scale)
            fac = u.div_he(fac * 120000, 120000 + disc)
        return {
            "task_id": tid,
            "status": "valid",
            "benefit": benefit,
            "pv_total": pv,
            "early_months": early,
            "delayed_months": delayed,
        }

    def fn_step(tid, d, u):
        cost = u.int_in(d.get("cost"), 0, 1000000000000)
        hi = u.int_in(d.get("hi"), 0, 1000000000000)
        lo = u.int_in(d.get("lo"), 0, 1000000000000)
        own = u.str_id(d.get("own"), 20)
        if cost is None or hi is None or lo is None or own is None:
            return u.inv(tid, "bad_v")
        if own not in ("community", "joint"):
            return u.inv(tid, "bad_own")
        if hi < lo:
            return u.inv(tid, "bad_q")
        fmv = u.div_he(hi + lo, 2)
        if own == "community":
            basis = fmv
            pct = 10000
            full = True
        else:
            basis = u.div_he(cost, 2) + u.div_he(fmv, 2)
            pct = 5000
            full = False
        return {
            "task_id": tid,
            "status": "valid",
            "fmv": fmv,
            "stepped_basis": basis,
            "step_up_amount": basis - cost,
            "step_up_pct_bp": pct,
            "is_full": full,
        }

    def fn_str(tid, d, u):
        adr = u.int_in(d.get("adr"), 100, 10000000)
        occ = u.int_in(d.get("occ"), 0, 100)
        amp = u.int_in(d.get("amp"), 0, 80)
        plat_bp = u.int_in(d.get("plat_bp"), 0, 3000)
        mgmt_bp = u.int_in(d.get("mgmt_bp"), 0, 3000)
        ins = u.int_in(d.get("ins"), 0, 10000000)
        piti = u.int_in(d.get("piti"), 0, 10000000)
        clean = u.int_in(d.get("clean"), 0, 10000000)
        stay = u.int_in(d.get("stay"), 1, 30)
        tax_bp = u.int_in(d.get("tax_bp"), 0, 2000)
        cash = u.int_in(d.get("cash"), 1000, 1000000000000)
        if (adr is None or occ is None or amp is None or plat_bp is None or mgmt_bp is None
                or ins is None or piti is None or clean is None or stay is None
                or tax_bp is None or cash is None):
            return u.inv(tid, "bad_v")
        dims = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        half = amp // 2
        gross = 0
        nights_total = 0
        for idx in range(12):
            mo = idx + 1
            if mo in (5, 6, 7, 8):
                adj = amp
                occ_m = occ + half
            elif mo in (1, 2, 11, 12):
                adj = -amp
                occ_m = occ - half
            else:
                adj = 0
                occ_m = occ
            if occ_m < 0:
                occ_m = 0
            if occ_m > 100:
                occ_m = 100
            adr_m = u.div_he(adr * (100 + adj), 100)
            nights_m = u.div_he(occ_m * dims[idx], 100)
            gross += adr_m * nights_m
            nights_total += nights_m
        plat = u.div_he(gross * plat_bp, 10000)
        mgmt = u.div_he(gross * mgmt_bp, 10000)
        stays = u.div_he(nights_total, stay)
        cleaning = stays * clean
        ins_year = ins * 12
        piti_year = piti * 12
        net = gross - plat - mgmt - cleaning - ins_year - piti_year
        coc_bp = u.div_he(net * 10000, cash)
        tax = u.div_he(gross * tax_bp, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "total_nights": nights_total,
            "gross_revenue": gross,
            "platform_fee": plat,
            "mgmt_fee": mgmt,
            "cleaning_cost": cleaning,
            "annual_insurance": ins_year,
            "annual_piti": piti_year,
            "lodging_tax": tax,
            "net_cash_flow": net,
            "coc_bp": coc_bp,
        }

    RENDER_FNS = {
        "fin-pf-sinking-fund-monthly-xfer": fn_sinking,
        "fin-pf-solar-srec-loan-cashflow": fn_solar,
        "fin-pf-ss-claim-age-62-to-70": fn_ss,
        "fin-pf-step-up-basis-estate-1014": fn_step,
        "fin-pf-str-airbnb-seasonal-model": fn_str,
    }
    return RENDER_FNS


def _init_b3():
    def r_1099misc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("box1_rents", "box2_royalties", "box3_prizes", "box6_medical", "box10_attorney")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in keys:
            x = u.int_in(d[k], 0, 10**12)
            if x is None:
                return u.inv(tid, "bad_amount")
            vals.append(x)
        e = vals[0] + vals[1]
        s1 = vals[2]
        sc = vals[3]
        af = vals[4]
        return {"task_id": tid, "status": "valid", "schedule_e_total": e, "schedule_1_total": s1,
                "schedule_c_total": sc, "attorney_fees_total": af, "total_reported": e + s1 + sc + af}

    def r_1099q(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("gross_distribution", "earnings", "qualified_expenses", "waiver")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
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

    def r_2210(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("ytd_3mo", "ytd_5mo", "ytd_8mo", "ytd_12mo")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
        v = []
        for k in keys:
            x = u.int_in(d[k], 0, 10**15)
            if x is None:
                return u.inv(tid, "bad_ytd")
            v.append(x)
        if not (v[0] <= v[1] <= v[2] <= v[3]):
            return u.inv(tid, "nonmonotonic")
        return {"task_id": tid, "status": "valid",
                "annualized_jan_mar": u.div_he(v[0] * 12, 3),
                "annualized_jan_may": u.div_he(v[1] * 12, 5),
                "annualized_jan_aug": u.div_he(v[2] * 12, 8),
                "annualized_jan_dec": u.div_he(v[3] * 12, 12)}

    def r_2441(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("qualifying_persons", "childcare_spend", "dcfsa", "agi", "provider_tin")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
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

    def r_2555(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("foreign_days", "window_days", "annual_cap", "foreign_salary", "housing_expense", "other_income")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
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

    RENDER_FNS = {T1: r_1099misc, T2: r_1099q, T3: r_2210, T4: r_2441, T5: r_2555}
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
