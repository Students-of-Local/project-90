#!/usr/bin/env python3
"""Deterministic two-layer checker for the txn-rule-categorize Project 90 skill.

Layer 1 (`runtime`): accepts only the canonical envelope
`{"batch_id": str, "transactions": [{"id", "date", "merchant", "amount", "category",
"needs_review"}], "category_totals": {12 closed categories}, "total_outflow", "total_inflow",
"net_cashflow", "review_ids", "categorized_count", "uncategorized_count"}`. It rejects
fences, prose, wrong keys or types, an amount that is not 2dp money, an invalid category, a
review flag that breaks the uncategorized-or-large-outflow rule, and any total, review list or
count that disagrees with the transactions.
Layer 2 (`grade`): runs Layer 1, then compares the envelope with case["expected"] exactly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

CATEGORIES = (
    "payroll",
    "cloud_infra",
    "saas_software",
    "travel_lodging",
    "meals_dining",
    "shipping_logistics",
    "office_supplies",
    "utilities_telecom",
    "professional_services",
    "marketing_ads",
    "bank_fees",
    "uncategorized",
)
CATEGORY_SET = set(CATEGORIES)
TOP_KEYS = {
    "batch_id",
    "transactions",
    "category_totals",
    "total_outflow",
    "total_inflow",
    "net_cashflow",
    "review_ids",
    "categorized_count",
    "uncategorized_count",
}
TXN_KEYS = {"id", "date", "merchant", "amount", "category", "needs_review"}
REVIEW_OUTFLOW = Decimal("5000.00")
MAX_AMOUNT = Decimal("1000000000")
MONEY_RE = re.compile(r"^-?(?:0|[1-9]\d*)\.\d{2}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class _StrictJSONError(ValueError):
    pass


def _no_constant(name: str) -> Any:
    raise _StrictJSONError(f"{name} is not valid JSON")


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise _StrictJSONError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def _loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_no_constant)


def parse_output(output: str) -> tuple[Any, list[str]]:
    raw = (output or "").strip("\ufeff").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output the one JSON envelope, with no fences."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output only the JSON envelope."]
    try:
        return _loads(raw), []
    except ValueError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc}). Output one JSON object only."]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _money(value: Any) -> Decimal | None:
    if not isinstance(value, str) or not MONEY_RE.fullmatch(value):
        return None
    try:
        parsed = Decimal(value)
    except InvalidOperation:
        return None
    if not parsed.is_finite() or abs(parsed) > MAX_AMOUNT:
        return None
    if parsed == 0 and value.startswith("-"):
        return None
    return parsed


def _check_transactions(transactions: Any, fixes: list[str]) -> list[dict[str, Any]] | None:
    if not isinstance(transactions, list) or not transactions:
        fixes.append("FIX: transactions must be one non-empty array, one object per input line.")
        return None
    cleaned: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, txn in enumerate(transactions):
        label = f"transactions[{index}]"
        if not isinstance(txn, dict) or set(txn) != TXN_KEYS:
            fixes.append(
                f"FIX: {label} must carry exactly id, date, merchant, amount, category and needs_review."
            )
            continue
        txn_id = txn["id"]
        txn_date = txn["date"]
        merchant = txn["merchant"]
        amount = _money(txn["amount"])
        category = txn["category"]
        review = txn["needs_review"]
        ok = True
        if not isinstance(txn_id, str) or not txn_id:
            fixes.append(f"FIX: {label}.id must be one non-empty string.")
            ok = False
        elif txn_id in seen_ids:
            fixes.append(f"FIX: {label}.id repeats an id already listed. Keep each id once.")
            ok = False
        if not isinstance(txn_date, str) or not DATE_RE.fullmatch(txn_date):
            fixes.append(f"FIX: {label}.date must be one YYYY-MM-DD string.")
            ok = False
        else:
            try:
                date.fromisoformat(txn_date)
            except ValueError:
                fixes.append(f"FIX: {label}.date must be a real calendar date.")
                ok = False
        if not isinstance(merchant, str) or not merchant:
            fixes.append(f"FIX: {label}.merchant must be one non-empty string.")
            ok = False
        if amount is None:
            fixes.append(f"FIX: {label}.amount must be a signed money string with exactly two decimals.")
            ok = False
        if not isinstance(category, str) or category not in CATEGORY_SET:
            fixes.append(f"FIX: {label}.category must be one of the twelve closed categories.")
            ok = False
        if not isinstance(review, bool):
            fixes.append(f"FIX: {label}.needs_review must be true or false.")
            ok = False
        if not ok:
            continue
        seen_ids.add(txn_id)
        expected_review = category == "uncategorized" or (amount < 0 and -amount >= REVIEW_OUTFLOW)
        if review is not expected_review:
            fixes.append(
                f"FIX: {label}.needs_review must be true only for an uncategorized merchant or a "
                "single outflow of 5000.00 or more."
            )
            continue
        cleaned.append(
            {
                "id": txn_id,
                "amount": amount,
                "category": category,
                "needs_review": review,
            }
        )
    return cleaned if not fixes else None


def check_runtime(input_text: Any, output: str) -> list[str]:
    value, fixes = parse_output(output)
    if value is None:
        return fixes
    if not isinstance(value, dict):
        return fixes + ["FIX: Output must be one JSON object starting with { and ending with }."]
    extra = set(value) - TOP_KEYS
    missing = TOP_KEYS - set(value)
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level field(s): {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing top-level field(s): {sorted(missing)}.")
    if missing or extra:
        return fixes

    if not isinstance(value["batch_id"], str) or not value["batch_id"]:
        fixes.append("FIX: batch_id must be one non-empty string.")
    transactions = _check_transactions(value["transactions"], fixes)
    if fixes or transactions is None:
        return fixes

    totals = value["category_totals"]
    if not isinstance(totals, dict) or set(totals) != CATEGORY_SET:
        return fixes + ["FIX: category_totals must carry exactly the twelve closed categories."]
    parsed_totals: dict[str, Decimal] = {}
    for category in CATEGORIES:
        parsed = _money(totals[category])
        if parsed is None or parsed < 0:
            fixes.append(f"FIX: category_totals[{category!r}] must be a non-negative money string.")
        else:
            parsed_totals[category] = parsed
    if fixes:
        return fixes

    total_outflow = _money(value["total_outflow"])
    total_inflow = _money(value["total_inflow"])
    net_cashflow = _money(value["net_cashflow"])
    if total_outflow is None or total_outflow < 0:
        fixes.append("FIX: total_outflow must be a non-negative money string.")
    if total_inflow is None or total_inflow < 0:
        fixes.append("FIX: total_inflow must be a non-negative money string.")
    if net_cashflow is None:
        fixes.append("FIX: net_cashflow must be a signed money string.")
    if fixes or total_outflow is None or total_inflow is None or net_cashflow is None:
        return fixes

    if net_cashflow != total_inflow - total_outflow:
        fixes.append("FIX: net_cashflow must equal total_inflow minus total_outflow.")
        return fixes

    computed_outflow = Decimal("0.00")
    computed_inflow = Decimal("0.00")
    computed_totals = {category: Decimal("0.00") for category in CATEGORIES}
    computed_review: list[str] = []
    for txn in transactions:
        amount = txn["amount"]
        if amount < 0:
            computed_outflow += -amount
            computed_totals[txn["category"]] += -amount
        elif amount > 0:
            computed_inflow += amount
        if txn["needs_review"]:
            computed_review.append(txn["id"])

    if computed_outflow != total_outflow:
        fixes.append("FIX: total_outflow must equal the sum of every outflow magnitude.")
    if computed_inflow != total_inflow:
        fixes.append("FIX: total_inflow must equal the sum of every refund or credit.")
    for category in CATEGORIES:
        if computed_totals[category] != parsed_totals[category]:
            fixes.append(
                f"FIX: category_totals[{category!r}] must equal that category's outflow sum."
            )
    if recomputed := sum(parsed_totals.values(), Decimal("0.00")):
        if recomputed != total_outflow:
            fixes.append("FIX: category_totals must add up to total_outflow.")
    if fixes:
        return fixes

    review_ids = value["review_ids"]
    if not isinstance(review_ids, list) or not all(isinstance(item, str) for item in review_ids):
        return fixes + ["FIX: review_ids must be one array of transaction ids."]
    if review_ids != computed_review:
        fixes.append(
            "FIX: review_ids must list every needs_review id once, in transaction order."
        )
    if len(review_ids) != len(set(review_ids)):
        fixes.append("FIX: review_ids repeats an id. List each review id once.")

    categorized = sum(1 for txn in transactions if txn["category"] != "uncategorized")
    uncategorized = len(transactions) - categorized
    for field, want in (
        ("categorized_count", categorized),
        ("uncategorized_count", uncategorized),
    ):
        got = value[field]
        if not _is_int(got) or got != want:
            fixes.append(f"FIX: {field} must equal the matching transaction count.")
    if (
        _is_int(value["categorized_count"])
        and _is_int(value["uncategorized_count"])
        and value["categorized_count"] + value["uncategorized_count"] != len(transactions)
    ):
        fixes.append("FIX: categorized_count plus uncategorized_count must equal the transaction count.")
    return fixes


def _diff(expected: Any, actual: Any, path: str) -> list[str]:
    label = path or "output"
    if isinstance(expected, bool) or isinstance(actual, bool):
        if not (isinstance(expected, bool) and isinstance(actual, bool) and expected == actual):
            return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
        return []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"FAIL: {label} = {actual!r}, expected an object."]
        problems: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            child = f"{path}.{key}" if path else str(key)
            if key not in actual:
                problems.append(f"FAIL: Missing key {child!r}.")
            elif key not in expected:
                problems.append(f"FAIL: Unexpected key {child!r}.")
            else:
                problems.extend(_diff(expected[key], actual[key], child))
        return problems
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return [f"FAIL: {label} = {actual!r}, expected an array."]
        if len(expected) != len(actual):
            return [f"FAIL: {label} has {len(actual)} items, expected {len(expected)}."]
        problems = []
        for index, (want, got) in enumerate(zip(expected, actual)):
            problems.extend(_diff(want, got, f"{path}[{index}]"))
        return problems
    if _is_int(expected):
        if not _is_int(actual) or actual != expected:
            return [f"FAIL: {label} = {actual!r}, expected whole number {expected!r}."]
        return []
    if expected is None:
        if actual is not None:
            return [f"FAIL: {label} = {actual!r}, expected null."]
        return []
    if not isinstance(expected, str) or not isinstance(actual, str) or expected != actual:
        return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", ""), output)
    if errors:
        return errors
    try:
        actual = _loads((output or "").strip())
    except ValueError as exc:
        return [f"FAIL: Output is not valid JSON ({exc})."]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = _loads(expected)
        except ValueError:
            return ["FAIL: Expected value is not JSON."]
    if not isinstance(expected, dict):
        return ["FAIL: Expected value is not an object."]
    return _diff(expected, actual, "")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (
        check_runtime(case.get("input", ""), output)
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
