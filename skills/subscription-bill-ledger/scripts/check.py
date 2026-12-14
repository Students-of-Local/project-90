#!/usr/bin/env python3
"""Deterministic two-layer checker for the subscription-bill-ledger Project 90 skill.

Layer 1 (`runtime`) reads ONLY the ledger input and the candidate output. It proves the
artifact is well formed and internally consistent: the exact key set and types, one bill
per BILLS line in the same order, every echoed field matching its source line, exact
monthly and annual conversions, days-until-due arithmetic, overdue and due-soon flags,
manual-pay alerts, sorted category totals whose parts sum to the burn totals, and a
sorted upcoming schedule that lists every non-overdue bill once.

Layer 2 (`grade`) runs Layer 1, then compares every field against case["expected"].
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

OUTPUT_KEYS = (
    "ledger_id",
    "as_of_date",
    "bill_count",
    "bills",
    "category_totals",
    "total_monthly_burn",
    "total_annual_burn",
    "upcoming_bills",
)
OUTPUT_KEY_SET = set(OUTPUT_KEYS)
BILL_KEYS = {
    "vendor",
    "amount",
    "cycle",
    "next_due",
    "category",
    "autopay",
    "monthly_equivalent",
    "annual_total",
    "days_until_due",
    "due_within_7_days",
    "overdue",
    "manual_pay_due_soon",
}
CATEGORY_KEYS = {"category", "monthly_total", "annual_total"}
UPCOMING_KEYS = {"vendor", "next_due", "amount", "days_until_due", "manual_pay_due_soon"}
CYCLES = ("monthly", "quarterly", "annual", "weekly", "biweekly")
CENT = Decimal("0.01")
MAX_MONEY = Decimal("1000000000")
ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
MONEY_RE = re.compile(r"^\$?\s*(\d[\d,]*(?:\.\d{1,2})?)$")
LEDGER_RE = re.compile(r"^\s*LEDGER_ID\s*:\s*(.*?)\s*$", re.I)
AS_OF_RE = re.compile(r"^\s*AS_OF\s*:\s*(.*?)\s*$", re.I)
MONTHLY_FACTOR = {
    "monthly": Decimal("1"),
    "quarterly": Decimal("1") / Decimal("3"),
    "annual": Decimal("1") / Decimal("12"),
    "weekly": Decimal("52") / Decimal("12"),
    "biweekly": Decimal("26") / Decimal("12"),
}
ANNUAL_FACTOR = {
    "monthly": Decimal("12"),
    "quarterly": Decimal("4"),
    "annual": Decimal("1"),
    "weekly": Decimal("52"),
    "biweekly": Decimal("26"),
}
CYCLE_ALIASES = {
    "monthly": "monthly",
    "month": "monthly",
    "per month": "monthly",
    "every month": "monthly",
    "mo": "monthly",
    "quarterly": "quarterly",
    "quarter": "quarterly",
    "per quarter": "quarterly",
    "every quarter": "quarterly",
    "qtr": "quarterly",
    "annual": "annual",
    "annually": "annual",
    "yearly": "annual",
    "year": "annual",
    "per year": "annual",
    "every year": "annual",
    "yr": "annual",
    "weekly": "weekly",
    "week": "weekly",
    "per week": "weekly",
    "every week": "weekly",
    "biweekly": "biweekly",
    "bi weekly": "biweekly",
    "every 2 weeks": "biweekly",
    "every two weeks": "biweekly",
    "fortnightly": "biweekly",
    "fortnight": "biweekly",
}
AUTOPAY_TRUE = {"yes", "y", "true", "auto", "autopay", "automatic", "on"}
AUTOPAY_FALSE = {"no", "n", "false", "manual", "off"}


def _iso(text: Any) -> datetime.date | None:
    if not isinstance(text, str):
        return None
    match = ISO_RE.match(text.strip())
    if match is None:
        return None
    try:
        return datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _cents(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        decimal_value = Decimal(str(value))
    except InvalidOperation:
        return None
    if not decimal_value.is_finite():
        return None
    if decimal_value < 0 or decimal_value > MAX_MONEY:
        return None
    return decimal_value.quantize(CENT, rounding=ROUND_HALF_UP)


def _int_value(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _text(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def _source_bill(line: str, index: int) -> tuple[dict[str, Any] | None, list[str]]:
    label = f"BILLS line {index + 1}"
    if not line.strip():
        return None, [f"FIX: {label} is blank; copy only the non-empty bill lines."]
    parts = [part.strip() for part in line.split("|")]
    if len(parts) != 6:
        return None, [f"FIX: {label} must have six pipe-separated fields."]
    vendor, amount_text, cycle_text, due_text, category, autopay_text = parts
    if not vendor or not category:
        return None, [f"FIX: {label} must have a vendor and a category."]
    match = MONEY_RE.match(amount_text)
    if match is None:
        return None, [f"FIX: {label} amount must be a plain amount such as 19.99."]
    try:
        amount = Decimal(match.group(1).replace(",", "")).quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None, [f"FIX: {label} amount must be a plain amount such as 19.99."]
    if amount <= 0 or amount > MAX_MONEY:
        return None, [f"FIX: {label} amount must be greater than zero and not too large."]
    folded = re.sub(r"[\s_-]+", " ", cycle_text.strip().lower())
    cycle = CYCLE_ALIASES.get(folded)
    if cycle is None:
        return None, [f"FIX: {label} cycle word is not one of the five allowed cadences."]
    due = _iso(due_text)
    if due is None:
        return None, [f"FIX: {label} NextDue must be an ISO YYYY-MM-DD date."]
    autopay_text = autopay_text.strip().lower()
    if autopay_text in AUTOPAY_TRUE:
        autopay = True
    elif autopay_text in AUTOPAY_FALSE:
        autopay = False
    else:
        return None, [f"FIX: {label} AutoPay must be yes or no."]
    return {
        "vendor": vendor,
        "amount": amount,
        "cycle": cycle,
        "next_due": due,
        "category": category,
        "autopay": autopay,
    }, []


def _parse_input(input_text: str) -> tuple[dict[str, Any] | None, list[str]]:
    normalized = input_text.replace("\r\n", "\n").replace("\r", "\n")
    ledger_id: str | None = None
    as_of_text: str | None = None
    raw_lines: list[str] = []
    in_bills = False
    for line in normalized.split("\n"):
        if not in_bills:
            match = LEDGER_RE.match(line)
            if match is not None and ledger_id is None:
                ledger_id = match.group(1).strip()
                continue
            match = AS_OF_RE.match(line)
            if match is not None and as_of_text is None:
                as_of_text = match.group(1).strip()
                continue
            if line.strip().upper() == "BILLS:":
                in_bills = True
            continue
        if line.strip():
            raw_lines.append(line.strip())
    if not ledger_id or not as_of_text or not raw_lines:
        return None, ["FIX: The input ledger must have LEDGER_ID, AS_OF, and BILLS lines."]
    as_of = _iso(as_of_text)
    if as_of is None:
        return None, ["FIX: The input AS_OF line must be an ISO YYYY-MM-DD date."]
    sources: list[dict[str, Any]] = []
    issues: list[str] = []
    for index, line in enumerate(raw_lines):
        source, line_issues = _source_bill(line, index)
        issues.extend(line_issues)
        if source is not None:
            sources.append(source)
    if issues or len(sources) != len(raw_lines):
        return None, issues or ["FIX: The input ledger has an unreadable BILLS line."]
    return {"ledger_id": ledger_id, "as_of": as_of, "sources": sources}, []


def _monthly(amount: Decimal, cycle: str) -> Decimal:
    return (amount * MONTHLY_FACTOR[cycle]).quantize(CENT, rounding=ROUND_HALF_UP)


def _annual(amount: Decimal, cycle: str) -> Decimal:
    return (amount * ANNUAL_FACTOR[cycle]).quantize(CENT, rounding=ROUND_HALF_UP)


def _check_top(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object."]
    keys = set(data)
    missing = [key for key in OUTPUT_KEYS if key not in keys]
    extra = sorted(keys - OUTPUT_KEY_SET)
    issues: list[str] = []
    if missing:
        issues.append("FIX: Output is missing required top-level keys: " + ", ".join(missing) + ".")
    if extra:
        issues.append("FIX: Remove unexpected top-level keys: " + ", ".join(extra) + ".")
    if issues:
        return issues
    if _text(data["ledger_id"]) is None:
        issues.append("FIX: ledger_id must be a non-empty string.")
    if _iso(data["as_of_date"]) is None:
        issues.append("FIX: as_of_date must be an ISO YYYY-MM-DD date.")
    count = _int_value(data["bill_count"])
    if count is None or count < 1:
        issues.append("FIX: bill_count must be a positive integer.")
    if not isinstance(data["bills"], list) or not data["bills"]:
        issues.append("FIX: bills must be a non-empty array.")
    if not isinstance(data["category_totals"], list):
        issues.append("FIX: category_totals must be an array.")
    if _cents(data["total_monthly_burn"]) is None:
        issues.append("FIX: total_monthly_burn must be a non-negative amount.")
    if _cents(data["total_annual_burn"]) is None:
        issues.append("FIX: total_annual_burn must be a non-negative amount.")
    if not isinstance(data["upcoming_bills"], list):
        issues.append("FIX: upcoming_bills must be an array.")
    return issues


def _check_bill(
    bill: Any, source: dict[str, Any], index: int, as_of: datetime.date
) -> tuple[list[str], dict[str, Any] | None]:
    label = f"bills[{index}]"
    if not isinstance(bill, dict):
        return [f"FIX: {label} must be one JSON object."], None
    issues: list[str] = []
    keys = set(bill)
    missing = sorted(BILL_KEYS - keys)
    extra = sorted(keys - BILL_KEYS)
    if missing:
        issues.append(f"FIX: {label} is missing keys: " + ", ".join(missing) + ".")
    if extra:
        issues.append(f"FIX: {label} has unexpected keys: " + ", ".join(extra) + ".")
    if issues:
        return issues, None
    vendor = _text(bill["vendor"])
    category = _text(bill["category"])
    cycle = bill["cycle"]
    next_due = _iso(bill["next_due"])
    autopay = bill["autopay"]
    amount = _cents(bill["amount"])
    monthly = _cents(bill["monthly_equivalent"])
    annual = _cents(bill["annual_total"])
    days = _int_value(bill["days_until_due"])
    due_soon = bill["due_within_7_days"]
    overdue = bill["overdue"]
    manual_soon = bill["manual_pay_due_soon"]
    if vendor is None:
        issues.append(f"FIX: {label} vendor must be a non-empty string.")
    elif vendor != source["vendor"]:
        issues.append(f"FIX: {label} vendor must match its BILLS line.")
    if category is None:
        issues.append(f"FIX: {label} category must be a non-empty string.")
    elif category != source["category"]:
        issues.append(f"FIX: {label} category must match its BILLS line.")
    if cycle not in CYCLES:
        issues.append(f"FIX: {label} cycle word is not one of the five allowed cadences.")
    elif cycle != source["cycle"]:
        issues.append(f"FIX: {label} cycle must match its BILLS line.")
    if next_due is None:
        issues.append(f"FIX: {label} next_due must be an ISO YYYY-MM-DD date.")
    elif next_due != source["next_due"]:
        issues.append(f"FIX: {label} next_due must match its BILLS line.")
    if not isinstance(autopay, bool):
        issues.append(f"FIX: {label} autopay must be true or false.")
    elif autopay != source["autopay"]:
        issues.append(f"FIX: {label} autopay must match its BILLS line.")
    if amount is None or amount <= 0:
        issues.append(f"FIX: {label} amount must be a positive amount.")
    elif amount != source["amount"]:
        issues.append(f"FIX: {label} amount must match its BILLS line.")
    if monthly is None:
        issues.append(f"FIX: {label} monthly_equivalent must be a non-negative amount.")
    else:
        expected_monthly = _monthly(source["amount"], source["cycle"])
        if monthly != expected_monthly:
            issues.append(f"FIX: {label} computed monthly_equivalent does not match its line.")
    if annual is None:
        issues.append(f"FIX: {label} annual_total must be a non-negative amount.")
    else:
        expected_annual = _annual(source["amount"], source["cycle"])
        if annual != expected_annual:
            issues.append(f"FIX: {label} computed annual_total does not match its line.")
    expected_days = (source["next_due"] - as_of).days
    if days is None:
        issues.append(f"FIX: {label} days_until_due must be an integer.")
        days = expected_days
    elif days != expected_days:
        issues.append(f"FIX: {label} days_until_due must equal next_due minus as_of_date.")
        days = expected_days
    if not isinstance(due_soon, bool):
        issues.append(f"FIX: {label} due_within_7_days must be true or false.")
    elif due_soon != (0 <= days <= 7):
        issues.append(f"FIX: {label} due_within_7_days must be true only when days_until_due is 0 through 7.")
    if not isinstance(overdue, bool):
        issues.append(f"FIX: {label} overdue must be true or false.")
    elif overdue != (days < 0):
        issues.append(f"FIX: {label} overdue must be true only when days_until_due is negative.")
    if not isinstance(manual_soon, bool):
        issues.append(f"FIX: {label} manual_pay_due_soon must be true or false.")
    elif manual_soon != ((0 <= days <= 7) and not source["autopay"]):
        issues.append(f"FIX: {label} manual_pay_due_soon must be true only for a non-autopay bill due in 0 through 7 days.")
    if issues:
        return issues, None
    return [], {
        "vendor": vendor,
        "category": category,
        "next_due": source["next_due"].isoformat(),
        "amount": amount,
        "monthly": monthly,
        "annual": annual,
        "days": days,
        "manual_soon": manual_soon,
    }


def _check_categories(data: dict[str, Any], views: list[dict[str, Any]]) -> list[str]:
    issues: list[str] = []
    rows = data["category_totals"]
    groups: dict[str, dict[str, Decimal]] = {}
    for view in views:
        category = view["category"]
        if category not in groups:
            groups[category] = {"monthly": Decimal("0.00"), "annual": Decimal("0.00")}
        groups[category]["monthly"] += view["monthly"]
        groups[category]["annual"] += view["annual"]
    seen: list[str] = []
    for index, row in enumerate(rows):
        label = f"category_totals[{index}]"
        if not isinstance(row, dict):
            issues.append(f"FIX: {label} must be one JSON object.")
            continue
        keys = set(row)
        missing = sorted(CATEGORY_KEYS - keys)
        extra = sorted(keys - CATEGORY_KEYS)
        if missing:
            issues.append(f"FIX: {label} is missing keys: " + ", ".join(missing) + ".")
        if extra:
            issues.append(f"FIX: {label} has unexpected keys: " + ", ".join(extra) + ".")
        if missing or extra:
            continue
        category = _text(row["category"])
        monthly = _cents(row["monthly_total"])
        annual = _cents(row["annual_total"])
        if category is None:
            issues.append(f"FIX: {label} category must be a non-empty string.")
            continue
        if category in seen:
            issues.append(f"FIX: {label} category appears more than once.")
        seen.append(category)
        if monthly is None or annual is None:
            issues.append(f"FIX: {label} totals must be non-negative amounts.")
            continue
        expected = groups.get(category)
        if expected is None:
            issues.append(f"FIX: {label} category does not appear in bills.")
        elif monthly != expected["monthly"] or annual != expected["annual"]:
            issues.append(f"FIX: {label} totals must equal the sum of that category's bills.")
    if seen != sorted(seen, key=lambda item: (item.casefold(), item)):
        issues.append("FIX: category_totals must be sorted by category name.")
    if set(seen) != set(groups):
        issues.append("FIX: category_totals must list every category in bills exactly once.")
    return issues


def _check_totals(data: dict[str, Any], views: list[dict[str, Any]]) -> list[str]:
    issues: list[str] = []
    monthly = sum((view["monthly"] for view in views), Decimal("0.00"))
    annual = sum((view["annual"] for view in views), Decimal("0.00"))
    if _cents(data["total_monthly_burn"]) != monthly:
        issues.append("FIX: total_monthly_burn must equal the sum of every bill's monthly_equivalent.")
    if _cents(data["total_annual_burn"]) != annual:
        issues.append("FIX: total_annual_burn must equal the sum of every bill's annual_total.")
    return issues


def _check_upcoming(data: dict[str, Any], views: list[dict[str, Any]]) -> list[str]:
    rows = data["upcoming_bills"]
    expected = [view for view in views if view["days"] >= 0]
    expected.sort(key=lambda view: (view["next_due"], view["vendor"].casefold(), view["vendor"]))
    issues: list[str] = []
    for index, row in enumerate(rows):
        label = f"upcoming_bills[{index}]"
        if not isinstance(row, dict):
            issues.append(f"FIX: {label} must be one JSON object.")
            continue
        keys = set(row)
        missing = sorted(UPCOMING_KEYS - keys)
        extra = sorted(keys - UPCOMING_KEYS)
        if missing:
            issues.append(f"FIX: {label} is missing keys: " + ", ".join(missing) + ".")
        if extra:
            issues.append(f"FIX: {label} has unexpected keys: " + ", ".join(extra) + ".")
    if len(rows) != len(expected):
        issues.append("FIX: upcoming_bills must list every non-overdue bill exactly once.")
    for row, view in zip(rows, expected):
        if not isinstance(row, dict) or set(row) != UPCOMING_KEYS:
            continue
        if _text(row["vendor"]) != view["vendor"]:
            issues.append("FIX: upcoming_bills rows must match the bill vendor.")
            break
        if _iso(row["next_due"]) != _iso(view["next_due"]):
            issues.append("FIX: upcoming_bills rows must match the bill due date.")
            break
        if _cents(row["amount"]) != view["amount"]:
            issues.append("FIX: upcoming_bills rows must match the bill amount.")
            break
        if _int_value(row["days_until_due"]) != view["days"]:
            issues.append("FIX: upcoming_bills rows must match the bill days_until_due.")
            break
        if row["manual_pay_due_soon"] is not view["manual_soon"]:
            issues.append("FIX: upcoming_bills rows must match the bill manual_pay_due_soon flag.")
            break
    if issues:
        return issues
    actual_keys = [(str(row["next_due"]), str(row["vendor"]).casefold(), str(row["vendor"])) for row in rows]
    expected_keys = [(view["next_due"], view["vendor"].casefold(), view["vendor"]) for view in expected]
    if actual_keys != expected_keys:
        return ["FIX: upcoming_bills must be sorted by next_due, then by vendor."]
    return []


def check_runtime(input_text: str, output: str) -> list[str]:
    text = (output or "").strip()
    if not text:
        return ["FIX: Output is empty; emit one raw JSON object."]
    if "```" in text:
        return ["FIX: Remove markdown fences; emit one raw JSON object."]
    try:
        data = json.loads(text)
    except ValueError:
        return ["FIX: Output must be one valid JSON object."]
    top_issues = _check_top(data)
    if top_issues:
        return top_issues
    ledger, input_issues = _parse_input(input_text or "")
    if ledger is None:
        return input_issues
    issues: list[str] = []
    if data["ledger_id"].strip() != ledger["ledger_id"]:
        issues.append("FIX: ledger_id must match the LEDGER_ID line.")
    if _iso(data["as_of_date"]) != ledger["as_of"]:
        issues.append("FIX: as_of_date must match the AS_OF line.")
    sources = ledger["sources"]
    bills = data["bills"]
    if data["bill_count"] != len(bills):
        issues.append("FIX: bill_count must equal the number of rows in bills.")
    if len(bills) != len(sources):
        issues.append("FIX: bills must copy every BILLS line, in order.")
    views: list[dict[str, Any]] = []
    for index in range(min(len(bills), len(sources))):
        bill_issues, view = _check_bill(bills[index], sources[index], index, ledger["as_of"])
        issues.extend(bill_issues)
        if view is not None:
            views.append(view)
    if len(views) == len(bills) == len(sources):
        issues.extend(_check_categories(data, views))
        issues.extend(_check_totals(data, views))
        issues.extend(_check_upcoming(data, views))
    return issues


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    if errors:
        return errors
    try:
        actual = json.loads((output or "").strip())
    except ValueError:
        return ["FIX: Output must be one valid JSON object."]
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ["FIX: The expected value is not valid JSON."]
    if not isinstance(expected, dict):
        return ["FIX: The expected value is not an object."]
    diffs: list[str] = []
    for key in OUTPUT_KEYS:
        if actual.get(key) != expected.get(key):
            diffs.append(f"FIX: {key} does not match the expected ledger summary.")
    return diffs


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except OSError:
        print("FIX: Could not read the case or output file.")
        return 1
    issues = (
        check_runtime(str(case.get("input", "")), output)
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
