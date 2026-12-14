#!/usr/bin/env python3
"""Deterministic two-layer checker for the loan-amortization-calc Project 90 skill.

Layer 1 (`runtime`): inspects ONLY the rendered canonical JSON. It proves the artifact is
well formed and internally consistent: exact 14-key set, real numbers at cent precision,
whole-number month counts, an ISO payoff month, and the amortization identities
(interest_saved equals the baseline-minus-actual difference, the first payment splits into
interest plus principal, the schedule never runs past the contractual term).
Layer 2 (`grade`): runs Layer 1, then compares every field against case["expected"] exactly.
Diagnostics name the rule that failed, never an expected value.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REQUIRED_KEYS = (
    "loan_id",
    "principal",
    "annual_rate_pct",
    "term_months",
    "monthly_payment",
    "baseline_total_interest",
    "actual_months",
    "actual_total_interest",
    "interest_saved",
    "months_saved",
    "payoff_month",
    "first_month_interest",
    "first_month_principal",
    "final_payment",
)

MONEY_FIELDS = (
    "principal",
    "monthly_payment",
    "baseline_total_interest",
    "actual_total_interest",
    "interest_saved",
    "first_month_interest",
    "first_month_principal",
    "final_payment",
)
COUNT_FIELDS = ("term_months", "actual_months", "months_saved")
CENT = Decimal("0.01")
MAX_TERM_MONTHS = 600
MAX_PRINCIPAL = Decimal("10000000")
MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_FENCE = "`" * 3


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _is_number(raw: Any) -> bool:
    return isinstance(raw, (int, float)) and not isinstance(raw, bool)


def _to_decimal(raw: Any) -> Decimal | None:
    if not _is_number(raw):
        return None
    try:
        value = Decimal(str(raw))
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    return value


def _to_count(raw: Any) -> int | None:
    value = _to_decimal(raw)
    if value is None:
        return None
    if value != value.to_integral_value():
        return None
    return int(value)


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. The renderer must emit one raw JSON object."
        ]
    if _FENCE in raw:
        return None, [
            "FIX: Remove markdown code fences. Emit ONLY the raw JSON object."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single JSON object with no prose before or after it."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, ["FIX: Invalid JSON syntax. Emit strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object."]
    return data, []


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    keys = set(data.keys())
    missing = [key for key in REQUIRED_KEYS if key not in keys]
    extra = sorted(keys - set(REQUIRED_KEYS))
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    loan_id = data["loan_id"]
    if not isinstance(loan_id, str) or not loan_id.strip():
        fixes.append("FIX: loan_id must be a non-empty string copied from the brief.")

    numbers: dict[str, Decimal] = {}
    for field in (*MONEY_FIELDS, "annual_rate_pct"):
        value = _to_decimal(data[field])
        if value is None:
            fixes.append(f"FIX: {field} must be a finite JSON number, not text.")
        else:
            numbers[field] = value

    counts: dict[str, int] = {}
    for field in COUNT_FIELDS:
        count = _to_count(data[field])
        if count is None:
            fixes.append(f"FIX: {field} must be a whole number of months, written as a JSON integer.")
        else:
            counts[field] = count

    payoff = data["payoff_month"]
    if not isinstance(payoff, str) or not MONTH_RE.match(payoff):
        fixes.append("FIX: payoff_month must be a calendar month written as YYYY-MM.")

    if fixes:
        return fixes

    principal = numbers["principal"]
    rate = numbers["annual_rate_pct"]
    payment = numbers["monthly_payment"]
    baseline_interest = numbers["baseline_total_interest"]
    actual_interest = numbers["actual_total_interest"]
    interest_saved = numbers["interest_saved"]
    first_interest = numbers["first_month_interest"]
    first_principal = numbers["first_month_principal"]
    final_payment = numbers["final_payment"]
    term_months = counts["term_months"]
    actual_months = counts["actual_months"]
    months_saved = counts["months_saved"]

    if principal <= 0 or principal > MAX_PRINCIPAL:
        fixes.append("FIX: principal must be greater than zero and no more than 10000000.")
    if rate < 0 or rate > 50:
        fixes.append("FIX: annual_rate_pct must be between 0 and 50 as a percent number.")
    if payment <= 0:
        fixes.append("FIX: monthly_payment must be greater than zero.")
    if final_payment <= 0:
        fixes.append("FIX: final_payment must be greater than zero.")
    if baseline_interest < 0 or actual_interest < 0 or interest_saved < 0:
        fixes.append("FIX: interest amounts must be zero or positive.")
    if first_interest < 0 or first_principal < 0:
        fixes.append("FIX: first_month_interest and first_month_principal must be zero or positive.")
    if term_months < 1 or term_months > MAX_TERM_MONTHS:
        fixes.append("FIX: term_months must be between 1 and 600.")
    if actual_months < 1:
        fixes.append("FIX: actual_months must be at least 1.")
    if actual_months > term_months:
        fixes.append("FIX: actual_months cannot exceed term_months.")
    if months_saved < 0:
        fixes.append("FIX: months_saved must be zero or positive.")
    if actual_months + months_saved > term_months:
        fixes.append("FIX: actual_months plus months_saved cannot exceed term_months.")
    if actual_interest > baseline_interest:
        fixes.append("FIX: actual_total_interest cannot exceed baseline_total_interest.")
    if _money(interest_saved) != _money(baseline_interest - actual_interest):
        fixes.append("FIX: interest_saved must equal baseline_total_interest minus actual_total_interest.")
    first_split = _money(first_interest + first_principal)
    if actual_months > 1 and first_split + CENT < _money(payment):
        fixes.append(
            "FIX: first_month_interest plus first_month_principal must cover the monthly_payment."
        )
    if rate == 0 and (baseline_interest != 0 or actual_interest != 0 or interest_saved != 0):
        fixes.append("FIX: a 0 percent annual_rate_pct loan has zero interest in every total.")
    if rate == 0 and first_interest != 0:
        fixes.append("FIX: a 0 percent annual_rate_pct loan has zero first_month_interest.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    if data["loan_id"] != exp["loan_id"]:
        errors.append(f"FAIL: loan_id={data['loan_id']!r} expected {exp['loan_id']!r}")
    if data["payoff_month"] != exp["payoff_month"]:
        errors.append(f"FAIL: payoff_month={data['payoff_month']!r} expected {exp['payoff_month']!r}")

    for field in COUNT_FIELDS:
        if int(data[field]) != int(exp[field]):
            errors.append(f"FAIL: {field}={data[field]!r} expected {exp[field]!r}")

    for field in (*MONEY_FIELDS, "annual_rate_pct"):
        got = _to_decimal(data[field])
        want = _to_decimal(exp[field])
        if got is None or want is None:
            errors.append(f"FAIL: {field} is not a finite number")
        elif _money(got) != _money(want):
            errors.append(f"FAIL: {field}={data[field]!r} expected {exp[field]!r}")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(str(case["input"]), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
