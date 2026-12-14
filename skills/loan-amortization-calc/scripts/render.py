#!/usr/bin/env python3
"""Deterministic renderer for the loan-amortization-calc Project 90 skill.

Pure function of --input ONLY. A <=3B student model reads a borrower brief and copies one
flat 7-key JSON loan card: loan_id, principal, annual_rate_pct, term_value, term_unit,
extra_monthly, start_month. This script owns ALL arithmetic: the exact level monthly
payment, month-by-month amortization at cent precision, the accelerated schedule with the
extra principal, interest saved, months saved, and the payoff month. The model never
computes, rounds, or converts anything.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

CARD_KEYS = (
    "loan_id",
    "principal",
    "annual_rate_pct",
    "term_value",
    "term_unit",
    "extra_monthly",
    "start_month",
)
ALLOWED_KEYS = set(CARD_KEYS)

CENT = Decimal("0.01")
ONE = Decimal(1)
ZERO = Decimal("0.00")
MAX_PRINCIPAL = Decimal("10000000")
MAX_RATE_PCT = Decimal("50")
MAX_EXTRA = Decimal("100000")
MAX_TERM_MONTHS = 600
MAX_LOAN_ID_CHARS = 64

MONTH_RE = re.compile(r"^(\d{4})[-/](\d{1,2})$")
MONTH_NAME_RE = re.compile(r"^([A-Za-z]{3,9})\.?[\s,]+(\d{4})$")
MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
MONTH_UNITS = {"months", "month", "mo", "mos"}
YEAR_UNITS = {"years", "year", "yrs", "yr"}


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _as_decimal(raw: Any, field: str) -> tuple[Decimal | None, str | None]:
    """Accept JSON numbers and numeric strings that carry currency or percent decoration."""
    if isinstance(raw, bool) or raw is None:
        return None, f"FIX: {field} must be a number, not text or a boolean."
    if isinstance(raw, int):
        return Decimal(raw), None
    if isinstance(raw, float):
        if raw != raw or raw in (float("inf"), float("-inf")):
            return None, f"FIX: {field} must be a finite number."
        return Decimal(str(raw)), None
    if isinstance(raw, str):
        text = raw.strip().replace("$", "").replace(",", "").replace("%", "").replace(" ", "")
        if not text:
            return None, f"FIX: {field} is empty. Copy the number from the brief."
        try:
            return Decimal(text), None
        except InvalidOperation:
            return None, f"FIX: {field} must be a plain number with no words or units."
    return None, f"FIX: {field} must be a number, not {type(raw).__name__}."


def _parse_term(value_raw: Any, unit_raw: Any) -> tuple[int | None, str | None]:
    value, err = _as_decimal(value_raw, "term_value")
    if err:
        return None, err
    if value <= 0 or value != value.to_integral_value():
        return None, "FIX: term_value must be a positive whole number of months or years."
    unit = unit_raw.strip().lower() if isinstance(unit_raw, str) else ""
    if unit in MONTH_UNITS:
        months = int(value)
    elif unit in YEAR_UNITS:
        months = int(value) * 12
    else:
        return (
            None,
            'FIX: term_unit must be "months" or "years", copied from the brief as written.',
        )
    if months < 1 or months > MAX_TERM_MONTHS:
        return None, "FIX: the term must be between 1 and 600 months."
    return months, None


def _parse_start_month(raw: Any) -> tuple[tuple[int, int] | None, str | None]:
    if not isinstance(raw, str):
        return None, "FIX: start_month must be text like 2026-03."
    text = raw.strip()
    match = MONTH_RE.match(text)
    if match:
        year, month = int(match.group(1)), int(match.group(2))
    else:
        named = MONTH_NAME_RE.match(text)
        month = MONTHS.get(named.group(1).lower()) if named else None
        if not named or month is None:
            return None, "FIX: start_month must be the first payment month as YYYY-MM."
        year = int(named.group(2))
    if not (1900 <= year <= 2200) or not (1 <= month <= 12):
        return None, "FIX: start_month must be a real month as YYYY-MM."
    return (year, month), None


def _level_payment(principal: Decimal, monthly_rate: Decimal, months: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 60
        if monthly_rate == 0:
            return _money(principal / Decimal(months))
        growth = (ONE + monthly_rate) ** months
        payment = principal * monthly_rate * growth / (growth - ONE)
    return _money(payment)


def _schedule(
    principal: Decimal,
    monthly_rate: Decimal,
    months: int,
    payment: Decimal,
    extra: Decimal,
) -> list[tuple[Decimal, Decimal, Decimal]] | None:
    """Month-by-month rows of (interest, principal, amount paid), each rounded to cents."""
    balance = principal
    rows: list[tuple[Decimal, Decimal, Decimal]] = []
    month = 0
    with localcontext() as ctx:
        ctx.prec = 60
        while month < months and balance > 0:
            month += 1
            interest = _money(balance * monthly_rate)
            due = payment + extra
            if month == months or balance + interest <= due:
                paid = _money(balance + interest)
            else:
                paid = due
            principal_paid = paid - interest
            if principal_paid <= 0:
                return None
            if principal_paid > balance:
                principal_paid = balance
                paid = principal_paid + interest
            balance = balance - principal_paid
            rows.append((interest, principal_paid, paid))
    if balance > 0 or not rows:
        return None
    return rows


def _add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, total % 12 + 1


def render_card(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: "
            "loan_id, principal, annual_rate_pct, term_value, term_unit, extra_monthly, start_month."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with an opening brace."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object that starts with an opening brace and ends with a closing brace."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, ["FIX: Invalid JSON syntax. Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object."]

    keys = set(data.keys())
    missing = [key for key in CARD_KEYS if key not in keys]
    extra_keys = sorted(keys - ALLOWED_KEYS)
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra_keys:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(extra_keys)}."]

    fixes: list[str] = []

    raw_id = data["loan_id"]
    loan_id: str | None = None
    if not isinstance(raw_id, str) or not raw_id.strip():
        fixes.append("FIX: loan_id must be a non-empty string copied from the brief.")
    else:
        loan_id = raw_id.strip()
        if len(loan_id) > MAX_LOAN_ID_CHARS:
            fixes.append(f"FIX: loan_id is longer than {MAX_LOAN_ID_CHARS} characters; copy only the loan reference code.")

    principal, err = _as_decimal(data["principal"], "principal")
    if err:
        fixes.append(err)
        principal = None
    elif principal <= 0 or principal > MAX_PRINCIPAL:
        fixes.append("FIX: principal must be greater than zero and no more than 10000000.")
        principal = None

    rate, err = _as_decimal(data["annual_rate_pct"], "annual_rate_pct")
    if err:
        fixes.append(err)
        rate = None
    elif rate < 0 or rate > MAX_RATE_PCT:
        fixes.append("FIX: annual_rate_pct must be between 0 and 50 as a percent number.")
        rate = None

    term_months, err = _parse_term(data["term_value"], data["term_unit"])
    if err:
        fixes.append(err)

    extra, err = _as_decimal(data["extra_monthly"], "extra_monthly")
    if err:
        fixes.append(err)
        extra = None
    elif extra < 0 or extra > MAX_EXTRA:
        fixes.append("FIX: extra_monthly must be zero or a positive amount.")
        extra = None

    start, err = _parse_start_month(data["start_month"])
    if err:
        fixes.append(err)

    if (
        fixes
        or loan_id is None
        or principal is None
        or rate is None
        or term_months is None
        or extra is None
        or start is None
    ):
        return None, fixes

    with localcontext() as ctx:
        ctx.prec = 60
        monthly_rate = rate / Decimal(100) / Decimal(12)
    payment = _level_payment(principal, monthly_rate, term_months)
    if payment <= 0:
        return None, ["FIX: principal, rate, and term do not produce a positive monthly payment."]

    baseline = _schedule(principal, monthly_rate, term_months, payment, ZERO)
    actual = _schedule(principal, monthly_rate, term_months, payment, _money(extra))
    if baseline is None or actual is None:
        return None, [
            "FIX: principal, rate, and term do not form a payable loan. Recheck principal, annual_rate_pct, and term_value."
        ]

    baseline_interest = sum((row[0] for row in baseline), ZERO)
    actual_interest = sum((row[0] for row in actual), ZERO)
    saved = baseline_interest - actual_interest
    if saved < 0:
        saved = ZERO
    months_saved = len(baseline) - len(actual)
    if months_saved < 0:
        months_saved = 0

    year, month = start
    payoff_year, payoff_month = _add_months(year, month, len(actual) - 1)
    first_interest, first_principal, _ = actual[0]

    rendered = {
        "loan_id": loan_id,
        "principal": float(principal),
        "annual_rate_pct": float(rate),
        "term_months": term_months,
        "monthly_payment": float(payment),
        "baseline_total_interest": float(baseline_interest),
        "actual_months": len(actual),
        "actual_total_interest": float(actual_interest),
        "interest_saved": float(saved),
        "months_saved": months_saved,
        "payoff_month": f"{payoff_year:04d}-{payoff_month:02d}",
        "first_month_interest": float(first_interest),
        "first_month_principal": float(first_principal),
        "final_payment": float(actual[-1][2]),
    }
    return json.dumps(rendered, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument(
        "--case",
        default=None,
        help="Accepted for CLI compatibility; ignored by this pure renderer.",
    )
    args = ap.parse_args()

    if args.case:
        pass

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_card(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
